"""ECharts 语义化构造器、10 类高级图表、视觉字段剥离与二维表推图单元测试。"""

from __future__ import annotations

from typing import Any

import pytest

from tidaltolabs.markdown_echarts import (
    ADVANCED_CHART_TYPES,
    EChartsFenceError,
    TableChartPolicy,
    build_advanced_chart_from_tool_args,
    build_chart_from_table,
    build_chart_from_tool_args,
    compute_chart_fingerprint,
    extract_and_validate_echarts_fences,
    get_advanced_chart_fix_hint,
    is_all_zero_option,
)


def test_infers_echarts_fence_from_table_and_stat_card() -> None:
    chart = build_chart_from_table(
        headers=["日期", "活跃用户", "收入"],
        rows=[["2026-11-28", "120", "1500.5"], ["2026-11-29", "140", "1780.0"]],
        title="近两日趋势",
    )
    assert chart is not None
    assert chart["version"] == 1
    assert chart["chart_type"] == "line"
    assert "```echarts" in chart["yaml_fence"]
    reparsed = extract_and_validate_echarts_fences(chart["yaml_fence"])
    assert len(reparsed) == 1
    assert reparsed[0]["option"]["series"][0]["data"] == [120, 140]

    stat_chart = build_chart_from_table(headers=["人数"], rows=[["42"]], title="在册总数")
    assert stat_chart is not None
    assert stat_chart["chart_type"] == "stat"
    assert stat_chart["option"]["value"] == 42


def test_build_chart_from_tool_args_validates_and_builds_all_types() -> None:
    line_spec = build_chart_from_tool_args(
        {
            "chart_type": "line",
            "title": "2022–2025 年趋势",
            "x_axis_name": "年份",
            "y_axis_name": "数量",
            "y_min": 60,
            "y_max": 150,
            "categories": ["2022", "2023", "2024", "2025"],
            "series": [
                {
                    "name": "指标A",
                    "values": [133, 132, 129, 140],
                    "mark_lines": [{"value": 140, "label": "参考上限 140"}],
                },
                {"name": "指标B", "values": [88, 74, 78, 86]},
            ],
            "height": 380,
        }
    )
    assert line_spec["version"] == 1
    assert line_spec["chart_type"] == "line"
    assert line_spec["height"] == "380px"
    assert line_spec["option"]["series"][0]["markLine"]["data"][0]["yAxis"] == 140
    assert "grid" not in line_spec["option"]
    assert "tooltip" not in line_spec["option"]
    assert line_spec["option"]["legend"] == {"data": ["指标A", "指标B"]}

    single_bar_spec = build_chart_from_tool_args(
        {
            "chart_type": "bar",
            "title": "人数分布",
            "categories": ["一组", "二组"],
            "series": [{"name": "人数", "values": [10, 20]}],
        }
    )
    assert "legend" not in single_bar_spec["option"]

    pie_spec = build_chart_from_tool_args(
        {
            "chart_type": "pie",
            "title": "消费占比",
            "categories": ["早餐", "午餐", "晚餐"],
            "series": [{"name": "餐次", "values": [30, 50, 20]}],
        }
    )
    assert pie_spec["option"]["series"][0]["data"][1]["name"] == "午餐"

    stat_spec = build_chart_from_tool_args(
        {
            "chart_type": "stat",
            "title": "当前总人数",
            "stat_value": 1650,
            "stat_unit": "人",
        }
    )
    assert stat_spec["chart_type"] == "stat"
    assert stat_spec["option"]["value"] == 1650

    with pytest.raises(EChartsFenceError) as err_ctx:
        build_chart_from_tool_args(
            {
                "chart_type": "bar",
                "title": "人数分布",
                "categories": ["一组", "二组"],
                "series": [{"name": "人数", "values": [10]}],
            }
        )
    assert err_ctx.value.error_code == "CHART_SCHEMA_INVALID"
    assert err_ctx.value.fix_hint is not None


