"""Agent-to-agent handoff over the event bus."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from ..platform.clock import Clock, FakeClock
from ..platform.ids import IdGenerator, DeterministicIds
from ..platform.events import Event, EventBus


@dataclass
class Conversation:
    conv_id: str
    handoffs: List[Dict[str, Any]] = field(default_factory=list)


class A2AHandoff:
    """Publishes HandoffRequested and routes to a registered receiver.

    The receiver callback gets (to_actor, context) and returns a result; the
    coordinator then publishes HandoffCompleted. Reprocessing the same event_id
    is a no-op (idempotent), and per-conversation order is preserved by the bus.
    """

    def __init__(self, bus: EventBus, clock: Optional[Clock] = None,
                 ids: Optional[IdGenerator] = None) -> None:
        self._bus = bus
        self._clock: Clock = clock or FakeClock()
        self._ids: IdGenerator = ids or DeterministicIds()
        self.conversations: Dict[str, Conversation] = {}
        self._receivers: Dict[str, Callable[[str, Dict[str, Any]], Any]] = {}
        self._completed: set[str] = set()
        self._bus.subscribe("HandoffRequested", self._on_handoff)

    def register_receiver(self, actor: str, handler: Callable[[str, Dict[str, Any]], Any]) -> None:
        self._receivers[actor] = handler

    def request(self, conv_id: str, from_actor: str, to_actor: str,
                context: Dict[str, Any]) -> str:
        conv = self.conversations.setdefault(conv_id, Conversation(conv_id))
        event_id = self._ids.new("evt-")
        conv.handoffs.append({"event_id": event_id, "from": from_actor, "to": to_actor})
        self._bus.publish(Event(event_id=event_id, type="HandoffRequested", actor=from_actor,
                                payload={"conv_id": conv_id, "from": from_actor,
                                         "to": to_actor, "context": context},
                                occurred_at=self._clock.now()))
        return event_id

    def _on_handoff(self, event: Event) -> None:
        # Idempotent: a retried HandoffRequested must not double-process.
        if event.event_id in self._completed:
            return
        p = event.payload
        receiver = self._receivers.get(p["to"])
        if receiver is None:
            raise RuntimeError(f"no receiver registered for actor '{p['to']}'")
        result = receiver(p["to"], p["context"])
        self._completed.add(event.event_id)
        self._bus.publish(Event(event_id=self._ids.new("evt-"), type="HandoffCompleted",
                                actor=p["to"], payload={"conv_id": p["conv_id"], "result": result},
                                occurred_at=self._clock.now()))
