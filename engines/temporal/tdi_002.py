"""
TDI-002 — Temporal Dynamics Engine
Deterministic temporal state derived from an append-only event ledger.

Measures:
- wall-clock elapsed time,
- process-local active execution time,
- time since last recorded user interaction,
- deadline proximity / overdue status,
- continuity state across clean shutdown and crash recovery.

No claim of subjective experience or autonomous processing during downtime.
"""
from __future__ import annotations

import json
import math
import sqlite3
import threading
import time
import uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path
from contextlib import contextmanager
from typing import Callable, Any


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def to_utc_iso(value: datetime) -> str:
    if value.tzinfo is None:
        raise ValueError("Datetime must be timezone-aware")
    return value.astimezone(timezone.utc).isoformat()


def parse_dt(value: str) -> datetime:
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("Persisted timestamp has no timezone")
    return dt.astimezone(timezone.utc)


class TemporalDynamicsEngine:
    def __init__(
        self,
        db_path: str | Path,
        wall_clock: Callable[[], datetime] = utc_now,
        monotonic_clock: Callable[[], float] = time.monotonic,
        pressure_horizon_seconds: float = 86400.0,
        *,
        user_id: str,
        lease_seconds: float = 90.0,
    ):
        if not isinstance(lease_seconds, (int, float)) or isinstance(lease_seconds, bool) or not math.isfinite(lease_seconds) or lease_seconds <= 0:
            raise ValueError("lease_seconds must be a finite positive number")
        if pressure_horizon_seconds <= 0:
            raise ValueError("pressure_horizon_seconds must be positive")
        if not isinstance(user_id, str) or not user_id.strip():
            raise ValueError("user_id must be a non-empty string")
        self.user_id = user_id.strip()
        self._closed = False
        self.db_path = str(db_path)
        self.wall_clock = wall_clock
        self.monotonic_clock = monotonic_clock
        self.pressure_horizon_seconds = float(pressure_horizon_seconds)
        self.lease_seconds = float(lease_seconds)
        self.session_id = str(uuid.uuid4())
        self._lock = threading.RLock()
        self._mono_start = self.monotonic_clock()
        self._last_mono = self._mono_start
        self._initialize()
        self._start_session()

    def _connect(self):
        con = sqlite3.connect(self.db_path, timeout=10, check_same_thread=False)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("PRAGMA synchronous=NORMAL")
        con.execute("PRAGMA foreign_keys=ON")
        con.execute("PRAGMA busy_timeout=10000")
        return con

    def _ensure_open(self):
        if self._closed:
            raise RuntimeError("Temporal engine is closed")

    @contextmanager
    def _connection(self, immediate: bool = False):
        con = self._connect()
        try:
            if immediate:
                con.execute("BEGIN IMMEDIATE")
            with con:
                yield con
        finally:
            con.close()

    def _initialize(self):
        with self._connection() as con:
            con.execute("PRAGMA journal_mode=WAL")
            con.executescript("""
                CREATE TABLE IF NOT EXISTS sessions(
                    session_id TEXT PRIMARY KEY,
                    started_at TEXT NOT NULL,
                    ended_at TEXT,
                    status TEXT NOT NULL,
                    active_seconds REAL NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS events(
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id TEXT NOT NULL UNIQUE,
                    session_id TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    occurred_at TEXT NOT NULL,
                    monotonic_offset REAL NOT NULL,
                    payload TEXT NOT NULL,
                    FOREIGN KEY(session_id) REFERENCES sessions(session_id)
                );
            """)
            session_columns = {r[1] for r in con.execute("PRAGMA table_info(sessions)")}
            event_columns = {r[1] for r in con.execute("PRAGMA table_info(events)")}
            if "user_id" not in session_columns:
                con.execute("ALTER TABLE sessions ADD COLUMN user_id TEXT")
            if "user_id" not in event_columns:
                con.execute("ALTER TABLE events ADD COLUMN user_id TEXT")
            if "last_heartbeat_at" not in session_columns:
                con.execute("ALTER TABLE sessions ADD COLUMN last_heartbeat_at TEXT")
            if "lease_expires_at" not in session_columns:
                con.execute("ALTER TABLE sessions ADD COLUMN lease_expires_at TEXT")
            con.execute("CREATE INDEX IF NOT EXISTS idx_sessions_user_started ON sessions(user_id, started_at)")
            con.execute("CREATE INDEX IF NOT EXISTS idx_events_user_seq ON events(user_id, seq)")
            con.execute("DROP INDEX IF EXISTS idx_one_running_session_per_user")
            con.execute("CREATE INDEX IF NOT EXISTS idx_sessions_user_status ON sessions(user_id, status)")

    def _start_session(self):
        now_dt = self.wall_clock()
        now = to_utc_iso(now_dt)
        lease_expires_at = to_utc_iso(now_dt + timedelta(seconds=self.lease_seconds))
        with self._connection(immediate=True) as con:
            con.execute(
                "UPDATE sessions SET status=? , ended_at=? WHERE status=? AND user_id=? AND (lease_expires_at IS NULL OR lease_expires_at<=?)",
                ("interrupted", now, "running", self.user_id, now),
            )
            con.execute(
                "INSERT INTO sessions(session_id,started_at,status,user_id,last_heartbeat_at,lease_expires_at) VALUES(?,?,?,?,?,?)",
                (self.session_id, now, "running", self.user_id, now, lease_expires_at),
            )
            self._append_in_transaction(con, "process_started", {"recovered": True})

    def _append_in_transaction(self, con, event_type: str, payload: dict):
        now = self.wall_clock()
        now_iso = to_utc_iso(now)
        mono = self.monotonic_clock()
        if mono < self._last_mono:
            raise RuntimeError("Monotonic clock moved backwards")
        lease_expires_at = to_utc_iso(now + timedelta(seconds=self.lease_seconds))
        cursor = con.execute(
            "UPDATE sessions SET last_heartbeat_at=?, lease_expires_at=? WHERE session_id=? AND user_id=? AND status=? AND lease_expires_at>?",
            (now_iso, lease_expires_at, self.session_id, self.user_id, "running", now_iso),
        )
        if cursor.rowcount != 1:
            raise RuntimeError("Session lease expired or session is no longer owned")
        con.execute(
            "INSERT INTO events(event_id,session_id,event_type,occurred_at,monotonic_offset,payload,user_id) VALUES(?,?,?,?,?,?,?)",
            (str(uuid.uuid4()), self.session_id, event_type, now_iso, mono - self._mono_start, json.dumps(payload, sort_keys=True, separators=(",", ":")), self.user_id),
        )
        self._last_mono = mono

    def heartbeat(self):
        with self._lock:
            return self._heartbeat_locked()

    def _heartbeat_locked(self):
        self._ensure_open()
        now = to_utc_iso(self.wall_clock())
        mono = self.monotonic_clock()
        if mono < self._last_mono:
            raise RuntimeError("Monotonic clock moved backwards")
        expires = to_utc_iso(parse_dt(now) + timedelta(seconds=self.lease_seconds))
        with self._connection(immediate=True) as con:
            cursor = con.execute("UPDATE sessions SET last_heartbeat_at=?, lease_expires_at=? WHERE session_id=? AND user_id=? AND status=? AND lease_expires_at>?", (now, expires, self.session_id, self.user_id, "running", now))
            if cursor.rowcount != 1:
                raise RuntimeError("Session lease expired or session is no longer owned")
        self._last_mono = mono
    def record_event(self, event_type: str, payload: dict | None = None):
        self._ensure_open()
        if not isinstance(event_type, str) or not event_type.strip():
            raise ValueError("event_type must be a non-empty string")
        payload = payload or {}
        # Validate JSON before opening the transaction.
        json.dumps(payload, allow_nan=False)
        with self._lock, self._connection() as con:
            self._append_in_transaction(con, event_type, payload)

    def record_interaction(self, user_id: str, details: dict | None = None):
        if not isinstance(user_id, str) or not user_id.strip():
            raise ValueError("user_id is required")
        if user_id.strip() != self.user_id:
            raise PermissionError("user_id does not match this temporal engine")
        if details is not None and not isinstance(details, dict):
            raise TypeError("details must be a dictionary")
        payload = {"user_id": self.user_id, "details": details or {}}
        self.record_event("user_interaction", payload)

    def register_deadline(
        self, deadline_id: str, due_at: datetime, label: str,
        importance: float = 1.0
    ):
        if not deadline_id or not label:
            raise ValueError("deadline_id and label are required")
        if not 0.0 <= importance <= 1.0:
            raise ValueError("importance must be between 0 and 1")
        self.record_event("deadline_registered", {
            "deadline_id": deadline_id,
            "due_at": to_utc_iso(due_at),
            "label": label,
            "importance": importance,
        })

    def _events(self):
        with self._connection() as con:
            return [dict(row) for row in con.execute(
                "SELECT * FROM events WHERE user_id=? ORDER BY seq ASC",
                (self.user_id,),
            ).fetchall()]

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return self._snapshot_locked()

    def _snapshot_locked(self) -> dict[str, Any]:
        self._ensure_open()
        now = self.wall_clock()
        mono = self.monotonic_clock()
        if mono < self._last_mono:
            raise RuntimeError("Monotonic clock moved backwards")
        events = self._events()
        interactions = [
            e for e in events if e["event_type"] == "user_interaction"
        ]
        last_interaction = (
            parse_dt(interactions[-1]["occurred_at"]) if interactions else None
        )
        absence = (
            max(0.0, (now - last_interaction).total_seconds())
            if last_interaction else None
        )

        deadlines = {}
        for event in events:
            if event["event_type"] == "deadline_registered":
                p = json.loads(event["payload"])
                deadlines[p["deadline_id"]] = p

        deadline_states = []
        for item in deadlines.values():
            due = parse_dt(item["due_at"])
            remaining = (due - now).total_seconds()
            overdue = remaining < 0
            proximity = 1.0 if overdue else max(
                0.0, 1.0 - remaining / self.pressure_horizon_seconds
            )
            pressure = round(proximity * float(item["importance"]), 6)
            deadline_states.append({
                "deadline_id": item["deadline_id"],
                "label": item["label"],
                "due_at": item["due_at"],
                "seconds_remaining": round(remaining, 3),
                "overdue": overdue,
                "pressure": pressure,
            })

        with self._connection() as con:
            sessions = [dict(r) for r in con.execute(
                "SELECT * FROM sessions WHERE user_id=? ORDER BY rowid ASC",
                (self.user_id,),
            ).fetchall()]

        prior_sessions = [s for s in sessions if s["session_id"] != self.session_id]
        current = next((s for s in sessions if s["session_id"] == self.session_id), None)
        if current is None:
            raise RuntimeError("Current session is missing from this user temporal history")
        current_active = max(0.0, mono - self._mono_start)
        completed_active = sum(float(s["active_seconds"]) for s in prior_sessions
                               if s["status"] == "closed")
        total_active = completed_active + current_active

        completed_sessions = [
            s for s in prior_sessions
            if s["status"] in ("closed", "interrupted") and s["ended_at"]
        ]
        previous = max(
            completed_sessions,
            key=lambda s: parse_dt(s["ended_at"]),
            default=None,
        )
        gap = None
        if previous:
            gap = max(
                0.0,
                (parse_dt(current["started_at"]) - parse_dt(previous["ended_at"])).total_seconds(),
            )

        if previous and previous["status"] == "interrupted":
            continuity = "recovered_after_interruption"
        elif previous:
            continuity = "resumed_after_clean_shutdown"
        else:
            continuity = "first_recorded_session"

        overdue_count = sum(1 for d in deadline_states if d["overdue"])
        max_pressure = max((d["pressure"] for d in deadline_states), default=0.0)

        return {
            "observed_at_utc": to_utc_iso(now),
            "user_id": self.user_id,
            "continuity_state": continuity,
            "session_gap_seconds": round(gap, 3) if gap is not None else None,
            "session_id": self.session_id,
            "elapsed_since_session_start_seconds": round(current_active, 3),
            "active_time_total_seconds": round(total_active, 3),
            "absence_duration_seconds": round(absence, 3) if absence is not None else None,
            "last_interaction_at": to_utc_iso(last_interaction) if last_interaction else None,
            "temporal_pressure": max_pressure,
            "overdue_deadline_count": overdue_count,
            "anticipated_events": deadline_states,
            "event_count": len(events),
            "state_revision": len(events),
            "interpretation": {
                "pressure_is_a_policy_metric_not_an_emotion": True,
                "downtime_is_not_counted_as_active_execution": True,
                "subjective_time_experience_is_not_established": True,
            },
        }

    def close(self):
        with self._lock:
            return self._close_locked()

    def _close_locked(self):
        if self._closed:
            return
        with self._connection(immediate=True) as con:
            row = con.execute("SELECT status FROM sessions WHERE session_id=? AND user_id=?", (self.session_id, self.user_id)).fetchone()
            if row is None or row["status"] != "running":
                raise RuntimeError("Owned running session was not found during close")
            now = to_utc_iso(self.wall_clock())
            mono = self.monotonic_clock()
            if mono < self._last_mono:
                raise RuntimeError("Monotonic clock moved backwards")
            elapsed = max(0.0, mono - self._mono_start)
            con.execute("INSERT INTO events(event_id,session_id,event_type,occurred_at,monotonic_offset,payload,user_id) VALUES(?,?,?,?,?,?,?)", (str(uuid.uuid4()), self.session_id, "process_stopped", now, mono - self._mono_start, json.dumps({}, sort_keys=True, separators=(",", ":")), self.user_id))
            cursor = con.execute("UPDATE sessions SET ended_at=?, status=?, active_seconds=? WHERE session_id=? AND user_id=? AND status=?", (now, "closed", elapsed, self.session_id, self.user_id, "running"))
            if cursor.rowcount != 1:
                raise RuntimeError("Owned running session was not found during close")
            self._last_mono = mono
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
