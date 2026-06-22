"""platform — cross-cutting infrastructure shared by all capabilities.

Provides deterministic ids, a swappable clock and an in-process event bus
(with idempotency + DLQ) for the event-driven async edges. Everything here is
designed so the *deterministic* mode produces byte-identical runs (the parity
oracle of the Big Bang cutover).
"""

from .ids import IdGenerator, DeterministicIds, RandomIds
from .clock import Clock, FakeClock, RealClock
from .events import Event, EventBus, Subscription

__all__ = [
    "IdGenerator",
    "DeterministicIds",
    "RandomIds",
    "Clock",
    "FakeClock",
    "RealClock",
    "Event",
    "EventBus",
    "Subscription",
]
