# tidaltolabs-markdown-echarts

[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

[简体中文](README.md) | English

A security-first ECharts YAML fence validator, semantic chart builder, and multilingual (`zh` / `en`) AI tool kit for Python, sharing the exact `version: 1` protocol with [@tidaltolabs/markdown-echarts](https://github.com/TidaltoLabs/markdown-echarts).

## Key Features

- **Restricted YAML Loading**: Rejects YAML anchors, aliases, explicit tags, and duplicate keys via a hardened `SafeLoader`.
- **Deep Security Policy**: Enforces a 29-key top-level `option` whitelist, `toolbox.feature` whitelist, prototype-pollution & callback blocking (`__proto__`, `renderItem`, `onclick`, etc.), XSS/protocol filtering, and structural complexity limits (`max_nodes`, `max_depth`, `max_hierarchy_nodes`, `max_graph_nodes`, `max_graph_edges`).
- **17 Series Semantic Validators**: Validates structure and coordinate dependencies for `line`, `bar`, `pie`, `scatter`, `radar`, `heatmap`, `boxplot`, `candlestick`, `tree`, `treemap`, `sunburst`, `graph`, `sankey`, `chord`, `funnel`, `gauge`, and `pictorialBar`.
- **AI Tool Builders & Self-Healing**:
  - Basic (`line` / `bar` / `pie` / `stat`) and 10 advanced chart builders;
  - Automatic stripping of LLM-injected visual overrides (`backgroundColor`, `textStyle.color`, overlapping top `legend.top`) and dual Y-axis `combo` auto-binding;
  - Generic 2D table-to-chart inference (`build_chart_from_table`);
  - Multi-format tool schema export (`json_schema`, `openai`, `anthropic`, `mcp`) and chart-type-specific `fix_hint` messages.
- **Built-in i18n**: Ships with `zh` and `en`, configurable per `EChartsToolkit(locale=...)` instance and extensible via `register_locale()`.

## Installation

```bash
pip install tidaltolabs-markdown-echarts
# or with uv
uv add tidaltolabs-markdown-echarts
```

## Quick Start

```python
from tidaltolabs.markdown_echarts import EChartsFenceError, EChartsToolkit

kit = EChartsToolkit(locale="en")

# 1. Export Tool Schemas for OpenAI / Anthropic / MCP
tools = kit.get_tool_schemas(format="openai")

# 2. Validate & build a standard ```echarts YAML fence
try:
    spec = kit.build_chart(
        {
            "chart_type": "line",
            "title": "Monthly Active Users",
            "categories": ["Oct", "Nov", "Dec"],
            "series": [{"name": "MAU", "values": [1200, 1580, 1940]}],
        }
    )
    print(spec["yaml_fence"])
except EChartsFenceError as exc:
    # Feed error_code and fix_hint back to the LLM for self-healing retry
    print(exc.error_code, exc.message, exc.fix_hint)

# 3. Extract & validate ```echarts fences from Markdown output
fences = kit.extract_fences(spec["yaml_fence"])
```

## Local Development

```bash
uv run --extra dev ruff check .
uv run --extra dev mypy src tests
uv run --extra dev pytest --cov=tidaltolabs.markdown_echarts --cov-report=term-missing --cov-fail-under=85
```

## License

[Apache-2.0](LICENSE)
