"""OutboxRelay — drains the durable outbox into a bus (at-least-once / recovery).

The outbox is the durable event log written by KnowledgePublisher. The relay
replays not-yet-published events onto a target bus, then marks them published.

Use cases:
- Recovery: after a restart, replay onto a FRESH bus to rebuild consumer state
  (reliability, improvement) from the durable log.
- Late subscribers: a consumer added after events occurred gets them on replay.

Idempotent downstream: the bus dedups by event_id and consumers track seen ids,
so a redelivery never double-applies on the same bus; on a fresh bus, handlers
run once. Re-journaling is a no-op (outbox PK is the event_id).
"""

from __future__ import annotations

from ..platform.events import Event, EventBus
from .store import KnowledgeStore


class OutboxRelay:
    def __init__(self, store: KnowledgeStore, bus: EventBus) -> None:
        self.store = store
        self.bus = bus

    def pending(self) -> int:
        return len(self.store.unpublished())

    def drain(self) -> int:
        """Replay all unpublished outbox events to the bus. Returns # delivered.

        Marks an event published ONLY when every subscriber accepted it. The bus
        swallows a raising handler into its DLQ instead of raising, so we detect
        a failed delivery by a growth in ``bus.dead_letters`` and leave that row
        unpublished — a later drain (after the consumer is fixed) replays it,
        preserving at-least-once instead of silently dropping it."""
        # Relies on the documented single-threaded EventBus contract: drain runs
        # on one thread and nothing else publishes concurrently, so the
        # before/after dead_letters delta isolates THIS event's delivery. (A
        # concurrent publisher would violate that contract — the bus is not
        # thread-safe by design; coordination forbids a bus under threads.)
        n = 0
        for rec in self.store.unpublished():
            before = len(self.bus.dead_letters)
            self.bus.publish(Event(
                event_id=rec["event_id"], type=rec["type"], actor=rec.get("actor", ""),
                payload=rec["payload"], occurred_at=rec["occurred_at"]))
            if len(self.bus.dead_letters) == before:  # every handler succeeded
                self.store.mark_published(rec["event_id"])
                n += 1
        return n
