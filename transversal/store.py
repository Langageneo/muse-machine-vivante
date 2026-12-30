"""Base transversale append-only chaînée (transversal.sqlite).

Nouvelle couche référencée : décisions de politique, transitions de
cycle de vie, exécutions d'audit, dossiers de preuves. Aucune écriture
dans les bases des moteurs ni dans les historiques d'instances.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .evidence_model import canonical_hash, canonical_json

GENESIS_HASH = "0" * 64
TABLES = ("policy_decisions", "lifecycle_transitions", "audit_runs",
          "evidence_packages")


class TransversalStore:
    def __init__(self, data_dir: str | Path):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._closed = False
        self._db = sqlite3.connect(
            str(self.data_dir / "transversal.sqlite"), timeout=10,
            check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        with self._lock:
            self._db.execute("PRAGMA journal_mode=WAL")
            self._db.execute("PRAGMA synchronous=FULL")
            self._db.execute("PRAGMA busy_timeout=10000")
            for table in TABLES:
                self._db.execute(f"""
                    CREATE TABLE IF NOT EXISTS {table} (
                        record_id TEXT PRIMARY KEY,
                        subject_id TEXT,
                        recorded_at TEXT NOT NULL,
                        payload_json TEXT NOT NULL,
                        prev_hash TEXT NOT NULL,
                        hash TEXT NOT NULL
                    )""")
                self._db.execute(f"""
                    CREATE TRIGGER IF NOT EXISTS {table}_no_update
                    BEFORE UPDATE ON {table}
                    BEGIN SELECT RAISE(ABORT, 'append-only'); END""")
                self._db.execute(f"""
                    CREATE TRIGGER IF NOT EXISTS {table}_no_delete
                    BEFORE DELETE ON {table}
                    BEGIN SELECT RAISE(ABORT, 'append-only'); END""")
            self._db.commit()

    def append(self, table: str, payload: dict,
               subject_id: str | None = None) -> dict:
        if table not in TABLES:
            raise ValueError(f"table inconnue : {table!r}")
        canonical_json(payload)
        recorded_at = datetime.now(timezone.utc).isoformat()
        with self._lock:
            if self._closed:
                raise RuntimeError("TransversalStore fermé")
            last = self._db.execute(
                f"SELECT hash FROM {table} ORDER BY rowid DESC LIMIT 1"
            ).fetchone()
            record = {
                "record_id": str(uuid.uuid4()),
                "subject_id": subject_id,
                "recorded_at": recorded_at,
                "payload": payload,
                "prev_hash": last["hash"] if last else GENESIS_HASH,
            }
            record["hash"] = canonical_hash(record)
            with self._db:
                self._db.execute(
                    f"INSERT INTO {table} VALUES (?,?,?,?,?,?)",
                    (record["record_id"], subject_id, recorded_at,
                     canonical_json(payload), record["prev_hash"],
                     record["hash"]))
            return record

    def list_records(self, table: str, subject_id: str | None = None,
                     limit: int = 500) -> list[dict]:
        if table not in TABLES:
            raise ValueError(f"table inconnue : {table!r}")
        sql = f"SELECT * FROM {table}"
        params: list = []
        if subject_id is not None:
            sql += " WHERE subject_id=?"
            params.append(subject_id)
        sql += " ORDER BY rowid ASC LIMIT ?"
        params.append(int(limit))
        with self._lock:
            rows = self._db.execute(sql, params).fetchall()
        return [{
            "record_id": r["record_id"], "subject_id": r["subject_id"],
            "recorded_at": r["recorded_at"],
            "payload": json.loads(r["payload_json"]),
            "prev_hash": r["prev_hash"], "hash": r["hash"],
        } for r in rows]

    def verify(self) -> dict:
        """Recalcule chaque chaîne ; ne modifie rien."""
        result = {}
        with self._lock:
            for table in TABLES:
                rows = self._db.execute(
                    f"SELECT * FROM {table} ORDER BY rowid ASC").fetchall()
                prev = GENESIS_HASH
                valid = True
                for row in rows:
                    record = {
                        "record_id": row["record_id"],
                        "subject_id": row["subject_id"],
                        "recorded_at": row["recorded_at"],
                        "payload": json.loads(row["payload_json"]),
                        "prev_hash": row["prev_hash"],
                    }
                    if row["prev_hash"] != prev or \
                            canonical_hash(record) != row["hash"]:
                        valid = False
                        break
                    prev = row["hash"]
                result[table] = {"valid": valid, "count": len(rows),
                                 "head_hash": prev if rows else None}
        return result

    def close(self) -> None:
        with self._lock:
            if not self._closed:
                try:
                    self._db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                finally:
                    self._db.close()
                    self._closed = True
