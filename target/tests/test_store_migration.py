"""Forward migration: a file DB with the old 5-column event_outbox upgrades."""

import os
import sqlite3
import tempfile

from agentic_framework.knowledge.store import KnowledgeStore

_OLD_OUTBOX = (
    "CREATE TABLE event_outbox ("
    "event_id TEXT PRIMARY KEY, type TEXT NOT NULL, payload_json TEXT NOT NULL, "
    "occurred_at REAL NOT NULL, published INTEGER NOT NULL DEFAULT 0)"
)


def test_old_db_gets_actor_column():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    try:
        # simulate a DB created by the previous (5-column) schema
        c = sqlite3.connect(path)
        c.execute(_OLD_OUTBOX)
        c.execute("INSERT INTO event_outbox VALUES ('old-1','TraceEnded','{}',1.0,0)")
        c.commit()
        c.close()

        # open with the current store → migration adds `actor`; enqueue works
        store = KnowledgeStore(path)
        store.enqueue("new-1", "PolicyViolated", {"rule": "x"}, 2.0, actor="agent-a")
        rows = {r["event_id"]: r for r in store.unpublished()}
        assert rows["new-1"]["actor"] == "agent-a"          # new row carries actor
        assert rows["old-1"]["actor"] == ""                 # legacy NULL coerced to "" on read
        store.close()
    finally:
        os.remove(path)


if __name__ == "__main__":
    test_old_db_gets_actor_column()
    print("test_store_migration OK")
