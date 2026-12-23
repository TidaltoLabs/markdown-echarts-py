"""ECharts v1 YAML 围栏协议解析、白名单安全策略与 17 种系列语义校验器。"""

from __future__ import annotations

import math
import re
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from typing import Any, TypeGuard

import yaml

from .errors import EChartsFenceError
from .i18n import t

ECHARTS_FENCE_VERSION = 1
DEFAULT_ECHARTS_FENCE_HEIGHT = "80mm"
MAX_FENCE_SOURCE_BYTES = 512 * 1024

SUPPORTED_ECHARTS_SERIES_TYPES: tuple[str, ...] = (
    "line",
    "bar",
    "pie",
    "scatter",
    "radar",
    "heatmap",
    "boxplot",
    "candlestick",
    "tree",
    "treemap",
    "sunburst",
    "graph",
    "sankey",
    "chord",
    "funnel",
    "gauge",
    "pictorialBar",
)
_SUPPORTED_SERIES_SET = frozenset(SUPPORTED_ECHARTS_SERIES_TYPES)

ADVANCED_CHART_TYPES: tuple[str, ...] = (
    "combo",
    "radar",
    "heatmap",
    "scatter",
    "boxplot",
    "funnel",
    "gauge",
    "sankey",
    "treemap",
    "sunburst",
)

VALID_FENCE_THEMES = frozenset({"document", "light", "dark", "aurora-glass", "midnight-glass", "editorial"})
VALID_FENCE_TOP_KEYS = frozenset({"version", "height", "aspectRatio", "theme", "caption", "option"})
_POSITIVE_LENGTH_RE = re.compile(r"^(?:0*[1-9]\d*(?:\.\d+)?|0*\.\d*[1-9]\d*)(?:mm|cm|in|px)$")

ALLOWED_TOP_LEVEL_OPTION_KEYS = frozenset(
    {
        "aria",
        "animation",
        "animationDelay",
        "animationDelayUpdate",
        "animationDuration",
        "animationDurationUpdate",
        "animationEasing",
        "animationEasingUpdate",
        "angleAxis",
        "axisPointer",
        "backgroundColor",
        "calendar",
        "color",
        "darkMode",
        "dataZoom",
        "dataset",
        "grid",
        "legend",
        "polar",
        "radar",
        "radiusAxis",
        "series",
        "textStyle",
        "title",
        "toolbox",
        "tooltip",
        "visualMap",
        "xAxis",
        "yAxis",
    }
)

ALLOWED_TOOLBOX_FEATURES = frozenset({"brush", "dataZoom", "magicType", "restore", "saveAsImage"})

FORBIDDEN_PROPERTY_NAMES = frozenset(
    {
        "__proto__",
        "prototype",
        "constructor",
        "renderItem",
        "optionToContent",
        "contentToOption",
        "extraCssText",
        "onclick",
        "onClick",
        "link",
        "sublink",
    }
)
_FORBIDDEN_PROPERTY_NAMES_LOWER = frozenset(name.lower() for name in FORBIDDEN_PROPERTY_NAMES)

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")
_UNSAFE_URL_OR_SCRIPT_RE = re.compile(
    r"(?i)(?:^(?:javascript|vbscript|blob|file|https?):|^//|^data:|url\s*\(|image://|"
    r"function\s*\(|=>|<\s*(?:script|iframe|svg|object|embed)\b|\beval\s*\(|new\s+Function\b|\bon[a-z]+\s*=)"
)
_FENCE_BLOCK_RE = re.compile(r"(^|\n)(`{3,})echarts[ \t]*\n(.*?)\n\2[ \t]*(?=\n|$)", re.DOTALL)
_AI_FENCE_WRAPPER_RE = re.compile(
    r"^\s*`{3,}(?:echarts|yaml|yml|json)?[ \t]*\n(.*?)\n`{3,}\s*$",
    re.DOTALL | re.IGNORECASE,
)
_ZERO_WIDTH_RE = re.compile(r"[\u200b\ufeff]")
_FULLWIDTH_COLON_KEY_RE = re.compile(r"^([ \t]*)([A-Za-z_][A-Za-z0-9_-]*)[ \t]*：(.*)$")


