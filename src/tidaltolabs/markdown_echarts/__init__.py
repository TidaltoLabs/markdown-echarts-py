"""TidaltoLabs ECharts Markdown 围栏校验与 AI 图表工具包。"""

from __future__ import annotations

from .builder import (
    TableChartPolicy,
    autofix_combo_dual_y_axis,
    build_advanced_chart_from_tool_args,
    build_chart_from_table,
    build_chart_from_tool_args,
    compute_chart_fingerprint,
    get_advanced_chart_fix_hint,
    get_basic_chart_fix_hint,
    is_all_zero_option,
    sanitize_llm_visual_overrides,
)
from .errors import EChartsFenceError
from .i18n import (
    get_default_locale,
    get_supported_locales,
    normalize_locale,
    register_locale,
    set_default_locale,
)
from .schemas import (
    ToolSchemaFormat,
    get_advanced_chart_parameters_schema,
    get_basic_chart_parameters_schema,
    get_echarts_tool_definitions,
)
from .toolkit import EChartsToolkit
from .validator import (
    ADVANCED_CHART_TYPES,
    ALLOWED_TOOLBOX_FEATURES,
    ALLOWED_TOP_LEVEL_OPTION_KEYS,
    DEFAULT_ECHARTS_FENCE_HEIGHT,
    DEFAULT_SECURITY_LIMITS,
    ECHARTS_FENCE_VERSION,
    FORBIDDEN_PROPERTY_NAMES,
    MAX_FENCE_SOURCE_BYTES,
    SUPPORTED_ECHARTS_SERIES_TYPES,
    VALID_FENCE_THEMES,
    VALID_FENCE_TOP_KEYS,
    EChartsSecurityLimits,
    assert_safe_echarts_json,
    extract_and_validate_echarts_fences,
    format_echarts_fence_yaml,
    parse_echarts_fence,
    repair_ai_echarts_yaml,
)

__version__ = "0.9.1"

__all__ = [
    "__version__",
    "ADVANCED_CHART_TYPES",
    "ALLOWED_TOOLBOX_FEATURES",
    "ALLOWED_TOP_LEVEL_OPTION_KEYS",
    "DEFAULT_ECHARTS_FENCE_HEIGHT",
    "DEFAULT_SECURITY_LIMITS",
    "ECHARTS_FENCE_VERSION",
    "FORBIDDEN_PROPERTY_NAMES",
    "MAX_FENCE_SOURCE_BYTES",
    "SUPPORTED_ECHARTS_SERIES_TYPES",
    "VALID_FENCE_THEMES",
    "VALID_FENCE_TOP_KEYS",
    "EChartsFenceError",
    "EChartsSecurityLimits",
    "EChartsToolkit",
    "TableChartPolicy",
    "ToolSchemaFormat",
    "assert_safe_echarts_json",
    "autofix_combo_dual_y_axis",
    "build_advanced_chart_from_tool_args",
    "build_chart_from_table",
    "build_chart_from_tool_args",
    "compute_chart_fingerprint",
    "extract_and_validate_echarts_fences",
    "format_echarts_fence_yaml",
    "get_advanced_chart_fix_hint",
    "get_advanced_chart_parameters_schema",
    "get_basic_chart_fix_hint",
    "get_basic_chart_parameters_schema",
    "get_default_locale",
    "get_echarts_tool_definitions",
    "get_supported_locales",
    "is_all_zero_option",
    "normalize_locale",
    "parse_echarts_fence",
    "register_locale",
    "repair_ai_echarts_yaml",
    "sanitize_llm_visual_overrides",
    "set_default_locale",
]
