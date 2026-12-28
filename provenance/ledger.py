from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path
from dataclasses import replace

from .schemas import (
    ProvenanceEvent,
    EventType,
    EventSource,
    VerificationStatus,
)


class ProvenanceLedger:
    """SQLite append-only event ledger with a SHA-256 hash chain."""

    def __init__(self, db_path: str | Path):
        self.db_path = str(db_path)
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(self.db_path, timeout=10, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._closed = False
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA synchronous=FULL")
        self._conn.execute("PRAGMA foreign_keys=ON")
        self._conn.execute("PRAGMA busy_timeout=10000")
        self._initialize()

    def _initialize(self) -> None:
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS provenance_events (
                seq INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id TEXT NOT NULL UNIQUE,
                event_type TEXT NOT NULL,
                occurred_at TEXT NOT NULL,
                recorded_at TEXT NOT NULL,
                actor TEXT NOT NULL,
                source TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                artifact_refs_json TEXT NOT NULL,
                verification_status TEXT NOT NULL,
                previous_hash TEXT,
                event_hash TEXT NOT NULL
            );
            CREATE TRIGGER IF NOT EXISTS provenance_no_update
            BEFORE UPDATE ON provenance_events
            BEGIN
                SELECT RAISE(ABORT, "provenance events are append-only");
            END;
            CREATE TRIGGER IF NOT EXISTS provenance_no_delete
            BEFORE DELETE ON provenance_events
            BEGIN
                SELECT RAISE(ABORT, "provenance events are append-only");
            END;
            """
        )

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("ProvenanceLedger is closed")

    def append(self, event: ProvenanceEvent) -> ProvenanceEvent:
        with self._lock:
            return self._append_locked(event)

    def _append_locked(self, event: ProvenanceEvent) -> ProvenanceEvent:
        self._ensure_open()
        if not isinstance(event, ProvenanceEvent):
            raise TypeError("event must be a ProvenanceEvent")
        self._conn.execute("BEGIN IMMEDIATE")
        try:
            row = self._conn.execute(
                "SELECT event_hash FROM provenance_events ORDER BY seq DESC LIMIT 1"
            ).fetchone()
            previous_hash = row["event_hash"] if row else None
            sealed = replace(
                event, previous_hash=previous_hash, event_hash=None
            ).with_hash()
            self._conn.execute(
                """
                INSERT INTO provenance_events (
                    event_id, event_type, occurred_at, recorded_at, actor,
                    source, payload_json, artifact_refs_json,
                    verification_status, previous_hash, event_hash
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sealed.event_id,
                    sealed.event_type.value,
                    sealed.occurred_at,
                    sealed.recorded_at,
                    sealed.actor,
                    sealed.source.value,
                    json.dumps(sealed.payload, sort_keys=True, ensure_ascii=False, allow_nan=False),
                    json.dumps(sealed.artifact_refs, ensure_ascii=False),
                    sealed.verification_status.value,
                    sealed.previous_hash,
                    sealed.event_hash,
                ),
            )
            self._conn.commit()
            return sealed
        except Exception:
            self._conn.rollback()
            raise

    def list_events(self, limit: int | None = None, offset: int = 0) -> list[ProvenanceEvent]:
        self._ensure_open()
        if limit is not None and (not isinstance(limit, int) or isinstance(limit, bool) or limit < 1):
            raise ValueError("limit doit être un entier >= 1 ou None")
        if not isinstance(offset, int) or isinstance(offset, bool) or offset < 0:
            raise ValueError("offset doit être un entier >= 0")
        query = "SELECT * FROM provenance_events ORDER BY seq"
        params: tuple = ()
        if limit is not None:
            query += " LIMIT ? OFFSET ?"; params = (limit, offset)
        elif offset:
            query += " LIMIT -1 OFFSET ?"; params = (offset,)
        with self._lock:
            rows = self._conn.execute(query, params).fetchall()
        return [
            ProvenanceEvent(
                event_id=row["event_id"],
                event_type=EventType(row["event_type"]),
                occurred_at=row["occurred_at"],
                recorded_at=row["recorded_at"],
                actor=row["actor"],
                source=EventSource(row["source"]),
                payload=json.loads(row["payload_json"]),
                artifact_refs=tuple(json.loads(row["artifact_refs_json"])),
                verification_status=VerificationStatus(row["verification_status"]),
                previous_hash=row["previous_hash"],
                event_hash=row["event_hash"],
            )
            for row in rows
        ]

    def verify_chain(self) -> bool:
        self._ensure_open()
        previous_hash = None
        try:
            for event in self.list_events():
                if event.previous_hash != previous_hash or not event.verify_hash():
                    return False
                previous_hash = event.event_hash
            return True
        except (TypeError, ValueError, KeyError, json.JSONDecodeError):
            return False

    def count(self) -> int:
        self._ensure_open()
        with self._lock:
            row = self._conn.execute(
                "SELECT COUNT(*) AS total FROM provenance_events"
            ).fetchone()
        return int(row["total"])

    def close(self) -> None:
        """Fermeture idempotente ; checkpoint WAL (TRUNCATE) si base fichier."""
        with self._lock:
            if self._closed:
                return
            self._closed = True
            try:
                if self.db_path != ":memory:":
                    try:
                        self._conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                    except sqlite3.Error:
                        pass  # checkpoint best-effort
            finally:
                self._conn.close()

    def __enter__(self):
        self._ensure_open()
        return self

    def __exit__(self, exc_type, exc, traceback):
        self.close()
