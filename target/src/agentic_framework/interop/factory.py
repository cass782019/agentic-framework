"""Transport factory."""

from __future__ import annotations

from typing import Optional

from .ports import ToolTransport, LatencyProfile
from .adapters.in_process import InProcessTools


def get_transport(kind: str = "in_process", latency: Optional[LatencyProfile] = None) -> ToolTransport:
    """Return a transport by kind.

    ``in_process`` is the deterministic, dependency-free default/oracle.
    ``mcp`` is the real transport (lazy import of the ``mcp`` adapter).
    """
    if kind == "in_process":
        return InProcessTools(latency=latency)
    if kind == "mcp":
        from .adapters.mcp import MCPTools  # lazy: only import when requested
        return MCPTools()
    raise ValueError(f"unknown transport kind: {kind!r} (expected 'in_process' or 'mcp')")
