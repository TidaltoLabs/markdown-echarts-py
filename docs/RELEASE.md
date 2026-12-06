# PyPI OIDC 自动发版手册

本仓库已内置基于 **PyPI Trusted Publishers（OIDC 免密短时令牌）** 的自动发布流水线（见 [.github/workflows/release.yml](../.github/workflows/release.yml)）。

## 一、PyPI 组织审核通过后的一次性配置

1. 登录 [PyPI](https://pypi.org/manage/account/publishing/)（以及可选的 [TestPyPI](https://test.pypi.org/manage/account/publishing/)），进入 **Your projects / Organization → Publishing → Add a new pending publisher**。
2. 按下表填写绑定参数（**必须完全精确匹配**）：

| 字段 | 填写值 |
| --- | --- |
| **PyPI Project Name** | `tidaltolabs-markdown-echarts` |
| **Owner** | `TidaltoLabs` |
| **Repository name** | `markdown-echarts-py` |
| **Workflow name** | `release.yml` |
| **Environment name** | `pypi`（若配置 TestPyPI 则填 `testpypi`） |

3. 确认 GitHub 仓库的 `Settings → Environments` 中已存在 `pypi` 与 `testpypi`（其中 `pypi` 建议限定仅允许 `v*.*.*` 标签部署）。

## 二、日常发版流程

1. 确认 `pyproject.toml` 中的 `version` 与 `CHANGELOG.md` 对应 `## X.Y.Z` 章节已更新并合入 `main`。
2. 推送语义化版本标签触发全自动构建、校验、PyPI 上架与 GitHub Release 创建：

```bash
git checkout main
git pull --ff-only origin main
git tag -a v0.1.0 -m "chore: release v0.1.0"
git push origin v0.1.0
```

3. 如需先在 TestPyPI 演练，可在 GitHub Actions 页面手动运行 `Release` 工作流并选择 `publish_target=testpypi`。
