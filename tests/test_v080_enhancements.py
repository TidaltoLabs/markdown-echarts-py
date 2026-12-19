"""markdown-echarts-py v0.8.0 增强单元测试：dataset/sankey/graph 全零与指纹、YYYYMM、policy 透传。"""

from __future__ import annotations

from tidaltolabs.markdown_echarts import (
    EChartsToolkit,
    TableChartPolicy,
    build_chart_from_table,
    compute_chart_fingerprint,
    is_all_zero_option,
)


def test_is_all_zero_option_covers_dataset_sankey_graph_and_wrapper() -> None:
    # 1. 空图默认 False，treat_empty_as_zero=True 返回 True
    assert is_all_zero_option({"series": [{"type": "bar", "data": []}]}) is False
    assert is_all_zero_option({"series": [{"type": "bar", "data": []}]}, treat_empty_as_zero=True) is True
    assert is_all_zero_option({"option": {"series": [{"type": "line", "data": [0, 0.0]}]}}) is True

    # 2. dataset.source 四形态：对象数组 / 二维表 / 列式对象 / 一维序列
    assert is_all_zero_option({"dataset": {"source": [{"name": "A", "v": 0}, {"name": "B", "v": 0}]}}) is True
    assert is_all_zero_option({"dataset": {"source": [{"name": "A", "v": 5}]}}) is False
    assert is_all_zero_option({"dataset": {"source": [["产品", "销量"], ["A", 0], ["B", 0]]}}) is True
    assert is_all_zero_option({"dataset": {"source": {"x": ["A", "B"], "y": [0, 0]}}}) is True
    assert is_all_zero_option({"dataset": {"source": [0, 0, 0]}}) is True

    # 3. sankey / graph links & edges
    assert is_all_zero_option(
        {
            "series": [
                {
                    "type": "sankey",
                    "nodes": [{"name": "A"}],
                    "links": [{"source": "A", "target": "B", "value": 0}],
                }
            ]
        }
    ) is True
    assert is_all_zero_option(
        {"series": [{"type": "graph", "edges": [{"source": "A", "target": "B", "value": 3}]}]}
    ) is False


def test_compute_chart_fingerprint_handles_dataset_multi_xaxis_and_sankey() -> None:
    fp_a = compute_chart_fingerprint(
        {
            "series": [
                {
                    "type": "sankey",
                    "nodes": [{"name": "B"}, {"name": "A"}],
                    "links": [{"source": "A", "target": "B", "value": 10}, {"source": "B", "target": "C", "value": 5}],
                }
            ]
        }
    )
    fp_b = compute_chart_fingerprint(
        {
            "series": [
                {
                    "type": "sankey",
                    "nodes": [{"name": "A"}, {"name": "B"}],
                    "links": [{"source": "B", "target": "C", "value": 5}, {"source": "A", "target": "B", "value": 10}],
                }
            ]
        }
    )
    assert fp_a == fp_b

    fp_ds1 = compute_chart_fingerprint({"dataset": {"source": [["x", "y"], ["A", 1]]}, "xAxis": [{"data": ["A"]}]})
    fp_ds2 = compute_chart_fingerprint({"dataset": {"source": [["x", "y"], ["A", 2]]}, "xAxis": [{"data": ["A"]}]})
    assert fp_ds1 != fp_ds2


def test_yyyymm_normalization_config_metric_exclusion_and_toolkit_policy() -> None:
    headers = ["账期", "阈值配置", "销量"]
    rows = [["202601", 100, 12], ["202602", 100, 20], ["202603", 100, 35]]
    policy = TableChartPolicy(extra_config_metric_tokens=("阈值",))
    res = build_chart_from_table(headers, rows, policy=policy)
    assert res is not None
    assert res["option"]["xAxis"]["data"] == ["2026-01", "2026-02", "2026-03"]
    assert res["chart_type"] == "line"
    assert [s["name"] for s in res["option"]["series"]] == ["销量"]

    tk = EChartsToolkit()
    tk_res = tk.build_chart_from_table(headers, rows, policy=policy)
    assert tk_res is not None
    assert [s["name"] for s in tk_res["option"]["series"]] == ["销量"]


