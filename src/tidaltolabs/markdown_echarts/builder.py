"""ECharts 语义化图表构造器、二维表自动推图与 LLM 视觉字段自愈清洗。"""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from .errors import EChartsFenceError
from .i18n import t
from .validator import (
    ADVANCED_CHART_TYPES,
    DEFAULT_ECHARTS_FENCE_HEIGHT,
    DEFAULT_SECURITY_LIMITS,
    ECHARTS_FENCE_VERSION,
    EChartsSecurityLimits,
    assert_safe_echarts_json,
    format_echarts_fence_yaml,
    is_finite_number,
    is_unsafe_chart_text,
    normalize_option_value,
)

_ADVANCED_CHART_TYPE_SET = frozenset(ADVANCED_CHART_TYPES)
_NUMERIC_CLEAN_RE = re.compile(r"[,%\s]")
_ID_HEADER_TOKENS = ("id", "code", "编码", "工号", "序号", "电话", "手机", "身份证")
_POLICY_EXTRA_ID_HEADER_TOKENS = (
    "uuid",
    "guid",
    "hash",
    "md5",
    "sha1",
    "sha256",
    "sha512",
    "sha-1",
    "sha-256",
    "编号",
    "代码",
)
_TIME_HEADER_TOKENS = ("date", "day", "month", "time", "日期", "月份", "时间")
_POLICY_EXTRA_TIME_HEADER_TOKENS = ("year", "年份", "年度")
_NUMERIC_TIME_HEADER_TOKENS = ("year", "month", "年份", "年度", "月份")
_RATIO_HEADER_TOKENS = (
    "率",
    "占比",
    "比例",
    "比重",
    "百分比",
    "同比",
    "环比",
    "%",
    "rate",
    "ratio",
    "pct",
    "percent",
    "share",
)
_NON_RATIO_TOKENS = (
    "倍率",
    "频率",
    "汇率",
    "心率",
    "脉率",
    "呼吸率",
    "代谢率",
    "电功率",
    "有功功率",
    "无功功率",
    "输入功率",
    "输出功率",
    "速率",
)
_CJK_CHAR_RE = re.compile(r"[\u4e00-\u9fff]")
_DATE_VALUE_RE = re.compile(
    r"^(?:\d{4}[-/]\d{1,2}(?:[-/]\d{1,2})?(?:[T\s]\d{2}:\d{2}(?::\d{2})?)?|\d{4}年(?:\d{1,2}月(?:\d{1,2}日?)?)?|\d{4}Q[1-4])$"
)
_COMMENT_HEADER_TOKENS = (
    "备注",
    "说明",
    "描述",
    "注释",
    "note",
    "notes",
    "remark",
    "remarks",
    "comment",
    "comments",
    "memo",
    "description",
)
_HEX_OR_UUID_RE = re.compile(
    r"^(?:[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|[0-9a-f]{16,})$",
    re.IGNORECASE,
)
_RAW_ALNUM_CODE_RE = re.compile(
    r"^(?=[A-Za-z0-9_-]{8,}$)(?=.*[A-Za-z])(?=.*\d)[A-Za-z0-9_-]+$"
)
_TABLE_FOOTER_TOTAL_TOKENS = frozenset({"合计", "总计", "小计", "汇总", "总和", "total", "grand total", "all"})


@dataclass(frozen=True)
class TableChartPolicy:
    """二维表自动推图的质量门禁与智能双轴策略（零特定业务领域硬编码）。

    说明：`max_series` 会在双轴拆分之前先生效截断候选数值列（例如当表格包含超过 5 个数值列
    且希望左右轴各自保留 Top-2 指标时，请按需调大 `max_series`，再配合
    `dual_y_axis_max_series_per_side=2` 做每侧裁剪）。
    """

    prune_all_zero_series: bool = True
    recognize_numeric_time_axis: bool = True
    reject_id_or_hash_axis: bool = True
    max_category_dup_ratio: float | None = 0.35
    dual_y_axis_ratio_split: bool = True
    dual_y_axis_magnitude_threshold: float = 20.0
    max_rows: int = 60
    max_series: int = 5
    extra_id_header_tokens: tuple[str, ...] = ()
    extra_time_header_tokens: tuple[str, ...] = ()
    extra_numeric_time_headers: tuple[str, ...] = ()
    extra_readable_dim_tokens: tuple[str, ...] = ()
    extra_ratio_header_tokens: tuple[str, ...] = ()
    extra_config_metric_tokens: tuple[str, ...] = ()
    extra_non_ratio_tokens: tuple[str, ...] = ()
    extra_id_value_patterns: tuple[str, ...] = ()
    dual_y_axis_max_series_per_side: int | None = None
    dual_y_axis_chart_type: Literal["combo", "bar"] = "combo"
    normalize_yyyymm_time_axis: bool = True


_YYYYMM_RE = re.compile(r"^(19|20)\d{2}(0[1-9]|1[0-2])$")


def _is_year_like_int(cell: Any) -> bool:
    """判断单元格是否为 4 位年份整数（排除 bool，用于识别混合年份列头）。"""
    return isinstance(cell, int) and not isinstance(cell, bool) and 1900 <= cell <= 2100


def _resolve_dataset_header_skip(ds: Mapping[str, Any], source: Sequence[Any]) -> int:
    """确定二维 `dataset.source` 需跳过的表头行数（兼容 `sourceHeader` 与混合年份表头）。"""
    raw_header = ds.get("sourceHeader")
    if isinstance(raw_header, bool):
        return 1 if raw_header else 0
    if isinstance(raw_header, int):
        return max(0, raw_header)
    if ds.get("dimensions"):
        return 0
    if not source:
        return 0
    first = source[0]
    if not isinstance(first, Sequence) or isinstance(first, (str, bytes)) or not first:
        return 0
    if all(isinstance(c, str) for c in first):
        return 1
    # 兼容 `["分类", 2025, 2026]` 或 `[None, 2025, 2026]` 这类混合年份表头：
    # 要求至少 2 个非空年份且严格递增，严禁将 `["北京仓", 2000, 1950]` 或 `["一厂", 5, 0]` 误判为表头。
    if len(source) > 1 and isinstance(first[0], (str, type(None))):
        tail = list(first[1:])
        if (
            len(tail) >= 2
            and all(_is_year_like_int(c) for c in tail)
            and all(int(tail[i]) < int(tail[i + 1]) for i in range(len(tail) - 1))
        ):
            return 1
    return 0


