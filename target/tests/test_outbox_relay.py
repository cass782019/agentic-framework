"""OutboxRelay: durable replay rebuilds consumer state on a fresh bus (recovery)."""

from agentic_framework.knowledge.store import KnowledgeStore
from agentic_framework.knowledge.publisher import KnowledgePublisher
from agentic_framework.knowledge.relay import OutboxRelay
from agentic_framework.platform.events import EventBus, Event
from agentic_framework.reliability.tracker import ReliabilityTracker


def test_relay_replays_to_fresh_bus():
    store = KnowledgeStore(":memory:")
    bus1 = EventBus()
    KnowledgePublisher(store, bus1)  # journals JOURNALLED events to the outbox

    bus1.publish(Event("evt-1", "PolicyViolated", "app", {"rule": "injection_pattern", "detected_at": 1.0}, 1.0))
    bus1.publish(Event("evt-2", "PolicyViolated", "app", {"rule": "length", "detected_at": 2.0}, 2.0))
    bus1.publish(Event("evt-3", "TraceEnded", "agent-a", {"trace_id": "t1"}, 3.0))
    assert store.count("event_outbox") == 3
    assert len(store.unpublished()) == 3

    # recovery: fresh bus + new consumer; relay replays the durable log
    bus2 = EventBus()
    reliability = ReliabilityTracker(bus2)
    relay = OutboxRelay(store, bus2)

    assert relay.drain() == 3
    assert relay.pending() == 0
    assert len(store.unpublished()) == 0
    # reliability rebuilt from the durable log: 2 PolicyViolated incidents
    assert len(reliability.incidents) == 2

    # idempotent: nothing left to replay
    assert relay.drain() == 0
    store.close()


def test_relay_preserves_actor():
    store = KnowledgeStore(":memory:")
    bus1 = EventBus()
    KnowledgePublisher(store, bus1)
    bus1.publish(Event("evt-x", "TraceEnded", "agent-z", {"trace_id": "t9"}, 5.0))

    seen = []
    bus2 = EventBus()
    bus2.subscribe("TraceEnded", lambda e: seen.append(e.actor))
    OutboxRelay(store, bus2).drain()
    assert seen == ["agent-z"]  # actor survives the durable round-trip
    store.close()


if __name__ == "__main__":
    test_relay_replays_to_fresh_bus()
    test_relay_preserves_actor()
    print("test_outbox_relay OK")
