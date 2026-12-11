"""ECharts 语义化图表构造器、二维表自动推图与 LLM 视觉字段自愈清洗。"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence
from typing import Any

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
_TIME_HEADER_TOKENS = ("date", "day", "month", "time", "日期", "月份", "时间")
_TABLE_FOOTER_TOTAL_TOKENS = frozenset({"合计", "总计", "小计", "汇总", "总和", "total", "grand total", "all"})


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


def _is_id_or_code_header(header: str) -> bool:
    low = header.strip().lower()
    return any(tok in low for tok in _ID_HEADER_TOKENS)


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
) -> dict[str, Any] | None:
    """基于通用二维表格构造安全 ECharts 规格载荷；单行数值表自动降级为 ``stat`` 卡片。"""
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

    numeric_cols: list[int] = []
    label_cols: list[int] = []
    for col_idx, header in enumerate(headers):
        vals = [_parse_number(r[col_idx]) if col_idx < len(r) else None for r in rows]
        non_empty = [v for v in vals if v is not None]
        if non_empty and len(non_empty) / max(1, len(rows)) >= 0.8 and not _is_id_or_code_header(str(header)):
            numeric_cols.append(col_idx)
        else:
            label_cols.append(col_idx)

    if not numeric_cols:
        return None

    resolved_title = str((chart_spec or {}).get("title") or resolved_default_title)
    if len(rows) == 1:
        y_col = numeric_cols[0]
        stat_opt = {
            "metricName": str(headers[y_col]),
            "value": _parse_number(rows[0][y_col]),
            "items": [
                {"label": str(headers[idx]), "value": _parse_number(rows[0][idx])}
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

    if not label_cols or len(rows) > 60:
        return None

    x_col = label_cols[0]
    x_data = [str(r[x_col]) if x_col < len(r) else "" for r in rows]
    x_header_low = str(headers[x_col]).lower()
    inferred_type = "line" if any(k in x_header_low for k in _TIME_HEADER_TOKENS) else "bar"
    ctype = str((chart_spec or {}).get("chart_type") or inferred_type)
    if ctype not in ("line", "bar", "pie"):
        ctype = inferred_type

    if ctype == "pie":
        y_col = numeric_cols[0]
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
            {"name": x_data[i], "value": max(0, _parse_number(rows[i][y_col]) or 0)}
            for i in effective_indices
        ]
        raw_opt: dict[str, Any] = {
            "series": [{"name": str(headers[y_col]), "type": "pie", "data": pie_data}],
        }
    else:
        raw_opt = {
            "legend": {"data": [str(headers[i]) for i in numeric_cols[:5]]},
            "xAxis": {"type": "category", "data": x_data},
            "yAxis": {"type": "value"},
            "series": [
                {
                    "name": str(headers[col_idx]),
                    "type": "line" if ctype == "line" else "bar",
                    "data": [(_parse_number(r[col_idx]) if col_idx < len(r) else None) for r in rows],
                }
                for col_idx in numeric_cols[:5]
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
