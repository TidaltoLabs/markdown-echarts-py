"""ECharts 图表工具包多语言（i18n）词条与语言注册表。

默认内置简体中文（``zh``）与英文（``en``）两套完整文案，支持初始化指定语言、
全局默认语言切换，以及通过 ``register_locale`` 注册自定义语种或覆写词条。
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

_DEFAULT_LOCALE = "zh"
_FALLBACK_LOCALE = "en"

_ZH_MESSAGES: dict[str, str] = {
    # 默认标题与通用名词
    "default.chart_title": "图表",
    "default.visualization_title": "数据可视化",
    "default.series_name": "指标{index}",
    # 严格 YAML 加载器错误
    "err.yaml_alias": "ECharts YAML 不允许使用别名",
    "err.yaml_anchor": "ECharts YAML 不允许使用锚点",
    "err.yaml_tag": "ECharts YAML 不允许使用显式标签：{tag}",
    "err.yaml_duplicate_key": "ECharts YAML 存在重复键：{key}",
    "err.yaml_syntax": "ECharts YAML 语法错误：{exc}",
    "err.source_too_large": "ECharts YAML 不能超过 {max_bytes} 字节",
    # 安全与结构递归限制
    "err.limit_nodes": "ECharts option 节点数量不能超过 {max_nodes}",
    "err.limit_depth": "ECharts option 嵌套深度不能超过 {max_depth}",
    "err.limit_string": "ECharts option 字符串长度超限",
    "err.limit_array": "ECharts option 数组长度超限",
    "err.limit_keys": "ECharts option 对象属性数量超限",
    "err.limit_series": "option.series 数量不能超过 {max_series}",
    "err.limit_hierarchy_nodes": "option.series.{idx} 层级节点总数不能超过 {max_nodes}",
    "err.limit_graph_nodes": "option.series.{idx} 关系图节点数量不能超过 {max_nodes}",
    "err.limit_graph_edges": "option.series.{idx} 关系边数量不能超过 {max_edges}",
    # Option 安全与白名单校验
    "err.non_finite_number": "option.{path} 必须是有限数值",
    "err.unsafe_text": "ECharts option 包含被禁止的危险脚本或外部资源引用",
    "err.unsafe_formatter_html": "option formatter 只允许不含 HTML 标签的模板字符串",
    "err.forbidden_property": "option 包含禁止属性 {key}",
    "err.unsafe_key": "option 键名包含危险文本：{key}",
    "err.json_only": "option 只能包含纯 JSON 值，拒绝 {type_name}",
    "err.option_must_be_object": "ECharts option 必须是对象",
    "err.top_key_not_allowed": "option.{key} 不在支持的顶层配置白名单中",
    "err.toolbox_feature_not_allowed": "toolbox.feature.{feature} 不在安全白名单中",
    "err.series_must_be_nonempty": "option.series 必须是非空数组",
    "err.series_item_must_be_object": "option.series.{idx} 必须是对象",
    "err.series_type_unsupported": "option.series.{idx}.type 不支持：{stype}",
    # 17 种系列语义校验错误
    "err.series_missing_data": "option.series.{idx}.data 必须是非空数组或引用有效 dataset",
    "err.coord_polar_missing": "option.{comp} 是 option.series.{idx} 所用极坐标系的必填组件",
    "err.coord_calendar_missing": "option.calendar 是 option.series.{idx} 所用日历坐标系的必填组件",
    "err.coord_unsupported": "option.series.{idx}.coordinateSystem 暂不支持 {coord}",
    "err.tuple_data_invalid": "option.series.{idx}.data.{d_idx} 必须是{desc}",
    "err.desc_date_value_array": "至少包含日期和值的数组",
    "err.desc_xy_array": "至少包含两个坐标值的数组",
    "err.desc_radar_array": "至少包含 {count} 个指标值的数组",
    "err.desc_heatmap_array": "包含 x、y、值的三元数组",
    "err.desc_boxplot_array": "包含最小值、Q1、中位数、Q3、最大值的五元数组",
    "err.desc_candlestick_array": "包含开盘、收盘、最低、最高值的四元数组",
    "err.finite_value_required": "option.series.{idx}.data.{d_idx}.value 必须是有限数值",
    "err.radar_indicator_required": "option.radar.indicator 是雷达图的必填非空数组",
    "err.hierarchy_nonempty": "option.series.{idx}.data 必须是非空层级节点数组",
    "err.hierarchy_node_object": "{path} 必须是层级节点对象",
    "err.hierarchy_children_array": "{path}.children 必须是数组",
    "err.hierarchy_leaf_value": "{path}.value 必须是有限数值或非空有限数值数组",
    "err.relation_nodes_required": "option.series.{idx} 必须提供非空 data 或 nodes 节点数组",
    "err.relation_node_invalid": "option.series.{idx}.{node_key}.{n_idx} 必须是节点对象、名称或数值",
    "err.relation_edges_required": "option.series.{idx}.links 必须是非空关系边数组",
    "err.relation_edge_object": "{e_path} 必须是关系边对象",
    "err.relation_edge_endpoint": "{e_path}.{end_key} 必须引用已存在的节点",
    "err.relation_edge_value": "{e_path}.value 必须是非负有限数值",
    # 围栏顶层协议校验
    "err.fence_must_be_mapping": "ECharts 围栏顶层必须是键值映射",
    "err.fence_unknown_keys": "存在未定义的围栏字段：{keys}",
    "err.fence_version": "仅支持 version={version}",
    "err.fence_theme": "theme 仅支持 {themes}",
    "err.fence_height": "height 必须是大于零的 mm、cm、in 或 px 长度",
    "err.fence_aspect_ratio": "aspectRatio 必须是 (0, 10] 之间的正数",
    "err.fence_caption_invalid": "caption 必须为 1..500 字符的非空字符串",
    "err.fence_caption_unsafe": "caption 包含被禁止的危险脚本或外部资源引用",
    "err.fence_missing_option": "ECharts 围栏缺少必填的 option 对象",
    "err.title_unsafe": "图表标题包含被禁止的危险脚本或外部资源引用",
    # 语义化 Builder 校验
    "err.basic_chart_type": "chart_type 仅支持 line、bar、pie 或 stat",
    "err.title_required": "title 必填且长度不能超过 200 字符",
    "err.stat_value_required": "stat 指标卡片必须提供 stat_value 或非空 series[0].values",
    "err.height_px_range": "height 像素值须在 200..900 之间",
    "err.series_param_required": "series 必须是非空数组，每项包含 name 与 values",
    "err.pie_series_object": "pie 图 series[0] 必须是对象",
    "err.pie_values_required": "pie 图 series[0].values 必须是非空数组",
    "err.pie_length_mismatch": "pie 图 categories（{cat_len} 项）与 values（{val_len} 项）长度必须一致",
    "err.pie_data_required": "pie 图必须提供 categories 与等长 values 数组",
    "err.categories_required": "{chart_type} 图必须提供非空 categories 类目数组",
    "err.categories_too_many": "categories 最多支持 80 个类目，建议先聚合后再出图",
    "err.series_item_param_object": "series[{idx}] 必须是对象",
    "err.series_values_length_mismatch": (
        "series[{idx}]「{name}」的 values 长度（{got_len}）必须与 categories 长度（{cat_len}）一致"
    ),
    "err.advanced_chart_type": "高级图表 chart_type 仅支持 {types}",
    "err.advanced_option_required": "必须提供标准 ECharts 纯 JSON 配置对象 `option`",
    "err.combo_min_series": "combo 柱折/多系列组合图须提供至少 2 个 line/bar 系列",
    "err.advanced_series_type_mismatch": "option.series 中缺少与 chart_type={chart_type} 对应的系列类型",
    "err.pie_negative_value": "pie 饼图所有数值必须为非负数（当前存在负值）",
    "err.percent_stack_negative_value": "百分比堆叠柱状图（stack_mode=percent）所有数值必须为非负数",
    "err.invalid_stack_mode": "stack_mode 仅支持 value 或 percent",
    # 自愈 fix_hint 文案
    "hint.basic": (
        "请核对 categories 与 series.values 长度一致、数值非负（pie / stack_mode=percent）、"
        "严格遵循同级互斥拆分（勿将合计/总计/全量父节点混入饼图或堆叠分项）后重试"
    ),
    "hint.advanced.combo": (
        "combo 组合图至少需要 2 个 line/bar 系列，若量纲不同建议配置双 yAxis 数组并通过 yAxisIndex=1 绑定右轴"
    ),
    "hint.advanced.radar": (
        "radar 雷达图必须在 option.radar.indicator 提供非空指标数组，且 series[].data 每项 value 数组长度须不少于指标数"
    ),
    "hint.advanced.heatmap": (
        "heatmap 热力图需提供类目 xAxis/yAxis（或 calendar）、visualMap "
        "以及至少包含 [x, y, value] 三元数组的 series.data"
    ),
    "hint.advanced.scatter": (
        "scatter 散点图需在 series[].data 提供至少包含 [x, y] 两个坐标值的数组（或引用有效 dataset）"
    ),
    "hint.advanced.boxplot": "boxplot 箱线图需在 series[].data 提供包含 [min, Q1, median, Q3, max] 的五元数组",
    "hint.advanced.funnel": "funnel 漏斗图需在 series[].data 提供含有限数值 value 与 name 的数组（如 [{name, value}]）",
    "hint.advanced.gauge": (
        "gauge 仪表盘需在 series[].data 提供含有限数值 value 的数组（如 [{value: 86, name: '达标率'}]）"
    ),
    "hint.advanced.sankey": (
        "sankey 桑基图必须在 series[] 提供非空 data(nodes) 节点列表与 links 边列表，"
        "每条边须引用已有节点且包含非负 value"
    ),
    "hint.advanced.treemap": (
        "treemap 矩形树图必须在 series[].data 提供层级节点数组，且每个叶子节点须包含有限数值 value"
    ),
    "hint.advanced.sunburst": (
        "sunburst 旭日图必须在 series[].data 提供层级节点数组，且每个叶子节点须包含有限数值 value"
    ),
    "hint.advanced.default": (
        "请传入受支持的高级 chart_type（combo/radar/heatmap/scatter/boxplot/funnel/gauge/sankey/treemap/sunburst）、"
        "title 以及合规的纯 JSON option 对象（不含 JS 函数、HTML 标签、外链与原型污染键）"
    ),
    # AI Tool Schema 描述文案
    "schema.basic.tool_desc": (
        "根据已核实的数据生成安全校验通过的可视化图表（趋势折线、柱状对比、占比饼图或核心指标卡），"
        "输出结构化 ECharts 规格与标准 echarts YAML 围栏。"
    ),
    "schema.basic.chart_type": (
        "图表类型：line(趋势折线)、bar(分组/堆叠柱状对比)、pie(互斥分项结构占比)、stat(核心总计/单指标卡)。"
        "若同时存在整体总计（如全油田/合计）与下级分项，总计用正文或 stat 卡片表达，pie/堆叠图仅传互斥下级分项"
    ),
    "schema.basic.title": "清晰简洁的图表标题",
    "schema.basic.x_axis_name": "可选：横轴名称（如年份、日期、分类维度）",
    "schema.basic.y_axis_name": "可选：纵轴单位或名称（如人数、金额、%）",
    "schema.basic.y_min": "可选：纵轴最小值",
    "schema.basic.y_max": "可选：纵轴最大值",
    "schema.basic.categories": (
        "X 轴或饼图维度分类标签列表（与每个 series.values 一一对应）。"
        "注意：当 chart_type=pie 或使用 series.stack 分层堆叠时，categories 必须是同一层级的互斥组成子项，"
        "严禁把父级汇总项/全量/总计（如全油田、合计、总计）与下属分项并列传入，以免占比被总计行稀释或压扁分项"
    ),
    "schema.basic.series_name": "指标系列名称",
    "schema.basic.series_values": "与 categories 等长的数值列表",
    "schema.basic.series_smooth": "仅 line 适用，是否平滑曲线（默认 true）",
    "schema.basic.series_stack": (
        "可选：堆叠分组名（仅当同一类别需按互斥维度拆分层级时使用，如正常+异常；"
        "严禁将「总人数/合计」系列与分项系列填入同一个 stack 分组名）"
    ),
    "schema.basic.stack_mode": (
        "可选（仅 chart_type=bar 且启用堆叠时生效）：value(默认，按原始绝对值堆叠)、"
        "percent(由图表工具按各分类柱总和精确计算 0~100% 归一化分层占比并输出百分比坐标轴，"
        "适用于对比不同主体内部构成比例)"
    ),
    "schema.basic.mark_lines": "可选：横向参考线（如达标线或警戒线）",
    "schema.basic.stat_value": "仅 chart_type=stat 时使用的核心指标值",
    "schema.basic.stat_unit": "可选：stat 指标单位",
    "schema.basic.height": "可选：图表高度像素值（200..900，默认 360）",
    "schema.advanced.tool_desc": (
        "按需构造高级可视化图表（双Y轴柱折组合 combo、雷达、热力、散点、箱线、漏斗、仪表盘、桑基、矩形树图、旭日图），"
        "由服务端执行完整安全与语义校验并生成标准 echarts YAML 围栏。"
    ),
    "schema.advanced.chart_type": (
        "高级图型：combo(柱折/双Y轴组合)、radar(雷达评估)、heatmap(热力矩阵)、scatter(散点相关)、"
        "boxplot(箱线分布)、funnel(转化漏斗)、gauge(KPI仪表盘)、sankey(流向桑基)、"
        "treemap(矩形树图)、sunburst(旭日层级占比)"
    ),
    "schema.advanced.title": "清晰简洁的高级图表标题",
    "schema.advanced.option": (
        "标准 ECharts 纯 JSON 配置对象（仅传数据、坐标系与业务语义字段，如 xAxis/yAxis/series/radar/visualMap/legend；"
        "若含饼图或同组 stack 堆叠，须保证分项互斥且不混入父级总计/全量行；"
        "建议避免硬编码 backgroundColor 与 textStyle.color 以便渲染端自适应暗色主题；"
        "双轴 combo 用双 yAxis + yAxisIndex=1；radar 须有 radar.indicator；"
        "heatmap/boxplot 须传三/五元数组；sankey 须含 nodes/links；禁用 JS 函数与 HTML）"
    ),
    "schema.advanced.height": "可选：图表高度像素值（200..900，默认 400）",
}

_EN_MESSAGES: dict[str, str] = {
    # 默认标题与通用名词
    "default.chart_title": "Chart",
    "default.visualization_title": "Data Visualization",
    "default.series_name": "Series {index}",
    # 严格 YAML 加载器错误
    "err.yaml_alias": "YAML aliases are not allowed in ECharts fences",
    "err.yaml_anchor": "YAML anchors are not allowed in ECharts fences",
    "err.yaml_tag": "Explicit YAML tags are not allowed in ECharts fences: {tag}",
    "err.yaml_duplicate_key": "Duplicate key found in ECharts YAML: {key}",
    "err.yaml_syntax": "Invalid ECharts YAML syntax: {exc}",
    "err.source_too_large": "ECharts YAML exceeds maximum size of {max_bytes} bytes",
    # 安全与结构递归限制
    "err.limit_nodes": "ECharts option exceeds maximum node count of {max_nodes}",
    "err.limit_depth": "ECharts option exceeds maximum nesting depth of {max_depth}",
    "err.limit_string": "ECharts option string exceeds maximum allowed length",
    "err.limit_array": "ECharts option array exceeds maximum allowed length",
    "err.limit_keys": "ECharts option object exceeds maximum allowed key count",
    "err.limit_series": "option.series cannot contain more than {max_series} items",
    "err.limit_hierarchy_nodes": "option.series.{idx} exceeds maximum hierarchy node count of {max_nodes}",
    "err.limit_graph_nodes": "option.series.{idx} exceeds maximum graph node count of {max_nodes}",
    "err.limit_graph_edges": "option.series.{idx} exceeds maximum graph edge count of {max_edges}",
    # Option 安全与白名单校验
    "err.non_finite_number": "option.{path} must be a finite number",
    "err.unsafe_text": "ECharts option contains forbidden script or external resource reference",
    "err.unsafe_formatter_html": "option formatter only allows template strings without HTML tags",
    "err.forbidden_property": "option contains forbidden property {key}",
    "err.unsafe_key": "option key contains unsafe text: {key}",
    "err.json_only": "option must contain plain JSON values only; rejected {type_name}",
    "err.option_must_be_object": "ECharts option must be an object",
    "err.top_key_not_allowed": "option.{key} is not in the allowed top-level option whitelist",
    "err.toolbox_feature_not_allowed": "toolbox.feature.{feature} is not in the allowed whitelist",
    "err.series_must_be_nonempty": "option.series must be a non-empty array",
    "err.series_item_must_be_object": "option.series.{idx} must be an object",
    "err.series_type_unsupported": "Unsupported option.series.{idx}.type: {stype}",
    # 17 种系列语义校验错误
    "err.series_missing_data": "option.series.{idx}.data must be a non-empty array or reference a valid dataset",
    "err.coord_polar_missing": "option.{comp} is required for polar coordinateSystem in option.series.{idx}",
    "err.coord_calendar_missing": "option.calendar is required for calendar coordinateSystem in option.series.{idx}",
    "err.coord_unsupported": "Unsupported coordinateSystem {coord} in option.series.{idx}",
    "err.tuple_data_invalid": "option.series.{idx}.data.{d_idx} must be {desc}",
    "err.desc_date_value_array": "an array containing at least date and value",
    "err.desc_xy_array": "an array containing at least two coordinate values",
    "err.desc_radar_array": "an array containing at least {count} indicator values",
    "err.desc_heatmap_array": "a 3-element array [x, y, value]",
    "err.desc_boxplot_array": "a 5-element array [min, Q1, median, Q3, max]",
    "err.desc_candlestick_array": "a 4-element array [open, close, lowest, highest]",
    "err.finite_value_required": "option.series.{idx}.data.{d_idx}.value must be a finite number",
    "err.radar_indicator_required": "option.radar.indicator must be a non-empty array for radar charts",
    "err.hierarchy_nonempty": "option.series.{idx}.data must be a non-empty hierarchy node array",
    "err.hierarchy_node_object": "{path} must be a hierarchy node object",
    "err.hierarchy_children_array": "{path}.children must be an array",
    "err.hierarchy_leaf_value": "{path}.value must be a finite number or a non-empty array of finite numbers",
    "err.relation_nodes_required": "option.series.{idx} must provide non-empty data or nodes array",
    "err.relation_node_invalid": "option.series.{idx}.{node_key}.{n_idx} must be a node object, string, or number",
    "err.relation_edges_required": "option.series.{idx}.links must be a non-empty edge array",
    "err.relation_edge_object": "{e_path} must be an edge object",
    "err.relation_edge_endpoint": "{e_path}.{end_key} must reference an existing node",
    "err.relation_edge_value": "{e_path}.value must be a non-negative finite number",
    # 围栏顶层协议校验
    "err.fence_must_be_mapping": "ECharts fence top-level YAML must be a mapping",
    "err.fence_unknown_keys": "Undefined ECharts fence field(s): {keys}",
    "err.fence_version": "Only version={version} is supported",
    "err.fence_theme": "theme must be one of: {themes}",
    "err.fence_height": "height must be a positive length in mm, cm, in, or px",
    "err.fence_aspect_ratio": "aspectRatio must be a positive number in (0, 10]",
    "err.fence_caption_invalid": "caption must be a non-empty string with 1..500 characters",
    "err.fence_caption_unsafe": "caption contains forbidden script or external resource reference",
    "err.fence_missing_option": "ECharts fence is missing required option object",
    "err.title_unsafe": "Chart title contains forbidden script or external resource reference",
    # 语义化 Builder 校验
    "err.basic_chart_type": "chart_type must be one of: line, bar, pie, stat",
    "err.title_required": "title is required and must be at most 200 characters",
    "err.stat_value_required": "stat chart requires stat_value or non-empty series[0].values",
    "err.height_px_range": "height pixel value must be between 200 and 900",
    "err.series_param_required": "series must be a non-empty array of objects containing name and values",
    "err.pie_series_object": "pie chart series[0] must be an object",
    "err.pie_values_required": "pie chart series[0].values must be a non-empty array",
    "err.pie_length_mismatch": (
        "pie chart categories ({cat_len} items) and values ({val_len} items) must have equal length"
    ),
    "err.pie_data_required": "pie chart requires categories and equal-length values arrays",
    "err.categories_required": "{chart_type} chart requires a non-empty categories array",
    "err.categories_too_many": "categories supports at most 80 items; aggregate before charting",
    "err.series_item_param_object": "series[{idx}] must be an object",
    "err.series_values_length_mismatch": (
        "series[{idx}] '{name}' values length ({got_len}) must match categories length ({cat_len})"
    ),
    "err.advanced_chart_type": "Advanced chart_type must be one of: {types}",
    "err.advanced_option_required": "A plain JSON ECharts configuration object `option` is required",
    "err.combo_min_series": "combo chart requires at least 2 line/bar series",
    "err.advanced_series_type_mismatch": "option.series is missing a series matching chart_type={chart_type}",
    "err.pie_negative_value": "All pie slice values must be non-negative",
    "err.percent_stack_negative_value": (
        "All values in percentage stacked bars (stack_mode=percent) must be non-negative"
    ),
    "err.invalid_stack_mode": "stack_mode must be either 'value' or 'percent'",
    # 自愈 fix_hint 文案
    "hint.basic": (
        "Ensure categories and each series.values have the same length, values are non-negative for pie or "
        "stack_mode=percent, and only mutually exclusive peer items are included "
        "(do not mix parent/total rows into pie or stacks)."
    ),
    "hint.advanced.combo": (
        "combo chart requires at least 2 line/bar series; for dual scales, provide a 2-element yAxis array "
        "and bind yAxisIndex=1 on the secondary axis."
    ),
    "hint.advanced.radar": (
        "radar chart requires a non-empty option.radar.indicator array, and each series[].data item's value "
        "array length must be >= the indicator count."
    ),
    "hint.advanced.heatmap": (
        "heatmap requires category xAxis/yAxis (or calendar), visualMap, and series.data with [x, y, value] tuples."
    ),
    "hint.advanced.scatter": (
        "scatter requires series[].data containing [x, y] coordinate pairs (or a valid dataset reference)."
    ),
    "hint.advanced.boxplot": (
        "boxplot requires series[].data containing 5-element arrays [min, Q1, median, Q3, max]."
    ),
    "hint.advanced.funnel": (
        "funnel requires series[].data items with finite numeric value and name (e.g. [{name, value}])."
    ),
    "hint.advanced.gauge": (
        "gauge requires series[].data items with finite numeric value (e.g. [{value: 86, name: 'Rate'}])."
    ),
    "hint.advanced.sankey": (
        "sankey requires non-empty data/nodes and links arrays in series[], where every link references existing "
        "nodes and carries a non-negative value."
    ),
    "hint.advanced.treemap": (
        "treemap requires hierarchical node arrays in series[].data where every leaf node has a finite numeric value."
    ),
    "hint.advanced.sunburst": (
        "sunburst requires hierarchical node arrays in series[].data where every leaf node has a finite numeric value."
    ),
    "hint.advanced.default": (
        "Provide a supported advanced chart_type (combo/radar/heatmap/scatter/boxplot/funnel/gauge/sankey/"
        "treemap/sunburst), a title, and a safe plain-JSON option object (no JS functions, HTML tags, "
        "external URLs, or prototype-pollution keys)."
    ),
    # AI Tool Schema 描述文案
    "schema.basic.tool_desc": (
        "Generate a security-validated visualization chart (line, bar, pie, or stat KPI card) from verified data, "
        "returning a structured ECharts specification and standard ```echarts YAML fence."
    ),
    "schema.basic.chart_type": (
        "Chart type: line (trend), bar (comparison/stacked), pie (mutually exclusive part-to-whole share), "
        "or stat (overall total/KPI card). If both a grand total and sub-items exist, "
        "put the total in prose or stat, not in pie/stack."
    ),
    "schema.basic.title": "Clear, concise chart title",
    "schema.basic.x_axis_name": "Optional X-axis label (e.g. Year, Date, Category)",
    "schema.basic.y_axis_name": "Optional Y-axis unit or label (e.g. Users, USD, %)",
    "schema.basic.y_min": "Optional Y-axis minimum value",
    "schema.basic.y_max": "Optional Y-axis maximum value",
    "schema.basic.categories": (
        "Dimension category labels for X-axis or pie slices matching each series.values. For pie or stacked bars, "
        "categories MUST be mutually exclusive peer items—"
        "never include parent/aggregate/All/Total rows alongside parts."
    ),
    "schema.basic.series_name": "Series display name",
    "schema.basic.series_values": "Numeric values array matching categories length",
    "schema.basic.series_smooth": "Applicable to line charts only: smooth curve (default true)",
    "schema.basic.series_stack": (
        "Optional stack group name for mutually exclusive part series; never place a total series into the same stack."
    ),
    "schema.basic.stack_mode": (
        "Optional for stacked bar charts: 'value' (default absolute stack) or 'percent' "
        "(tool computes exact 0-100% normalized part shares per category)."
    ),
    "schema.basic.mark_lines": "Optional horizontal reference lines (e.g. target or threshold)",
    "schema.basic.stat_value": "Primary metric value used when chart_type=stat",
    "schema.basic.stat_unit": "Optional unit label for stat KPI card",
    "schema.basic.height": "Optional chart height in pixels (200..900, default 360)",
    "schema.advanced.tool_desc": (
        "Build an advanced ECharts visualization (combo dual-axis, radar, heatmap, scatter, boxplot, funnel, "
        "gauge, sankey, treemap, or sunburst) with full security & semantic validation and standard YAML fence output."
    ),
    "schema.advanced.chart_type": (
        "Advanced chart type: combo, radar, heatmap, scatter, boxplot, funnel, gauge, sankey, treemap, or sunburst"
    ),
    "schema.advanced.title": "Clear, concise title for the advanced chart",
    "schema.advanced.option": (
        "Standard plain-JSON ECharts option object (data, coordinate axes, and semantic components such as "
        "xAxis/yAxis/series/radar/visualMap/legend; for pie/stacked bars, keep parts mutually exclusive "
        "without parent/total rows; avoid hardcoding backgroundColor or textStyle.color so renderers can apply "
        "dark/light themes cleanly; no JS functions or HTML tags)."
    ),
    "schema.advanced.height": "Optional chart height in pixels (200..900, default 400)",
}

_LOCALE_REGISTRY: dict[str, dict[str, str]] = {
    "zh": dict(_ZH_MESSAGES),
    "en": dict(_EN_MESSAGES),
}


def normalize_locale(locale: str | None) -> str:
    """将输入语言标签归一化为标准短码（如 ``zh-CN`` -> ``zh``，``en-US`` -> ``en``）。"""
    if locale is None:
        return _DEFAULT_LOCALE
    raw = locale.strip().lower().replace("_", "-")
    if not raw:
        return _DEFAULT_LOCALE
    if raw in _LOCALE_REGISTRY:
        return raw
    prefix = raw.split("-", 1)[0]
    if prefix in _LOCALE_REGISTRY:
        return prefix
    return _FALLBACK_LOCALE


def set_default_locale(locale: str) -> str:
    """设置全局默认语言代码并返回归一化后的语言标识。"""
    global _DEFAULT_LOCALE
    normalized = normalize_locale(locale)
    _DEFAULT_LOCALE = normalized
    return normalized


def get_default_locale() -> str:
    """获取当前全局默认语言代码。"""
    return _DEFAULT_LOCALE


def get_supported_locales() -> tuple[str, ...]:
    """返回当前已注册的全部语言代码。"""
    return tuple(_LOCALE_REGISTRY.keys())


def register_locale(locale: str, messages: Mapping[str, str]) -> None:
    """注册新语种或增量覆盖现有语种词条（用于业务定制或扩展更多语言）。"""
    key = locale.strip().lower().replace("_", "-")
    if not key:
        raise ValueError("locale cannot be empty")
    bucket = _LOCALE_REGISTRY.setdefault(key, {})
    for msg_key, template in messages.items():
        bucket[str(msg_key)] = str(template)


def t(msg_key: str, /, *, locale: str | None = None, **kwargs: Any) -> str:
    """按指定语言格式化输出词条；缺失词条自动回退至英文模板。"""
    lang = normalize_locale(locale)
    template = _LOCALE_REGISTRY.get(lang, {}).get(msg_key)
    if template is None:
        template = _LOCALE_REGISTRY[_FALLBACK_LOCALE].get(msg_key, msg_key)
    if not kwargs:
        return template
    try:
        return template.format(**kwargs)
    except (KeyError, IndexError, ValueError):
        return template
