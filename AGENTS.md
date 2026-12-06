# AGENTS.md

本文件规范 `TidaltoLabs/markdown-echarts-py` 仓库的开发、测试与发布约定。

## 1. 仓库定位

- 本仓产出 PyPI 公共包 `tidaltolabs-markdown-echarts`，Import 路径为 PEP 420 原生命名空间包 `tidaltolabs.markdown_echarts`。
- **严禁在 `src/tidaltolabs/` 下创建 `__init__.py`**，确保可与 `tidaltolabs.*` 系列其他包共存安装而不互相遮蔽。
- 本仓与前端 `@tidaltolabs/markdown-echarts` 保持 `version: 1` ECharts 围栏协议与安全策略对齐，不耦合任何具体宿主应用业务逻辑。

## 2. 开发与代码规范

- 代码注释、Docstring、提交说明与文档统一使用 **简体中文**（标识符、命令、英文 i18n 词条除外）。
- 核心包仅允许依赖 `PyYAML`，保持零重量级第三方框架依赖。
- 面向用户的异常文案、自愈 `fix_hint` 与 Tool Schema 描述必须走 `i18n.py`（至少同步维护 `zh` 与 `en` 词条）。

## 3. 提交前门禁

```bash
uv run --extra dev ruff check .
uv run --extra dev mypy src tests
uv run --extra dev pytest -q
uv build
```
