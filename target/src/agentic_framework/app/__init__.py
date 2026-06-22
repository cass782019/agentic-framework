"""app — end-to-end assembly wiring all capabilities over the event bus.

This is the composition root: it instantiates the bus and every consumer
(governance, reliability, knowledge, improvement) and the agent, then runs a
query through the full chain. Demonstrates the event-driven edges working
together — the integration the architecture implies.
"""

from .assembly import Application

__all__ = ["Application"]
