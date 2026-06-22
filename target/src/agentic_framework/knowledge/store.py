"""SQLite knowledge store + outbox. Schema = target_data_model.md."""

from __future__ import annotations

import json
import sqlite3
import threading
from typing import Any, Dict, List, Optional

from ..provenance.model import ExecutionTrace

_SCHEMA = """
CREATE TABLE IF NOT EXISTS traces (
    trace_id TEXT PRIMARY KEY, actor_id TEXT NOT NULL, metadata TEXT,
    started_at REAL NOT NULL, ended_at REAL, duration_s REAL);
CREATE TABLE IF NOT EXISTS provenance_nodes (
    node_id TEXT PRIMARY KEY, trace_id TEXT NOT NULL REFERENCES traces(trace_id),
    event_type TEXT NOT NULL, agent_id TEXT, transport TEXT,
    input_json TEXT, output_json TEXT, is_error INTEGER NOT NULL DEFAULT 0,
    error_msg TEXT, ts_epoch REAL NOT NULL, ts_iso TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS provenance_edges (
    trace_id TEXT NOT NULL REFERENCES traces(trace_id),
    parent_id TEXT NOT NULL, child_id TEXT NOT NULL,
    PRIMARY KEY (parent_id, child_id));
CREATE TABLE IF NOT EXISTS experiment_runs (
    run_id TEXT PRIMARY KEY, started_at REAL NOT NULL, repeats INTEGER NOT NULL,
    transports TEXT NOT NULL, summary_json TEXT);
CREATE TABLE IF NOT EXISTS samples (
    sample_id TEXT PRIMARY KEY, run_id TEXT NOT NULL REFERENCES experiment_runs(run_id),
    scenario TEXT NOT NULL, agent_type TEXT NOT NULL, transport TEXT NOT NULL,
    sample_index INTEGER NOT NULL, exec_time_s REAL, steps INTEGER,
    trace_nodes INTEGER, trace_edges INTEGER, errors INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS knowledge_items (
    item_id TEXT PRIMARY KEY, kind TEXT NOT NULL, version INTEGER NOT NULL DEFAULT 1,
    payload_json TEXT NOT NULL, created_at REAL NOT NULL, UNIQUE (kind, version));
CREATE TABLE IF NOT EXISTS policy_violations (
    violation_id TEXT PRIMARY KEY, action_ref TEXT NOT NULL, rule TEXT NOT NULL,
    detected_at REAL NOT NULL, resolved_at REAL);
CREATE TABLE IF NOT EXISTS event_outbox (
    event_id TEXT PRIMARY KEY, type TEXT NOT NULL, actor TEXT, payload_json TEXT NOT NULL,
    occurred_at REAL NOT NULL, published INTEGER NOT NULL DEFAULT 0);
CREATE INDEX IF NOT EXISTS idx_outbox_pending
    ON event_outbox(published, occurred_at, event_id);
"""


