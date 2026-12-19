# markdown-echarts-py 完整 API 与白名单参考

本文档列出 `tidaltolabs-markdown-echarts==0.8.1` 的全部安全白名单、限制常量、`EChartsToolkit` 类及独立构造/校验函数（含 `TableChartPolicy` 与支持 `graph` `nodes`/`links`/`edges` 别名键的 `is_all_zero_option`）。

---

## 1. 围栏协议与安全白名单常量 (`validator.py`)

| 常量名 | 精确值 | 说明 |
|---|---|---|
| `ECHARTS_FENCE_VERSION` | `1` | ECharts YAML 围栏协议版本号 |
| `DEFAULT_ECHARTS_FENCE_HEIGHT` | `'80mm'` | 未显式指定高度时的默认高度 |
| `MAX_FENCE_SOURCE_BYTES` | `512 * 1024`（512 KiB） | 单个 ` ```echarts ` 围栏源码最大字节数 |
| `VALID_FENCE_TOP_KEYS` | `{'version', 'height', 'aspectRatio', 'theme', 'caption', 'option'}` | 围栏顶层 YAML 允许键 |
| `VALID_FENCE_THEMES` | `{'document', 'light', 'dark', 'aurora-glass', 'midnight-glass', 'editorial'}` | 允许声明的视觉主题 |
| `ALLOWED_TOOLBOX_FEATURES` | `{'brush', 'dataZoom', 'magicType', 'restore', 'saveAsImage'}` | 允许的工具箱功能开关 |
| `ALLOWED_TOP_LEVEL_OPTION_KEYS` | `29 项`：`angleAxis`, `animation`, `animationDelay`, `animationDelayUpdate`, `animationDuration`, `animationDurationUpdate`, `animationEasing`, `animationEasingUpdate`, `aria`, `axisPointer`, `backgroundColor`, `calendar`, `color`, `darkMode`, `dataZoom`, `dataset`, `grid`, `legend`, `polar`, `radar`, `radiusAxis`, `series`, `textStyle`, `title`, `toolbox`, `tooltip`, `visualMap`, `xAxis`, `yAxis` | 与 TS 端严格对齐的 29 项顶层 `option` 白名单 |
| `SUPPORTED_ECHARTS_SERIES_TYPES` | `17 种`：`bar`, `boxplot`, `candlestick`, `chord`, `funnel`, `gauge`, `graph`, `heatmap`, `line`, `pictorialBar`, `pie`, `radar`, `sankey`, `scatter`, `sunburst`, `tree`, `treemap` | 支持的 ECharts 系列类型 |
| `ADVANCED_CHART_TYPES` | `10 种`：`boxplot`, `combo`, `funnel`, `gauge`, `heatmap`, `radar`, `sankey`, `scatter`, `sunburst`, `treemap` | 高级构造器支持的复合/专业图型 |
| `FORBIDDEN_PROPERTY_NAMES` | `__proto__`, `prototype`, `constructor`, `renderItem`, `optionToContent`, `contentToOption`, `extraCssText`, `onclick`, `onClick` 等 | 严禁出现的原型污染与 JS 事件/回调键 |

### 1.1 `EChartsSecurityLimits`（`DEFAULT_SECURITY_LIMITS`）

`max_depth = 32`、`max_nodes = 50000`、`max_object_keys = 1000`、`max_array_length = 20000`、`max_string_length = 100000`、`max_series = 32`、`max_hierarchy_nodes = 5000`、`max_graph_nodes = 5000`、`max_graph_edges = 10000`。

---

## 2. 核心门面类 `EChartsToolkit` (`toolkit.py`)

`EChartsToolkit(*, locale: str = 'zh', limits: EChartsSecurityLimits = DEFAULT_SECURITY_LIMITS, max_source_bytes: int = MAX_FENCE_SOURCE_BYTES, allowed_themes: Collection[str] | None = None)`

| 方法名 | 精确签名 | 说明 |
|---|---|---|
| `assert_safe_json` | `(option: Any, *, require_series: bool = False) -> dict[str, Any]` | 安全归一化与白名单校验任意 ECharts Option |
| `parse_fence` | `(source: str) -> dict[str, Any]` | 解析单个 ` ```echarts ` YAML 源码 |
| `format_fence_yaml` | `(spec: Mapping[str, Any]) -> str` | 输出规范化 ` ```echarts ` Markdown 围栏文本 |
| `extract_fences` | `(markdown_text: str) -> list[dict[str, Any]]` | 从完整 Markdown 文档提取并校验全部图表围栏 |
| `build_chart` / `build_advanced_chart` | `(args: Mapping[str, Any]) -> dict[str, Any]` | 校验大模型构图工具入参并返回 `option` 与 `yaml_fence` |
| `build_chart_from_table` | `(headers, rows, *, chart_spec=None, title=None) -> dict \| None` | 从二维数据表启发式推断最佳基础图表 |
| `get_basic_fix_hint` | `() -> str` | 获取基础图表报错后喂给模型自愈的示例修复提示 |
| `get_advanced_fix_hint` | `(chart_type: str \| None = None) -> str` | 获取按高级图型特化的自愈修复提示 |
| `get_basic_parameters_schema` / `get_advanced_parameters_schema` | `(*, description_overrides: Mapping[str, str] \| None = None) -> dict[str, Any]` | 生成纯工具参数 JSON Schema |
| `get_tool_schemas` | `(*, format='json_schema', basic_tool_name='build_echarts_chart', advanced_tool_name='build_echarts_advanced_chart', description_overrides=None)` | 生成兼容 `'json_schema' \| 'openai' \| 'anthropic' \| 'mcp'` 的工具声明列表 |

---

## 3. 独立工具函数、i18n 与异常 (`validator.py`, `builder.py`, `schemas.py`, `i18n.py`, `errors.py`)

- **独立校验/渲染函数**：`assert_safe_echarts_json`、`parse_echarts_fence`、`format_echarts_fence_yaml`、`extract_and_validate_echarts_fences`、`build_chart_from_tool_args`、`build_advanced_chart_from_tool_args`、`build_chart_from_table`、`sanitize_llm_visual_overrides`、`autofix_combo_dual_y_axis`、`is_unsafe_chart_text`、`is_finite_number`。
- **Schema 导出**：`get_basic_chart_parameters_schema`、`get_advanced_chart_parameters_schema`、`get_echarts_tool_definitions`。
- **i18n (`i18n.py`)**：`normalize_locale`、`set_default_locale`、`get_default_locale`、`get_supported_locales`、`register_locale(locale, messages)`、`t(msg_key, *, locale=None, **kwargs)`。
- **异常 (`errors.py`)**：`EChartsFenceError(error_code, message, *, fix_hint=None)`（继承自 `ValueError`）。