def _extract_dataset_numeric_values(dataset: Any) -> tuple[list[float], bool]:
    """从 ECharts `dataset`（单对象或对象数组）的四种 `source` 形态提取有限数值列表及是否存在数据容器。"""
    out: list[float] = []
    has_source = False
    datasets = dataset if isinstance(dataset, Sequence) and not isinstance(dataset, (str, bytes)) else [dataset]
    for ds in datasets:
        if not isinstance(ds, Mapping):
            continue
        source = ds.get("source")
        if source is None:
            continue
        if isinstance(source, Mapping):
            has_source = True
            # 列式对象：{ product: [...], sales: [...] }
            for col_vals in source.values():
                if isinstance(col_vals, Sequence) and not isinstance(col_vals, (str, bytes)):
                    for cell in col_vals:
                        out.extend(_iter_option_numeric_values(cell))
        elif isinstance(source, Sequence) and not isinstance(source, (str, bytes)):
            has_source = True
            is_matrix = bool(source) and all(
                isinstance(r, Sequence) and not isinstance(r, (str, bytes)) for r in source
            )
            skip_rows = _resolve_dataset_header_skip(ds, source) if is_matrix else 0
            for idx, row in enumerate(source):
                if isinstance(row, Mapping):
                    for val in row.values():
                        out.extend(_iter_option_numeric_values(val))
                elif isinstance(row, Sequence) and not isinstance(row, (str, bytes)):
                    if idx < skip_rows:
                        continue
                    for cell in row:
                        out.extend(_iter_option_numeric_values(cell))
                else:
                    out.extend(_iter_option_numeric_values(row))
    return out, has_source


def _iter_option_numeric_values(value: Any) -> list[float]:
    """递归提取 ECharts `series[].data`、`links`/`edges` 或 `stat` 载荷中的有限数值列表。"""
    out: list[float] = []
    if isinstance(value, bool):
        return out
    if isinstance(value, (int, float)):
        fval = float(value)
        if math.isfinite(fval):
            out.append(fval)
        return out
    if isinstance(value, Mapping):
        if "value" in value:
            out.extend(_iter_option_numeric_values(value.get("value")))
        if "children" in value:
            out.extend(_iter_option_numeric_values(value.get("children")))
        return out
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
        for item in value:
            out.extend(_iter_option_numeric_values(item))
    return out


def is_all_zero_option(
    option: Mapping[str, Any],
    *,
    treat_empty_as_zero: bool = False,
) -> bool:
    """判断 ECharts 或 `stat` 规格中所有有限数值数据点是否全部为 0。

    支持外层 `{"option": ...}` 包装解包，覆盖 `series[].data`（兼容单对象 `series`）、
    `sankey`/`graph` 的 `links`/`edges` 以及 `dataset.source` 四种形态（含 `sourceHeader`
    与混合年份表头）。当存在显式数据容器但未提取到任何有限数值时返回
    `bool(treat_empty_as_zero)`；对于不含任何数据容器的空对象/仅标题配置始终返回 `False`。
    """
    raw_inner = option.get("option")
    inner: Mapping[str, Any] = raw_inner if isinstance(raw_inner, Mapping) else option
    series = inner.get("series")
    nums: list[float] = []
    has_series_or_dataset = False
    has_data_container = False

    series_items: Sequence[Any] | None = None
    if isinstance(series, Mapping):
        series_items = [series]
    elif isinstance(series, Sequence) and not isinstance(series, (str, bytes)):
        series_items = series

    if series_items is not None:
        has_series_or_dataset = True
        for s_item in series_items:
            if not isinstance(s_item, Mapping):
                continue
            if "data" in s_item and s_item.get("data") is not None:
                has_data_container = True
                nums.extend(_iter_option_numeric_values(s_item.get("data")))
            for alias_key in ("nodes", "links", "edges"):
                raw_items = s_item.get(alias_key)
                if isinstance(raw_items, Sequence) and not isinstance(raw_items, (str, bytes)):
                    has_data_container = True
                    nums.extend(_iter_option_numeric_values(raw_items))

    if inner.get("dataset") is not None:
        has_series_or_dataset = True
        ds_nums, ds_has_source = _extract_dataset_numeric_values(inner.get("dataset"))
        if ds_has_source:
            has_data_container = True
        nums.extend(ds_nums)

    if not has_series_or_dataset and ("value" in inner or "items" in inner):
        if "value" in inner:
            has_data_container = True
            nums.extend(_iter_option_numeric_values(inner.get("value")))
        items = inner.get("items")
        if isinstance(items, Sequence) and not isinstance(items, (str, bytes)):
            has_data_container = True
            for it in items:
                if isinstance(it, Mapping):
                    nums.extend(_iter_option_numeric_values(it.get("value")))

    if not nums:
        return bool(treat_empty_as_zero) and has_data_container
    return all(abs(v) == 0.0 for v in nums)


def _canonicalize_pie_data(data: Any) -> Any:
    """将饼图序列数据按 `(name, value)` 规范排序，确保相同数据不同顺序生成一致指纹。"""
    if not isinstance(data, Sequence) or isinstance(data, (str, bytes)):
        return data

    def _sort_key(item: Any) -> tuple[int, str, str, str]:
        if isinstance(item, Mapping):
            serialized = json.dumps(item, ensure_ascii=False, sort_keys=True, default=str)
            return (0, str(item.get("name", "")), str(item.get("value", "")), serialized)
        return (1, "", "", str(item))

    return sorted(list(data), key=_sort_key)


def _canonicalize_graph_items(items: Any) -> Any:
    """对 `sankey`/`graph` 的节点与连边列表做规范排序，提升乱序图表去重稳定性。"""
    if not isinstance(items, Sequence) or isinstance(items, (str, bytes)):
        return items

    def _sort_key(item: Any) -> tuple[str, str, str, str]:
        if isinstance(item, Mapping):
            serialized = json.dumps(item, ensure_ascii=False, sort_keys=True, default=str)
            return (
                str(item.get("source", "")),
                str(item.get("target", "")),
                str(item.get("name", "")),
                serialized,
            )
        return ("", "", "", str(item))

    return sorted(list(items), key=_sort_key)


