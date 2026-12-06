# Changelog

## 0.1.0

- 首次发布 `tidaltolabs-markdown-echarts`（PEP 420 命名空间包 `tidaltolabs.markdown_echarts`）。
- 完整支持 ECharts `version: 1` 受限 YAML 围栏解析、白名单安全策略与 17 种系列语义校验。
- 提供基础语义图表（`line`/`bar`/`pie`/`stat`）、10 类高级图表构建、二维表自动推图与双轴/暗色主题视觉自修复。
- 新增 `EChartsToolkit` 初始化语言选择、`zh`/`en` 双语 i18n 词条、自定义语言注册及 `json_schema`/`openai`/`anthropic`/`mcp` Tool Schema 导出。
- 接入 GitHub Actions CI 与基于 PyPI OIDC Trusted Publishers 的自动发版工作流。
