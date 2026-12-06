"""ECharts 围栏解析与图表构建异常定义。"""

from __future__ import annotations


class EChartsFenceError(ValueError):
    """ECharts YAML 围栏协议与安全策略校验异常。

    继承标准 ``ValueError``，同时保留语言无关的稳定错误码 ``error_code`` 与
    本地化自愈修复提示 ``fix_hint``，便于 AI Agent 框架统一捕获与重试。
    """

    def __init__(
        self,
        error_code: str,
        message: str,
        *,
        fix_hint: str | None = None,
    ) -> None:
        self.error_code = error_code
        self.message = message
        self.fix_hint = fix_hint
        super().__init__(message)