def compute_chart_fingerprint(option: Mapping[str, Any]) -> str:
    """计算图表核心数据结构的确定性 SHA-256 指纹（兼容多 `xAxis`、`dataset`、`sankey`/`graph` 与 `stat`）。"""
    raw_inner = option.get("option")
    inner: Mapping[str, Any] = raw_inner if isinstance(raw_inner, Mapping) else option
    x_axis = inner.get("xAxis")
    if isinstance(x_axis, Mapping):
        x_data: Any = x_axis.get("data")
    elif isinstance(x_axis, Sequence) and not isinstance(x_axis, (str, bytes)):
        x_data = [ax.get("data") if isinstance(ax, Mapping) else None for ax in x_axis]
    else:
        x_data = None
    series_raw = inner.get("series")
    series_sig: list[dict[str, Any]] = []
    if isinstance(series_raw, Mapping):
        series_list: Sequence[Any] = [series_raw]
    elif isinstance(series_raw, Sequence) and not isinstance(series_raw, (str, bytes)):
        series_list = series_raw
    else:
        series_list = ()
    for s_item in series_list:
        if not isinstance(s_item, Mapping):
            continue
        s_type = s_item.get("type")
        if s_type == "pie":
            s_data = _canonicalize_pie_data(s_item.get("data"))
        elif s_type in ("sankey", "graph"):
            s_data = _canonicalize_graph_items(s_item.get("data"))
        else:
            s_data = s_item.get("data")
        entry: dict[str, Any] = {
            "name": s_item.get("name"),
            "type": s_type,
            "data": s_data,
            "yAxisIndex": s_item.get("yAxisIndex"),
        }
        if s_type in ("sankey", "graph"):
            if s_item.get("nodes") is not None:
                entry["nodes"] = _canonicalize_graph_items(s_item.get("nodes"))
            if s_item.get("links") is not None:
                entry["links"] = _canonicalize_graph_items(s_item.get("links"))
            if s_item.get("edges") is not None:
                entry["edges"] = _canonicalize_graph_items(s_item.get("edges"))
        series_sig.append(entry)
    payload: dict[str, Any] = {
        "x": x_data,
        "series": series_sig,
    }
    if inner.get("dataset") is not None:
        payload["dataset"] = inner.get("dataset")
    if not series_sig and "value" in inner:
        payload["stat"] = {
            "metricName": inner.get("metricName"),
            "value": inner.get("value"),
            "items": inner.get("items"),
        }
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def get_basic_chart_fix_hint(*, locale: str | None = None) -> str:
    """返回基础图表构建失败时的多语言自愈修复提示。"""
    return t("hint.basic", locale=locale)


def get_advanced_chart_fix_hint(chart_type: str | None = None, *, locale: str | None = None) -> str:
    """按高级图型返回精准自愈提示，引导大模型修正入参或数据结构。"""
    key = str(chart_type or "").strip()
    if key in _ADVANCED_CHART_TYPE_SET:
        return t(f"hint.advanced.{key}", locale=locale)
    return t("hint.advanced.default", locale=locale)


def _parse_number(cell: Any) -> float | int | None:
    if cell is None or isinstance(cell, bool):
        return None
    if isinstance(cell, (int, float)):
        return cell if math.isfinite(float(cell)) else None
    s = _NUMERIC_CLEAN_RE.sub("", str(cell).strip())
    if not s or s in ("-", "NULL", "null"):
        return None
    try:
        f = float(s)
        if not math.isfinite(f):
            return None
        return int(f) if f.is_integer() and "." not in s else f
    except ValueError:
        return None


def _is_id_or_code_header(
    header: str,
    *,
    extra_id_tokens: Sequence[str] = (),
    extra_readable_tokens: Sequence[str] = (),
    include_policy_tokens: bool = False,
) -> bool:
    low = header.strip().lower()
    if extra_readable_tokens and any(tok.lower() in low for tok in extra_readable_tokens if tok):
        return False
    tokens = _ID_HEADER_TOKENS + (_POLICY_EXTRA_ID_HEADER_TOKENS if include_policy_tokens else ())
    if any(tok in low for tok in tokens):
        return True
    return any(tok.lower() in low for tok in extra_id_tokens if tok)


def _is_numeric_time_column(
    header: str,
    vals: Sequence[float | int | None],
    policy: TableChartPolicy,
) -> bool:
    if not policy.recognize_numeric_time_axis:
        return False
    low = header.strip().lower()
    tokens = tuple(t.lower() for t in (*_NUMERIC_TIME_HEADER_TOKENS, *policy.extra_numeric_time_headers) if t)
    if not any(tok in low for tok in tokens):
        return False
    non_empty = [v for v in vals if v is not None]
    if not non_empty:
        return False
    if "year" in low or "年" in low:
        return all(isinstance(v, int) or float(v).is_integer() for v in non_empty) and all(
            1900 <= int(float(v)) <= 2100 for v in non_empty
        )
    return all(isinstance(v, int) or float(v).is_integer() for v in non_empty) and all(
        1 <= int(float(v)) <= 2100 for v in non_empty
    )


def _is_ratio_metric_col(
    header: str,
    raw_cells: Sequence[Any],
    policy: TableChartPolicy,
) -> bool:
    low = header.strip().lower()
    non_ratio_tokens = (*_NON_RATIO_TOKENS, *policy.extra_non_ratio_tokens)
    if low == "功率" or any(non.strip().lower() in low for non in non_ratio_tokens if non and non.strip()):
        return False
    tokens = (*_RATIO_HEADER_TOKENS, *policy.extra_ratio_header_tokens)
    if any(tok.strip().lower() in low for tok in tokens if tok and tok.strip()):
        return True
    non_empty_strs = [str(c).strip() for c in raw_cells if c is not None and str(c).strip()]
    return bool(non_empty_strs) and all(s.endswith("%") for s in non_empty_strs)


def _compile_extra_id_patterns(patterns: Sequence[str]) -> list[re.Pattern[str]]:
    """安全编译自定义短编码拦截正则（忽略空白与非法正则，避免自动推图崩溃）。"""
    compiled: list[re.Pattern[str]] = []
    for pat in patterns:
        if not pat or not pat.strip():
            continue
        try:
            compiled.append(re.compile(pat))
        except re.error:
            continue
    return compiled


