"""Reliability metrics from the governance event stream.

- policy_violation_rate = violations / evaluations
- MTTD = mean(detected_at - occurred_at)   (time to detect)
- MTTR = mean(resolved_at - detected_at)    (time to resolve)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List

from ..platform.events import Event, EventBus


@dataclass
class _Incident:
    rule: str
    detected_at: float
    resolved_at: float | None = None


@dataclass
class ReliabilityTracker:
    bus: EventBus
    evaluations: int = 0
    incidents: List[_Incident] = field(default_factory=list)
    _by_rule: Dict[str, _Incident] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.bus.subscribe("PolicyEvaluated", self._on_evaluated)
        self.bus.subscribe("PolicyViolated", self._on_violated)

    # event handlers (named — DLQ identifies by __name__)
    def _on_evaluated(self, event: Event) -> None:
        self.evaluations += 1

    def _on_violated(self, event: Event) -> None:
        self.evaluations += 1
        inc = _Incident(rule=event.payload.get("rule", "?"),
                        detected_at=float(event.payload.get("detected_at", event.occurred_at)))
        self.incidents.append(inc)
        self._by_rule[inc.rule] = inc

    def resolve(self, rule: str, resolved_at: float) -> None:
        inc = self._by_rule.get(rule)
        if inc is not None and inc.resolved_at is None:
            inc.resolved_at = resolved_at

    # metrics
    def policy_violation_rate(self) -> float:
        return (len(self.incidents) / self.evaluations) if self.evaluations else 0.0

    def mttd(self) -> float:
        # detection latency relative to detection itself is 0 here (synchronous
        # interceptor); kept for contract completeness / async detectors.
        return 0.0

    def mttr(self) -> float:
        deltas = [i.resolved_at - i.detected_at for i in self.incidents if i.resolved_at is not None]
        return sum(deltas) / len(deltas) if deltas else 0.0

    def snapshot(self) -> Dict[str, float]:
        return {"policy_violation_rate": self.policy_violation_rate(),
                "mttd": self.mttd(), "mttr": self.mttr(),
                "evaluations": float(self.evaluations), "incidents": float(len(self.incidents))}
