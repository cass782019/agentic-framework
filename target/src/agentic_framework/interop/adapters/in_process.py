"""In-process transport — the deterministic, dependency-free oracle."""

from __future__ import annotations

import time
from typing import Any, Dict, Optional

from ..ports import ToolTransport, ToolError, LatencyProfile
from ..tools import CANONICAL_TOOLS, TOOL_NAMES


class InProcessTools(ToolTransport):
    """Dispatches to the single-source canonical tools. Pure stdlib.

    Applies the (transport-level) simulated latency, then calls the pure tool.
    With ``LatencyProfile.zero()`` results stay identical but runs are instant —
    useful for fast deterministic parity tests.
    """

    name = "in_process"

    def __init__(self, latency: Optional[LatencyProfile] = None) -> None:
        self._latency = latency or LatencyProfile()

    def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Any:
        fn = CANONICAL_TOOLS.get(tool_name)
        if fn is None:
            raise ToolError(tool_name, f"unknown tool (expected one of {TOOL_NAMES})")
        delay = self._latency.of(tool_name)
        if delay:
            time.sleep(delay)
        try:
            return fn(arguments)
        except KeyError as exc:  # missing required argument
            raise ToolError(tool_name, f"missing argument {exc}") from exc
