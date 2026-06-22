"""knowledge — persistence (knowledge stores). SQLite repository + outbox.

First persistence in the project (legacy had none). The repository abstracts
the store so Postgres is a drop-in later (RISK-006). Schema mirrors
target_data_model.md. Append-only / immutable rows.
"""

from .store import KnowledgeStore
from .publisher import KnowledgePublisher
from .relay import OutboxRelay

__all__ = ["KnowledgeStore", "KnowledgePublisher", "OutboxRelay"]
