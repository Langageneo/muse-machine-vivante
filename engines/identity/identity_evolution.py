from __future__ import annotations

import hashlib
import json
import math
import sqlite3
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable


@dataclass(frozen=True)
class InstanceIdentity:
    instance_id: str
    model_id: str
    created_at: str
    configuration: dict[str, Any]


@dataclass(frozen=True)
class IdentityEvent:
    event_id: int
    instance_id: str
    revision: int
    event_type: str
    occurred_at: str
    recorded_at: str
    payload: dict[str, Any]
    previous_hash: str
    event_hash: str


class IdentityEvolutionEngine:
    def __init__(self, database_path: str | Path, clock: Callable[[], datetime] | None = None):
        self.database_path = Path(database_path)
        if str(database_path) != ":memory:":
            self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.lock = threading.RLock()
        self._closed = False
        self.db = sqlite3.connect(str(self.database_path), timeout=10, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode = WAL")
        self.db.execute("PRAGMA synchronous = FULL")
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.execute("PRAGMA busy_timeout = 10000")
        self._initialize()

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("IdentityEvolutionEngine fermé")

    @staticmethod
    def _normalize(value: datetime, name: str = "clock()") -> str:
        if not isinstance(value, datetime):
            raise TypeError(f"{name} doit renvoyer un datetime aware")
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError(f"{name} naïf rejeté : fuseau horaire obligatoire")
        return value.astimezone(timezone.utc).isoformat()

    @classmethod
    def _normalize_iso(cls, value: str, name: str = "occurred_at") -> str:
        if not isinstance(value, str):
            raise TypeError(f"{name} doit être une chaîne ISO 8601 aware")
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError(f"{name} ISO 8601 invalide: {value!r}") from exc
        return cls._normalize(parsed, name)

    def _now(self) -> str:
        return self._normalize(self.clock())

    def _initialize(self) -> None:
        with self.lock:
            self.db.executescript("""
                CREATE TABLE IF NOT EXISTS identities (
                    instance_id TEXT PRIMARY KEY,
                    model_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    configuration TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS identity_events (
                    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    instance_id TEXT NOT NULL,
                    revision INTEGER NOT NULL,
                    event_type TEXT NOT NULL,
                    occurred_at TEXT NOT NULL,
                    recorded_at TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    previous_hash TEXT NOT NULL,
                    event_hash TEXT NOT NULL,
                    FOREIGN KEY(instance_id) REFERENCES identities(instance_id),
                    UNIQUE(instance_id, revision)
                );
                CREATE INDEX IF NOT EXISTS idx_identity_events_instance_revision
                ON identity_events(instance_id, revision);
                CREATE TRIGGER IF NOT EXISTS identity_events_no_update
                BEFORE UPDATE ON identity_events
                BEGIN SELECT RAISE(ABORT, "append-only event"); END;
                CREATE TRIGGER IF NOT EXISTS identity_events_no_delete
                BEFORE DELETE ON identity_events
                BEGIN SELECT RAISE(ABORT, "append-only event"); END;
                CREATE TRIGGER IF NOT EXISTS identities_no_update
                BEFORE UPDATE ON identities
                BEGIN SELECT RAISE(ABORT, "immutable identity"); END;
                CREATE TRIGGER IF NOT EXISTS identities_no_delete
                BEFORE DELETE ON identities
                BEGIN SELECT RAISE(ABORT, "immutable identity"); END;
            """)


    @staticmethod
    def _validate_json_value(value: Any, path: str = "root", _active: set[int] | None = None, _depth: int = 0) -> None:
        active = _active if _active is not None else set()
        max_depth = 64
        if _depth > max_depth:
            raise ValueError(f"Maximum JSON nesting depth exceeded at {path}")
        if value is None or type(value) in (str, bool, int):
            return
        if type(value) is float:
            if not math.isfinite(value):
                raise ValueError(f"Non-finite number at {path}")
            return
        if type(value) in (list, dict):
            oid = id(value)
            if oid in active:
                raise ValueError(f"Circular reference detected at {path}")
            active.add(oid)
            try:
                if type(value) is list:
                    for index, item in enumerate(value):
                        IdentityEvolutionEngine._validate_json_value(item, f"{path}[{index}]", active, _depth + 1)
                    return
                for key, item in value.items():
                    if type(key) is not str:
                        raise ValueError(f"JSON object key must be a string at {path}")
                    IdentityEvolutionEngine._validate_json_value(item, f"{path}.{key}", active, _depth + 1)
                return
            finally:
                active.remove(oid)
        raise ValueError(f"Unsupported JSON type at {path}: {type(value).__name__}")
    @staticmethod
    def _reject_json_constant(value: str) -> None:
        raise ValueError(f"Invalid JSON constant: {value}")

    @staticmethod
    def _canonical(data: dict[str, Any]) -> bytes:
        IdentityEvolutionEngine._validate_json_value(data)
        return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")

    @classmethod
    def _hash(cls, data: dict[str, Any]) -> str:
        return hashlib.sha256(cls._canonical(data)).hexdigest()


    def create_instance(self, instance_id: str, model_id: str, configuration: dict[str, Any] | None = None) -> InstanceIdentity:
        self._ensure_open()
        if not instance_id.strip() or not model_id.strip():
            raise ValueError("instance_id and model_id must be non-empty")
        config = {} if configuration is None else configuration
        if type(config) is not dict:
            raise ValueError("configuration must be a dictionary or None")
        self._validate_json_value(config, "configuration")
        config_json = json.dumps(config, sort_keys=True, ensure_ascii=False, allow_nan=False)
        created_at = self._now()
        payload = {"model_id": model_id, "configuration": config}
        event_data = {
            "instance_id": instance_id,
            "revision": 1,
            "event_type": "GENESIS",
            "occurred_at": created_at,
            "recorded_at": created_at,
            "payload": payload,
            "previous_hash": "0" * 64,
        }
        event_hash = self._hash(event_data)
        with self.lock, self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self.db.execute(
                "INSERT INTO identities (instance_id, model_id, created_at, configuration) VALUES (?, ?, ?, ?)",
                (instance_id, model_id, created_at, config_json),
            )
            self.db.execute(
                "INSERT INTO identity_events (instance_id, revision, event_type, occurred_at, recorded_at, payload, previous_hash, event_hash) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (instance_id, 1, "GENESIS", created_at, created_at, json.dumps(payload, sort_keys=True, ensure_ascii=False, allow_nan=False), "0" * 64, event_hash),
            )
        return InstanceIdentity(instance_id, model_id, created_at, config)


    def record_event(self, instance_id: str, event_type: str, payload: dict[str, Any], occurred_at: str | None = None) -> IdentityEvent:
        self._ensure_open()
        if not instance_id.strip() or not event_type.strip() or event_type == "GENESIS":
            raise ValueError("Invalid instance_id or event_type")
        if type(payload) is not dict:
            raise ValueError("payload must be a dictionary")
        self._validate_json_value(payload, "payload")
        payload_json = json.dumps(payload, sort_keys=True, ensure_ascii=False, allow_nan=False)
        recorded_at = self._now()
        event_time = self._normalize_iso(occurred_at) if occurred_at else recorded_at
        with self.lock, self.db:
            self.db.execute("BEGIN IMMEDIATE")
            identity = self.db.execute("SELECT instance_id FROM identities WHERE instance_id = ?", (instance_id,)).fetchone()
            if identity is None:
                raise KeyError(f"Unknown identity: {instance_id}")
            previous = self.db.execute("SELECT revision, event_hash FROM identity_events WHERE instance_id = ? ORDER BY revision DESC LIMIT 1", (instance_id,)).fetchone()
            if previous is None:
                raise RuntimeError("Identity has no genesis event")
            revision = previous["revision"] + 1
            previous_hash = previous["event_hash"]
            event_data = {"instance_id": instance_id, "revision": revision, "event_type": event_type, "occurred_at": event_time, "recorded_at": recorded_at, "payload": payload, "previous_hash": previous_hash}
            event_hash = self._hash(event_data)
            cursor = self.db.execute("INSERT INTO identity_events (instance_id, revision, event_type, occurred_at, recorded_at, payload, previous_hash, event_hash) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (instance_id, revision, event_type, event_time, recorded_at, payload_json, previous_hash, event_hash))
            event_id = cursor.lastrowid
        return IdentityEvent(event_id, instance_id, revision, event_type, event_time, recorded_at, dict(payload), previous_hash, event_hash)


    def get_identity(self, instance_id: str) -> InstanceIdentity:
        self._ensure_open()
        with self.lock:
            row = self.db.execute("SELECT * FROM identities WHERE instance_id = ?", (instance_id,)).fetchone()
        if row is None:
            raise KeyError(f"Unknown identity: {instance_id}")
        return InstanceIdentity(row["instance_id"], row["model_id"], row["created_at"], json.loads(row["configuration"]))

    def get_history(self, instance_id: str) -> list[IdentityEvent]:
        self._ensure_open()
        with self.lock:
            identity = self.db.execute("SELECT instance_id FROM identities WHERE instance_id = ?", (instance_id,)).fetchone()
            if identity is None:
                raise KeyError(f"Unknown identity: {instance_id}")
            rows = self.db.execute("SELECT * FROM identity_events WHERE instance_id = ? ORDER BY revision ASC", (instance_id,)).fetchall()
        return [IdentityEvent(row["event_id"], row["instance_id"], row["revision"], row["event_type"], row["occurred_at"], row["recorded_at"], json.loads(row["payload"]), row["previous_hash"], row["event_hash"]) for row in rows]


    def verify_chain(self, instance_id: str) -> bool:
        self._ensure_open()
        with self.lock:
            self.db.execute("SAVEPOINT verify_chain_snapshot")
            try:
                identity = self.db.execute("SELECT * FROM identities WHERE instance_id = ?", (instance_id,)).fetchone()
                rows = self.db.execute("SELECT * FROM identity_events WHERE instance_id = ? ORDER BY revision ASC", (instance_id,)).fetchall()
                self.db.execute("RELEASE SAVEPOINT verify_chain_snapshot")
            except Exception:
                self.db.execute("ROLLBACK TO SAVEPOINT verify_chain_snapshot")
                self.db.execute("RELEASE SAVEPOINT verify_chain_snapshot")
                raise
        if identity is None or not rows:
            return False
        try:
            configuration = json.loads(identity["configuration"], parse_constant=self._reject_json_constant)
            if type(configuration) is not dict:
                return False
            self._validate_json_value(configuration, "configuration")
        except (TypeError, ValueError, KeyError, RecursionError):
            return False
        if identity["instance_id"] != instance_id or type(identity["model_id"]) is not str or not identity["model_id"].strip() or type(identity["created_at"]) is not str or not identity["created_at"]:
            return False
        previous_hash = "0" * 64
        for expected_revision, row in enumerate(rows, start=1):
            try:
                payload = json.loads(row["payload"], parse_constant=self._reject_json_constant)
                if type(payload) is not dict:
                    return False
                self._validate_json_value(payload, "payload")
                if row["instance_id"] != instance_id:
                    return False
                if type(row["revision"]) is not int or row["revision"] != expected_revision:
                    return False
                if type(row["event_type"]) is not str or not row["event_type"].strip():
                    return False
                if type(row["occurred_at"]) is not str or not row["occurred_at"] or type(row["recorded_at"]) is not str or not row["recorded_at"]:
                    return False
                if type(row["previous_hash"]) is not str or len(row["previous_hash"]) != 64 or any(c not in "0123456789abcdef" for c in row["previous_hash"]):
                    return False
                if type(row["event_hash"]) is not str or len(row["event_hash"]) != 64 or any(c not in "0123456789abcdef" for c in row["event_hash"]):
                    return False
                event_data = {"instance_id": row["instance_id"], "revision": row["revision"], "event_type": row["event_type"], "occurred_at": row["occurred_at"], "recorded_at": row["recorded_at"], "payload": payload, "previous_hash": row["previous_hash"]}
                if row["previous_hash"] != previous_hash:
                    return False
                if self._hash(event_data) != row["event_hash"]:
                    return False
                if expected_revision == 1:
                    expected_payload = {"model_id": identity["model_id"], "configuration": configuration}
                    if row["event_type"] != "GENESIS" or payload != expected_payload:
                        return False
                    if row["occurred_at"] != identity["created_at"] or row["recorded_at"] != identity["created_at"]:
                        return False
                elif row["event_type"] == "GENESIS":
                    return False
                previous_hash = row["event_hash"]
            except (TypeError, ValueError, KeyError, RecursionError):
                return False
        return True


    def close(self) -> None:
        """Fermeture idempotente ; checkpoint WAL (TRUNCATE) si base fichier."""
        with self.lock:
            if self._closed:
                return
            self._closed = True
            try:
                if str(self.database_path) != ":memory:":
                    try:
                        self.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                    except sqlite3.Error:
                        pass  # checkpoint best-effort
            finally:
                self.db.close()

    def __enter__(self) -> IdentityEvolutionEngine:
        self._ensure_open()
        return self

    def __exit__(self, exc_type: Any, exc_value: Any, traceback: Any) -> None:
        self.close()