def test_build_advanced_chart_supports_all_10_types_and_visual_cleanup() -> None:
    samples = [
        {
            "chart_type": "combo",
            "title": "人次与人均费用对比",
            "option": {
                "xAxis": {"type": "category", "data": ["一厂", "二厂"]},
                "yAxis": [{"type": "value", "name": "人次"}, {"type": "value", "name": "元"}],
                "series": [
                    {"name": "人次", "type": "bar", "data": [5800, 4500], "yAxisIndex": 0},
                    {"name": "费用", "type": "line", "data": [1824, 1950], "yAxisIndex": 1},
                ],
            },
        },
        {
            "chart_type": "radar",
            "title": "多维能力画像",
            "option": {
                "radar": {
                    "indicator": [
                        {"name": "A", "max": 100},
                        {"name": "B", "max": 100},
                        {"name": "C", "max": 100},
                    ]
                },
                "series": [{"type": "radar", "data": [{"name": "样本1", "value": [85, 90, 78]}]}],
            },
        },
        {
            "chart_type": "heatmap",
            "title": "周时段热力矩阵",
            "option": {
                "xAxis": {"type": "category", "data": ["周一", "周二"]},
                "yAxis": {"type": "category", "data": ["上午", "下午"]},
                "visualMap": {"min": 0, "max": 20},
                "series": [{"type": "heatmap", "data": [[0, 0, 5], [1, 1, 18]]}],
            },
        },
        {
            "chart_type": "scatter",
            "title": "双指标散点分布",
            "option": {
                "xAxis": {"type": "value"},
                "yAxis": {"type": "value"},
                "series": [{"type": "scatter", "data": [[22.4, 118], [27.8, 142]]}],
            },
        },
        {
            "chart_type": "boxplot",
            "title": "分组箱线分布",
            "option": {
                "xAxis": {"type": "category", "data": ["一组", "二组"]},
                "yAxis": {"type": "value"},
                "series": [{"type": "boxplot", "data": [[62, 72, 78, 84, 96], [64, 74, 80, 88, 102]]}],
            },
        },
        {
            "chart_type": "funnel",
            "title": "流程转化漏斗",
            "option": {
                "series": [
                    {
                        "type": "funnel",
                        "data": [{"name": "访问", "value": 1000}, {"name": "转化", "value": 850}],
                    }
                ],
            },
        },
        {
            "chart_type": "gauge",
            "title": "整体达标率",
            "option": {"series": [{"type": "gauge", "data": [{"name": "达标率", "value": 92.5}]}]},
        },
        {
            "chart_type": "sankey",
            "title": "分层流向图",
            "option": {
                "series": [
                    {
                        "type": "sankey",
                        "data": [{"name": "源"}, {"name": "中"}, {"name": "汇"}],
                        "links": [
                            {"source": "源", "target": "中", "value": 120},
                            {"source": "中", "target": "汇", "value": 95},
                        ],
                    }
                ],
            },
        },
        {
            "chart_type": "treemap",
            "title": "层级占比树图",
            "option": {
                "series": [
                    {
                        "type": "treemap",
                        "data": [{"name": "总计", "children": [{"name": "分部", "value": 5800}]}],
                    }
                ],
            },
        },
        {
            "chart_type": "sunburst",
            "title": "层级旭日分布",
            "option": {
                "series": [
                    {
                        "type": "sunburst",
                        "data": [{"name": "大类", "children": [{"name": "子类", "value": 320}]}],
                    }
                ],
            },
        },
    ]
    assert len(samples) == len(ADVANCED_CHART_TYPES)
    for sample in samples:
        spec = build_advanced_chart_from_tool_args(sample)
        assert spec["version"] == 1
        assert spec["chart_type"] == sample["chart_type"]
        assert spec["height"] == "400px"
        assert "```echarts" in spec["yaml_fence"]

    cleaned_combo = build_advanced_chart_from_tool_args(
        {
            "chart_type": "combo",
            "title": "人次与费用对比",
            "option": {
                "backgroundColor": "#ffffff",
                "textStyle": {"color": "#333333", "fontSize": 12},
                "title": {"text": "人次与费用对比", "textStyle": {"color": "#111111"}},
                "legend": {"top": 6, "data": ["人次", "费用"]},
                "xAxis": {"type": "category", "data": ["一厂", "二厂"]},
                "yAxis": [{"type": "value"}, {"type": "value"}],
                "series": [
                    {"name": "人次", "type": "bar", "data": [500, 400]},
                    {"name": "费用", "type": "line", "data": [1800, 2000]},
                ],
            },
        }
    )
    c_opt = cleaned_combo["option"]
    assert "backgroundColor" not in c_opt
    assert "color" not in c_opt.get("textStyle", {})
    assert "textStyle" not in c_opt["title"]
    assert "top" not in c_opt["legend"]
    assert c_opt["series"][0]["yAxisIndex"] == 0
    assert c_opt["series"][1]["yAxisIndex"] == 1


