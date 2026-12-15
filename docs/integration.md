# markdown-echarts-py 跨仓对接契约

`markdown-echarts-py` 在 Python 侧充当 AI 产图工具底座与 ` ```echarts ` YAML 围栏的安全把关人，直接与前端 `@tidaltolabs/markdown-echarts` 共享同一套 `version: 1` 围栏协议。

---

## 1. 上下游协作链

```mermaid
flowchart LR
    Agent["agent-core / agent-plugins[report] (LLM 工具调用)"] --> PyKit["markdown-echarts-py (EChartsToolkit)"]
    PyKit -- "产出安全 ```echarts YAML 围栏" --> MD["Markdown 报告正文"]
    MD -- "SSE 推送 / 服务端渲染" --> TS["@tidaltolabs/markdown-echarts (parseEChartsFence / 主题适配)"]
    TS -- "SVG / Canvas / Print" --> UI["浏览器 / paging-pdf"]
```

---

## 2. 核心对接约定

1. **双端白名单与复杂度锁死同步**：
   - `ALLOWED_TOP_LEVEL_OPTION_KEYS`（29 项）、`VALID_FENCE_TOP_KEYS`（6 项）、`VALID_FENCE_THEMES`（6 套主题）、`SUPPORTED_ECHARTS_SERIES_TYPES`（17 种系列）与 TS 端 `markdown-echarts` 完全一致；只要在 Python 生成工具环节通过校验，送到前端渲染绝不会触发安全拦截。
2. **与大模型工具闭环接入（`agent-core` / `agent-plugins`）**：
   - 注册图表工具时，直接调用 `EChartsToolkit(locale="zh").get_tool_schemas(format="openai")` 生成工具描述；
   - 工具调用报错捕获 `EChartsFenceError` 后，把 `exc.error_code`、`exc.message` 与 `exc.fix_hint` 封装成 `ToolResult(ok=False, error_code=exc.error_code, text=...)`，AI 模型即可依据示例修正参数重试。
3. **主题视觉剥离（与 `markdown-themes` 协同）**：
   - `sanitize_llm_visual_overrides()` 自动剥除 LLM 喜欢私自添加的深色背景、刺眼文本色或遮挡标题的图例定位，让图表真正继承前端 `document` / `aurora-glass` / `midnight-glass` 等渲染主题。
