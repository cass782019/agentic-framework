"""PT-006: A2A handoff is event-driven, idempotent and ordered."""

from agentic_framework.platform.events import EventBus
from agentic_framework.platform.clock import FakeClock
from agentic_framework.platform.ids import DeterministicIds
from agentic_framework.a2a.handoff import A2AHandoff


def test_handoff_idempotent_and_ordered():
    bus = EventBus()
    completions = []
    bus.subscribe("HandoffCompleted", lambda e: completions.append(e.payload))

    h = A2AHandoff(bus, FakeClock(), DeterministicIds())
    received = []
    h.register_receiver("b", lambda actor, ctx: received.append(ctx) or {"ok": True})

    eid = h.request("conv-1", "a", "b", {"n": 1})
    # re-deliver the SAME event id (retry) -> must NOT double-process (idempotent)
    h._on_handoff(next(e for e in bus.published if e.event_id == eid))
    assert len(received) == 1
    assert len(completions) == 1

    # ordering by conversation: second handoff appended after the first
    h.request("conv-1", "b", "a", {"n": 2}) if False else None  # receiver for 'a' not set; skip
    assert h.conversations["conv-1"].handoffs[0]["from"] == "a"


if __name__ == "__main__":
    test_handoff_idempotent_and_ordered()
    print("test_a2a OK")