def repair_ai_echarts_yaml(source: str) -> str:
    """对大模型生成的 ECharts YAML 围栏源码执行无歧义安全预清洗。"""
    text = _ZERO_WIDTH_RE.sub("", str(source or "").replace("\r\n", "\n").replace("\r", "\n"))
    fence_match = _AI_FENCE_WRAPPER_RE.match(text.strip())
    if fence_match:
        text = fence_match.group(1)
    repaired_lines: list[str] = []
    for line in text.split("\n"):
        expanded = line.replace("\t", "  ")
        m = _FULLWIDTH_COLON_KEY_RE.match(expanded)
        if m:
            rest = m.group(3).lstrip()
            repaired_lines.append(f"{m.group(1)}{m.group(2)}: {rest}" if rest else f"{m.group(1)}{m.group(2)}:")
        else:
            repaired_lines.append(expanded)
    return "\n".join(repaired_lines).strip()


def is_unsafe_chart_text(text: str) -> bool:
    """剔除 ASCII 控制字符混淆后检查是否命中危险脚本、协议或事件处理器模式。"""
    normalized = _CONTROL_CHARS_RE.sub("", text or "").strip()
    return bool(_UNSAFE_URL_OR_SCRIPT_RE.search(normalized))


@dataclass(frozen=True)
class EChartsSecurityLimits:
    """ECharts option 结构复杂度与防拒绝服务上限配置。"""

    max_depth: int = 32
    max_nodes: int = 50_000
    max_object_keys: int = 1_000
    max_array_length: int = 20_000
    max_string_length: int = 100_000
    max_series: int = 32
    max_hierarchy_nodes: int = 5_000
    max_graph_nodes: int = 5_000
    max_graph_edges: int = 10_000


DEFAULT_SECURITY_LIMITS = EChartsSecurityLimits()


def _make_strict_yaml_loader(locale: str | None) -> type[yaml.SafeLoader]:
    """构建绑定指定语言上下文的受限 YAML 加载器，拒绝锚点、别名、显式标签与重复键。"""

    class _StrictYamlLoader(yaml.SafeLoader):
        def compose_node(self, parent: yaml.Node | None, index: Any) -> yaml.Node:
            if self.check_event(yaml.AliasEvent):
                raise EChartsFenceError("YAML_ALIAS_NOT_ALLOWED", t("err.yaml_alias", locale=locale))
            event = self.peek_event()
            if getattr(event, "anchor", None):
                raise EChartsFenceError("YAML_ANCHOR_NOT_ALLOWED", t("err.yaml_anchor", locale=locale))
            tag = getattr(event, "tag", None)
            if tag is not None and str(tag) != "!":
                raise EChartsFenceError("YAML_TAG_NOT_ALLOWED", t("err.yaml_tag", locale=locale, tag=tag))

            node = super().compose_node(parent, index)
            if node is None:  # 兼容新旧版本 types-PyYAML 对 compose_node 返回类型的差异
                raise EChartsFenceError("INVALID_YAML", t("err.yaml_syntax", locale=locale, exc="empty node"))
            if isinstance(node, yaml.MappingNode):
                seen_keys: set[Any] = set()
                for k_node, _v_node in node.value:
                    key_repr = getattr(k_node, "value", None)
                    if key_repr in seen_keys:
                        raise EChartsFenceError(
                            "INVALID_YAML",
                            t("err.yaml_duplicate_key", locale=locale, key=key_repr),
                        )
                    seen_keys.add(key_repr)
            return node

    return _StrictYamlLoader


