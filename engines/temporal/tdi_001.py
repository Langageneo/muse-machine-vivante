"""
TDI-001 — Temporal Dynamics of Identity
Prototype: persistent temporal ledger, process-local monotonic duration,
wall-clock continuity, and restart-gap reconstruction.

This prototype measures temporal facts. It does NOT claim subjective time
experience, autonomous thought during downtime, or consciousness.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Any


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime) -> str:
    if dt.tzinfo is None:
        raise ValueError("Timestamps must be timezone-aware.")
    return dt.astimezone(timezone.utc).isoformat()


class TemporalLedger:
    def __init__(
        self,
        db_path: str | Path,
        wall_clock: Callable = utc_now,
        monotonic_clock: Callable = time.monotonic,
    ):
        self.db_path = str(db_path)
        self.wall_clock = wall_clock
        self.monotonic_clock = monotonic_clock
        self._process_started_mono = self.monotonic_clock()
        self._last_mono = self._process_started_mono
        self._session_id = str(uuid.uuid4())
        self._closed = False
        self._lock = threading.RLock()
        self._initialize()
        self._recover_and_start()

    def _connect(self):
        con = sqlite3.connect(self.db_path, timeout=10, check_same_thread=False)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("PRAGMA synchronous=NORMAL")
        con.execute("PRAGMA foreign_keys=ON")
        con.execute("PRAGMA busy_timeout=10000")
        return con

    @contextmanager
    def _connection(self):
        """Connexion fermée à coup sûr (le ``with con`` sqlite3 ne ferme pas :
        c'était la fuite TDI-001 corrigée en 0.9). Transaction via ``with con``."""
        con = self._connect()
        try:
            with con:
                yield con
        finally:
            con.close()

    def _ensure_open(self):
        if self._closed:
            raise RuntimeError("TemporalLedger fermé")

    def _initialize(self):
        with self._connection() as con:
            con.execute("PRAGMA journal_mode=WAL")
            con.executescript("""
                CREATE TABLE IF NOT EXISTS temporal_sessions (
                    session_id TEXT PRIMARY KEY,
                    started_at TEXT NOT NULL,
                    ended_at TEXT,
                    status TEXT NOT NULL,
                    process_elapsed_seconds REAL NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS temporal_events (
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id TEXT NOT NULL UNIQUE,
                    session_id TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    occurred_at TEXT NOT NULL,
                    monotonic_offset_seconds REAL NOT NULL,
                    payload_json TEXT NOT NULL,
                    FOREIGN KEY(session_id) REFERENCES temporal_sessions(session_id)
                );
                CREATE TABLE IF NOT EXISTS temporal_meta (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
            """)

    def _recover_and_start(self):
        now = iso(self.wall_clock())
        with self._connection() as con:
            previous = con.execute(
                "SELECT * FROM temporal_sessions WHERE status='running' "
                "ORDER BY started_at DESC LIMIT 1"
            ).fetchone()
            if previous:
                # A prior process did not close cleanly. We know the wall-clock
                # interval, but cannot claim it was active execution time.
                con.execute(
                    "UPDATE temporal_sessions SET status='interrupted', ended_at=? "
                    "WHERE session_id=?",
                    (now, previous["session_id"]),
                )
                con.execute(
                    "INSERT INTO temporal_events "
                    "(event_id, session_id, event_type, occurred_at, "
                    "monotonic_offset_seconds, payload_json) VALUES (?, ?, ?, ?, ?, ?)",
                    (str(uuid.uuid4()), previous["session_id"], "process_recovered",
                     now, 0.0, json.dumps({"previous_status": "running"})),
                )
            con.execute(
                "INSERT INTO temporal_sessions(session_id, started_at, status) "
                "VALUES (?, ?, 'running')",
                (self._session_id, now),
            )
            con.execute(
                "INSERT INTO temporal_meta(key,value) VALUES('last_observed_at',?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (now,),
            )

    def record_event(self, event_type: str, payload: dict[str, Any] | None = None):
        with self._lock:
            return self._record_event_locked(event_type, payload)

    def _record_event_locked(self, event_type: str, payload: dict[str, Any] | None = None):
        self._ensure_open()
        if not event_type or not isinstance(event_type, str):
            raise ValueError("event_type must be a non-empty string")
        payload = payload or {}
        # Ensure the payload is JSON-serializable before opening transaction.
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
        wall = self.wall_clock()
        mono = self.monotonic_clock()
        if mono < self._last_mono:
            raise RuntimeError("Monotonic clock moved backwards.")
        offset = mono - self._process_started_mono
        with self._connection() as con:
            con.execute(
                "INSERT INTO temporal_events "
                "(event_id,session_id,event_type,occurred_at,"
                "monotonic_offset_seconds,payload_json) VALUES(?,?,?,?,?,?)",
                (str(uuid.uuid4()), self._session_id, event_type, iso(wall), offset, encoded),
            )
            con.execute(
                "UPDATE temporal_sessions SET process_elapsed_seconds=? WHERE session_id=?",
                (offset, self._session_id),
            )
            con.execute(
                "INSERT INTO temporal_meta(key,value) VALUES('last_observed_at',?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (iso(wall),),
            )
        self._last_mono = mono

    def snapshot(self) -> dict:
        with self._lock:
            return self._snapshot_locked()

    def _snapshot_locked(self) -> dict:
        self._ensure_open()
        now = self.wall_clock()
        mono = self.monotonic_clock()
        if mono < self._last_mono:
            raise RuntimeError("Monotonic clock moved backwards.")
        with self._connection() as con:
            previous = con.execute(
                "SELECT started_at, ended_at, status FROM temporal_sessions "
                "WHERE session_id != ? ORDER BY rowid DESC LIMIT 1",
                (self._session_id,),
            ).fetchone()
            events = con.execute(
                "SELECT COUNT(*) AS n FROM temporal_events"
            ).fetchone()["n"]
            current = con.execute(
                "SELECT started_at FROM temporal_sessions WHERE session_id=?",
                (self._session_id,),
            ).fetchone()
        gap_seconds = None
        if previous and previous["ended_at"]:
            gap_seconds = max(
                0.0,
                (now - datetime.fromisoformat(previous["ended_at"])).total_seconds()
            )
        return {
            "session_id": self._session_id,
            "observed_at_utc": iso(now),
            "process_elapsed_seconds": mono - self._process_started_mono,
            "events_persisted": events,
            "current_session_started_at": current["started_at"],
            "previous_session": dict(previous) if previous else None,
            "previous_session_gap_seconds": gap_seconds,
            "claims": {
                "wall_clock_is_not_subjective_experience": True,
                "downtime_is_not_claimed_as_active_execution": True,
            },
        }

    def close(self):
        """Fermeture idempotente ; checkpoint WAL après la transaction."""
        with self._lock:
            if self._closed:
                return
            now = iso(self.wall_clock())
            elapsed = max(0.0, self.monotonic_clock() - self._process_started_mono)
            with self._connection() as con:
                con.execute(
                    "UPDATE temporal_sessions SET ended_at=?, status='closed', "
                    "process_elapsed_seconds=? WHERE session_id=?",
                    (now, elapsed, self._session_id),
                )
            self._closed = True
            if self.db_path != ":memory:":
                con = self._connect()
                try:
                    con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                finally:
                    con.close()

    def __enter__(self):
        self._ensure_open()
        return self

    def __exit__(self, *args):
        self.close()
