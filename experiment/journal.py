"""Journal unifié append-only de MUSE 0.18 (``experiment.sqlite``).

Chaque fait significatif d'une instance y entre une fois, avec une révision
monotone par instance et une chaîne SHA-256 (``prev_hash``/``hash``) calculée
sur le JSON canonique de l'événement. La table ``outbox`` du même fichier
porte les intentions d'écriture inter-moteurs : ``outbox_begin`` avant les
écritures moteurs, ``outbox_complete`` après le journal. Une intention restée
``pending`` à la réouverture signale une divergence possible, jamais masquée.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .clock import VirtualClock

SCHEMA_VERSION = 2  # 0.24 : correlation_id/causation_id hashés ; v1 vérifié tel quel
GENESIS_HASH = "0" * 64
OUTBOX_STATUSES = ("pending", "completed", "diverged", "failed")


class MissingDatabaseError(RuntimeError):
    """Base attendue absente/vide sur une instance existante.

    Réparation 0.25 (volet base) : une perte de base est une erreur
    explicite et nommée, jamais une recréation vide silencieuse ni
    une fausse genèse. ``missing`` nomme les fichiers perdus ;
    ``status`` est le statut machine (« base_manquante » par défaut).
    """

    def __init__(self, message: str, *, missing=(), instance_id=None,
                 path=None, status: str = "base_manquante"):
        super().__init__(message)
        self.missing = tuple(missing)
        self.instance_id = instance_id
        self.path = path
        self.status = status


class OrphanCausationError(ValueError):
    """causation_id inexistant ou hors fil, refusé à l'écriture.

    Seule exception : une qualification explicite portée par le
    payload (``causation_qualification``, ex. production
    inter-instances dont l'événement source vit dans un autre
    journal) — alors le lien est accepté comme qualifié, jamais
    comme vérifié localement.
    """

    status = "causation_orpheline"


def canonical_json(value) -> str:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False,
    )


def canonical_hash(value) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def _normalize_instant(value: datetime | str) -> str:
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if not isinstance(value, datetime):
        raise TypeError("instant attendu : datetime ou chaîne ISO 8601")
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("les instants doivent porter un fuseau horaire")
    return value.astimezone(timezone.utc).isoformat()


class EventJournal:
    """Journal chaîné + outbox, un fichier par instance."""

    def __init__(self, path: str | Path, clock: VirtualClock, *,
                 must_exist: bool = False):
        """``must_exist`` : instance existante — un journal absent,
        vide ou sans table est une perte explicite
        (MissingDatabaseError), jamais recréé en silence. Sans ce
        drapeau (instance fraîche, tests, outils), création légitime.
        """
        self.path = str(path)
        self.clock = clock
        self._lock = threading.RLock()
        self._closed = False
        if must_exist and self.path != ":memory:":
            journal_path = Path(self.path)
            if not journal_path.is_file() or journal_path.stat().st_size == 0:
                raise MissingDatabaseError(
                    "journal experiment.sqlite absent ou vide sur une "
                    f"instance existante : {self.path} — perte de base "
                    "explicite, aucune genèse fabriquée, restauration "
                    "requise",
                    missing=("experiment.sqlite",), path=self.path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(self.path, timeout=10, check_same_thread=False)
        if must_exist and self.path != ":memory:":
            tables = {r[0] for r in self._db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
            if "journal_events" not in tables:
                self._db.close()
                raise MissingDatabaseError(
                    "experiment.sqlite présent mais sans table "
                    f"journal_events : {self.path} — perte de base "
                    "explicite, aucune genèse fabriquée",
                    missing=("experiment.sqlite",), path=self.path)
        self._db.row_factory = sqlite3.Row
        with self._lock:
            self._db.execute("PRAGMA journal_mode=WAL")
            self._db.execute("PRAGMA synchronous=FULL")
            self._db.execute("PRAGMA foreign_keys=ON")
            self._db.execute("PRAGMA busy_timeout=10000")
            self._db.executescript(
                """
                CREATE TABLE IF NOT EXISTS journal_events (
                    event_id TEXT PRIMARY KEY,
                    instance_id TEXT NOT NULL,
                    revision INTEGER NOT NULL,
                    schema_version INTEGER NOT NULL,
                    type TEXT NOT NULL,
                    occurred_at TEXT NOT NULL,
                    recorded_at TEXT NOT NULL,
                    parent_id TEXT,
                    cause TEXT,
                    payload_json TEXT NOT NULL,
                    prev_hash TEXT NOT NULL,
                    hash TEXT NOT NULL,
                    UNIQUE(instance_id, revision)
                );
                CREATE INDEX IF NOT EXISTS idx_journal_instance_revision
                    ON journal_events(instance_id, revision);
                CREATE INDEX IF NOT EXISTS idx_journal_instance_type
                    ON journal_events(instance_id, type, revision);
                CREATE TRIGGER IF NOT EXISTS journal_events_no_update
                BEFORE UPDATE ON journal_events
                BEGIN SELECT RAISE(ABORT, 'journal append-only'); END;
                CREATE TRIGGER IF NOT EXISTS journal_events_no_delete
                BEFORE DELETE ON journal_events
                BEGIN SELECT RAISE(ABORT, 'journal append-only'); END;
                CREATE TABLE IF NOT EXISTS outbox (
                    intent_id TEXT PRIMARY KEY,
                    instance_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    detail TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_outbox_instance_status
                    ON outbox(instance_id, status);
                """
            )
            self._db.commit()
            # 0.24 : colonnes de corrélation, ajoutées sans réécrire
            # l'historique (anciennes lignes : NULL, étiquetées telles).
            cols = {r[1] for r in self._db.execute(
                "PRAGMA table_info(journal_events)")}
            for col in ("correlation_id", "causation_id"):
                if col not in cols:
                    self._db.execute(
                        f"ALTER TABLE journal_events ADD COLUMN {col} TEXT")
            self._db.execute(
                "CREATE INDEX IF NOT EXISTS idx_journal_correlation "
                "ON journal_events(correlation_id, revision)")
            self._db.commit()
            if must_exist:
                count = self._db.execute(
                    "SELECT COUNT(*) FROM journal_events").fetchone()[0]
                if count == 0:
                    self._db.close()
                    raise MissingDatabaseError(
                        "journal experiment.sqlite vide (0 événement) "
                        "sur une instance existante : "
                        f"{self.path} — histoire perdue ou base "
                        "recréée à vide, aucune genèse fabriquée",
                        missing=("experiment.sqlite",), path=self.path)

    # -- interne ---------------------------------------------------------
    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("EventJournal fermé")

    @staticmethod
    def _row_to_event(row: sqlite3.Row) -> dict:
        return {
            "event_id": row["event_id"],
            "instance_id": row["instance_id"],
            "revision": row["revision"],
            "schema_version": row["schema_version"],
            "type": row["type"],
            "occurred_at": row["occurred_at"],
            "recorded_at": row["recorded_at"],
            "parent_id": row["parent_id"],
            "cause": row["cause"],
            "correlation_id": (row["correlation_id"]
                               if "correlation_id" in row.keys() else None),
            "causation_id": (row["causation_id"]
                             if "causation_id" in row.keys() else None),
            "payload": json.loads(row["payload_json"]),
            "prev_hash": row["prev_hash"],
            "hash": row["hash"],
        }

    @staticmethod
    def _event_hash(event: dict) -> str:
        keys = ["event_id", "instance_id", "revision", "schema_version",
                "type", "occurred_at", "recorded_at", "parent_id",
                "cause", "payload", "prev_hash"]
        if event.get("schema_version", 1) >= 2:
            # 0.24 : le fil est dans le hash. Les événements v1
            # gardent leur corps d'origine, vérifiés inchangés.
            keys += ["correlation_id", "causation_id"]
        return canonical_hash({k: event.get(k) for k in keys})

    # -- journal ---------------------------------------------------------
    def append(self, instance_id: str, event_type: str, payload: dict, *,
               occurred_at=None, parent_id=None, cause=None,
               correlation_id=None, causation_id=None,
               chain_seed: dict | None = None) -> dict:
        # 0.18 : chain_seed (clonage futur) continue la chaîne du parent :
        # premier événement propre prev_hash=parent_journal_head et
        # révision suivante de celle du segment parent copié. Le fichier
        # devient valide comme chaîne unique. Historiques inchangés.
        if not isinstance(instance_id, str) or not instance_id.strip():
            raise ValueError("instance_id requis")
        if not isinstance(event_type, str) or not event_type.strip():
            raise ValueError("event_type requis")
        if not isinstance(payload, dict):
            raise TypeError("payload doit être un dict")
        for label, value in (("correlation_id", correlation_id),
                             ("causation_id", causation_id)):
            if value is not None and (not isinstance(value, str)
                                      or not value.strip()):
                raise ValueError(f"{label} doit être une chaîne non vide ou None")
        canonical_json(payload)  # valide JSON fini avant toute écriture
        recorded_at = self.clock.now_iso()
        occurred = _normalize_instant(occurred_at) if occurred_at is not None else recorded_at
        with self._lock:
            self._ensure_open()
            try:
                self._db.execute("BEGIN IMMEDIATE")
                if causation_id is not None:
                    # 0.25 : causation orpheline refusée. L'événement
                    # source doit exister dans ce journal (segment de
                    # lignée inclus) et porter le même fil ; un v1
                    # (correlation null) est hors fil. Qualification
                    # explicite dans le payload = seule exception,
                    # étiquetée telle quelle, jamais vérifiée ici.
                    source = self._db.execute(
                        "SELECT correlation_id FROM journal_events "
                        "WHERE event_id=?", (causation_id,)).fetchone()
                    qualification = payload.get("causation_qualification")
                    qualified = isinstance(qualification, str) \
                        and bool(qualification.strip())
                    if source is None and not qualified:
                        raise OrphanCausationError(
                            "causation_id inexistant dans ce journal : "
                            f"{causation_id} — écriture refusée "
                            "(qualification explicite requise pour un "
                            "lien inter-journaux)")
                    if source is not None and not qualified and (
                            correlation_id is None
                            or source[0] != correlation_id):
                        raise OrphanCausationError(
                            "causation_id hors fil : l'événement "
                            f"{causation_id} porte correlation_id="
                            f"{source[0]!r}, pas {correlation_id!r} — "
                            "écriture refusée")
                last = self._db.execute(
                    "SELECT revision, hash FROM journal_events "
                    "WHERE instance_id=? ORDER BY revision DESC LIMIT 1",
                    (instance_id,),
                ).fetchone()
                if last is None and chain_seed:
                    base_revision = int(chain_seed["base_revision"])
                    seed_prev = str(chain_seed["prev_hash"])
                    if base_revision < 1 or len(seed_prev) != 64:
                        raise ValueError("chain_seed invalide")
                    first_revision = base_revision + 1
                    first_prev = seed_prev
                elif last is None:
                    first_revision, first_prev = 1, GENESIS_HASH
                else:
                    first_revision = last["revision"] + 1
                    first_prev = last["hash"]
                event = {
                    "event_id": str(uuid.uuid4()),
                    "instance_id": instance_id,
                    "revision": first_revision,
                    "schema_version": SCHEMA_VERSION,
                    "type": event_type,
                    "occurred_at": occurred,
                    "recorded_at": recorded_at,
                    "parent_id": parent_id,
                    "cause": cause,
                    "correlation_id": correlation_id,
                    "causation_id": causation_id,
                    "payload": payload,
                    "prev_hash": first_prev,
                }
                event["hash"] = self._event_hash(event)
                self._db.execute(
                    "INSERT INTO journal_events (event_id, instance_id,"
                    " revision, schema_version, type, occurred_at,"
                    " recorded_at, parent_id, cause, payload_json,"
                    " prev_hash, hash, correlation_id, causation_id)"
                    " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        event["event_id"], instance_id, event["revision"],
                        SCHEMA_VERSION, event_type, occurred, recorded_at,
                        parent_id, cause, canonical_json(payload),
                        event["prev_hash"], event["hash"],
                        correlation_id, causation_id,
                    ),
                )
                self._db.commit()
                return event
            except Exception:
                self._db.rollback()
                raise

    def list_events(self, instance_id: str, limit: int = 100, offset: int = 0,
                    event_type: str | None = None, descending: bool = False) -> list[dict]:
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 10000:
            raise ValueError("limit doit être un entier entre 1 et 10000")
        if not isinstance(offset, int) or isinstance(offset, bool) or offset < 0:
            raise ValueError("offset doit être un entier >= 0")
        order = "DESC" if descending else "ASC"
        sql = "SELECT * FROM journal_events WHERE instance_id=?"
        params: list = [instance_id]
        if event_type is not None:
            sql += " AND type=?"
            params.append(event_type)
        sql += f" ORDER BY revision {order} LIMIT ? OFFSET ?"
        params += [limit, offset]
        with self._lock:
            self._ensure_open()
            rows = self._db.execute(sql, params).fetchall()
        return [self._row_to_event(r) for r in rows]

    def correlation_thread(self, correlation_id: str) -> list[dict]:
        """Fil complet d'une opération, ordonné par révision."""
        with self._lock:
            self._ensure_open()
            rows = self._db.execute(
                "SELECT * FROM journal_events WHERE correlation_id=? "
                "ORDER BY revision ASC", (correlation_id,)).fetchall()
        return [self._row_to_event(r) for r in rows]

    def count(self, instance_id: str, event_type: str | None = None) -> int:
        sql = "SELECT COUNT(*) AS n FROM journal_events WHERE instance_id=?"
        params: list = [instance_id]
        if event_type is not None:
            sql += " AND type=?"
            params.append(event_type)
        with self._lock:
            self._ensure_open()
            return int(self._db.execute(sql, params).fetchone()["n"])

    def head_hash(self, instance_id: str) -> str | None:
        with self._lock:
            self._ensure_open()
            row = self._db.execute(
                "SELECT hash FROM journal_events WHERE instance_id=? "
                "ORDER BY revision DESC LIMIT 1", (instance_id,),
            ).fetchone()
            return row["hash"] if row else None

    def _causation_issues(self, events: list[dict]) -> tuple[list, list]:
        """Causations orphelines (inexistantes/hors fil) vs qualifiées.

        La recherche couvre tout le fichier : un segment de lignée
        (clone) peut légitimement désigner un événement du parent
        copié dans le même journal. Une qualification explicite dans
        le payload classe le lien à part, sans le valider.
        """
        with self._lock:
            lookup = {r[0]: r[1] for r in self._db.execute(
                "SELECT event_id, correlation_id FROM journal_events")}
        orphans, qualified = [], []
        for event in events:
            causation_id = event.get("causation_id")
            if causation_id is None:
                continue
            if causation_id not in lookup:
                reason = "inexistant"
            elif event.get("correlation_id") is None or \
                    lookup[causation_id] != event.get("correlation_id"):
                reason = "hors_fil"
            else:
                continue
            entry = {"event_id": event["event_id"],
                     "revision": event["revision"],
                     "causation_id": causation_id, "reason": reason}
            qualification = event["payload"].get(
                "causation_qualification")
            if isinstance(qualification, str) and qualification.strip():
                qualified.append({**entry,
                                  "qualification": qualification})
            else:
                orphans.append(entry)
        return orphans, qualified

    def verify(self, instance_id: str) -> dict:
        with self._lock:
            self._ensure_open()
            rows = self._db.execute(
                "SELECT * FROM journal_events WHERE instance_id=? ORDER BY revision ASC",
                (instance_id,),
            ).fetchall()
        valid = True
        if rows:
            first = self._row_to_event(rows[0])
            if first["revision"] == 1:
                prev_hash = GENESIS_HASH
            elif first["type"] in ("clone", "restored_from_snapshot") and \
                    first["payload"].get("parent_journal_head") == \
                    first["prev_hash"]:
                # Segment de clone 0.18+ : continuation du parent.
                prev_hash = first["prev_hash"]
            else:
                valid = False
                prev_hash = GENESIS_HASH
            expected_revision = first["revision"]
            if valid:
                for row in rows:
                    event = self._row_to_event(row)
                    if event["revision"] != expected_revision or \
                            event["prev_hash"] != prev_hash:
                        valid = False
                        break
                    if self._event_hash(event) != event["hash"]:
                        valid = False
                        break
                    prev_hash = event["hash"]
                    expected_revision += 1
        orphans, qualified = self._causation_issues(
            [self._row_to_event(r) for r in rows])
        return {
            "valid": valid and not orphans,
            "chain_valid": valid,
            "causation_valid": not orphans,
            "orphan_causations": orphans,
            "qualified_causations": qualified,
            "count": len(rows),
            "head_hash": rows[-1]["hash"] if rows else None,
            "empty": not rows,
        }

    def verify_global(self) -> dict:
        """Fichier entier comme chaîne unique (contrat 0.18).

        Vrai pour les instances ordinaires et les clones 0.18+ ;
        faux, honnêtement, pour les 55 clones historiques dont la
        liaison parent est référentielle (integrity_unverified).
        """
        with self._lock:
            self._ensure_open()
            rows = self._db.execute(
                "SELECT * FROM journal_events ORDER BY revision ASC, rowid ASC"
            ).fetchall()
        prev_hash = GENESIS_HASH
        valid = True
        for expected_revision, row in enumerate(rows, start=1):
            event = self._row_to_event(row)
            if event["revision"] != expected_revision or \
                    event["prev_hash"] != prev_hash:
                valid = False
                break
            if self._event_hash(event) != event["hash"]:
                valid = False
                break
            prev_hash = event["hash"]
        orphans, qualified = self._causation_issues(
            [self._row_to_event(r) for r in rows])
        return {"valid": valid and not orphans, "chain_valid": valid,
                "causation_valid": not orphans,
                "orphan_causations": orphans,
                "qualified_causations": qualified,
                "count": len(rows),
                "head_hash": rows[-1]["hash"] if rows else None,
                "empty": not rows}

    # -- outbox ----------------------------------------------------------
    def outbox_begin(self, instance_id: str, action: str, payload: dict) -> str:
        if not isinstance(payload, dict):
            raise TypeError("payload outbox doit être un dict")
        canonical_json(payload)
        intent_id = str(uuid.uuid4())
        now = self.clock.now_iso()
        with self._lock:
            self._ensure_open()
            with self._db:
                self._db.execute(
                    "INSERT INTO outbox VALUES (?,?,?,?,?,?,?,?)",
                    (intent_id, instance_id, action, canonical_json(payload),
                     "pending", None, now, now),
                )
        return intent_id

    def outbox_complete(self, intent_id: str) -> None:
        self.outbox_mark(intent_id, "completed")

    def outbox_mark(self, intent_id: str, status: str, detail: str | None = None) -> None:
        if status not in OUTBOX_STATUSES:
            raise ValueError(f"statut outbox inconnu : {status!r}")
        with self._lock:
            self._ensure_open()
            with self._db:
                cursor = self._db.execute(
                    "UPDATE outbox SET status=?, detail=?, updated_at=? WHERE intent_id=?",
                    (status, detail, self.clock.now_iso(), intent_id),
                )
                if cursor.rowcount != 1:
                    raise KeyError(f"intention outbox inconnue : {intent_id}")

    def outbox_pending(self, instance_id: str) -> list[dict]:
        with self._lock:
            self._ensure_open()
            rows = self._db.execute(
                "SELECT * FROM outbox WHERE instance_id=? AND status='pending' "
                "ORDER BY created_at, intent_id", (instance_id,),
            ).fetchall()
        return [{
            "intent_id": r["intent_id"],
            "instance_id": r["instance_id"],
            "action": r["action"],
            "payload": json.loads(r["payload_json"]),
            "status": r["status"],
            "detail": r["detail"],
            "created_at": r["created_at"],
            "updated_at": r["updated_at"],
        } for r in rows]

    def outbox_counts(self, instance_id: str) -> dict:
        with self._lock:
            self._ensure_open()
            rows = self._db.execute(
                "SELECT status, COUNT(*) AS n FROM outbox WHERE instance_id=? GROUP BY status",
                (instance_id,),
            ).fetchall()
        counts = {status: 0 for status in OUTBOX_STATUSES}
        for row in rows:
            counts[row["status"]] = int(row["n"])
        return counts

    # -- cycle de vie ------------------------------------------------------
    def checkpoint(self) -> None:
        with self._lock:
            if not self._closed:
                self._db.execute("PRAGMA wal_checkpoint(TRUNCATE)")

    def close(self) -> None:
        with self._lock:
            if self._closed:
                return
            try:
                self._db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            finally:
                self._db.close()
                self._closed = True

    def __enter__(self) -> "EventJournal":
        self._ensure_open()
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.close()