def normalize_option_value(
    value: Any,
    path: tuple[str | int, ...],
    depth: int,
    state: dict[str, int],
    limits: EChartsSecurityLimits,
    *,
    locale: str | None = None,
) -> Any:
    """递归校验并规范化纯 JSON 值，拦截危险脚本、原型污染键与超限结构。"""
    state["nodes"] += 1
    if state["nodes"] > limits.max_nodes:
        raise EChartsFenceError("LIMIT_EXCEEDED", t("err.limit_nodes", locale=locale, max_nodes=limits.max_nodes))
    if depth > limits.max_depth:
        raise EChartsFenceError("LIMIT_EXCEEDED", t("err.limit_depth", locale=locale, max_depth=limits.max_depth))

    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        if not math.isfinite(value):
            raise EChartsFenceError(
                "INVALID_OPTION",
                t("err.non_finite_number", locale=locale, path=".".join(map(str, path))),
            )
        return value
    if isinstance(value, str):
        if len(value) > limits.max_string_length:
            raise EChartsFenceError("LIMIT_EXCEEDED", t("err.limit_string", locale=locale))
        if is_unsafe_chart_text(value):
            raise EChartsFenceError("UNSAFE_OPTION", t("err.unsafe_text", locale=locale))
        if path and path[-1] == "formatter" and ("<" in value or ">" in value):
            raise EChartsFenceError("UNSAFE_OPTION", t("err.unsafe_formatter_html", locale=locale))
        return value
    if isinstance(value, (list, tuple)):
        if len(value) > limits.max_array_length:
            raise EChartsFenceError("LIMIT_EXCEEDED", t("err.limit_array", locale=locale))
        return [
            normalize_option_value(item, (*path, idx), depth + 1, state, limits, locale=locale)
            for idx, item in enumerate(value)
        ]
    if isinstance(value, Mapping):
        if len(value) > limits.max_object_keys:
            raise EChartsFenceError("LIMIT_EXCEEDED", t("err.limit_keys", locale=locale))
        out: dict[str, Any] = {}
        for k, v in value.items():
            sk = str(k)
            if sk.lower() in _FORBIDDEN_PROPERTY_NAMES_LOWER:
                raise EChartsFenceError("UNSAFE_OPTION", t("err.forbidden_property", locale=locale, key=sk))
            if is_unsafe_chart_text(sk):
                raise EChartsFenceError("UNSAFE_OPTION", t("err.unsafe_key", locale=locale, key=sk))
            out[sk] = normalize_option_value(v, (*path, sk), depth + 1, state, limits, locale=locale)
        return out
    raise EChartsFenceError("INVALID_OPTION", t("err.json_only", locale=locale, type_name=type(value).__name__))


def is_finite_number(val: Any) -> TypeGuard[int | float]:
    """判断是否为非布尔类型的有限整数或浮点数。"""
    return isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(float(val))


def _item_value(item: Any) -> Any:
    return item["value"] if isinstance(item, dict) and "value" in item else item


def _as_dict_list(val: Any) -> list[dict[str, Any]]:
    if isinstance(val, list):
        return [x for x in val if isinstance(x, dict)]
    if isinstance(val, dict):
        return [val]
    return []


def _dataset_has_rows(ds: dict[str, Any]) -> bool:
    src = ds.get("source")
    if isinstance(src, list):
        if not src:
            return False
        first = src[0]
        has_header = ds.get("sourceHeader") is True or (
            isinstance(first, list) and len(first) > 0 and all(isinstance(v, str) for v in first)
        )
        return len(src) > 1 if has_header else True
    if isinstance(src, dict):
        return any(isinstance(col, list) and len(col) > 0 for col in src.values())
    return False


def _dataset_has_source(option: dict[str, Any], ds_idx: int, visited: set[int] | None = None) -> bool:
    all_datasets = _as_dict_list(option.get("dataset"))
    seen = visited if visited is not None else set()
    if ds_idx < 0 or ds_idx >= len(all_datasets) or ds_idx in seen:
        return False
    seen.add(ds_idx)
    ds = all_datasets[ds_idx]
    if _dataset_has_rows(ds):
        return True
    if ds.get("transform") is None:
        return False
    upstream = ds.get("fromDatasetIndex")
    if isinstance(upstream, int) and not isinstance(upstream, bool) and upstream >= 0:
        return _dataset_has_source(option, upstream, seen)
    return any(i != ds_idx and _dataset_has_rows(cand) for i, cand in enumerate(all_datasets))


def _validate_cartesian_or_polar(
    option: dict[str, Any],
    item: dict[str, Any],
    idx: int,
    *,
    locale: str | None,
) -> None:
    coord = item.get("coordinateSystem")
    if coord in (None, "cartesian2d"):
        option.setdefault("xAxis", {})
        option.setdefault("yAxis", {})
        return
    if coord == "polar":
        for comp in ("polar", "angleAxis", "radiusAxis"):
            if comp not in option:
                raise EChartsFenceError(
                    "INVALID_OPTION",
                    t("err.coord_polar_missing", locale=locale, comp=comp, idx=idx),
                )
        return
    raise EChartsFenceError(
        "INVALID_OPTION",
        t("err.coord_unsupported", locale=locale, idx=idx, coord=coord),
    )