def _is_time_column(
    header: str,
    raw_vals: Sequence[str],
    policy: TableChartPolicy | None,
) -> bool:
    """判断列是否为时间维度（表头命中时间词或非空值 80%+ 符合常见日期/年月格式）。"""
    low = header.strip().lower()
    time_tokens = _TIME_HEADER_TOKENS + (
        (*_POLICY_EXTRA_TIME_HEADER_TOKENS, *policy.extra_time_header_tokens) if policy is not None else ()
    )
    if any(tok.strip().lower() in low for tok in time_tokens if tok and tok.strip()):
        return True
    non_empty = [v.strip() for v in raw_vals if v is not None and v.strip()]
    if not non_empty:
        return False
    date_hits = sum(
        1
        for v in non_empty
        if _DATE_VALUE_RE.match(v)
        or (policy is not None and policy.normalize_yyyymm_time_axis and _YYYYMM_RE.match(v))
    )
    return date_hits / len(non_empty) >= 0.8


def _is_low_quality_x_values(
    x_data: Sequence[str],
    policy: TableChartPolicy,
    *,
    is_time_col: bool = False,
) -> bool:
    non_empty = [v.strip() for v in x_data if v is not None and v.strip()]
    if not non_empty:
        return True
    if policy.reject_id_or_hash_axis:
        extra_patterns = _compile_extra_id_patterns(policy.extra_id_value_patterns)
        bad_vals = sum(
            1
            for v in non_empty
            if _HEX_OR_UUID_RE.match(v)
            or _RAW_ALNUM_CODE_RE.match(v)
            or any(p.match(v) for p in extra_patterns)
        )
        if bad_vals / len(non_empty) >= 0.5:
            return True
    if not is_time_col and policy.max_category_dup_ratio is not None and len(non_empty) >= 3:
        dup_ratio = 1.0 - (len(set(non_empty)) / len(non_empty))
        if dup_ratio > policy.max_category_dup_ratio:
            return True
    return False


def _score_x_candidate(
    header: str,
    raw_vals: Sequence[str],
    parsed_vals: Sequence[float | int | None],
    policy: TableChartPolicy,
) -> int:
    """为候选 X 轴列打分：时间列 (4) > 显式可读维度 (3) > 非备注含中文文本 (2) > 其他非 ID 文本 (1)。"""
    if _is_time_column(header, raw_vals, policy) or _is_numeric_time_column(header, parsed_vals, policy):
        return 4
    low = header.strip().lower()
    if policy.extra_readable_dim_tokens and any(
        tok.strip().lower() in low for tok in policy.extra_readable_dim_tokens if tok and tok.strip()
    ):
        return 3
    non_empty = [v.strip() for v in raw_vals if v is not None and v.strip()]
    is_comment = any(tok.lower() in low for tok in _COMMENT_HEADER_TOKENS)
    if not is_comment and any(_CJK_CHAR_RE.search(v) for v in non_empty):
        return 2
    return 1


def sanitize_llm_visual_overrides(option: dict[str, Any]) -> None:
    """剥离大模型顺手写入且易破坏暗色主题切换或防重叠留白的硬编码视觉字段。"""
    option.pop("backgroundColor", None)

    text_style = option.get("textStyle")
    if isinstance(text_style, dict):
        text_style.pop("color", None)
        if not text_style:
            option.pop("textStyle", None)

    title_obj = option.get("title")
    if isinstance(title_obj, dict) and isinstance(title_obj.get("textStyle"), dict):
        title_obj["textStyle"].pop("color", None)
        if not title_obj["textStyle"]:
            title_obj.pop("textStyle", None)

    # 若存在标题且传入过小的顶部 legend.top（或 "top"），直接移除交由前端主题管线自适应托管
    legend_obj = option.get("legend")
    if isinstance(title_obj, dict) and isinstance(legend_obj, dict):
        if legend_obj.get("bottom") is None and legend_obj.get("y") != "bottom":
            raw_top = legend_obj.get("top")
            should_strip = False
            if raw_top == "top":
                should_strip = True
            elif is_finite_number(raw_top) and float(raw_top) < 34:
                should_strip = True
            elif isinstance(raw_top, str):
                cleaned_top = raw_top.strip().lower()
                if cleaned_top.endswith("%"):
                    try:
                        if float(cleaned_top[:-1].strip()) < 10:
                            should_strip = True
                    except ValueError:
                        pass
                else:
                    if cleaned_top.endswith("px"):
                        cleaned_top = cleaned_top[:-2].strip()
                    try:
                        if float(cleaned_top) < 34:
                            should_strip = True
                    except ValueError:
                        pass
            if should_strip:
                legend_obj.pop("top", None)


def autofix_combo_dual_y_axis(option: dict[str, Any]) -> None:
    """当 combo 组合图配置双 yAxis 但所有系列均未显式声明 yAxisIndex 时，自动为折线系列绑定右轴。"""
    y_axes = option.get("yAxis")
    series = option.get("series")
    if not (isinstance(y_axes, list) and len(y_axes) == 2 and all(isinstance(ax, dict) for ax in y_axes)):
        return
    if not isinstance(series, list) or len(series) < 2:
        return
    if any("yAxisIndex" in s for s in series if isinstance(s, dict)):
        return
    has_bar = any(isinstance(s, dict) and s.get("type") == "bar" for s in series)
    has_line = any(isinstance(s, dict) and s.get("type") == "line" for s in series)
    if not (has_bar and has_line):
        return
    for s in series:
        if not isinstance(s, dict):
            continue
        if s.get("type") == "bar":
            s["yAxisIndex"] = 0
        elif s.get("type") == "line":
            s["yAxisIndex"] = 1


