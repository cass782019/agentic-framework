"""Semantic, multi-level logging. Structured records, deterministic timestamps."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum
from typing import Any, Callable, Dict, List, Optional

from ..platform.clock import Clock, FakeClock


class LogLevel(IntEnum):
    TOKEN = 10   # finest grain (legacy gap, now first-class)
    STEP = 20
    AGENT = 30


@dataclass
class LogRecord:
    level: LogLevel
    actor_id: str
    message: str
    data: Dict[str, Any] = field(default_factory=dict)
    ts_iso: str = ""


class SemanticLogger:
    """Captures structured records at token/step/agent granularity.

    Records are kept in memory and optionally forwarded to a sink (e.g. stdout
    or a knowledge store). The ``min_level`` gates verbosity.
    """

    def __init__(self, actor_id: str, clock: Optional[Clock] = None,
                 min_level: LogLevel = LogLevel.STEP,
                 sink: Optional[Callable[[LogRecord], None]] = None) -> None:
        self.actor_id = actor_id
        self._clock = clock or FakeClock()
        self._min = min_level
        self._sink = sink
        self.records: List[LogRecord] = []

    def log(self, level: LogLevel, message: str, **data: Any) -> None:
        if level < self._min:
            return
        rec = LogRecord(level=level, actor_id=self.actor_id, message=message,
                        data=data, ts_iso=self._clock.iso())
        self.records.append(rec)
        if self._sink is not None:
            self._sink(rec)

    def token(self, message: str, **data: Any) -> None:
        self.log(LogLevel.TOKEN, message, **data)

    def step(self, message: str, **data: Any) -> None:
        self.log(LogLevel.STEP, message, **data)

    def agent(self, message: str, **data: Any) -> None:
        self.log(LogLevel.AGENT, message, **data)