def test_build_advanced_chart_rejections_and_fix_hints() -> None:
    bad_cases = [
        {
            "chart_type": "radar",
            "title": "雷达图",
            "option": {"series": [{"type": "radar", "data": [{"value": [1, 2]}]}]},
        },
        {
            "chart_type": "heatmap",
            "title": "热力图",
            "option": {"series": [{"type": "heatmap", "data": [[0, 1]]}]},
        },
        {
            "chart_type": "boxplot",
            "title": "箱线图",
            "option": {"series": [{"type": "boxplot", "data": [[10, 20, 30]]}]},
        },
        {
            "chart_type": "sankey",
            "title": "桑基图",
            "option": {
                "series": [
                    {
                        "type": "sankey",
                        "data": [{"name": "A"}],
                        "links": [{"source": "A", "target": "X", "value": 1}],
                    }
                ]
            },
        },
        {
            "chart_type": "treemap",
            "title": "树图",
            "option": {"series": [{"type": "treemap", "data": [{"name": "A"}]}]},
        },
        {
            "chart_type": "combo",
            "title": "组合图",
            "option": {"series": [{"type": "bar", "data": [1, 2]}]},
        },
        {
            "chart_type": "funnel",
            "title": "漏斗图",
            "option": {"series": [{"type": "pie", "data": [{"name": "A", "value": 10}]}]},
        },
        {
            "chart_type": "gauge",
            "title": "<script>alert(1)</script>",
            "option": {"series": [{"type": "gauge", "data": [{"value": 80}]}]},
        },
    ]
    for bad in bad_cases:
        with pytest.raises(EChartsFenceError) as exc:
            build_advanced_chart_from_tool_args(bad)
        assert exc.value.fix_hint is not None

    assert "radar.indicator" in get_advanced_chart_fix_hint("radar")
    assert "chart_type" in get_advanced_chart_fix_hint("unknown")