def test_yyyymm_regression_strip_and_numeric_time_header_preserved() -> None:
    # 回归验证：「年度销售额」「处理时间(秒)」等纯数值指标列不得因表头命中时间词被误吞入 label_cols
    headers = ["账期", "年度销售额", "处理时间(秒)"]
    rows = [[" 202601 ", 120, 3.2], [" 202602 ", 180, 2.8], [" 202603 ", 210, 2.5]]
    res = build_chart_from_table(headers, rows, policy=TableChartPolicy())
    assert res is not None
    assert res["option"]["xAxis"]["data"] == ["2026-01", "2026-02", "2026-03"]
    assert [s["name"] for s in res["option"]["series"]] == ["年度销售额", "处理时间(秒)"]

    # 无 policy 时保持旧行为：不把 6 位纯数字列当作 YYYYMM 时间轴强行识别或改写
    no_policy_res = build_chart_from_table(["编号", "销量"], [["202601", 10], ["202602", 20]])
    assert no_policy_res is None


def test_is_all_zero_option_v081_mixed_year_headers_and_empty_guards() -> None:
    # 混合年份表头（文本标签 + 4 位整数年份）全零应识别为 True，非零应为 False
    assert is_all_zero_option({"dataset": {"source": [["分类", 2025, 2026], ["一厂", 0, 0], ["二厂", 0, 0]]}}) is True
    assert is_all_zero_option({"dataset": {"source": [["分类", 2025, 2026], ["一厂", 0, 3]]}}) is False

    # 显式 sourceHeader 控制（True / False / 整数 2）
    assert is_all_zero_option({"dataset": {"sourceHeader": True, "source": [["a", 1], ["b", 0]]}}) is True
    assert is_all_zero_option({"dataset": {"sourceHeader": False, "source": [["a", 2025], ["b", 0]]}}) is False
    assert is_all_zero_option({"dataset": {"sourceHeader": 2, "source": [["h1", 1], ["h2", 2], ["b", 0]]}}) is True

    # 防误杀：首行含非年份真实度量值（非表头），不得跳过首行错判全零
    assert is_all_zero_option({"dataset": {"source": [["一厂", 5, 0], ["二厂", 0, 0]]}}) is False

    # 单对象 series 与显式 dimensions
    assert is_all_zero_option({"series": {"type": "bar", "data": [0, 0]}}) is True
    assert is_all_zero_option({"series": {"type": "bar", "data": [0, 2]}}) is False
    assert (
        is_all_zero_option({"dataset": {"dimensions": ["name", "val"], "source": [["一厂", 2025], ["二厂", 0]]}})
        is False
    )

    # 无任何数据容器的空对象/仅标题对象/data=None 即使 treat_empty_as_zero=True 也不应误判
    assert is_all_zero_option({}, treat_empty_as_zero=True) is False
    assert is_all_zero_option({"title": {"text": "无数据配置"}}, treat_empty_as_zero=True) is False
    assert is_all_zero_option({"series": [{"type": "bar", "data": None}]}, treat_empty_as_zero=True) is False
    assert is_all_zero_option({"dataset": {}}, treat_empty_as_zero=True) is False
    assert is_all_zero_option({"series": []}, treat_empty_as_zero=True) is False
    # 防误杀：非递增年份或单数字不应视为表头；首格 None + 递增年份应视为表头
    assert is_all_zero_option({"dataset": {"source": [["北京仓", 2000, 1950], ["上海仓", 0, 0]]}}) is False
    assert is_all_zero_option({"dataset": {"source": [["产品", 2025], ["A", 0]]}}) is False
    assert is_all_zero_option({"dataset": {"source": [[None, 2025, 2026], ["一厂", 0, 0]]}}) is True
    assert is_all_zero_option({"dataset": {"sourceHeader": -1, "source": [["a", 2025], ["b", 0]]}}) is False
    # 单对象 series 与数组 series 指纹一致
    assert compute_chart_fingerprint({"series": {"type": "bar", "data": [1, 2]}}) == compute_chart_fingerprint(
        {"series": [{"type": "bar", "data": [1, 2]}]}
    )
    # 存在显式空数据容器时仍按 treat_empty_as_zero 返回
    assert is_all_zero_option({"dataset": {"source": [["分类", "销量"]]}}, treat_empty_as_zero=True) is True
    assert is_all_zero_option({"items": []}, treat_empty_as_zero=True) is True