def _validate_tuple_data(
    item: dict[str, Any],
    idx: int,
    min_len: int,
    desc: str,
    has_ds: bool,
    *,
    locale: str | None,
) -> None:
    if has_ds:
        return
    data = item.get("data")
    if not isinstance(data, list):
        return
    for d_idx, entry in enumerate(data):
        val = _item_value(entry)
        if not isinstance(val, list) or len(val) < min_len:
            raise EChartsFenceError(
                "INVALID_OPTION",
                t("err.tuple_data_invalid", locale=locale, idx=idx, d_idx=d_idx, desc=desc),
            )


def _validate_finite_value_data(
    item: dict[str, Any],
    idx: int,
    has_ds: bool,
    *,
    locale: str | None,
) -> None:
    if has_ds:
        return
    data = item.get("data")
    if not isinstance(data, list):
        return
    for d_idx, entry in enumerate(data):
        val = _item_value(entry)
        if not is_finite_number(val):
            raise EChartsFenceError(
                "INVALID_OPTION",
                t("err.finite_value_required", locale=locale, idx=idx, d_idx=d_idx),
            )


def _validate_hierarchy_nodes(
    item: dict[str, Any],
    idx: int,
    *,
    require_leaf_value: bool,
    max_hierarchy_nodes: int,
    locale: str | None,
) -> None:
    roots = item.get("data")
    if not isinstance(roots, list) or not roots:
        raise EChartsFenceError("INVALID_OPTION", t("err.hierarchy_nonempty", locale=locale, idx=idx))
    stack: list[tuple[Any, str]] = [
        (node, f"option.series.{idx}.data.{n_idx}") for n_idx, node in enumerate(roots)
    ]
    visited = 0
    while stack:
        node, path = stack.pop()
        visited += 1
        if visited > max_hierarchy_nodes:
            raise EChartsFenceError(
                "LIMIT_EXCEEDED",
                t("err.limit_hierarchy_nodes", locale=locale, idx=idx, max_nodes=max_hierarchy_nodes),
            )
        if not isinstance(node, dict):
            raise EChartsFenceError("INVALID_OPTION", t("err.hierarchy_node_object", locale=locale, path=path))
        children = node.get("children")
        if children is not None and not isinstance(children, list):
            raise EChartsFenceError("INVALID_OPTION", t("err.hierarchy_children_array", locale=locale, path=path))
        child_list = children if isinstance(children, list) else []
        for c_idx, child in enumerate(child_list):
            stack.append((child, f"{path}.children.{c_idx}"))
        if not require_leaf_value or child_list:
            continue
        val = node.get("value")
        valid_num = is_finite_number(val)
        valid_arr = isinstance(val, list) and len(val) > 0 and all(is_finite_number(v) for v in val)
        if not (valid_num or valid_arr):
            raise EChartsFenceError("INVALID_OPTION", t("err.hierarchy_leaf_value", locale=locale, path=path))


