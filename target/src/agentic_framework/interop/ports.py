"""ToolTransport port (Hexagonal) + shared types."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict


class ToolError(RuntimeError):
    """A tool/transport-level failure.

    Agents translate this into an ERROR provenance node without aborting the
    run (RF-05 / RN-14 / BR-MIGRAR-008). Covers unknown tool, missing argument,
    transport failure, timeout and malformed response.
    """

    def __init__(self, tool_name: str, message: str) -> None:
        self.tool_name = tool_name
        super().__init__(f"tool '{tool_name}' failed: {message}")


@dataclass
class LatencyProfile:
    """Per-tool simulated I/O latency (seconds). Default matches the legacy
    mocks. Use ``LatencyProfile.zero()`` for fast deterministic test runs."""

    seconds: Dict[str, float] = field(default_factory=lambda: {
        "search_database": 0.1,
        "extract_entities": 0.05,
        "rank_results": 0.08,
    })

    def of(self, tool_name: str) -> float:
        return self.seconds.get(tool_name, 0.0)

    @classmethod
    def zero(cls) -> "LatencyProfile":
        return cls(seconds={"search_database": 0.0, "extract_entities": 0.0, "rank_results": 0.0})


class ToolTransport(ABC):
    """Strategy for invoking domain tools. Business output must be deterministic
    so baseline<->framework parity holds regardless of transport (RN-01)."""

    name: str = "abstract"

    @abstractmethod
    def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Any:
        raise NotImplementedError

    def start(self) -> None:
        """Acquire resources for a batch (default no-op)."""

    def stop(self) -> None:
        """Release resources at end of a batch (default no-op)."""

    def __enter__(self) -> "ToolTransport":
        self.start()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.stop()
