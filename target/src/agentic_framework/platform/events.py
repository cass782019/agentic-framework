"""In-process event bus for the event-driven async edges.

Synchronous, single-threaded dispatch in registration order → deterministic.
Idempotency by ``event_id`` per handler (a retried event is not processed
twice). Failed handlers land in a DLQ and can be retried, mirroring the
at-least-once semantics of a real broker without external dependencies — the
deterministic counterpart of the ``mcp`` real transport (BR-MIGRAR-010).
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any, Callable, Dict, List, Tuple


@dataclass(frozen=True)
class Event:
    """A domain event. ``event_id`` is the idempotency key."""

    event_id: str
    type: str
    actor: str
    payload: Dict[str, Any] = field(default_factory=dict)
    occurred_at: float = 0.0


Handler = Callable[[Event], None]


@dataclass
class Subscription:
    bus: "EventBus"
    event_type: str
    handler: Handler

    def cancel(self) -> None:
        self.bus._unsubscribe(self)


@dataclass
class _DeadLetter:
    event: Event
    handler: Handler          # the exact failing handler (identity, not name)
    error: str
    attempts: int


class EventBus:
    """Deterministic in-process pub/sub with idempotency and a DLQ."""

    def __init__(self, max_attempts: int = 3) -> None:
        self._subs: Dict[str, List[Handler]] = {}
        self._max_attempts = max_attempts
        # (event_id, handler-identity) already applied successfully.
        self._applied: set[Tuple[str, int]] = set()
        self.dead_letters: List[_DeadLetter] = []
        self.published: List[Event] = []

    # -- subscription ------------------------------------------------------- #

    def subscribe(self, event_type: str, handler: Handler) -> Subscription:
        self._subs.setdefault(event_type, []).append(handler)
        return Subscription(self, event_type, handler)

    def _unsubscribe(self, sub: Subscription) -> None:
        handlers = self._subs.get(sub.event_type, [])
        if sub.handler in handlers:
            handlers.remove(sub.handler)

    # -- publish ------------------------------------------------------------ #

    def publish(self, event: Event) -> None:
        """Dispatch to every subscriber of ``event.type`` (registration order).

        Idempotent per handler: re-publishing the same ``event_id`` does not
        re-apply a handler that already succeeded. A raising handler is routed
        to the DLQ (does not abort the suite — RN-14/BR-MIGRAR-008).
        """
        self.published.append(event)
        for handler in list(self._subs.get(event.type, [])):
            self._dispatch(event, handler)

    def _dispatch(self, event: Event, handler: Handler) -> None:
        key = (event.event_id, id(handler))
        if key in self._applied:
            return  # idempotent: already applied this event to this handler
        try:
            handler(event)
            self._applied.add(key)
        except Exception as exc:  # route to DLQ, keep going
            self.dead_letters.append(
                _DeadLetter(event=event, handler=handler, error=str(exc), attempts=1)
            )

    # -- DLQ retry ---------------------------------------------------------- #

    def retry_dead_letters(self) -> int:
        """Retry DLQ entries up to ``max_attempts``. Returns # still failing."""
        pending = self.dead_letters
        self.dead_letters = []
        for dl in pending:
            if dl.attempts >= self._max_attempts:
                self.dead_letters.append(dl)
                continue
            handler = dl.handler
            # Retry the EXACT handler that failed (identity), not every handler
            # that happens to share its __name__ — two distinct handlers with the
            # same name (e.g. _ingest on two instances) must not cross-apply.
            if handler not in self._subs.get(dl.event.type, []):
                # handler no longer subscribed: cannot retry; age it out.
                self.dead_letters.append(replace(dl, attempts=dl.attempts + 1))
                continue
            key = (dl.event.event_id, id(handler))
            if key in self._applied:
                continue
            try:
                handler(dl.event)
                self._applied.add(key)
            except Exception as exc:
                self.dead_letters.append(replace(dl, error=str(exc), attempts=dl.attempts + 1))
        return len(self.dead_letters)
