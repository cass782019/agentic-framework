"""interop — tool transport (Hexagonal port + adapters).

The port (:class:`ToolTransport`) decouples HOW a tool is invoked from the agent
logic, keeping baseline<->framework parity independent of transport (RN-01/RN-12).
Two adapters share the single-source canonical tools (closes DT-03):
``in_process`` (deterministic oracle, dep-free) and ``mcp`` (real, lazy import).
"""

from .tools import (
    TOOL_SEARCH_DATABASE,
    TOOL_EXTRACT_ENTITIES,
    TOOL_RANK_RESULTS,
    TOOL_NAMES,
    search_database,
    extract_entities,
    rank_results,
    CANONICAL_TOOLS,
)
from .ports import ToolTransport, ToolError, LatencyProfile
from .factory import get_transport

__all__ = [
    "TOOL_SEARCH_DATABASE",
    "TOOL_EXTRACT_ENTITIES",
    "TOOL_RANK_RESULTS",
    "TOOL_NAMES",
    "search_database",
    "extract_entities",
    "rank_results",
    "CANONICAL_TOOLS",
    "ToolTransport",
    "ToolError",
    "LatencyProfile",
    "get_transport",
]
