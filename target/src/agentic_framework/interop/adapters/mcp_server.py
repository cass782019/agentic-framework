"""MCP stdio server exposing the canonical tools (reuses the single source).

``--list`` prints the tool names without requiring the ``mcp`` package
(onboarding); without it, builds the FastMCP server (lazy import) and runs stdio.
"""

from __future__ import annotations

import sys
import time
from typing import Any, Dict, List

from ..tools import (
    TOOL_NAMES,
    search_database as _search,
    extract_entities as _extract,
    rank_results as _rank,
)
from ..ports import LatencyProfile

# The simulated I/O latency is a property of the TOOL'S WORK and must be identical
# regardless of transport — otherwise interop_overhead (mcp vs in_process) would
# measure the absence of latency instead of the protocol cost. The server applies
# the same default profile the in_process adapter uses.
_LATENCY = LatencyProfile()


def _sleep(tool_name: str) -> None:
    d = _LATENCY.of(tool_name)
    if d:
        time.sleep(d)


def _build_server():
    from mcp.server.fastmcp import FastMCP  # lazy
    mcp = FastMCP("agentic-framework-tools")

    @mcp.tool()
    def search_database(query: str) -> Dict[str, Any]:
        _sleep("search_database")
        return _search(query)

    @mcp.tool()
    def extract_entities(text: str) -> Dict[str, Any]:
        _sleep("extract_entities")
        return _extract(text)

    @mcp.tool()
    def rank_results(results: List[Dict], criteria: str = "relevance") -> List[Dict]:
        _sleep("rank_results")
        return _rank(results, criteria)

    return mcp


def main(argv: List[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if "--list" in argv:
        print("\n".join(TOOL_NAMES))
        return 0
    try:
        server = _build_server()
    except ImportError:
        print("error: the 'mcp' package is required (uv sync --extra mcp; Python >= 3.10).",
              file=sys.stderr)
        return 1
    server.run(transport="stdio")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