def test_builder_edge_cases_table_pie_and_legend_cleanup() -> None:
    # 1. table -> pie / chart_spec 直接透传 / 超大表与纯文本表返回 None
    pie_from_tbl = build_chart_from_table(
        headers=["部门", "预算"],
        rows=[["研发", "1200"], ["产品", "800"]],
        chart_spec={"chart_type": "pie", "title": "预算占比"},
    )
    assert pie_from_tbl is not None
    assert pie_from_tbl["chart_type"] == "pie"

    stat_from_spec = build_chart_from_table(
        headers=[],
        rows=[],
        chart_spec={"chart_type": "stat", "title": "总指标", "option": {"metricName": "总指标", "value": 99}},
    )
    assert stat_from_spec is not None
    assert stat_from_spec["chart_type"] == "stat"

    opt_from_spec = build_chart_from_table(
        headers=[],
        rows=[],
        chart_spec={"title": "透传图", "option": {"series": [{"type": "bar", "data": [1, 2]}]}},
    )
    assert opt_from_spec is not None
    assert "```echarts" in opt_from_spec["yaml_fence"]

    assert build_chart_from_table(headers=["姓名"], rows=[["张三"], ["李四"]]) is None
    assert build_chart_from_table(headers=["部门", "人数"], rows=[[f"D{i}", i] for i in range(61)]) is None

    # 2. stat 从 series[0].values 提取与 pie 无 categories 使用 name/value 列表
    stat_from_series = build_chart_from_tool_args(
        {
            "chart_type": "stat",
            "title": "核心指标",
            "stat_unit": "次",
            "series": [{"name": "今日访问", "values": [320]}],
        }
    )
    assert stat_from_series["option"]["value"] == 320

    pie_nv = build_chart_from_tool_args(
        {
            "chart_type": "pie",
            "title": "占比",
            "series": [{"name": "渠道", "values": [{"name": "A", "value": 30}, {"name": "B", "value": 70}]}],
        }
    )
    assert pie_nv["option"]["series"][0]["data"][0]["value"] == 30

    # 3. 基础图表各类校验失败
    invalid_basic: list[dict[str, Any]] = [
        {"chart_type": "unknown", "title": "x"},
        {"chart_type": "bar", "title": ""},
        {"chart_type": "stat", "title": "缺值"},
        {
            "chart_type": "bar",
            "title": "越界高",
            "height": 100,
            "categories": ["A"],
            "series": [{"name": "S", "values": [1]}],
        },
        {"chart_type": "bar", "title": "缺类目", "series": [{"name": "S", "values": [1]}]},
        {
            "chart_type": "bar",
            "title": "类目超限",
            "categories": [str(i) for i in range(81)],
            "series": [{"name": "S", "values": list(range(81))}],
        },
        {
            "chart_type": "pie",
            "title": "长度错",
            "categories": ["A", "B"],
            "series": [{"name": "S", "values": [1]}],
        },
    ]
    for bad in invalid_basic:
        with pytest.raises(EChartsFenceError):
            build_chart_from_tool_args(bad)

    # 4. legend.top 字符串 ("top" / "5%" / "20px") 剥离
    for top_val in ("top", "5%", "20px"):
        cleaned = build_advanced_chart_from_tool_args(
            {
                "chart_type": "gauge",
                "title": "达标率",
                "option": {
                    "title": {"text": "达标率"},
                    "legend": {"top": top_val},
                    "series": [{"type": "gauge", "data": [{"name": "A", "value": 90}]}],
                },
            }
        )
        assert "top" not in cleaned["option"]["legend"]


def test_percent_stack_mode_normalizes_to_exact_100_percent_and_validates_negatives() -> None:
    """验证 stack_mode='percent' 采用最大余数法精确归一化至 100.0%，并拦截饼图及百分比堆叠负值。"""
    pct_spec = build_chart_from_tool_args(
        {
            "chart_type": "bar",
            "title": "各采油厂年龄结构占比",
            "stack_mode": "percent",
            "categories": ["第一采油厂", "第二采油厂", "第三采油厂"],
            "series": [
                {"name": "35岁以下", "values": [1, 300, 0]},
                {"name": "35-50岁", "values": [1, 500, 0]},
                {"name": "50岁以上", "values": [1, 200, 0]},
            ],
        }
    )
    series = pct_spec["option"]["series"]
    assert all(s["stack"] == "total" for s in series)
    # 1:1:1 均分在最大余数法下总和严格等于 100.00%
    col0_sum = round(sum(s["data"][0] for s in series), 2)
    col1_sum = round(sum(s["data"][1] for s in series), 2)
    col2_sum = round(sum(s["data"][2] for s in series), 2)
    assert col0_sum == 100.0
    assert col1_sum == 100.0
    assert col2_sum == 0.0
    assert pct_spec["option"]["yAxis"]["min"] == 0
    assert pct_spec["option"]["yAxis"]["max"] == 100
    assert pct_spec["option"]["yAxis"]["axisLabel"] == {"formatter": "{value}%"}

    # 饼图负值必须拦截并给出 fix_hint
    with pytest.raises(EChartsFenceError) as pie_err:
        build_chart_from_tool_args(
            {
                "chart_type": "pie",
                "title": "异常饼图",
                "categories": ["A", "B"],
                "series": [{"name": "值", "values": [-10, 50]}],
            }
        )
    assert pie_err.value.error_code == "CHART_SCHEMA_INVALID"
    assert pie_err.value.fix_hint is not None

    # 百分比堆叠柱状图负值必须拦截
    with pytest.raises(EChartsFenceError):
        build_chart_from_tool_args(
            {
                "chart_type": "bar",
                "title": "负值百分比",
                "stack_mode": "percent",
                "categories": ["A", "B"],
                "series": [{"name": "正常", "values": [-5, 20]}, {"name": "异常", "values": [10, 30]}],
            }
        )

    # build_chart_from_table 对纯二维表末行通用「合计」直推饼图做脚注过滤
    tbl_pie = build_chart_from_table(
        headers=["分厂", "人数"],
        rows=[["一厂", 100], ["二厂", 200], ["合计", 300]],
        chart_spec={"chart_type": "pie", "title": "分厂占比"},
    )
    assert tbl_pie is not None
    assert [d["name"] for d in tbl_pie["option"]["series"][0]["data"]] == ["一厂", "二厂"]


