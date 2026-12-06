"""ECharts v1 YAML 围栏协议与安全策略校验单元测试。"""

from __future__ import annotations

import pytest

from tidaltolabs.markdown_echarts import (
    EChartsFenceError,
    EChartsSecurityLimits,
    EChartsToolkit,
    assert_safe_echarts_json,
    extract_and_validate_echarts_fences,
    parse_echarts_fence,
)


def test_parses_valid_echarts_yaml_fence_and_extracts_from_markdown() -> None:
    md = (
        "以下是各月份趋势：\n\n"
        "```echarts\n"
        "version: 1\n"
        "height: 80mm\n"
        "theme: document\n"
        "caption: 月度趋势\n"
        "option:\n"
        "  xAxis:\n"
        "    type: category\n"
        "    data: ['10月', '11月']\n"
        "  yAxis:\n"
        "    type: value\n"
        "  series:\n"
        "    - type: line\n"
        "      data: [120, 180]\n"
        "```\n"
    )
    fences = extract_and_validate_echarts_fences(md)
    assert len(fences) == 1
    f = fences[0]
    assert f["version"] == 1
    assert f["height"] == "80mm"
    assert f["theme"] == "document"
    assert f["caption"] == "月度趋势"
    assert f["chart_type"] == "line"
    assert f["option"]["series"][0]["data"] == [120, 180]
    assert "```echarts" in f["yaml_fence"]


def test_rejects_yaml_aliases_anchors_tags_duplicate_keys_and_unsafe_options() -> None:
    alias_yaml = "option:\n  x: &a [1, 2]\n  series:\n    - type: bar\n      data: *a\n"
    with pytest.raises(EChartsFenceError) as c1:
        parse_echarts_fence(alias_yaml)
    assert c1.value.error_code in ("YAML_ANCHOR_NOT_ALLOWED", "YAML_ALIAS_NOT_ALLOWED")

    tag_yaml = "option:\n  title:\n    text: !!str ok\n  series:\n    - type: bar\n      data: [1]\n"
    with pytest.raises(EChartsFenceError) as c2:
        parse_echarts_fence(tag_yaml)
    assert c2.value.error_code == "YAML_TAG_NOT_ALLOWED"

    dup_yaml = "version: 1\nversion: 1\noption:\n  series:\n    - type: bar\n      data: [1]\n"
    with pytest.raises(EChartsFenceError) as c3:
        parse_echarts_fence(dup_yaml)
    assert c3.value.error_code == "INVALID_YAML"

    bad_options = [
        {"tooltip": {"formatter": "function(p) { return p.value; }"}, "series": [{"type": "bar", "data": [1]}]},
        {"tooltip": {"formatter": "<b>{b}</b>"}, "series": [{"type": "bar", "data": [1]}]},
        {"backgroundColor": "javascript:alert(1)", "series": [{"type": "bar", "data": [1]}]},
        {"__proto__": {"admin": True}, "series": [{"type": "bar", "data": [1]}]},
        {"toolbox": {"feature": {"customEvil": {}}}, "series": [{"type": "bar", "data": [1]}]},
        {"unknownTopKey": 1, "series": [{"type": "bar", "data": [1]}]},
        {"series": [{"type": "custom", "data": [1]}]},
        {"series": [{"type": "bar", "data": []}]},
    ]
    for bad in bad_options:
        with pytest.raises(EChartsFenceError):
            assert_safe_echarts_json(bad, require_series=True)


def test_enforces_strict_v1_echarts_fence_protocol() -> None:
    flat_yaml = (
        "version: 1\n"
        "title:\n"
        "  text: 组织分布\n"
        "xAxis:\n"
        "  type: category\n"
        "  data: ['总部', '分部']\n"
        "yAxis:\n"
        "  type: value\n"
        "series:\n"
        "  - type: bar\n"
        "    data: [10, 20]\n"
    )
    with pytest.raises(EChartsFenceError):
        parse_echarts_fence(flat_yaml)

    invalid_fences = [
        (
            "version: 5\nheight: 360px\noption:\n"
            "  xAxis:\n    type: category\n    data: ['2024', '2025']\n"
            "  yAxis:\n    type: value\n  series:\n    - type: line\n      data: [130, 140]\n"
        ),
        "version: 1\nheight: 360\noption:\n  series:\n    - type: bar\n      data: [1]\n",
        "version: 1\ntheme: default\noption:\n  series:\n    - type: bar\n      data: [1]\n",
        "version: 1\noption:\n  title:\n    text: '<script>x</script>'\n  series:\n    - type: bar\n      data: [1]\n",
    ]
    for yml in invalid_fences:
        with pytest.raises(EChartsFenceError):
            parse_echarts_fence(yml)