class KnowledgeStore:
    def __init__(self, path: str = ":memory:") -> None:
        # check_same_thread=False + a process-wide lock: the durable store may be
        # journaled from a bus dispatch running on a different thread (relay /
        # off-thread publish). The lock serializes access so the single
        # connection is never used concurrently (avoids sqlite3.ProgrammingError
        # and 'database is locked').
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._lock = threading.RLock()
        self._conn.execute("PRAGMA foreign_keys=ON")
        self._conn.executescript(_SCHEMA)
        self._migrate()
        self._conn.commit()

    def _migrate(self) -> None:
        """Lightweight forward migrations for DBs created by an older schema.

        CREATE TABLE IF NOT EXISTS does not add columns to a pre-existing table,
        so a file DB from a prior version keeps the old shape. Add missing
        columns idempotently (the column lands at the end — enqueue uses named
        columns, so position does not matter)."""
        cols = {r[1] for r in self._conn.execute("PRAGMA table_info(event_outbox)").fetchall()}
        if "actor" not in cols:
            try:
                self._conn.execute("ALTER TABLE event_outbox ADD COLUMN actor TEXT")
                self._conn.commit()
            except sqlite3.OperationalError as exc:
                # Only swallow the race where another process already added it;
                # re-raise real failures (locked, I/O, corrupt) instead of masking.
                # ("duplicate column" on modern SQLite; "already has column" pre-3.25.)
                msg = str(exc).lower()
                if "duplicate column" not in msg and "already" not in msg:
                    raise

    # -- traces (append-only) ---------------------------------------------- #

    def save_trace(self, trace: ExecutionTrace) -> None:
        with self._lock:
            c = self._conn
            c.execute("INSERT OR IGNORE INTO traces VALUES (?,?,?,?,?,?)",
                      (trace.trace_id, trace.actor_id, json.dumps(trace.metadata),
                       trace.start_time, trace.end_time, trace.duration_seconds))
            for n in trace.nodes:
                c.execute("INSERT OR IGNORE INTO provenance_nodes VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                          (n.node_id, trace.trace_id, n.event_type.value, n.agent_id, n.transport,
                           json.dumps(n.input_data), json.dumps(n.output_data),
                           1 if n.is_error else 0, n.error, n.ts_epoch, n.ts_iso))
            for e in trace.edges:
                c.execute("INSERT OR IGNORE INTO provenance_edges VALUES (?,?,?)",
                          (trace.trace_id, e.parent_id, e.child_id))
            c.commit()

    # -- knowledge items (immutable, versioned) ---------------------------- #

    def store_item(self, item_id: str, kind: str, payload: Dict[str, Any],
                   created_at: float, version: int = 1) -> None:
        with self._lock:
            self._conn.execute("INSERT OR IGNORE INTO knowledge_items VALUES (?,?,?,?,?)",
                               (item_id, kind, version, json.dumps(payload), created_at))
            self._conn.commit()

    def retrieve(self, kind: str) -> List[Dict[str, Any]]:
        with self._lock:
            cur = self._conn.execute(
                "SELECT payload_json FROM knowledge_items WHERE kind=? ORDER BY version", (kind,))
            return [json.loads(r[0]) for r in cur.fetchall()]

    # -- outbox (event-driven, at-least-once) ------------------------------ #

    def enqueue(self, event_id: str, type_: str, payload: Dict[str, Any], occurred_at: float,
                actor: str = "") -> None:
        # Named columns: robust to a migrated table where `actor` was appended last.
        with self._lock:
            self._conn.execute(
                "INSERT OR IGNORE INTO event_outbox "
                "(event_id, type, actor, payload_json, occurred_at, published) VALUES (?,?,?,?,?,0)",
                (event_id, type_, actor, json.dumps(payload), occurred_at))
            self._conn.commit()

    def unpublished(self) -> List[Dict[str, Any]]:
        with self._lock:
            cur = self._conn.execute(
                "SELECT event_id, type, actor, payload_json, occurred_at "
                "FROM event_outbox WHERE published=0 ORDER BY occurred_at, event_id")
            # Coerce a NULL actor (pre-migration rows) to "" so consumers always get
            # a str — Event.actor is typed str, and "" vs NULL stays uniform on read.
            return [{"event_id": r[0], "type": r[1], "actor": r[2] or "",
                     "payload": json.loads(r[3]), "occurred_at": r[4]}
                    for r in cur.fetchall()]

    def mark_published(self, event_id: str) -> None:
        with self._lock:
            self._conn.execute("UPDATE event_outbox SET published=1 WHERE event_id=?", (event_id,))
            self._conn.commit()

    def count(self, table: str) -> int:
        # table is from a fixed internal allowlist (no user input)
        allowed = {"traces", "provenance_nodes", "provenance_edges", "experiment_runs",
                   "samples", "knowledge_items", "policy_violations", "event_outbox"}
        if table not in allowed:
            raise ValueError(f"unknown table {table!r}")
        with self._lock:
            return self._conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]

    def close(self) -> None:
        with self._lock:
            self._conn.close()