def _validate_relation_series(
    item: dict[str, Any],
    idx: int,
    *,
    require_edges: bool,
    require_edge_value: bool,
    default_graph_layout: bool,
    max_graph_nodes: int,
    max_graph_edges: int,
    locale: str | None,
) -> None:
    data = item.get("data")
    nodes = item.get("nodes")
    if isinstance(data, list) and data:
        node_values, node_key = data, "data"
    elif isinstance(nodes, list) and nodes:
        node_values, node_key = nodes, "nodes"
    else:
        raise EChartsFenceError("INVALID_OPTION", t("err.relation_nodes_required", locale=locale, idx=idx))

    if len(node_values) > max_graph_nodes:
        raise EChartsFenceError(
            "LIMIT_EXCEEDED",
            t("err.limit_graph_nodes", locale=locale, idx=idx, max_nodes=max_graph_nodes),
        )

    identifiers: set[str] = set()
    for n_idx, node in enumerate(node_values):
        identifiers.add(f"#{n_idx}")
        if isinstance(node, dict):
            for k in ("id", "name"):
                v = node.get(k)
                if isinstance(v, (str, int, float)) and not isinstance(v, bool):
                    identifiers.add(str(v))
        elif isinstance(node, (str, int, float)) and not isinstance(node, bool):
            identifiers.add(str(node))
        else:
            raise EChartsFenceError(
                "INVALID_OPTION",
                t("err.relation_node_invalid", locale=locale, idx=idx, node_key=node_key, n_idx=n_idx),
            )

    if default_graph_layout and item.get("layout") is None:
        has_xy = all(
            isinstance(n, dict) and is_finite_number(n.get("x")) and is_finite_number(n.get("y"))
            for n in node_values
        )
        item["layout"] = "none" if has_xy else "force"

    raw_links = item.get("links")
    raw_edges = item.get("edges")
    if isinstance(raw_links, list) and raw_links:
        edge_values, edge_key = raw_links, "links"
    elif isinstance(raw_edges, list) and raw_edges:
        edge_values, edge_key = raw_edges, "edges"
    elif require_edges:
        raise EChartsFenceError("INVALID_OPTION", t("err.relation_edges_required", locale=locale, idx=idx))
    else:
        return

    if len(edge_values) > max_graph_edges:
        raise EChartsFenceError(
            "LIMIT_EXCEEDED",
            t("err.limit_graph_edges", locale=locale, idx=idx, max_edges=max_graph_edges),
        )

    node_count = len(node_values)
    for e_idx, edge in enumerate(edge_values):
        e_path = f"option.series.{idx}.{edge_key}.{e_idx}"
        if not isinstance(edge, dict):
            raise EChartsFenceError("INVALID_OPTION", t("err.relation_edge_object", locale=locale, e_path=e_path))
        for end_key in ("source", "target"):
            end_val = edge.get(end_key)
            ok_idx = (
                isinstance(end_val, int)
                and not isinstance(end_val, bool)
                and 0 <= end_val < node_count
            )
            ok_id = (
                isinstance(end_val, (str, int, float))
                and not isinstance(end_val, bool)
                and str(end_val) in identifiers
            )
            if not (ok_idx or ok_id):
                raise EChartsFenceError(
                    "INVALID_OPTION",
                    t("err.relation_edge_endpoint", locale=locale, e_path=e_path, end_key=end_key),
                )
        if require_edge_value or edge.get("value") is not None:
            edge_val = edge.get("value")
            if not is_finite_number(edge_val) or float(edge_val) < 0:
                raise EChartsFenceError("INVALID_OPTION", t("err.relation_edge_value", locale=locale, e_path=e_path))