def test_table_chart_policy_quality_gates_and_dual_axis() -> None:
    """验证 TableChartPolicy 全 0 裁剪、纯数字年份轴、UUID/高重复拦截、自动双 Y 轴与指纹去重。"""
    policy = TableChartPolicy(
        extra_config_metric_tokens=("排序号",),
        extra_readable_dim_tokens=("部门名称",),
    )

    # 1. 全 0 列裁剪 & 纯 0 整表拦截
    pruned = build_chart_from_table(
        headers=["日期", "异常数", "有效人数", "排序号"],
        rows=[
            ["2026-01", "0", "120", "1"],
            ["2026-02", "0", "150", "2"],
        ],
        policy=policy,
    )
    assert pruned is not None
    assert [s["name"] for s in pruned["option"]["series"]] == ["有效人数"]

    all_zero = build_chart_from_table(
        headers=["日期", "异常数"],
        rows=[["2026-01", "0"], ["2026-02", "0.0"]],
        policy=policy,
    )
    assert all_zero is None

    # 2. 纯数字年份识别为时间 X 轴而非数值 Y 轴
    year_trend = build_chart_from_table(
        headers=["年份", "产量"],
        rows=[["2023", "100"], ["2024", "130"], ["2025", "160"]],
        policy=policy,
    )
    assert year_trend is not None
    assert year_trend["chart_type"] == "line"
    assert year_trend["option"]["xAxis"]["data"] == ["2023", "2024", "2025"]
    assert [s["name"] for s in year_trend["option"]["series"]] == ["产量"]

    # 3. UUID / 哈希编码 X 轴拦截 & 自动切换后续可读维度
    uuid_only = build_chart_from_table(
        headers=["记录编码", "人数"],
        rows=[
            ["550e8400-e29b-41d4-a716-446655440000", "10"],
            ["550e8400-e29b-41d4-a716-446655440001", "20"],
        ],
        policy=policy,
    )
    assert uuid_only is None

    fallback_dim = build_chart_from_table(
        headers=["编码", "部门名称", "人数"],
        rows=[
            ["DEPT_00012A", "研发一部", "45"],
            ["DEPT_00012B", "研发二部", "60"],
        ],
        policy=policy,
    )
    assert fallback_dim is not None
    assert fallback_dim["option"]["xAxis"]["data"] == ["研发一部", "研发二部"]

    # 4. 高重复明细表拦截
    dup_detail = build_chart_from_table(
        headers=["车间", "得分"],
        rows=[
            ["一车间", "90"],
            ["一车间", "91"],
            ["一车间", "92"],
            ["二车间", "88"],
        ],
        policy=policy,
    )
    assert dup_detail is None

    # 5. 比率列自动拆分右 Y 轴（combo）
    ratio_combo = build_chart_from_table(
        headers=["部门名称", "到课人次", "完成率"],
        rows=[
            ["甲组", "1200", "92.5%"],
            ["乙组", "980", "88.0%"],
        ],
        policy=policy,
    )
    assert ratio_combo is not None
    assert ratio_combo["chart_type"] == "combo"
    assert isinstance(ratio_combo["option"]["yAxis"], list)
    assert len(ratio_combo["option"]["yAxis"]) == 2
    assert ratio_combo["option"]["series"][0]["yAxisIndex"] == 0
    assert ratio_combo["option"]["series"][1]["yAxisIndex"] == 1
    assert ratio_combo["option"]["series"][1]["type"] == "line"
    assert len(extract_and_validate_echarts_fences(ratio_combo["yaml_fence"])) == 1

    # 5b. 回归验证："成功率" 含 "功率" 仍识别为比率；"market_share" 含 "sha" 仍保留为数值指标
    edge_combo = build_chart_from_table(
        headers=["部门名称", "任务数", "成功率", "market_share"],
        rows=[
            ["甲组", "500", "92.5%", "35.0"],
            ["乙组", "420", "88.0%", "28.5"],
        ],
        policy=policy,
    )
    assert edge_combo is not None
    assert edge_combo["chart_type"] == "combo"
    right_names = [
        s["name"] for s in edge_combo["option"]["series"] if s.get("yAxisIndex") == 1
    ]
    assert "成功率" in right_names
    assert "market_share" in right_names

    # 5c. 回归验证：显式 chart_type="combo" 未触发双轴拆分时应安全回退，不标错单轴图类型
    fallback_ctype = build_chart_from_table(
        headers=["部门名称", "任务数"],
        rows=[["甲组", "500"], ["乙组", "420"]],
        chart_spec={"chart_type": "combo", "title": "回退校验"},
        policy=policy,
    )
    assert fallback_ctype is not None
    assert fallback_ctype["chart_type"] == "bar"

    # 5d. policy=None 100% 向后兼容：全 0、年份纯数字与高重复明细保持旧默认路径
    legacy_zero = build_chart_from_table(
        headers=["年份", "异常数"],
        rows=[["2023", "0"], ["2024", "0"]],
    )
    assert legacy_zero is None  # 无剩余 label 列按旧规则返回 None

    # 6. >= 20x 跨量级自动拆左右轴
    mag_combo = build_chart_from_table(
        headers=["部门名称", "营收金额", "人均产出"],
        rows=[
            ["甲组", "50000", "120"],
            ["乙组", "42000", "110"],
        ],
        policy=policy,
    )
    assert mag_combo is not None
    assert mag_combo["chart_type"] == "combo"
    assert mag_combo["option"]["series"][0]["yAxisIndex"] == 0
    assert mag_combo["option"]["series"][1]["yAxisIndex"] == 1
    assert len(extract_and_validate_echarts_fences(mag_combo["yaml_fence"])) == 1

    # 7. is_all_zero_option & compute_chart_fingerprint（覆盖散点、pie、层级 children 与 stat.items）
    assert is_all_zero_option({"series": [{"type": "bar", "data": [0, 0.0, None]}]}) is True
    assert is_all_zero_option({"series": [{"type": "bar", "data": [0, 1]}]}) is False
    assert is_all_zero_option({"series": [{"type": "scatter", "data": [[20, 0]]}]}) is False
    assert is_all_zero_option({"series": [{"type": "pie", "data": [{"name": "A", "value": 0}]}]}) is True
    assert is_all_zero_option(
        {"series": [{"type": "treemap", "data": [{"name": "P", "value": 0, "children": [{"value": 5}]}]}]}
    ) is False
    assert is_all_zero_option({"value": 0}) is True
    assert is_all_zero_option({"value": 0, "items": [{"label": "明细", "value": 3}]}) is False
    fp1 = compute_chart_fingerprint(
        {
            "xAxis": {"type": "category", "data": ["A", "B"]},
            "series": [{"name": "S", "type": "bar", "data": [10, 20]}],
            "title": {"text": "标题1"},
        }
    )
    fp2 = compute_chart_fingerprint(
        {
            "title": {"text": "标题2"},
            "series": [{"data": [10, 20], "type": "bar", "name": "S"}],
            "xAxis": {"data": ["A", "B"], "type": "category"},
        }
    )
    assert fp1 == fp2
    fp_stat1 = compute_chart_fingerprint({"metricName": "总量", "value": 10, "items": [{"label": "A", "value": 10}]})
    fp_stat2 = compute_chart_fingerprint({"metricName": "总量", "value": 10, "items": [{"label": "B", "value": 10}]})
    assert fp_stat1 != fp_stat2


