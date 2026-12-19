# tidaltolabs-markdown-echarts (`markdown-echarts-py`)

[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

简体中文 | [English](README.en.md)

面向 Python AI Agent 与 Markdown 渲染流水线的安全 ECharts YAML 围栏校验、语义化构建与多语言（`zh` / `en`）工具包（PEP 420 原生命名空间包 `tidaltolabs.markdown_echarts`，当前锁步版本 `0.8.1`），与前端 `@tidaltolabs/markdown-echarts@0.8.1` 保持 `version: 1` 围栏协议与安全白名单严格同源。

## 核心能力

- **严格 YAML 安全加载**：基于受限 `SafeLoader` 拒绝 YAML 锚点、别名、显式标签与重复键。
- **深度安全策略（`EChartsSecurityLimits`）**：29 项顶层 `option` 白名单、`toolbox.feature` 白名单、原型污染与事件回调键拦截（`__proto__` / `renderItem` / `onclick` 等）、危险协议/XSS 拦截及深度/节点复杂度上限控制。
- **17 种系列语义校验**：完整校验 `line` / `bar` / `pie` / `scatter` / `radar` / `heatmap` / `boxplot` / `candlestick` / `tree` / `treemap` / `sunburst` / `graph` / `sankey` / `chord` / `funnel` / `gauge` / `pictorialBar` 及 `dataset` 引用。
- **AI Tool 构造与自愈**：
  - 基础图表构造（`line` / `bar` / `pie` / `stat`）与 10 类高级图表构造；
  - 自动剥离大模型生成的硬编码视觉覆写（`backgroundColor`、`textStyle.color`、遮挡标题的顶部 `legend.top`），自动修复双 Y 轴 `combo` 图绑定；
  - 通用二维表自动推图（`build_chart_from_table`）；
  - 开箱即用的 `json_schema` / `openai` / `anthropic` / `mcp` Tool Schema 导出与按图型自愈 `fix_hint`。
- **多语言 i18n 支持**：内置简体中文（`zh`）与英文（`en`），支持初始化选定语言与 `register_locale()` 扩展新语种。

## 安装

```bash
pip install tidaltolabs-markdown-echarts
# 或使用 uv
uv add tidaltolabs-markdown-echarts
```

运行时依赖：`pyyaml>=6.0`。要求 Python `>=3.10`。

## 快速上手

```python
from tidaltolabs.markdown_echarts import EChartsFenceError, EChartsToolkit

kit = EChartsToolkit(locale="zh")

# 1. 导出给 OpenAI / Anthropic / MCP 使用的 Tool Schema
tools = kit.get_tool_schemas(format="openai")

# 2. 校验大模型工具入参并生成标准 ```echarts YAML 围栏
try:
    spec = kit.build_chart(
        {
            "chart_type": "line",
            "title": "月度访问趋势",
            "categories": ["10月", "11月", "12月"],
            "series": [{"name": "PV", "values": [1200, 1580, 1940]}],
        }
    )
    print(spec["yaml_fence"])
except EChartsFenceError as exc:
    print(exc.error_code, exc.message, exc.fix_hint)

# 3. 从 Markdown 文本提取并安全校验 ```echarts 围栏
fences = kit.extract_fences(spec["yaml_fence"])
```

## 文档导航

| 文档 | 内容摘要 | 适用读者 |
|---|---|---|
| [完整 API 与白名单参考](docs/api-reference.md) | `EChartsToolkit`、全部安全常量（29 顶层键/17 系列/安全阈值）、构图函数与 i18n API | Agent 工具与排版开发者 |
| [跨仓对接契约](docs/integration.md) | 与前端 `@tidaltolabs/markdown-echarts` 及 `agent-plugins[report]` 的 v1 围栏与主题接缝 | 全栈研发 |
| [发布说明](docs/RELEASE.md) | 发版流程与 PyPI OIDC 规范 | 仓库维护者 |

## 本地开发与校验

```bash
uv run --extra dev ruff check .
uv run --extra dev mypy src tests
uv run --extra dev pytest -q
```

## 开源协议

[Apache-2.0](LICENSE)
