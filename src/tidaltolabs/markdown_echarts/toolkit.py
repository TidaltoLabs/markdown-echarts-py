"""面向对象且支持初始化配置语言与安全策略的 ECharts 工具套件。"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from typing import Any

from .builder import (
    TableChartPolicy,
    build_advanced_chart_from_tool_args,
    build_chart_from_table,
    build_chart_from_tool_args,
    get_advanced_chart_fix_hint,
    get_basic_chart_fix_hint,
)
from .i18n import normalize_locale
from .schemas import (
    ToolSchemaFormat,
    get_advanced_chart_parameters_schema,
    get_basic_chart_parameters_schema,
    get_echarts_tool_definitions,
)
from .validator import (
    DEFAULT_SECURITY_LIMITS,
    MAX_FENCE_SOURCE_BYTES,
    EChartsSecurityLimits,
    assert_safe_echarts_json,
    extract_and_validate_echarts_fences,
    format_echarts_fence_yaml,
    parse_echarts_fence,
)


class EChartsToolkit:
    """面向宿主应用与 AI Agent 的 ECharts 校验、构建与多语言 Tool 套件。

    初始化时可固定 ``locale``（如 ``"zh"`` / ``"en"``）与 ``limits``，
    避免多线程或异步多租户场景下依赖全局可变语言状态。
    """

    def __init__(
        self,
        *,
        locale: str = "zh",
        limits: EChartsSecurityLimits = DEFAULT_SECURITY_LIMITS,
        max_source_bytes: int = MAX_FENCE_SOURCE_BYTES,
        allowed_themes: Collection[str] | None = None,
    ) -> None:
        self.locale = normalize_locale(locale)
        self.limits = limits
        self.max_source_bytes = max_source_bytes
        self.allowed_themes = frozenset(allowed_themes) if allowed_themes is not None else None

    def assert_safe_json(self, option: Any, *, require_series: bool = False) -> dict[str, Any]:
        """校验并规范化纯 JSON ECharts ``option`` 对象。"""
        return assert_safe_echarts_json(
            option,
            limits=self.limits,
            require_series=require_series,
            locale=self.locale,
        )

    def parse_fence(self, source: str) -> dict[str, Any]:
        """解析并校验单个 ``echarts`` YAML 围栏正文。"""
        return parse_echarts_fence(
            source,
            max_source_bytes=self.max_source_bytes,
            limits=self.limits,
            allowed_themes=self.allowed_themes,
            locale=self.locale,
        )

    def format_fence_yaml(self, spec: Mapping[str, Any]) -> str:
        """将校验后的图表规格序列化为标准 `` ```echarts `` YAML 围栏文本。"""
        return format_echarts_fence_yaml(spec)

    def extract_fences(self, markdown_text: str) -> list[dict[str, Any]]:
        """从 Markdown 文本中提取全部合规 ``echarts`` 围栏并跳过无效块。"""
        return extract_and_validate_echarts_fences(
            markdown_text,
            max_source_bytes=self.max_source_bytes,
            limits=self.limits,
            allowed_themes=self.allowed_themes,
            locale=self.locale,
        )

    def build_chart(self, args: Mapping[str, Any]) -> dict[str, Any]:
        """构造基础语义化图表（``line`` / ``bar`` / ``pie`` / ``stat``）。"""
        return build_chart_from_tool_args(args, limits=self.limits, locale=self.locale)

    def build_advanced_chart(self, args: Mapping[str, Any]) -> dict[str, Any]:
        """构造 10 类高级图表并执行安全策略、视觉清洗与双轴自动绑定。"""
        return build_advanced_chart_from_tool_args(args, limits=self.limits, locale=self.locale)

    def build_chart_from_table(
        self,
        headers: Sequence[str],
        rows: Sequence[Sequence[Any]],
        *,
        chart_spec: Mapping[str, Any] | None = None,
        title: str | None = None,
        policy: TableChartPolicy | None = None,
    ) -> dict[str, Any] | None:
        """基于通用二维表格数据自动推断并构造安全图表载荷（支持透传 `TableChartPolicy`）。"""
        return build_chart_from_table(
            headers,
            rows,
            chart_spec=chart_spec,
            title=title,
            limits=self.limits,
            locale=self.locale,
            policy=policy,
        )

    def get_basic_fix_hint(self) -> str:
        """获取基础图表构建失败的自愈提示。"""
        return get_basic_chart_fix_hint(locale=self.locale)

    def get_advanced_fix_hint(self, chart_type: str | None = None) -> str:
        """按图型获取高级图表构建失败的自愈提示。"""
        return get_advanced_chart_fix_hint(chart_type, locale=self.locale)

    def get_basic_parameters_schema(
        self,
        *,
        description_overrides: Mapping[str, str] | None = None,
    ) -> dict[str, Any]:
        """导出基础图表工具参数 JSON Schema。"""
        return get_basic_chart_parameters_schema(
            locale=self.locale,
            description_overrides=description_overrides,
        )

    def get_advanced_parameters_schema(
        self,
        *,
        description_overrides: Mapping[str, str] | None = None,
    ) -> dict[str, Any]:
        """导出高级图表工具参数 JSON Schema。"""
        return get_advanced_chart_parameters_schema(
            locale=self.locale,
            description_overrides=description_overrides,
        )

    def get_tool_schemas(
        self,
        *,
        format: ToolSchemaFormat = "json_schema",
        basic_tool_name: str = "build_echarts_chart",
        advanced_tool_name: str = "build_echarts_advanced_chart",
        description_overrides: Mapping[str, str] | None = None,
    ) -> list[dict[str, Any]]:
        """导出适配 OpenAI / Anthropic / MCP / 标准 JSON Schema 的工具定义列表。"""
        return get_echarts_tool_definitions(
            locale=self.locale,
            format=format,
            basic_tool_name=basic_tool_name,
            advanced_tool_name=advanced_tool_name,
            description_overrides=description_overrides,
        )