def test_table_chart_policy_x_axis_scoring_and_domain_tokens() -> None:
    """验证 X 轴确定性打分选优、时间轴免重复率拦截、非比率频率词与短编码正则扩展。"""
    policy = TableChartPolicy(
        extra_readable_dim_tokens=("部门",),
        extra_non_ratio_tokens=("转化功率",),
        extra_id_value_patterns=(r"^[A-Z]\d{2}[A-Z]\d$",),
    )

    # 1. [备注, 统计日期, 人数] 优先选 统计日期 作为时间 X 轴且生成折线图
    date_over_comment = build_chart_from_table(
        headers=["备注", "统计日期", "人数"],
        rows=[
            ["普通记录", "2026-01-01", "100"],
            ["复核记录", "2026-01-02", "140"],
            ["普通记录", "2026-01-03", "180"],
        ],
        policy=policy,
    )
    assert date_over_comment is not None
    assert date_over_comment["chart_type"] == "line"
    assert date_over_comment["option"]["xAxis"]["data"] == ["2026-01-01", "2026-01-02", "2026-01-03"]

    # 2. [备注, 部门名称, 人数] 优先选 部门名称
    dim_over_comment = build_chart_from_table(
        headers=["备注", "部门名称", "人数"],
        rows=[
            ["备注A", "研发中心", "80"],
            ["备注B", "运维中心", "65"],
        ],
        policy=policy,
    )
    assert dim_over_comment is not None
    assert dim_over_comment["option"]["xAxis"]["data"] == ["研发中心", "运维中心"]

    # 3. [部门, 心率, 检出率] 与自定义 extra_non_ratio_tokens：心率/转化功率留左轴，仅检出率走右轴
    hr_combo = build_chart_from_table(
        headers=["部门", "心率", "转化功率", "检出率"],
        rows=[
            ["一组", "72", "68", "12.5%"],
            ["二组", "76", "71", "18.0%"],
        ],
        policy=policy,
    )
    assert hr_combo is not None
    assert hr_combo["chart_type"] == "combo"
    right_names = [s["name"] for s in hr_combo["option"]["series"] if s.get("yAxisIndex") == 1]
    left_names = [s["name"] for s in hr_combo["option"]["series"] if s.get("yAxisIndex") == 0]
    assert right_names == ["检出率"]
    assert left_names == ["心率", "转化功率"]

    # 4. 时间列含重复日期（重复率 > 0.35）仍保留为时间 X 轴，不被 max_category_dup_ratio 误拦
    dup_time_chart = build_chart_from_table(
        headers=["统计日期", "工单数"],
        rows=[
            ["2026-01-01", "10"],
            ["2026-01-01", "15"],
            ["2026-01-01", "20"],
            ["2026-01-02", "25"],
        ],
        policy=policy,
    )
    assert dup_time_chart is not None
    assert dup_time_chart["chart_type"] == "line"

    # 5. 短业务编码（如 A01B2）经 extra_id_value_patterns 拦截
    short_code_blocked = build_chart_from_table(
        headers=["分组", "数值"],
        rows=[
            ["A01B2", "10"],
            ["C03D4", "20"],
        ],
        policy=policy,
    )
    assert short_code_blocked is None

    # 6. 第 2 梯队（非备注含中文文本 > 备注列）、同分稳定取最左侧、中文年月值识别与无效正则容错
    cjk_over_comment = build_chart_from_table(
        headers=["备注", "产品名称", "销量"],
        rows=[["注1", "网关设备", "50"], ["注2", "采集终端", "80"]],
        policy=TableChartPolicy(),
    )
    assert cjk_over_comment is not None
    assert cjk_over_comment["option"]["xAxis"]["data"] == ["网关设备", "采集终端"]

    tie_stable = build_chart_from_table(
        headers=["大区", "品类", "数值"],
        rows=[["华东", "电脑", "10"], ["华南", "手机", "20"]],
        policy=TableChartPolicy(),
    )
    assert tie_stable is not None
    assert tie_stable["option"]["xAxis"]["data"] == ["华东", "华南"]

    cn_ym = build_chart_from_table(
        headers=["统计周期", "脉率", "呼吸率", "代谢率", "达标率"],
        rows=[["2026年1月", "70", "16", "1500", "90%"], ["2026年2月", "72", "17", "1520", "95%"]],
        policy=TableChartPolicy(
            extra_numeric_time_headers=("届次",),
            extra_non_ratio_tokens=("   ", "PowerRate"),
            extra_id_value_patterns=("", "   ", "[unclosed"),
        ),
    )
    assert cn_ym is not None
    assert cn_ym["chart_type"] == "combo"
    assert [s["name"] for s in cn_ym["option"]["series"] if s.get("yAxisIndex") == 1] == ["达标率"]

    numeric_time_line = build_chart_from_table(
        headers=["届次", "人数"],
        rows=[["2022", "10"], ["2023", "20"]],
        policy=TableChartPolicy(extra_numeric_time_headers=("届次",)),
    )
    assert numeric_time_line is not None and numeric_time_line["chart_type"] == "line"

    case_insensitive_non_ratio = build_chart_from_table(
        headers=["部门", "Avg_PowerRate", "达标率"],
        rows=[["研发", "80", "90%"], ["运维", "85", "92%"]],
        policy=TableChartPolicy(extra_non_ratio_tokens=("powerrate",)),
    )
    assert case_insensitive_non_ratio is not None
    assert [s["name"] for s in case_insensitive_non_ratio["option"]["series"] if s.get("yAxisIndex") == 1] == ["达标率"]