def _normalize_percent_stacks(
    built_series: list[dict[str, Any]],
    category_count: int,
    *,
    locale: str | None,
    hint: str,
) -> None:
    """按堆叠分组逐列精确归一化为 0~100% 分层占比（采用最大余数法保证非零列总和严格为 100.0）。"""
    # 按 stack 分组；若单组含未声明 stack 的柱图系列，在百分比模式下统一归入默认组 "total"
    for s_obj in built_series:
        if not s_obj.get("stack"):
            s_obj["stack"] = "total"

    stack_groups: dict[str, list[dict[str, Any]]] = {}
    for s_obj in built_series:
        stack_groups.setdefault(str(s_obj["stack"]), []).append(s_obj)

    for grp_series in stack_groups.values():
        # 校验同组所有数值均非负
        for s_obj in grp_series:
            for v in s_obj["data"]:
                if v is not None and float(v) < 0:
                    raise EChartsFenceError(
                        "CHART_SCHEMA_INVALID",
                        t("err.percent_stack_negative_value", locale=locale),
                        fix_hint=hint,
                    )
        for col_idx in range(category_count):
            col_vals = [
                max(0.0, float(s_obj["data"][col_idx])) if s_obj["data"][col_idx] is not None else 0.0
                for s_obj in grp_series
            ]
            col_sum = sum(col_vals)
            if col_sum <= 0:
                for s_obj in grp_series:
                    if s_obj["data"][col_idx] is not None:
                        s_obj["data"][col_idx] = 0.0
                continue

            # 放大到百分之一（即 10000 单位代表 100.00%），使用最大余数法消除四舍五入尾差
            exact_units = [(v / col_sum) * 10000.0 for v in col_vals]
            floored = [math.floor(u) for u in exact_units]
            remainder = 10000 - sum(floored)
            if remainder > 0:
                order = sorted(
                    range(len(exact_units)),
                    key=lambda idx: (exact_units[idx] - floored[idx], col_vals[idx]),
                    reverse=True,
                )
                for idx in order[:remainder]:
                    floored[idx] += 1
            for s_idx, s_obj in enumerate(grp_series):
                if s_obj["data"][col_idx] is not None:
                    s_obj["data"][col_idx] = round(floored[s_idx] / 100.0, 2)