def _validate_series_semantics(
    option: dict[str, Any],
    *,
    limits: EChartsSecurityLimits,
    locale: str | None,
) -> None:
    """对齐前端 `@tidaltolabs/markdown-echarts` 对全部 17 种系列执行结构与坐标系语义校验。"""
    for idx, item in enumerate(option["series"]):
        stype = item["type"]
        data = item.get("data")
        has_data = (isinstance(data, list) and len(data) > 0) or (isinstance(data, dict) and len(data) > 0)
        raw_ds_idx = item.get("datasetIndex", 0)
        has_ds = (
            isinstance(raw_ds_idx, int)
            and not isinstance(raw_ds_idx, bool)
            and _dataset_has_source(option, raw_ds_idx)
        )

        if stype in ("line", "bar", "pictorialBar"):
            if not has_data and not has_ds:
                raise EChartsFenceError("INVALID_OPTION", t("err.series_missing_data", locale=locale, idx=idx))
            _validate_cartesian_or_polar(option, item, idx, locale=locale)
        elif stype in ("pie", "funnel", "gauge"):
            if not has_data and not has_ds:
                raise EChartsFenceError("INVALID_OPTION", t("err.series_missing_data", locale=locale, idx=idx))
            _validate_finite_value_data(item, idx, has_ds, locale=locale)
        elif stype == "scatter":
            if not has_data and not has_ds:
                raise EChartsFenceError("INVALID_OPTION", t("err.series_missing_data", locale=locale, idx=idx))
            if item.get("coordinateSystem") == "calendar":
                if "calendar" not in option:
                    raise EChartsFenceError("INVALID_OPTION", t("err.coord_calendar_missing", locale=locale, idx=idx))
                _validate_tuple_data(
                    item,
                    idx,
                    2,
                    t("err.desc_date_value_array", locale=locale),
                    has_ds,
                    locale=locale,
                )
            else:
                _validate_cartesian_or_polar(option, item, idx, locale=locale)
                _validate_tuple_data(
                    item,
                    idx,
                    2,
                    t("err.desc_xy_array", locale=locale),
                    has_ds,
                    locale=locale,
                )
        elif stype == "radar":
            if not has_data and not has_ds:
                raise EChartsFenceError("INVALID_OPTION", t("err.series_missing_data", locale=locale, idx=idx))
            indicators = [
                ind
                for r in _as_dict_list(option.get("radar"))
                if isinstance(r.get("indicator"), list)
                for ind in r["indicator"]
                if isinstance(ind, dict)
            ]
            if not indicators:
                raise EChartsFenceError("INVALID_OPTION", t("err.radar_indicator_required", locale=locale))
            _validate_tuple_data(
                item,
                idx,
                len(indicators),
                t("err.desc_radar_array", locale=locale, count=len(indicators)),
                has_ds,
                locale=locale,
            )
        elif stype == "heatmap":
            if not has_data and not has_ds:
                raise EChartsFenceError("INVALID_OPTION", t("err.series_missing_data", locale=locale, idx=idx))
            coord = item.get("coordinateSystem")
            if coord == "calendar":
                if "calendar" not in option:
                    raise EChartsFenceError("INVALID_OPTION", t("err.coord_calendar_missing", locale=locale, idx=idx))
                _validate_tuple_data(
                    item,
                    idx,
                    2,
                    t("err.desc_date_value_array", locale=locale),
                    has_ds,
                    locale=locale,
                )
            elif coord in (None, "cartesian2d"):
                option.setdefault("xAxis", {})
                option.setdefault("yAxis", {})
                _validate_tuple_data(
                    item,
                    idx,
                    3,
                    t("err.desc_heatmap_array", locale=locale),
                    has_ds,
                    locale=locale,
                )
            else:
                raise EChartsFenceError(
                    "INVALID_OPTION",
                    t("err.coord_unsupported", locale=locale, idx=idx, coord=coord),
                )
        elif stype == "boxplot":
            if not has_data and not has_ds:
                raise EChartsFenceError("INVALID_OPTION", t("err.series_missing_data", locale=locale, idx=idx))
            option.setdefault("xAxis", {})
            option.setdefault("yAxis", {})
            _validate_tuple_data(
                item,
                idx,
                5,
                t("err.desc_boxplot_array", locale=locale),
                has_ds,
                locale=locale,
            )
        elif stype == "candlestick":
            if not has_data and not has_ds:
                raise EChartsFenceError("INVALID_OPTION", t("err.series_missing_data", locale=locale, idx=idx))
            option.setdefault("xAxis", {})
            option.setdefault("yAxis", {})
            _validate_tuple_data(
                item,
                idx,
                4,
                t("err.desc_candlestick_array", locale=locale),
                has_ds,
                locale=locale,
            )
        elif stype == "tree":
            _validate_hierarchy_nodes(
                item,
                idx,
                require_leaf_value=False,
                max_hierarchy_nodes=limits.max_hierarchy_nodes,
                locale=locale,
            )
        elif stype in ("treemap", "sunburst"):
            _validate_hierarchy_nodes(
                item,
                idx,
                require_leaf_value=True,
                max_hierarchy_nodes=limits.max_hierarchy_nodes,
                locale=locale,
            )
        elif stype == "graph":
            coord = item.get("coordinateSystem")
            if coord not in (None, "none"):
                raise EChartsFenceError(
                    "INVALID_OPTION",
                    t("err.coord_unsupported", locale=locale, idx=idx, coord=coord),
                )
            _validate_relation_series(
                item,
                idx,
                require_edges=False,
                require_edge_value=False,
                default_graph_layout=True,
                max_graph_nodes=limits.max_graph_nodes,
                max_graph_edges=limits.max_graph_edges,
                locale=locale,
            )
        elif stype == "sankey":
            coord = item.get("coordinateSystem")
            if coord not in (None, "view"):
                raise EChartsFenceError(
                    "INVALID_OPTION",
                    t("err.coord_unsupported", locale=locale, idx=idx, coord=coord),
                )
            _validate_relation_series(
                item,
                idx,
                require_edges=True,
                require_edge_value=True,
                default_graph_layout=False,
                max_graph_nodes=limits.max_graph_nodes,
                max_graph_edges=limits.max_graph_edges,
                locale=locale,
            )
        elif stype == "chord":
            coord = item.get("coordinateSystem")
            if coord not in (None, "none"):
                raise EChartsFenceError(
                    "INVALID_OPTION",
                    t("err.coord_unsupported", locale=locale, idx=idx, coord=coord),
                )
            _validate_relation_series(
                item,
                idx,
                require_edges=True,
                require_edge_value=True,
                default_graph_layout=False,
                max_graph_nodes=limits.max_graph_nodes,
                max_graph_edges=limits.max_graph_edges,
                locale=locale,
            )


