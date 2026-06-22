"""KnowledgePublisher — bridges the event bus to the knowledge store.

Journals lifecycle / governance / a2a events into the durable outbox (the
event log) and persists rich objects (traces, experiment summaries) into their
tables. This is what wires the event-driven edges to persistence (the missing
link flagged in the handoff).
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from ..platform.events import Event, EventBus
from ..provenance.model import ExecutionTrace
from .store import KnowledgeStore

# Events worth journaling durably (per-node NodeRecorded is intentionally omitted
# — too granular; the full graph is persisted via persist_trace()).
_JOURNALLED = ("TraceEnded", "ErrorRecorded", "ExperimentCompleted",
               "PolicyViolated", "HandoffCompleted")


class KnowledgePublisher:
    def __init__(self, store: KnowledgeStore, bus: EventBus) -> None:
        self.store = store
        self.bus = bus
        self._subs = [bus.subscribe(t, self._journal) for t in _JOURNALLED]

    def _journal(self, event: Event) -> None:
        self.store.enqueue(event.event_id, event.type, event.payload, event.occurred_at,
                           actor=event.actor)

    # rich persistence (called with the in-memory objects) ------------------ #

    def persist_trace(self, trace: ExecutionTrace) -> None:
        self.store.save_trace(trace)

    def persist_experiment(self, item_id: str, summary: Dict[str, Any], created_at: float) -> None:
        self.store.store_item(item_id, "experiment_summary", summary, created_at)

    def journalled_types(self) -> List[str]:
        return list(_JOURNALLED)

    def close(self) -> None:
        for s in self._subs:
            s.cancel()