def build_chart_from_table(
    headers: Sequence[str],
    rows: Sequence[Sequence[Any]],
    *,
    chart_spec: Mapping[str, Any] | None = None,
    title: str | None = None,
    limits: EChartsSecurityLimits = DEFAULT_SECURITY_LIMITS,
    locale: str | None = None,
    policy: TableChartPolicy | None = None,
) -> dict[str, Any] | None:
    """基于通用二维表格构造安全 ECharts 规格载荷；支持 `TableChartPolicy` 质量门禁与智能双轴。"""
    resolved_default_title = title or t("default.visualization_title", locale=locale)

    if chart_spec is not None and isinstance(chart_spec.get("option"), Mapping):
        ctype = str(chart_spec.get("chart_type") or "bar")
        resolved_title = str(chart_spec.get("title") or resolved_default_title)
        if ctype == "stat":
            safe_stat = normalize_option_value(
                chart_spec["option"],
                (),
                0,
                {"nodes": 0},
                limits,
                locale=locale,
            )
            return {
                "version": ECHARTS_FENCE_VERSION,
                "title": resolved_title,
                "chart_type": "stat",
                "option": safe_stat,
            }
        safe_opt = assert_safe_echarts_json(
            chart_spec["option"],
            limits=limits,
            require_series=True,
            locale=locale,
        )
        out_spec: dict[str, Any] = {
            "version": ECHARTS_FENCE_VERSION,
            "theme": "document",
            "height": DEFAULT_ECHARTS_FENCE_HEIGHT,
            "caption": resolved_title,
            "chart_type": str(safe_opt["series"][0]["type"]),
            "title": resolved_title,
            "option": safe_opt,
        }
        out_spec["yaml_fence"] = format_echarts_fence_yaml(out_spec)
        return out_spec

    if not headers or not rows:
        return None

    parsed_cols: list[list[float | int | None]] = []
    numeric_cols: list[int] = []
    label_cols: list[int] = []
    config_tokens = tuple(tok.lower() for tok in (policy.extra_config_metric_tokens if policy else ()) if tok)

    for col_idx, header in enumerate(headers):
        h_str = str(header)
        vals = [_parse_number(r[col_idx]) if col_idx < len(r) else None for r in rows]
        parsed_cols.append(vals)
        non_empty = [v for v in vals if v is not None]
        is_id_hdr = _is_id_or_code_header(
            h_str,
            extra_id_tokens=policy.extra_id_header_tokens if policy else (),
            extra_readable_tokens=policy.extra_readable_dim_tokens if policy else (),
            include_policy_tokens=policy is not None,
        )
        is_cfg_hdr = bool(config_tokens) and any(tok in h_str.strip().lower() for tok in config_tokens)
        raw_col_vals = [str(r[col_idx]).strip() if col_idx < len(r) else "" for r in rows]
        non_empty_raw = [v for v in raw_col_vals if v]
        is_yyyymm_col = (
            policy is not None
            and policy.normalize_yyyymm_time_axis
            and bool(non_empty_raw)
            and sum(1 for v in non_empty_raw if _YYYYMM_RE.match(v)) / len(non_empty_raw) >= 0.8
        )
        if is_cfg_hdr:
            # 配置参数列前置剔除，既不作指标也不误选为 X 轴
            continue
        elif policy is not None and (_is_numeric_time_column(h_str, vals, policy) or is_yyyymm_col):
            label_cols.append(col_idx)
        elif non_empty and len(non_empty) / max(1, len(rows)) >= 0.8 and not is_id_hdr:
            numeric_cols.append(col_idx)
        else:
            label_cols.append(col_idx)

    if policy is not None and policy.prune_all_zero_series:
        numeric_cols = [
            idx
            for idx in numeric_cols
            if any(v is not None and abs(float(v)) > 0.0 for v in parsed_cols[idx])
        ]

    if not numeric_cols:
        return None

    resolved_title = str((chart_spec or {}).get("title") or resolved_default_title)
    if len(rows) == 1:
        y_col = numeric_cols[0]
        stat_opt = {
            "metricName": str(headers[y_col]),
            "value": parsed_cols[y_col][0],
            "items": [
                {"label": str(headers[idx]), "value": parsed_cols[idx][0]}
                for idx in numeric_cols[:6]
            ],
        }
        safe_stat = normalize_option_value(stat_opt, (), 0, {"nodes": 0}, limits, locale=locale)
        return {
            "version": ECHARTS_FENCE_VERSION,
            "title": resolved_title,
            "chart_type": "stat",
            "option": safe_stat,
        }

    max_rows = policy.max_rows if policy is not None else 60
    max_series = policy.max_series if policy is not None else 5
    if not label_cols or len(rows) > max_rows:
        return None

    x_col: int | None = None
    if policy is None:
        x_col = label_cols[0]
    else:
        best_score = -1
        for cand_idx in label_cols:
            cand_hdr = str(headers[cand_idx])
            if policy.reject_id_or_hash_axis and _is_id_or_code_header(
                cand_hdr,
                extra_id_tokens=policy.extra_id_header_tokens,
                extra_readable_tokens=policy.extra_readable_dim_tokens,
                include_policy_tokens=True,
            ):
                continue
            cand_vals = [str(r[cand_idx]) if cand_idx < len(r) else "" for r in rows]
            is_time_cand = _is_time_column(cand_hdr, cand_vals, policy) or _is_numeric_time_column(
                cand_hdr, parsed_cols[cand_idx], policy
            )
            if _is_low_quality_x_values(cand_vals, policy, is_time_col=is_time_cand):
                continue
            cand_score = _score_x_candidate(cand_hdr, cand_vals, parsed_cols[cand_idx], policy)
            if cand_score > best_score:
                best_score = cand_score
                x_col = cand_idx
        if x_col is None:
            return None

    x_data = [str(r[x_col]) if x_col < len(r) else "" for r in rows]
    is_x_time = _is_time_column(str(headers[x_col]), x_data, policy) or (
        policy is not None and _is_numeric_time_column(str(headers[x_col]), parsed_cols[x_col], policy)
    )
    if policy is not None and policy.normalize_yyyymm_time_axis and is_x_time:
        # 6 位 YYYYMM 时间轴统一归一化为 YYYY-MM（先 strip 防前导空白导致切片错位）
        normalized_x: list[str] = []
        for v in x_data:
            s = v.strip()
            normalized_x.append(f"{s[:4]}-{s[4:]}" if _YYYYMM_RE.match(s) else v)
        x_data = normalized_x
    inferred_type = "line" if is_x_time else "bar"
    requested_ctype = (chart_spec or {}).get("chart_type")
    ctype = str(requested_ctype or inferred_type)
    if ctype not in ("line", "bar", "pie"):
        ctype = inferred_type

    chosen_cols = numeric_cols[:max_series]

    if ctype == "pie":
        y_col = chosen_cols[0]
        # 仅面向无 LLM 参与的二维表直推：剥离 SQL ROLLUP 常见的明确末/首行汇总脚注
        effective_indices = list(range(len(rows)))
        if len(rows) >= 3:
            filtered = [
                i
                for i in effective_indices
                if x_data[i].strip().lower() not in _TABLE_FOOTER_TOTAL_TOKENS
            ]
            if len(filtered) >= 2:
                effective_indices = filtered
        pie_data = [
            {"name": x_data[i], "value": max(0, parsed_cols[y_col][i] or 0)}
            for i in effective_indices
        ]
        raw_opt: dict[str, Any] = {
            "series": [{"name": str(headers[y_col]), "type": "pie", "data": pie_data}],
        }
    else:
        left_cols: list[int] = list(chosen_cols)
        right_cols: list[int] = []
        if policy is not None and requested_ctype is None and len(chosen_cols) >= 2:
            if policy.dual_y_axis_ratio_split:
                ratio_flags = {
                    idx: _is_ratio_metric_col(
                        str(headers[idx]),
                        [r[idx] if idx < len(r) else None for r in rows],
                        policy,
                    )
                    for idx in chosen_cols
                }
                r_cols = [idx for idx in chosen_cols if ratio_flags[idx]]
                v_cols = [idx for idx in chosen_cols if not ratio_flags[idx]]
                if r_cols and v_cols:
                    left_cols = v_cols
                    right_cols = r_cols
            if not right_cols and policy.dual_y_axis_magnitude_threshold > 0:
                scales = {
                    idx: max((abs(float(v)) for v in parsed_cols[idx] if v is not None), default=0.0)
                    for idx in chosen_cols
                }
                pos_scales = [s for s in scales.values() if s > 0.0]
                if len(pos_scales) >= 2 and max(pos_scales) / min(pos_scales) >= policy.dual_y_axis_magnitude_threshold:
                    geo_mid = math.sqrt(max(pos_scales) * min(pos_scales))
                    big_cols = [idx for idx in chosen_cols if scales[idx] >= geo_mid]
                    small_cols = [idx for idx in chosen_cols if scales[idx] < geo_mid]
                    if big_cols and small_cols:
                        left_cols = big_cols
                        right_cols = small_cols

        if right_cols:
            if policy is not None and policy.dual_y_axis_max_series_per_side is not None:
                per_side_cap = max(1, int(policy.dual_y_axis_max_series_per_side))
                left_cols = left_cols[:per_side_cap]
                right_cols = right_cols[:per_side_cap]
            left_set = set(left_cols)
            right_set = set(right_cols)
            active_cols = [col_idx for col_idx in chosen_cols if col_idx in left_set or col_idx in right_set]
            ctype = policy.dual_y_axis_chart_type if policy is not None else "combo"
            left_name = " / ".join(str(headers[i]) for i in left_cols[:2])
            right_name = " / ".join(str(headers[i]) for i in right_cols[:2])
            raw_opt = {
                "legend": {"data": [str(headers[i]) for i in active_cols]},
                "xAxis": {"type": "category", "data": x_data},
                "yAxis": [
                    {"type": "value", "name": left_name},
                    {"type": "value", "name": right_name},
                ],
                "series": [
                    {
                        "name": str(headers[col_idx]),
                        "type": "line" if col_idx in right_set else ("line" if inferred_type == "line" else "bar"),
                        "yAxisIndex": 1 if col_idx in right_set else 0,
                        "data": list(parsed_cols[col_idx]),
                    }
                    for col_idx in active_cols
                ],
            }
        else:
            raw_opt = {
                "legend": {"data": [str(headers[i]) for i in chosen_cols]},
                "xAxis": {"type": "category", "data": x_data},
                "yAxis": {"type": "value"},
                "series": [
                    {
                        "name": str(headers[col_idx]),
                        "type": "line" if ctype == "line" else "bar",
                        "data": list(parsed_cols[col_idx]),
                    }
                    for col_idx in chosen_cols
                ],
            }

    safe_opt = assert_safe_echarts_json(raw_opt, limits=limits, require_series=True, locale=locale)
    spec: dict[str, Any] = {
        "version": ECHARTS_FENCE_VERSION,
        "theme": "document",
        "height": DEFAULT_ECHARTS_FENCE_HEIGHT,
        "caption": resolved_title,
        "chart_type": ctype,
        "title": resolved_title,
        "option": safe_opt,
    }
    spec["yaml_fence"] = format_echarts_fence_yaml(spec)
    return spec


