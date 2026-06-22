"""Clock abstraction — real wall-clock or a deterministic fake.

The fake clock makes durations reproducible so trace timestamps and the
overhead measurement do not depend on the host. The real clock mirrors the
legacy ``time.time()``.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Protocol
import time


def iso_from_epoch(t: float) -> str:
    """UTC ISO-8601 string for an epoch instant.

    Single source of truth so a node's ``ts_epoch`` and ``ts_iso`` always
    describe the SAME instant (the fake clock advances on each ``now()``, so
    calling ``now()`` then ``iso()`` would otherwise desync the two)."""
    return datetime.fromtimestamp(t, tz=timezone.utc).isoformat()


class Clock(Protocol):
    def now(self) -> float:  # epoch seconds  # pragma: no cover - protocol
        ...

    def iso(self) -> str:  # pragma: no cover - protocol
        ...


class RealClock:
    """Wall-clock. Legacy-equivalent (``time.time()`` + ISO timestamp)."""

    def now(self) -> float:
        return time.time()

    def iso(self) -> str:
        return datetime.now(timezone.utc).isoformat()


class FakeClock:
    """Deterministic clock. ``now()`` advances by a fixed step on each call.

    Default epoch is fixed (2026-01-01T00:00:00Z) and the step is 1ms, so two
    runs of the same workload produce identical timestamps and durations.
    """

    _EPOCH = 1767225600.0  # 2026-01-01T00:00:00Z

    def __init__(self, start: float | None = None, step: float = 0.001) -> None:
        self._t = self._EPOCH if start is None else start
        self._step = step

    def now(self) -> float:
        t = self._t
        self._t += self._step
        return t

    def iso(self) -> str:
        # NOTE: reads the CURRENT _t (already advanced by a prior now()). Callers
        # that need a node's epoch and iso to agree must derive iso from the
        # captured epoch via iso_from_epoch(), not call now() then iso().
        return iso_from_epoch(self._t)

    def tick(self, seconds: float) -> None:
        self._t += seconds
