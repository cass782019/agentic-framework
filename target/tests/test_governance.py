"""Governance + reliability: policy violation -> event -> measured rate."""

from agentic_framework.platform.events import EventBus
from agentic_framework.platform.clock import FakeClock
from agentic_framework.platform.ids import DeterministicIds
from agentic_framework.governance.policy import PolicyEngine, DenyTermRule
from agentic_framework.reliability.tracker import ReliabilityTracker


def test_policy_violation_and_reliability():
    bus = EventBus()
    tracker = ReliabilityTracker(bus)
    engine = PolicyEngine(rules=[DenyTermRule(terms=["forbidden"])],
                          event_bus=bus, clock=FakeClock(), ids=DeterministicIds())

    assert engine.evaluate({"query": "search ok"}).allowed is True
    v = engine.evaluate({"query": "this is forbidden"})
    assert v.allowed is False and v.rule == "deny_term"

    snap = tracker.snapshot()
    assert snap["evaluations"] == 2.0
    assert snap["incidents"] == 1.0
    assert snap["policy_violation_rate"] == 0.5


if __name__ == "__main__":
    test_policy_violation_and_reliability()
    print("test_governance OK")
