"""a2a — agent-to-agent handoff (event-driven, idempotent, ordered).

New capability (DT-09; legacy was synchronous). A handoff is an event; the
target consumes it asynchronously and it appears as an edge in the provenance
graph (RF-03 / BR-MIGRAR-009). Idempotent by event_id; ordered by conversation.
"""

from .handoff import Conversation, A2AHandoff

__all__ = ["Conversation", "A2AHandoff"]