def test_security_policy_precision_limits_and_dataset_refs() -> None:
    # 1. 不误伤合法业务词 "component=redis" / "seconds=30"
    valid = parse_echarts_fence(
        "version: 1\noption:\n  title:\n    text: 'component=redis metrics (seconds=30)'\n"
        "  series:\n    - type: bar\n      data: [10, 20]\n"
    )
    assert valid["version"] == 1

    # 2. 控制字符混淆、大小写变体与 XSS 拦截
    unsafe_payloads = [
        "version: 1\ncaption: 'vbscript:msgbox(1)'\noption:\n  series:\n    - type: bar\n      data: [1]\n",
        (
            "version: 1\noption:\n  tooltip:\n    ExtraCssText: 'background:red'\n"
            "  series:\n    - type: bar\n      data: [1]\n"
        ),
        "version: 1\noption:\n  series:\n    - type: bar\n      RenderItem: 'x'\n      data: [1]\n",
        (
            "version: 1\noption:\n  title:\n    text: 'java\x00script:alert(1)'\n"
            "  series:\n    - type: bar\n      data: [1]\n"
        ),
        (
            "version: 1\noption:\n  title:\n    text: '<svg onload=alert(1)>'\n"
            "  series:\n    - type: bar\n      data: [1]\n"
        ),
    ]
    for yml in unsafe_payloads:
        with pytest.raises(EChartsFenceError):
            parse_echarts_fence(yml)

    # 3. 限制超限与 dataset 引用
    tight_limits = EChartsSecurityLimits(max_series=1)
    with pytest.raises(EChartsFenceError) as err_lim:
        assert_safe_echarts_json(
            {"series": [{"type": "bar", "data": [1]}, {"type": "line", "data": [2]}]},
            limits=tight_limits,
            require_series=True,
        )
    assert err_lim.value.error_code == "LIMIT_EXCEEDED"

    ds_option = assert_safe_echarts_json(
        {
            "dataset": {"source": [["产品", "销量"], ["A", 10], ["B", 20]]},
            "series": [{"type": "bar", "datasetIndex": 0}],
        },
        require_series=True,
    )
    assert ds_option["xAxis"] == {}
    assert ds_option["yAxis"] == {}


def test_hierarchy_graph_limits_allowed_themes_and_extra_series() -> None:
    # 1. 层级节点上限 max_hierarchy_nodes
    with pytest.raises(EChartsFenceError) as err_h:
        assert_safe_echarts_json(
            {
                "series": [
                    {
                        "type": "tree",
                        "data": [{"name": "root", "children": [{"name": "c1"}, {"name": "c2"}]}],
                    }
                ]
            },
            limits=EChartsSecurityLimits(max_hierarchy_nodes=2),
            require_series=True,
        )
    assert err_h.value.error_code == "LIMIT_EXCEEDED"

    # 2. 关系图节点与边上限 max_graph_nodes / max_graph_edges
    with pytest.raises(EChartsFenceError) as err_gn:
        assert_safe_echarts_json(
            {"series": [{"type": "graph", "data": [{"name": "A"}, {"name": "B"}, {"name": "C"}]}]},
            limits=EChartsSecurityLimits(max_graph_nodes=2),
            require_series=True,
        )
    assert err_gn.value.error_code == "LIMIT_EXCEEDED"

    with pytest.raises(EChartsFenceError) as err_ge:
        assert_safe_echarts_json(
            {
                "series": [
                    {
                        "type": "graph",
                        "data": [{"name": "A"}, {"name": "B"}],
                        "links": [{"source": "A", "target": "B"}, {"source": "B", "target": "A"}],
                    }
                ]
            },
            limits=EChartsSecurityLimits(max_graph_edges=1),
            require_series=True,
        )
    assert err_ge.value.error_code == "LIMIT_EXCEEDED"

    # 3. 自定义主题白名单 allowed_themes
    kit = EChartsToolkit(locale="en", allowed_themes=("document", "corp-brand"))
    spec = kit.parse_fence(
        "version: 1\ntheme: corp-brand\noption:\n  series:\n    - type: bar\n      data: [10, 20]\n"
    )
    assert spec["theme"] == "corp-brand"

    # 4. 极坐标、日历、K线与和弦图语义校验
    polar_opt = assert_safe_echarts_json(
        {
            "polar": {},
            "angleAxis": {"type": "category", "data": ["A", "B"]},
            "radiusAxis": {},
            "series": [{"type": "bar", "coordinateSystem": "polar", "data": [10, 20]}],
        },
        require_series=True,
    )
    assert polar_opt["polar"] == {}

    cal_opt = assert_safe_echarts_json(
        {
            "calendar": {"range": "2026"},
            "visualMap": {"min": 0, "max": 100},
            "series": [{"type": "heatmap", "coordinateSystem": "calendar", "data": [["2026-01-01", 80]]}],
        },
        require_series=True,
    )
    assert cal_opt["calendar"]["range"] == "2026"

    kline_opt = assert_safe_echarts_json(
        {"series": [{"type": "candlestick", "data": [[20, 34, 10, 38]]}]},
        require_series=True,
    )
    assert kline_opt["xAxis"] == {}

    chord_opt = assert_safe_echarts_json(
        {
            "series": [
                {
                    "type": "chord",
                    "nodes": [{"name": "N1"}, {"name": "N2"}],
                    "edges": [{"source": "N1", "target": "N2", "value": 12}],
                }
            ]
        },
        require_series=True,
    )
    assert chord_opt["series"][0]["type"] == "chord"
