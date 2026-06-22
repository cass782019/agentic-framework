"""Id generation — deterministic by default for reproducible runs.

The legacy used ``uuid4()[:8]`` (random, non-reproducible). For the parity
oracle we need determinism, so the default generator is a seeded counter.
``RandomIds`` preserves the legacy behavior for the real (non-oracle) mode.
"""

from __future__ import annotations

from typing import Protocol
import uuid


class IdGenerator(Protocol):
    """Strategy for minting stable identifiers."""

    def new(self, prefix: str = "") -> str:  # pragma: no cover - protocol
        ...


class DeterministicIds:
    """Counter-based ids. Same sequence on every run → reproducible traces.

    Per-prefix counters keep ids readable (``trace-00000001``, ``node-00000001``).
    """

    def __init__(self, width: int = 8) -> None:
        self._width = width
        self._counters: dict[str, int] = {}

    def new(self, prefix: str = "") -> str:
        n = self._counters.get(prefix, 0) + 1
        self._counters[prefix] = n
        body = f"{n:0{self._width}d}"
        return f"{prefix}{body}" if prefix else body

    def reset(self) -> None:
        """Reset all counters (e.g. between experiment batches)."""
        self._counters.clear()


class RandomIds:
    """uuid4 truncated — legacy behavior. Use only in the non-deterministic mode."""

    def __init__(self, width: int = 8) -> None:
        self._width = width

    def new(self, prefix: str = "") -> str:
        body = uuid.uuid4().hex[: self._width]
        return f"{prefix}{body}" if prefix else body
