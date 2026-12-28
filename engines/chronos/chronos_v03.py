"""CHRONOS v0.3 — continuité temporelle active et récupération après arrêt.

Note MUSE 0.9 : ce module s'appelait ``chronos_v03_fixed.py`` en 0.8 ; il est
renommé ``chronos_v03.py`` (l'ancien ``chronos_v03.py`` non corrigé n'est pas
repris). Les imports internes et les tests suivent le nouveau nom.

Le moteur évalue périodiquement le journal pendant que le processus tourne.
Après un arrêt, il mesure l'intervalle depuis le dernier cycle persisté au
redémarrage. Il ne prétend pas exécuter du code pendant que le processus est arrêté.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import threading
import time
from typing import Any

from .chronos import SQLiteJournal, state, ts, VERSION as JOURNAL_VERSION

VERSION = "0.3"


class TemporalRuntime:
    """Boucle temporelle adossée au journal SQLite de CHRONOS v0.2.

    `step()` est déterministe si `now` est fourni. Sans `now`, le moteur utilise
    UTC pour dater les cycles et `time.monotonic()` pour mesurer le temps écoulé
    pendant la vie du processus.
    """

    def __init__(self, journal: SQLiteJournal):
        if not isinstance(journal, SQLiteJournal):
            raise TypeError("TemporalRuntime exige un SQLiteJournal persistant")
        journal._ensure_open()
        self.journal = journal
        self._closed = False
        self._db = journal._db
        self._lock = journal._lock
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._last_monotonic: float | None = None
        self._has_stepped_this_instance = False
        self.last_error: str | None = None
        with self._lock:
            self._db.execute("""
                CREATE TABLE IF NOT EXISTS temporal_ticks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    observed_at TEXT NOT NULL,
                    elapsed_seconds REAL NOT NULL,
                    recovered_after_restart INTEGER NOT NULL,
                    phase TEXT NOT NULL,
                    attention_level INTEGER NOT NULL,
                    state_digest TEXT NOT NULL,
                    state_json TEXT NOT NULL
                )
            """)
            self._db.execute("""
                CREATE TABLE IF NOT EXISTS temporal_meta (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
            """)
            self._db.commit()

    @staticmethod
    def _derive_phase(snapshot: dict[str, Any]) -> tuple[str, int]:
        consequences = snapshot.get("consequences", [])
        if any(x.startswith("ÉCHÉANCE PASSÉE") for x in consequences):
            return "attention_required", 3
        if any(x.startswith("URGENT") for x in consequences):
            return "urgent", 2
        if any(x.startswith(("EXPIRÉ", "À RÉVISER", "NON VÉRIFIÉ")) for x in consequences):
            return "review_required", 2
        if any(x.startswith("INTERRUPTION") for x in consequences):
            return "interrupted", 1
        if not snapshot.get("rules") and not consequences:
            return "initializing", 0
        return "monitoring", 0

    def _meta(self, key: str) -> str | None:
        row = self._db.execute("SELECT value FROM temporal_meta WHERE key=?", (key,)).fetchone()
        return row[0] if row else None

    def _set_meta(self, key: str, value: str) -> None:
        self._db.execute(
            "INSERT INTO temporal_meta(key,value) VALUES(?,?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, value),
        )

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("TemporalRuntime fermé")
        self.journal._ensure_open()

    def step(self, now: str | datetime | None = None) -> dict[str, Any]:
        """Exécute un cycle, calcule l'état et persiste la trace temporelle."""
        self._ensure_open()
        supplied_time = now is not None
        wall_now = ts(now if supplied_time else datetime.now(timezone.utc))
        mono_now = time.monotonic()

        with self._lock:
            previous_wall_s = self._meta("last_observed_at")
            previous_digest = self._meta("last_state_digest")
            recovered = (not self._has_stepped_this_instance) and previous_wall_s is not None

            if self._last_monotonic is not None and not supplied_time:
                elapsed = max(0.0, mono_now - self._last_monotonic)
            elif previous_wall_s is not None:
                elapsed = max(0.0, (wall_now - ts(previous_wall_s)).total_seconds())
            else:
                elapsed = 0.0

            snapshot = state(self.journal, wall_now)
            phase, attention = self._derive_phase(snapshot)
            known_events = self.journal.known_at(wall_now)
            if known_events:
                last_event_recorded_at = max(ts(event.recorded_at) for event in known_events)
                silence_seconds = max(0.0, (wall_now - last_event_recorded_at).total_seconds())
            else:
                first_observed_s = self._meta("first_observed_at")
                if first_observed_s is None:
                    silence_seconds = 0.0
                else:
                    silence_seconds = max(0.0, (wall_now - ts(first_observed_s)).total_seconds())
                last_event_recorded_at = None

            # Le temps écoulé devient une variable explicite de l'état interne.
            # Le digest évolue donc même sans nouvel événement du monde extérieur.
            temporal_state = {
                "phase": phase,
                "attention_level": attention,
                "silence_seconds": silence_seconds,
                "last_event_recorded_at": last_event_recorded_at.isoformat() if last_event_recorded_at else None,
                "elapsed_since_previous_cycle_seconds": elapsed,
                "recovered_after_restart": recovered,
            }
            persisted_state = {**snapshot, "temporal": temporal_state}
            state_json = json.dumps(persisted_state, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
            digest = hashlib.sha256(state_json.encode("utf-8")).hexdigest()
            changed = previous_digest is not None and previous_digest != digest

            self._db.execute("BEGIN IMMEDIATE")
            try:
                self._db.execute(
                    """INSERT INTO temporal_ticks
                    (observed_at,elapsed_seconds,recovered_after_restart,phase,attention_level,state_digest,state_json)
                    VALUES(?,?,?,?,?,?,?)""",
                    (wall_now.isoformat(), elapsed, int(recovered), phase, attention, digest, state_json),
                )
                self._set_meta("last_observed_at", wall_now.isoformat())
                self._set_meta("last_state_digest", digest)
                if self._meta("first_observed_at") is None:
                    self._set_meta("first_observed_at", wall_now.isoformat())
                self._db.commit()
            except Exception:
                self._db.rollback()
                raise

            self._last_monotonic = None if supplied_time else mono_now
            self._has_stepped_this_instance = True

        return {
            "engine": VERSION,
            "journal_engine": JOURNAL_VERSION,
            "observed_at": wall_now.isoformat(),
            "elapsed_since_previous_cycle_seconds": elapsed,
            "recovered_after_restart": recovered,
            "state_changed_since_previous_cycle": changed,
            "phase": phase,
            "attention_level": attention,
            "state_digest": digest,
            "state": persisted_state,
        }

    def history(self, limit: int = 100, offset: int = 0) -> list[dict[str, Any]]:
        """Ticks paginés : les ``limit`` plus récents (après ``offset``), ordre chronologique."""
        self._ensure_open()
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1 or limit > 10000:
            raise ValueError("limit doit être un entier entre 1 et 10000")
        if not isinstance(offset, int) or isinstance(offset, bool) or offset < 0:
            raise ValueError("offset doit être un entier >= 0")
        with self._lock:
            rows = self._db.execute(
                """SELECT id,observed_at,elapsed_seconds,recovered_after_restart,
                phase,attention_level,state_digest,state_json
                FROM temporal_ticks ORDER BY id DESC LIMIT ? OFFSET ?""", (limit, offset)
            ).fetchall()
        rows.reverse()
        return [
            {
                "id": row[0], "observed_at": row[1], "elapsed_seconds": row[2],
                "recovered_after_restart": bool(row[3]), "phase": row[4],
                "attention_level": row[5], "state_digest": row[6],
                "state": json.loads(row[7]),
            }
            for row in rows
        ]

    def ticks(self, limit: int = 100, offset: int = 0) -> list[dict[str, Any]]:
        """Alias paginé de :meth:`history` pour l'UI/runtime."""
        return self.history(limit=limit, offset=offset)

    def count(self) -> int:
        self._ensure_open()
        with self._lock:
            return int(self._db.execute("SELECT COUNT(*) FROM temporal_ticks").fetchone()[0])

    def start(self, interval_seconds: float = 1.0) -> None:
        """Démarre la boucle périodique dans un thread daemon."""
        self._ensure_open()
        if interval_seconds <= 0:
            raise ValueError("interval_seconds doit être strictement positif")
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self.last_error = None
        self.step()

        def loop() -> None:
            while not self._stop_event.wait(interval_seconds):
                try:
                    self.step()
                except Exception as exc:  # conserve l'erreur pour diagnostic
                    self.last_error = f"{type(exc).__name__}: {exc}"
                    self._stop_event.set()

        self._thread = threading.Thread(target=loop, name="chronos-temporal-runtime", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=timeout)
            if self._thread.is_alive():
                raise TimeoutError("le moteur temporel ne s'est pas arrêté dans le délai prévu")
            self._thread = None

    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def close(self) -> None:
        """Arrête la boucle et ferme le runtime (idempotent).

        Le journal SQLite appartient à l'appelant : il n'est pas fermé ici.
        ``stop()`` seul laisse le runtime réutilisable ; ``close()`` est terminal.
        """
        if self._closed:
            return
        self.stop()
        self._closed = True

    def __enter__(self) -> "TemporalRuntime":
        self._ensure_open()
        return self

    def __exit__(self, *args) -> None:
        self.close()