def assert_safe_echarts_json(
    option: Any,
    *,
    limits: EChartsSecurityLimits = DEFAULT_SECURITY_LIMITS,
    require_series: bool = False,
    locale: str | None = None,
) -> dict[str, Any]:
    """按图表安全策略校验并规范化 ECharts option 对象。"""
    if not isinstance(option, Mapping):
        raise EChartsFenceError("INVALID_OPTION", t("err.option_must_be_object", locale=locale))
    normalized = normalize_option_value(option, (), 0, {"nodes": 0}, limits, locale=locale)

    for key in normalized:
        if key not in ALLOWED_TOP_LEVEL_OPTION_KEYS:
            raise EChartsFenceError("INVALID_OPTION", t("err.top_key_not_allowed", locale=locale, key=key))

    toolbox = normalized.get("toolbox")
    if isinstance(toolbox, dict) and isinstance(toolbox.get("feature"), dict):
        for feat in toolbox["feature"]:
            if feat not in ALLOWED_TOOLBOX_FEATURES:
                raise EChartsFenceError(
                    "UNSAFE_OPTION",
                    t("err.toolbox_feature_not_allowed", locale=locale, feature=feat),
                )

    if require_series or "series" in normalized:
        series = normalized.get("series")
        if isinstance(series, dict):
            series = [series]
            normalized["series"] = series
        if not isinstance(series, list) or not series:
            raise EChartsFenceError("INVALID_OPTION", t("err.series_must_be_nonempty", locale=locale))
        if len(series) > limits.max_series:
            raise EChartsFenceError(
                "LIMIT_EXCEEDED",
                t("err.limit_series", locale=locale, max_series=limits.max_series),
            )
        for idx, item in enumerate(series):
            if not isinstance(item, dict):
                raise EChartsFenceError("INVALID_OPTION", t("err.series_item_must_be_object", locale=locale, idx=idx))
            stype = item.get("type")
            if not isinstance(stype, str) or stype not in _SUPPORTED_SERIES_SET:
                raise EChartsFenceError(
                    "INVALID_OPTION",
                    t("err.series_type_unsupported", locale=locale, idx=idx, stype=repr(stype)),
                )
        _validate_series_semantics(normalized, limits=limits, locale=locale)

    return normalized


def _extract_option_title(option: dict[str, Any]) -> str | None:
    title = option.get("title")
    if isinstance(title, dict) and isinstance(title.get("text"), str) and title["text"].strip():
        return title["text"].strip()
    return None


def format_echarts_fence_yaml(spec: Mapping[str, Any]) -> str:
    """将已校验的规格序列化为标准 `` ```echarts `` YAML 围栏。"""
    doc: dict[str, Any] = {"version": spec.get("version", ECHARTS_FENCE_VERSION)}
    if spec.get("height"):
        doc["height"] = spec["height"]
    if spec.get("aspectRatio") is not None:
        doc["aspectRatio"] = spec["aspectRatio"]
    doc["theme"] = spec.get("theme", "document")
    if spec.get("caption"):
        doc["caption"] = spec["caption"]
    doc["option"] = spec["option"]
    body = yaml.safe_dump(doc, allow_unicode=True, sort_keys=False).strip()
    return f"```echarts\n{body}\n```"