def build_chart_from_tool_args(
    args: Mapping[str, Any],
    *,
    limits: EChartsSecurityLimits = DEFAULT_SECURITY_LIMITS,
    locale: str | None = None,
) -> dict[str, Any]:
    """根据基础语义化图表参数构建并通过安全策略校验 ECharts 规格载荷。"""
    hint = get_basic_chart_fix_hint(locale=locale)

    def _fail(code: str, msg_key: str, **kwargs: Any) -> EChartsFenceError:
        return EChartsFenceError(code, t(msg_key, locale=locale, **kwargs), fix_hint=hint)

    chart_type = str(args.get("chart_type") or "").strip().lower()
    if chart_type not in ("line", "bar", "pie", "stat"):
        raise _fail("CHART_SCHEMA_INVALID", "err.basic_chart_type")

    title = str(args.get("title") or "").strip()
    if not title or len(title) > 200:
        raise _fail("CHART_SCHEMA_INVALID", "err.title_required")
    if is_unsafe_chart_text(title):
        raise _fail("UNSAFE_OPTION", "err.title_unsafe")

    try:
        if chart_type == "stat":
            stat_value = args.get("stat_value")
            raw_series = args.get("series")
            items: list[dict[str, Any]] = []
            if isinstance(raw_series, list):
                for s in raw_series[:6]:
                    if not isinstance(s, Mapping):
                        continue
                    s_name = str(s.get("name") or "").strip()
                    vals = s.get("values")
                    first_val = vals[0] if isinstance(vals, list) and vals else s.get("value")
                    if s_name and first_val is not None:
                        items.append({"label": s_name, "value": first_val})
                        if stat_value is None:
                            stat_value = first_val
            if stat_value is None:
                raise _fail("CHART_SCHEMA_INVALID", "err.stat_value_required")
            stat_opt: dict[str, Any] = {
                "metricName": title,
                "value": stat_value,
                **({"unit": str(args["stat_unit"]).strip()} if args.get("stat_unit") else {}),
                **({"items": items} if items else {}),
            }
            safe_stat = normalize_option_value(stat_opt, (), 0, {"nodes": 0}, limits, locale=locale)
            return {
                "version": ECHARTS_FENCE_VERSION,
                "title": title,
                "caption": title,
                "chart_type": "stat",
                "option": safe_stat,
            }

        raw_height = args.get("height")
        height_px = 360
        if raw_height is not None:
            if (
                isinstance(raw_height, bool)
                or not isinstance(raw_height, (int, float))
                or not (200 <= float(raw_height) <= 900)
            ):
                raise _fail("CHART_SCHEMA_INVALID", "err.height_px_range")
            height_px = int(raw_height)

        raw_categories = args.get("categories")
        categories = [str(c).strip() for c in raw_categories] if isinstance(raw_categories, list) else []
        raw_series = args.get("series")
        if not isinstance(raw_series, list) or not raw_series:
            raise _fail("CHART_SCHEMA_INVALID", "err.series_param_required")

        if chart_type == "pie":
            first = raw_series[0]
            if not isinstance(first, Mapping):
                raise _fail("CHART_SCHEMA_INVALID", "err.pie_series_object")
            s_name = str(first.get("name") or title).strip()
            vals = first.get("values")
            if not isinstance(vals, list) or not vals:
                raise _fail("CHART_SCHEMA_INVALID", "err.pie_values_required")
            pie_data: list[dict[str, Any]] = []
            if categories:
                if len(categories) != len(vals):
                    raise _fail(
                        "CHART_SCHEMA_INVALID",
                        "err.pie_length_mismatch",
                        cat_len=len(categories),
                        val_len=len(vals),
                    )
                for idx, v in enumerate(vals):
                    num = float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else _parse_number(v)
                    pie_data.append({"name": categories[idx], "value": 0 if num is None else num})
            else:
                for item in vals:
                    if isinstance(item, Mapping) and item.get("name") is not None:
                        num = _parse_number(item.get("value"))
                        pie_data.append({"name": str(item["name"]), "value": 0 if num is None else num})
            if not pie_data:
                raise _fail("CHART_SCHEMA_INVALID", "err.pie_data_required")
            if any(float(item["value"]) < 0 for item in pie_data):
                raise _fail("CHART_SCHEMA_INVALID", "err.pie_negative_value")
            raw_opt: dict[str, Any] = {
                "title": {"text": title, "left": "center"},
                "series": [{"name": s_name, "type": "pie", "data": pie_data}],
            }
        else:
            raw_stack_mode = args.get("stack_mode")
            stack_mode = str(raw_stack_mode or "value").strip().lower()
            if stack_mode not in ("value", "percent"):
                raise _fail("CHART_SCHEMA_INVALID", "err.invalid_stack_mode")
            if stack_mode == "percent" and chart_type != "bar":
                stack_mode = "value"
            if not categories:
                raise _fail("CHART_SCHEMA_INVALID", "err.categories_required", chart_type=chart_type)
            if len(categories) > 80:
                raise _fail("CHART_SCHEMA_INVALID", "err.categories_too_many")
            built_series: list[dict[str, Any]] = []
            legend_names: list[str] = []
            for idx, item in enumerate(raw_series[:6]):
                if not isinstance(item, Mapping):
                    raise _fail("CHART_SCHEMA_INVALID", "err.series_item_param_object", idx=idx)
                s_name = str(item.get("name") or t("default.series_name", locale=locale, index=idx + 1)).strip()
                vals = item.get("values")
                if not isinstance(vals, list) or len(vals) != len(categories):
                    got_len = len(vals) if isinstance(vals, list) else 0
                    raise _fail(
                        "CHART_SCHEMA_INVALID",
                        "err.series_values_length_mismatch",
                        idx=idx,
                        name=s_name,
                        got_len=got_len,
                        cat_len=len(categories),
                    )
                parsed_vals: list[float | int | None] = []
                for v in vals:
                    if v is None:
                        parsed_vals.append(None)
                    elif isinstance(v, (int, float)) and not isinstance(v, bool):
                        parsed_vals.append(v)
                    else:
                        parsed_vals.append(_parse_number(v))
                s_obj: dict[str, Any] = {
                    "name": s_name,
                    "type": chart_type,
                    "data": parsed_vals,
                }
                if chart_type == "line":
                    s_obj["smooth"] = bool(item.get("smooth", True))
                if item.get("stack"):
                    s_obj["stack"] = str(item["stack"]).strip()[:40]
                raw_marks = item.get("mark_lines")
                if isinstance(raw_marks, list) and raw_marks:
                    ml_data: list[dict[str, Any]] = []
                    for m in raw_marks[:4]:
                        if not isinstance(m, Mapping):
                            continue
                        mv = _parse_number(m.get("value"))
                        if mv is None:
                            continue
                        ml_entry: dict[str, Any] = {"yAxis": mv}
                        if m.get("label"):
                            ml_entry["label"] = {"formatter": str(m["label"]).strip()[:40]}
                        ml_data.append(ml_entry)
                    if ml_data:
                        s_obj["markLine"] = {"data": ml_data}
                built_series.append(s_obj)
                legend_names.append(s_name)

            if stack_mode == "percent":
                _normalize_percent_stacks(built_series, len(categories), locale=locale, hint=hint)

            x_name = str(args.get("x_axis_name") or "").strip()
            y_name = str(args.get("y_axis_name") or ("占比 (%)" if stack_mode == "percent" else "")).strip()
            y_axis: dict[str, Any] = {"type": "value"}
            if y_name:
                y_axis["name"] = y_name
            y_min_val = args.get("y_min")
            y_max_val = args.get("y_max")
            if stack_mode == "percent":
                y_axis["min"] = (
                    y_min_val if isinstance(y_min_val, (int, float)) and not isinstance(y_min_val, bool) else 0
                )
                y_axis["max"] = (
                    y_max_val if isinstance(y_max_val, (int, float)) and not isinstance(y_max_val, bool) else 100
                )
                y_axis["axisLabel"] = {"formatter": "{value}%"}
            else:
                if isinstance(y_min_val, (int, float)) and not isinstance(y_min_val, bool):
                    y_axis["min"] = y_min_val
                if isinstance(y_max_val, (int, float)) and not isinstance(y_max_val, bool):
                    y_axis["max"] = y_max_val

            raw_opt = {
                "title": {"text": title, "left": "center"},
                "xAxis": {"type": "category", "data": categories, **({"name": x_name} if x_name else {})},
                "yAxis": y_axis,
                "series": built_series,
            }
            if len(legend_names) > 1:
                raw_opt["legend"] = {"data": legend_names}

        safe_opt = assert_safe_echarts_json(raw_opt, limits=limits, require_series=True, locale=locale)
    except EChartsFenceError as exc:
        if exc.fix_hint is None:
            raise EChartsFenceError(exc.error_code, exc.message, fix_hint=hint) from exc
        raise

    spec: dict[str, Any] = {
        "version": ECHARTS_FENCE_VERSION,
        "theme": "document",
        "height": f"{height_px}px",
        "caption": title,
        "chart_type": chart_type,
        "title": title,
        "option": safe_opt,
    }
    spec["yaml_fence"] = format_echarts_fence_yaml(spec)
    return spec


