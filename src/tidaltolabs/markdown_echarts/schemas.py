"""框架无关的 ECharts AI Tool JSON Schema 与多平台工具定义适配器。"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Literal

from .i18n import t
from .validator import ADVANCED_CHART_TYPES

ToolSchemaFormat = Literal["json_schema", "openai", "anthropic", "mcp"]


def _desc(
    key: str,
    override_key: str,
    *,
    locale: str | None,
    overrides: Mapping[str, str] | None,
) -> str:
    if overrides and override_key in overrides:
        return str(overrides[override_key])
    return t(key, locale=locale)


def get_basic_chart_parameters_schema(
    *,
    locale: str | None = None,
    description_overrides: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """生成基础语义化 ECharts 图表工具的 JSON Schema（支持多语言与宿主流式文案覆盖）。"""
    return {
        "type": "object",
        "properties": {
            "chart_type": {
                "type": "string",
                "enum": ["line", "bar", "pie", "stat"],
                "description": _desc(
                    "schema.basic.chart_type",
                    "basic.chart_type",
                    locale=locale,
                    overrides=description_overrides,
                ),
            },
            "title": {
                "type": "string",
                "description": _desc(
                    "schema.basic.title",
                    "basic.title",
                    locale=locale,
                    overrides=description_overrides,
                ),
            },
            "x_axis_name": {
                "type": "string",
                "description": _desc(
                    "schema.basic.x_axis_name",
                    "basic.x_axis_name",
                    locale=locale,
                    overrides=description_overrides,
                ),
            },
            "y_axis_name": {
                "type": "string",
                "description": _desc(
                    "schema.basic.y_axis_name",
                    "basic.y_axis_name",
                    locale=locale,
                    overrides=description_overrides,
                ),
            },
            "y_min": {
                "type": "number",
                "description": _desc(
                    "schema.basic.y_min",
                    "basic.y_min",
                    locale=locale,
                    overrides=description_overrides,
                ),
            },
            "y_max": {
                "type": "number",
                "description": _desc(
                    "schema.basic.y_max",
                    "basic.y_max",
                    locale=locale,
                    overrides=description_overrides,
                ),
            },
            "categories": {
                "type": "array",
                "items": {"type": "string"},
                "description": _desc(
                    "schema.basic.categories",
                    "basic.categories",
                    locale=locale,
                    overrides=description_overrides,
                ),
            },
            "series": {
                "type": "array",
                "minItems": 1,
                "maxItems": 6,
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {
                            "type": "string",
                            "description": _desc(
                                "schema.basic.series_name",
                                "basic.series.name",
                                locale=locale,
                                overrides=description_overrides,
                            ),
                        },
                        "values": {
                            "type": "array",
                            "items": {"type": ["number", "null"]},
                            "description": _desc(
                                "schema.basic.series_values",
                                "basic.series.values",
                                locale=locale,
                                overrides=description_overrides,
                            ),
                        },
                        "smooth": {
                            "type": "boolean",
                            "description": _desc(
                                "schema.basic.series_smooth",
                                "basic.series.smooth",
                                locale=locale,
                                overrides=description_overrides,
                            ),
                        },
                        "stack": {
                            "type": "string",
                            "description": _desc(
                                "schema.basic.series_stack",
                                "basic.series.stack",
                                locale=locale,
                                overrides=description_overrides,
                            ),
                        },
                        "mark_lines": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "value": {"type": "number"},
                                    "label": {"type": "string"},
                                },
                                "required": ["value"],
                            },
                            "description": _desc(
                                "schema.basic.mark_lines",
                                "basic.series.mark_lines",
                                locale=locale,
                                overrides=description_overrides,
                            ),
                        },
                    },
                    "required": ["name", "values"],
                },
            },
            "stack_mode": {
                "type": "string",
                "enum": ["value", "percent"],
                "description": _desc(
                    "schema.basic.stack_mode",
                    "basic.stack_mode",
                    locale=locale,
                    overrides=description_overrides,
                ),
            },
            "stat_value": {
                "type": ["number", "string"],
                "description": _desc(
                    "schema.basic.stat_value",
                    "basic.stat_value",
                    locale=locale,
                    overrides=description_overrides,
                ),
            },
            "stat_unit": {
                "type": "string",
                "description": _desc(
                    "schema.basic.stat_unit",
                    "basic.stat_unit",
                    locale=locale,
                    overrides=description_overrides,
                ),
            },
            "height": {
                "type": "integer",
                "minimum": 200,
                "maximum": 900,
                "default": 360,
                "description": _desc(
                    "schema.basic.height",
                    "basic.height",
                    locale=locale,
                    overrides=description_overrides,
                ),
            },
        },
        "required": ["chart_type", "title"],
    }


def get_advanced_chart_parameters_schema(
    *,
    locale: str | None = None,
    description_overrides: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """生成 10 类高级 ECharts 图表工具的 JSON Schema。"""
    return {
        "type": "object",
        "properties": {
            "chart_type": {
                "type": "string",
                "enum": list(ADVANCED_CHART_TYPES),
                "description": _desc(
                    "schema.advanced.chart_type",
                    "advanced.chart_type",
                    locale=locale,
                    overrides=description_overrides,
                ),
            },
            "title": {
                "type": "string",
                "description": _desc(
                    "schema.advanced.title",
                    "advanced.title",
                    locale=locale,
                    overrides=description_overrides,
                ),
            },
            "option": {
                "type": "object",
                "additionalProperties": True,
                "description": _desc(
                    "schema.advanced.option",
                    "advanced.option",
                    locale=locale,
                    overrides=description_overrides,
                ),
            },
            "height": {
                "type": "integer",
                "minimum": 200,
                "maximum": 900,
                "default": 400,
                "description": _desc(
                    "schema.advanced.height",
                    "advanced.height",
                    locale=locale,
                    overrides=description_overrides,
                ),
            },
        },
        "required": ["chart_type", "title", "option"],
    }


def _format_tool_definition(
    *,
    name: str,
    description: str,
    parameters: dict[str, Any],
    output_format: ToolSchemaFormat,
) -> dict[str, Any]:
    if output_format == "json_schema":
        return {"name": name, "description": description, "parameters": parameters}
    if output_format == "openai":
        return {
            "type": "function",
            "function": {
                "name": name,
                "description": description,
                "parameters": parameters,
            },
        }
    if output_format == "anthropic":
        return {"name": name, "description": description, "input_schema": parameters}
    if output_format == "mcp":
        return {"name": name, "description": description, "inputSchema": parameters}
    raise ValueError(f"Unsupported tool schema format: {output_format}")


def get_echarts_tool_definitions(
    *,
    locale: str | None = None,
    format: ToolSchemaFormat = "json_schema",
    basic_tool_name: str = "build_echarts_chart",
    advanced_tool_name: str = "build_echarts_advanced_chart",
    description_overrides: Mapping[str, str] | None = None,
) -> list[dict[str, Any]]:
    """按目标协议格式导出基础图表与高级图表的 AI Tool 定义列表。"""
    basic_desc = _desc(
        "schema.basic.tool_desc",
        "basic.tool_desc",
        locale=locale,
        overrides=description_overrides,
    )
    adv_desc = _desc(
        "schema.advanced.tool_desc",
        "advanced.tool_desc",
        locale=locale,
        overrides=description_overrides,
    )
    return [
        _format_tool_definition(
            name=basic_tool_name,
            description=basic_desc,
            parameters=get_basic_chart_parameters_schema(
                locale=locale,
                description_overrides=description_overrides,
            ),
            output_format=format,
        ),
        _format_tool_definition(
            name=advanced_tool_name,
            description=adv_desc,
            parameters=get_advanced_chart_parameters_schema(
                locale=locale,
                description_overrides=description_overrides,
            ),
            output_format=format,
        ),
    ]
