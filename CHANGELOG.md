# Changelog

## [0.9.2] - 2026-12-26

### 变更
- 随 `markdown-kit v0.9.2` 全 15 仓严格锁步对齐发布（无功能行为变更）。

## [0.9.1] - 2026-12-26

### 变更
- 随 `markdown-kit v0.9.1` 全 15 仓严格锁步对齐发布（无功能行为变更）。

## [0.9.0] - 2026-12-23

### 变更
- 随 `markdown-kit v0.9.0` 全 15 仓严格锁步对齐发布（无功能行为变更）。

## [0.8.2] - 2026-12-19

### 变更
- 随 `markdown-kit v0.8.2` 全 14 仓严格锁步发布（含 `main` 上已合入的 `graph` `nodes` 别名键支持与 PEP 639 元数据清理）。

## [0.8.1] - 2026-12-19

- 修复 `is_all_zero_option` / `_extract_dataset_numeric_values` 二维 `dataset.source` 表头跳过逻辑：支持 `sourceHeader`（bool/int/负数）、`dimensions` 优先级与严格递增混合年份表头（防误杀真实数据行）。
- `is_all_zero_option` 兼容单对象 `series`，并收紧 `has_data_container` 避免空对象/仅标题配置/`data: None` 被 `treat_empty_as_zero=True` 误判；`compute_chart_fingerprint` 同步兼容单对象 `series`。
- 全 14 仓锁步对齐 `v0.8.1`。

## 0.7.4 - 2026-12-18

- 在 `TableChartPolicy` 文档注释中明确说明 `max_series` 会在双轴拆分之前先生效截断候选数值列（多指标双轴场景可按需调大 `max_series`）；
- 随 `markdown-kit` 全生态锁步统一升版至 `0.7.4`。

## 0.7.3 - 2026-12-18

- `TableChartPolicy` 新增 `dual_y_axis_max_series_per_side` 与 `dual_y_axis_chart_type`，支持双轴系列数量裁剪与图例/轴名严格对齐；
- `compute_chart_fingerprint` 对 `type == "pie"` 数据执行规范排序后再计算哈希，提升饼图乱序同指纹去重召回率；
- 随 `markdown-kit` 全生态锁步统一升版至 `0.7.3`。

## 0.7.2 - 2026-12-17

- 增强 `TableChartPolicy` 自动推图精度：`build_chart_from_table` 对候选 X 轴改用确定性优先级打分（时间列 > `extra_readable_dim_tokens` > 非备注含中文列 > 其他非 ID 文本列），时间维度（含 `extra_numeric_time_headers` 与 `2026年1月` 等中文年月值）自动跳过 `max_category_dup_ratio` 并正确推断为 `line`；
- `_NON_RATIO_TOKENS` 补充 `心率`/`脉率`/`呼吸率`/`代谢率`，`TableChartPolicy` 末尾新增 `extra_non_ratio_tokens` 与 `extra_id_value_patterns`（非法正则安全容错跳过）。

## 0.7.1 - 2026-12-17

- 新增通用可配置 `TableChartPolicy`（全 0 指标列裁剪、纯数字年份/月份时间轴识别、UUID/哈希/编码 X 轴拦截、明细高重复率门禁、比率与 `>=20×` 跨量级自动双 Y 轴 `combo` 拆分及领域词表扩展参数），`build_chart_from_table(..., policy=...)` 支持一键开启；
- 新增并导出 `is_all_zero_option()` 与 `compute_chart_fingerprint()`；
- 随 `markdown-kit` 全生态锁步统一升版至 `0.7.1`。

## 0.7.0 - 2026-12-17

- 对齐未知主题错误码为 `UNKNOWN_THEME`，新增 `repair_ai_echarts_yaml` 与单对象 `series` 归一化，并通过 ECharts v1 全部 19 条黄金契约校验。
- 随 `markdown-kit` 全生态锁步统一升版至 `0.7.0`。

## 0.6.0 - 2026-12-15

- 随 `markdown-kit` 全生态锁步统一升级版本号至 `0.6.0`（与 `@tidaltolabs/markdown-echarts@0.6.0` 保持跨端协议基线对齐）。

## 0.2.0

- 强化 `get_basic_chart_parameters_schema()` 与 `get_advanced_chart_parameters_schema()` 的工具调用语义约束：明确 `pie` 结构占比图与同组 `stack` 分层堆叠严禁混入父级总计/合计行或总计系列，总计数值须通过正文或 `stat` 指标卡呈现。
- 为基础柱状图新增 `stack_mode` 参数（`value` / `percent`），支持 `stack_mode="percent"` 由底座精确归一化计算 0~100% 分层占比（最大余数法消尾差并自动配置 `{value}%` 坐标轴）。
- 补齐 `pie` 与百分比堆叠柱状图的非负数学不变量校验与 `fix_hint` 自愈引导；`build_chart_from_table()` 直推饼图补充通用汇总脚注过滤。

## 0.1.0

- 首次发布 `tidaltolabs-markdown-echarts`（PEP 420 命名空间包 `tidaltolabs.markdown_echarts`）。
- 完整支持 ECharts `version: 1` 受限 YAML 围栏解析、白名单安全策略与 17 种系列语义校验。
- 提供基础语义图表（`line`/`bar`/`pie`/`stat`）、10 类高级图表构建、二维表自动推图与双轴/暗色主题视觉自修复。
- 新增 `EChartsToolkit` 初始化语言选择、`zh`/`en` 双语 i18n 词条、自定义语言注册及 `json_schema`/`openai`/`anthropic`/`mcp` Tool Schema 导出。
- 接入 GitHub Actions CI 与基于 PyPI OIDC Trusted Publishers 的自动发版工作流。

## [0.8.0] - 2026-12-19

### 新增与修复
- `TableChartPolicy` 新增 `normalize_yyyymm_time_axis: bool = True`；仅在显式传入 `policy` 且开启时将 6 位 `YYYYMM` 归一化为 `YYYY-MM`（先 `strip()` 防错位，且列分类按值判断不误吞「年度销售额」「处理时间(秒)」等数值指标列）。
- `is_all_zero_option` 支持 `treat_empty_as_zero: bool = False`、`{"option": ...}` 解包、4 种 `dataset.source` 形态与 `sankey`/`graph` 的 `links`/`edges`。
- `compute_chart_fingerprint` 增强多 `xAxis`、`dataset` 与规范排序的 `sankey`/`graph`；`EChartsToolkit.build_chart_from_table` 透传 `policy`。