def build_advanced_chart_from_tool_args(
    args: Mapping[str, Any],
    *,
    limits: EChartsSecurityLimits = DEFAULT_SECURITY_LIMITS,
    locale: str | None = None,
) -> dict[str, Any]:
    """根据高级图表参数构建并严格校验 10 类高阶图型规格载荷。"""
    raw_chart_type = str(args.get("chart_type") or "").strip()
    hint = get_advanced_chart_fix_hint(raw_chart_type, locale=locale)

    def _fail(code: str, msg_key: str, **kwargs: Any) -> EChartsFenceError:
        return EChartsFenceError(code, t(msg_key, locale=locale, **kwargs), fix_hint=hint)

    if raw_chart_type not in _ADVANCED_CHART_TYPE_SET:
        raise _fail("CHART_SCHEMA_INVALID", "err.advanced_chart_type", types=", ".join(ADVANCED_CHART_TYPES))

    title = str(args.get("title") or "").strip()
    if not title or len(title) > 200:
        raise _fail("CHART_SCHEMA_INVALID", "err.title_required")
    if is_unsafe_chart_text(title):
        raise _fail("UNSAFE_OPTION", "err.title_unsafe")

    raw_height = args.get("height")
    height_px = 400
    if raw_height is not None:
        if (
            isinstance(raw_height, bool)
            or not isinstance(raw_height, (int, float))
            or not (200 <= float(raw_height) <= 900)
        ):
            raise _fail("CHART_SCHEMA_INVALID", "err.height_px_range")
        height_px = int(raw_height)

    raw_option_arg = args.get("option")
    if not isinstance(raw_option_arg, Mapping):
        raise _fail("CHART_SCHEMA_INVALID", "err.advanced_option_required")

    try:
        safe_opt = assert_safe_echarts_json(dict(raw_option_arg), limits=limits, require_series=True, locale=locale)
    except EChartsFenceError as exc:
        if exc.fix_hint is None:
            raise EChartsFenceError(exc.error_code, exc.message, fix_hint=hint) from exc
        raise

    series = safe_opt["series"]
    series_types = [str(item["type"]) for item in series]

    if raw_chart_type == "combo":
        if len(series) < 2 or not all(st in ("line", "bar") for st in series_types):
            raise _fail("CHART_SCHEMA_INVALID", "err.combo_min_series")
    elif raw_chart_type not in series_types:
        raise _fail("CHART_SCHEMA_INVALID", "err.advanced_series_type_mismatch", chart_type=raw_chart_type)

    safe_opt.setdefault("title", {"text": title, "left": "center"})
    sanitize_llm_visual_overrides(safe_opt)
    if raw_chart_type == "combo":
        autofix_combo_dual_y_axis(safe_opt)

    spec: dict[str, Any] = {
        "version": ECHARTS_FENCE_VERSION,
        "theme": "document",
        "height": f"{height_px}px",
        "caption": title,
        "chart_type": raw_chart_type,
        "title": title,
        "option": safe_opt,
    }
    spec["yaml_fence"] = format_echarts_fence_yaml(spec)
    return spec
