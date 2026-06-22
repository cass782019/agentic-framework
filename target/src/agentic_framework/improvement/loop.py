"""Improvement loop — ingest events, accumulate signals, propose adjustments."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List

from ..platform.events import Event, EventBus


@dataclass
class ImprovementLoop:
    bus: EventBus
    signals: List[Dict[str, Any]] = field(default_factory=list)
    _seen: set = field(default_factory=set)

    def __post_init__(self) -> None:
        self.bus.subscribe("ExperimentCompleted", self._ingest)
        self.bus.subscribe("PolicyViolated", self._ingest)

    def _ingest(self, event: Event) -> None:
        if event.event_id in self._seen:  # idempotent
            return
        self._seen.add(event.event_id)
        self.signals.append({"type": event.type, "payload": event.payload})

    def propose(self) -> List[str]:
        """Derive concrete adjustment proposals from accumulated signals."""
        proposals: List[str] = []
        violations = [s for s in self.signals if s["type"] == "PolicyViolated"]
        if violations:
            rules = sorted({s["payload"].get("rule", "?") for s in violations})
            proposals.append(f"Tighten or review {len(violations)} policy violation(s): rules {rules}.")
        for s in self.signals:
            if s["type"] != "ExperimentCompleted":
                continue
            summary = s["payload"].get("summary", {})
            for test, entry in summary.get("tests", {}).items():
                for tr, cmp in entry.get("by_transport", {}).items():
                    std = cmp.get("framework_time_std", 0.0)
                    avg = cmp.get("framework_avg_time", 0.0)
                    if avg <= 0:  # no meaningful denominator (e.g. zero-latency run)
                        continue
                    if std / avg > 0.5:
                        proposals.append(
                            f"High variance in {test}/{tr} (std/avg>{0.5}); increase --repeats.")
        if not proposals:
            proposals.append("No adjustments proposed; signals within expected ranges.")
        return proposals