def test_dual_y_axis_series_cap_chart_type_and_pie_fingerprint() -> None:
    """验证双轴每侧系列数裁剪（legend/series/yAxis 一致）、dual_y_axis_chart_type 与饼图乱序同指纹。"""
    headers = ["部门", "产值", "利润", "成本", "增长率", "达标率"]
    rows = [
        ["研发", "1000", "300", "700", "15%", "92%"],
        ["销售", "2000", "600", "1400", "22%", "96%"],
    ]
    capped = build_chart_from_table(
        headers=headers,
        rows=rows,
        policy=TableChartPolicy(
            max_series=5,
            dual_y_axis_max_series_per_side=1,
            dual_y_axis_chart_type="bar",
        ),
    )
    assert capped is not None
    assert capped["chart_type"] == "bar"
    opt = capped["option"]
    assert opt["legend"]["data"] == ["产值", "增长率"]
    assert [s["name"] for s in opt["series"]] == ["产值", "增长率"]
    assert opt["yAxis"][0]["name"] == "产值"
    assert opt["yAxis"][1]["name"] == "增长率"

    # 饼图乱序归一化生成一致指纹
    pie_a = {
        "series": [{"name": "占比", "type": "pie", "data": [{"name": "甲", "value": 30}, {"name": "乙", "value": 70}]}]
    }
    pie_b = {
        "series": [{"name": "占比", "type": "pie", "data": [{"name": "乙", "value": 70}, {"name": "甲", "value": 30}]}]
    }
    pie_c = {
        "series": [{"name": "占比", "type": "pie", "data": [{"name": "乙", "value": 60}, {"name": "甲", "value": 40}]}]
    }
    assert compute_chart_fingerprint(pie_a) == compute_chart_fingerprint(pie_b)
    assert compute_chart_fingerprint(pie_a) != compute_chart_fingerprint(pie_c)
    assert compute_chart_fingerprint({"series": [{"type": "pie", "data": [10, 20]}]}) == compute_chart_fingerprint(
        {"series": [{"type": "pie", "data": [20, 10]}]}
    )


def test_is_all_zero_option_scans_graph_nodes_alias() -> None:
    """校验 is_all_zero_option 支持扫描 graph/sankey 系列的 nodes 别名键。"""
    from tidaltolabs.markdown_echarts import is_all_zero_option

    assert is_all_zero_option({"series": [{"type": "graph", "nodes": [{"name": "A", "value": 0}]}]}) is True
    assert is_all_zero_option({"series": [{"type": "graph", "nodes": [{"name": "A", "value": 12}]}]}) is False
    assert (
        is_all_zero_option(
            {"series": [{"type": "sankey", "nodes": []}]},
            treat_empty_as_zero=True,
        )
        is True
    )
    assert is_all_zero_option({"series": [{"type": "sankey", "nodes": []}]}) is False