def parse_echarts_fence(
    source: str,
    *,
    max_source_bytes: int = MAX_FENCE_SOURCE_BYTES,
    limits: EChartsSecurityLimits = DEFAULT_SECURITY_LIMITS,
    allowed_themes: Collection[str] | None = None,
    locale: str | None = None,
    repair_ai_yaml: bool = True,
) -> dict[str, Any]:
    """解析并校验 ECharts v1 YAML 围栏正文。"""
    prepared = repair_ai_echarts_yaml(source) if repair_ai_yaml else source
    if len(prepared.encode("utf-8")) > max_source_bytes:
        raise EChartsFenceError(
            "SOURCE_TOO_LARGE",
            t("err.source_too_large", locale=locale, max_bytes=max_source_bytes),
        )

    loader_cls = _make_strict_yaml_loader(locale)
    try:
        parsed = yaml.load(prepared, Loader=loader_cls)
    except EChartsFenceError:
        raise
    except yaml.YAMLError as exc:
        raise EChartsFenceError("INVALID_YAML", t("err.yaml_syntax", locale=locale, exc=exc)) from exc

    if not isinstance(parsed, dict):
        raise EChartsFenceError("INVALID_PROTOCOL", t("err.fence_must_be_mapping", locale=locale))

    unknown = sorted(set(parsed) - VALID_FENCE_TOP_KEYS)
    if unknown:
        raise EChartsFenceError(
            "INVALID_PROTOCOL",
            t("err.fence_unknown_keys", locale=locale, keys=", ".join(unknown)),
        )

    version = parsed.get("version", ECHARTS_FENCE_VERSION)
    if isinstance(version, bool) or version != ECHARTS_FENCE_VERSION:
        raise EChartsFenceError(
            "INVALID_PROTOCOL",
            t("err.fence_version", locale=locale, version=ECHARTS_FENCE_VERSION),
        )

    theme_set = frozenset(allowed_themes) if allowed_themes is not None else VALID_FENCE_THEMES
    theme = parsed.get("theme", "document")
    if theme not in theme_set:
        raise EChartsFenceError(
            "UNKNOWN_THEME",
            t("err.fence_theme", locale=locale, themes=", ".join(sorted(theme_set))),
        )

    height = parsed.get("height")
    if height is not None:
        if not isinstance(height, str) or not _POSITIVE_LENGTH_RE.match(height):
            raise EChartsFenceError("INVALID_PROTOCOL", t("err.fence_height", locale=locale))

    aspect_ratio = parsed.get("aspectRatio")
    if aspect_ratio is not None:
        if (
            isinstance(aspect_ratio, bool)
            or not isinstance(aspect_ratio, (int, float))
            or not (0 < aspect_ratio <= 10)
        ):
            raise EChartsFenceError("INVALID_PROTOCOL", t("err.fence_aspect_ratio", locale=locale))

    caption = parsed.get("caption")
    if caption is not None:
        if not isinstance(caption, str) or not caption.strip() or len(caption.strip()) > 500:
            raise EChartsFenceError("INVALID_PROTOCOL", t("err.fence_caption_invalid", locale=locale))
        caption = caption.strip()
        if is_unsafe_chart_text(caption):
            raise EChartsFenceError("UNSAFE_OPTION", t("err.fence_caption_unsafe", locale=locale))

    if "option" not in parsed:
        raise EChartsFenceError("INVALID_PROTOCOL", t("err.fence_missing_option", locale=locale))

    safe_option = assert_safe_echarts_json(parsed["option"], limits=limits, require_series=True, locale=locale)
    chart_type = str(safe_option["series"][0]["type"])
    resolved_title = caption or _extract_option_title(safe_option) or t("default.chart_title", locale=locale)
    if is_unsafe_chart_text(resolved_title):
        raise EChartsFenceError("UNSAFE_OPTION", t("err.title_unsafe", locale=locale))

    spec: dict[str, Any] = {
        "version": ECHARTS_FENCE_VERSION,
        "theme": theme,
        "chart_type": chart_type,
        "title": resolved_title,
        "option": safe_option,
    }
    if height is not None:
        spec["height"] = height
    elif aspect_ratio is None:
        spec["height"] = DEFAULT_ECHARTS_FENCE_HEIGHT
    if aspect_ratio is not None:
        spec["aspectRatio"] = aspect_ratio
    if caption is not None:
        spec["caption"] = caption
    spec["yaml_fence"] = format_echarts_fence_yaml(spec)
    return spec


def extract_and_validate_echarts_fences(
    markdown_text: str,
    *,
    max_source_bytes: int = MAX_FENCE_SOURCE_BYTES,
    limits: EChartsSecurityLimits = DEFAULT_SECURITY_LIMITS,
    allowed_themes: Collection[str] | None = None,
    locale: str | None = None,
) -> list[dict[str, Any]]:
    """从 Markdown 文本中提取并校验所有合规的 ``echarts`` YAML 围栏。"""
    results: list[dict[str, Any]] = []
    for m in _FENCE_BLOCK_RE.finditer(markdown_text or ""):
        raw_yaml = m.group(3)
        try:
            results.append(
                parse_echarts_fence(
                    raw_yaml,
                    max_source_bytes=max_source_bytes,
                    limits=limits,
                    allowed_themes=allowed_themes,
                    locale=locale,
                )
            )
        except EChartsFenceError:
            continue
    return results
