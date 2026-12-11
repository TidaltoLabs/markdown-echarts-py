"""EChartsToolkit 初始化、多语言 i18n 与 AI Tool Schema 适配单元测试。"""

from __future__ import annotations

import pytest

from tidaltolabs.markdown_echarts import (
    EChartsFenceError,
    EChartsToolkit,
    get_supported_locales,
    normalize_locale,
    register_locale,
)


def test_toolkit_supports_zh_and_en_error_messages_and_fix_hints() -> None:
    zh_kit = EChartsToolkit(locale="zh-CN")
    en_kit = EChartsToolkit(locale="en-US")

    assert zh_kit.locale == "zh"
    assert en_kit.locale == "en"

    with pytest.raises(EChartsFenceError) as zh_err:
        zh_kit.parse_fence("version: 99\noption:\n  series:\n    - type: bar\n      data: [1]\n")
    assert "仅支持 version=1" in str(zh_err.value)

    with pytest.raises(EChartsFenceError) as en_err:
        en_kit.parse_fence("version: 99\noption:\n  series:\n    - type: bar\n      data: [1]\n")
    assert "Only version=1 is supported" in str(en_err.value)

    assert "radar.indicator" in en_kit.get_advanced_fix_hint("radar")
    assert "指标数组" in zh_kit.get_advanced_fix_hint("radar")


def test_tool_schemas_support_multiple_formats_and_overrides() -> None:
    en_kit = EChartsToolkit(locale="en")

    openai_tools = en_kit.get_tool_schemas(format="openai")
    assert len(openai_tools) == 2
    assert openai_tools[0]["type"] == "function"
    assert openai_tools[0]["function"]["name"] == "build_echarts_chart"
    assert "Generate a security-validated visualization chart" in openai_tools[0]["function"]["description"]

    anthropic_tools = en_kit.get_tool_schemas(format="anthropic")
    assert "input_schema" in anthropic_tools[1]
    assert anthropic_tools[1]["name"] == "build_echarts_advanced_chart"

    mcp_tools = en_kit.get_tool_schemas(
        format="mcp",
        basic_tool_name="custom_basic_chart",
        description_overrides={"basic.title": "Custom business chart title"},
    )
    assert mcp_tools[0]["name"] == "custom_basic_chart"
    assert "inputSchema" in mcp_tools[0]
    assert mcp_tools[0]["inputSchema"]["properties"]["title"]["description"] == "Custom business chart title"


def test_custom_locale_registration_and_fallback() -> None:
    register_locale("fr", {"err.fence_version": "Seule la version={version} est prise en charge"})
    assert "fr" in get_supported_locales()
    assert normalize_locale("fr-FR") == "fr"

    fr_kit = EChartsToolkit(locale="fr-FR")
    with pytest.raises(EChartsFenceError) as fr_err:
        fr_kit.parse_fence("version: 2\noption:\n  series:\n    - type: bar\n      data: [1]\n")
    assert "Seule la version=1" in str(fr_err.value)

    # 未翻译的词条自动回退到英文
    assert "radar.indicator" in fr_kit.get_advanced_fix_hint("radar")


def test_toolkit_full_method_surface() -> None:
    kit = EChartsToolkit(locale="zh")
    safe_opt = kit.assert_safe_json({"series": [{"type": "bar", "data": [1, 2]}]}, require_series=True)
    assert safe_opt["xAxis"] == {}

    spec = kit.build_chart(
        {
            "chart_type": "bar",
            "title": "柱状图",
            "categories": ["A", "B"],
            "series": [{"name": "指标", "values": [10, 20]}],
        }
    )
    yaml_fence = kit.format_fence_yaml(spec)
    assert len(kit.extract_fences(yaml_fence)) == 1

    adv = kit.build_advanced_chart(
        {
            "chart_type": "gauge",
            "title": "达标率",
            "option": {"series": [{"type": "gauge", "data": [{"name": "A", "value": 88}]}]},
        }
    )
    assert adv["chart_type"] == "gauge"

    tbl_chart = kit.build_chart_from_table(["类目", "数量"], [["一", 10], ["二", 20]], title="表推图")
    assert tbl_chart is not None and tbl_chart["chart_type"] == "bar"

    assert kit.get_basic_fix_hint()
    params_schema = kit.get_basic_parameters_schema()
    assert params_schema["required"] == ["chart_type", "title"]
    assert "stack_mode" in params_schema["properties"]
    assert params_schema["properties"]["stack_mode"]["enum"] == ["value", "percent"]
    assert "互斥" in params_schema["properties"]["categories"]["description"]
    assert kit.get_advanced_parameters_schema()["required"] == ["chart_type", "title", "option"]
