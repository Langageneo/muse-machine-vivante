"""CHRONOS v0.4 — mémoire de trajectoire et influence historique contrôlée.

Cette version analyse l'historique des cycles v0.3. Elle ne prétend pas apprendre
un modèle neuronal : les indicateurs et la règle de priorité sont explicites.

0.19 : alimentation réelle — le runtime persiste un profil
(``snapshot_if_changed``) aux points de cycle ``tick()`` et
``advance_time()`` quand la trajectoire a changé. Avant 0.19,
``trajectory_profiles`` contenait 0 ligne dans tout le laboratoire
(calcul à la demande seulement) ; cet historique vide n'est pas
rétro-rempli. Le bonus historique n'entre toujours dans aucune
décision : il est calculé et affiché, pas appliqué.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from typing import Any

from .chronos import SQLiteJournal, ts
from .chronos_v03 import TemporalRuntime

VERSION = "0.4"
HIGH_ATTENTION_PHASES = {"urgent", "attention_required"}


def _digest(value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class TrajectoryEngine:
    """Construit un profil historique depuis les cycles persistés de CHRONOS."""

    def __init__(self, journal: SQLiteJournal, runtime: TemporalRuntime | None = None):
        if not isinstance(journal, SQLiteJournal):
            raise TypeError("TrajectoryEngine exige un SQLiteJournal")
        journal._ensure_open()
        self.journal = journal
        self._closed = False
        self.runtime = runtime or TemporalRuntime(journal)
        self._db = journal._db
        self._lock = journal._lock
        with self._lock:
            self._db.execute("""
                CREATE TABLE IF NOT EXISTS trajectory_profiles (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    computed_at TEXT NOT NULL,
                    profile_digest TEXT NOT NULL,
                    profile_json TEXT NOT NULL
                )
            """)
            self._db.commit()

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("TrajectoryEngine fermé")
        self.journal._ensure_open()

    def profile(self, now: str | datetime | None = None, limit: int = 10000) -> dict[str, Any]:
        """Profil recalculé depuis les ticks ; le digest stocké de chaque tick
        est revérifié contre son ``state_json`` (``digest_verified`` /
        ``digest_mismatches``), jamais simplement cru."""
        self._ensure_open()
        if not isinstance(limit, int) or not 1 <= limit <= 10000:
            raise ValueError("limit doit être un entier entre 1 et 10000")
        current = ts(now or datetime.now(timezone.utc))
        ticks = self.runtime.history(limit=limit)
        if not ticks:
            return {
                "engine": VERSION, "computed_at": current.isoformat(), "sample_size": 0,
                "phase_counts": {}, "transitions": {}, "phase_durations_seconds": {},
                "attention_rate": 0.0, "high_attention_streak": 0,
                "historical_priority_bonus": 0, "trajectory_digest": _digest([]),
                "digest_verified": True, "digest_mismatches": [],
            }

        phase_counts: dict[str, int] = {}
        transitions: dict[str, int] = {}
        durations: dict[str, list[float]] = {}
        attentions: list[int] = []
        phases: list[str] = []
        parsed_times: list[datetime] = []
        for tick in ticks:
            phase = tick["phase"]
            phases.append(phase)
            phase_counts[phase] = phase_counts.get(phase, 0) + 1
            attentions.append(int(tick["attention_level"]))
            parsed_times.append(ts(tick["observed_at"]))

        for index in range(len(ticks) - 1):
            phase = phases[index]
            delta = max(0.0, (parsed_times[index + 1] - parsed_times[index]).total_seconds())
            durations.setdefault(phase, []).append(delta)
            if phases[index] != phases[index + 1]:
                key = f"{phases[index]}->{phases[index + 1]}"
                transitions[key] = transitions.get(key, 0) + 1
        if len(ticks) == 1:
            durations.setdefault(phases[0], [])
        else:
            final_delta = max(0.0, (current - parsed_times[-1]).total_seconds())
            durations.setdefault(phases[-1], []).append(final_delta)

        high = [phase in HIGH_ATTENTION_PHASES for phase in phases]
        streak = 0
        for is_high in reversed(high):
            if not is_high:
                break
            streak += 1
        attention_rate = sum(high) / len(high)
        # Bonus borné et explicite : la répétition historique compte, sans
        # pouvoir dépasser un niveau de priorité de 3.
        bonus = 0
        if streak >= 3 and attention_rate >= 0.5:
            bonus = 2
        elif streak >= 2 and attention_rate >= 0.4:
            bonus = 1

        profile = {
            "engine": VERSION,
            "computed_at": current.isoformat(),
            "sample_size": len(ticks),
            "phase_counts": dict(sorted(phase_counts.items())),
            "transitions": dict(sorted(transitions.items())),
            "phase_durations_seconds": {
                phase: {
                    "count": len(values),
                    "mean": (sum(values) / len(values)) if values else 0.0,
                    "max": max(values) if values else 0.0,
                }
                for phase, values in sorted(durations.items())
            },
            "attention_rate": attention_rate,
            "high_attention_streak": streak,
            "historical_priority_bonus": bonus,
            "trajectory_digest": _digest([
                {"observed_at": tick["observed_at"], "phase": tick["phase"],
                 "attention_level": tick["attention_level"], "state_digest": tick["state_digest"]}
                for tick in ticks
            ]),
            # Vérification honnête : digest stocké vs digest recalculé du state.
            "digest_mismatches": [
                tick["id"] for tick in ticks
                if _digest(tick["state"]) != tick["state_digest"]
            ],
        }
        profile["digest_verified"] = not profile["digest_mismatches"]
        return profile

    def snapshot(self, now: str | datetime | None = None) -> dict[str, Any]:
        """Calcule et persiste une photographie du profil de trajectoire."""
        profile = self.profile(now)
        payload = json.dumps(profile, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
        digest = _digest(profile)
        with self._lock:
            self._db.execute(
                "INSERT INTO trajectory_profiles(computed_at,profile_digest,profile_json) VALUES(?,?,?)",
                (profile["computed_at"], digest, payload),
            )
            self._db.commit()
        return {"profile": profile, "profile_digest": digest}

    def snapshot_if_changed(self, now: str | datetime | None = None) -> dict[str, Any]:
        """Persiste le profil seulement si la trajectoire a changé.

        Déduplication par ``trajectory_digest`` du dernier profil
        persisté : un tick sans nouveau cycle ne crée pas de ligne.
        Retourne {persisted, profile, profile_digest}.
        """
        profile = self.profile(now)
        digest = _digest(profile)
        with self._lock:
            row = self._db.execute(
                "SELECT profile_json FROM trajectory_profiles "
                "ORDER BY id DESC LIMIT 1").fetchone()
            if row is not None:
                last = json.loads(row[0])
                if (last.get("trajectory_digest")
                        == profile["trajectory_digest"]
                        and last.get("sample_size")
                        == profile["sample_size"]):
                    return {"persisted": False, "profile": profile,
                            "profile_digest": digest,
                            "reason": "trajectoire inchangée"}
            payload = json.dumps(profile, ensure_ascii=False,
                                 sort_keys=True, separators=(",", ":"),
                                 allow_nan=False)
            self._db.execute(
                "INSERT INTO trajectory_profiles"
                "(computed_at,profile_digest,profile_json) VALUES(?,?,?)",
                (profile["computed_at"], digest, payload))
            self._db.commit()
        return {"persisted": True, "profile": profile,
                "profile_digest": digest}

    def persisted_count(self) -> int:
        self._ensure_open()
        with self._lock:
            return int(self._db.execute(
                "SELECT COUNT(*) FROM trajectory_profiles"
            ).fetchone()[0])

    def profile_history(self, limit: int = 100) -> list[dict[str, Any]]:
        self._ensure_open()
        if not isinstance(limit, int) or not 1 <= limit <= 10000:
            raise ValueError("limit doit être un entier entre 1 et 10000")
        with self._lock:
            rows = self._db.execute(
                "SELECT id,computed_at,profile_digest,profile_json FROM trajectory_profiles ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        rows.reverse()
        return [{"id": r[0], "computed_at": r[1], "profile_digest": r[2], "profile": json.loads(r[3])} for r in rows]

    def compare_decision_contexts(self, current_state: dict[str, Any], now: str | datetime | None = None) -> dict[str, Any]:
        """Compare deux traitements du même état présent, avec/sans trajectoire.

        La règle est volontairement transparente : priorité historique = priorité
        présente + bonus borné calculé à partir des phases passées.
        """
        self._ensure_open()
        if not isinstance(current_state, dict):
            raise TypeError("current_state doit être un dictionnaire")
        temporal = current_state.get("temporal", {})
        current_priority = int(temporal.get("attention_level", 0))
        if current_priority < 0 or current_priority > 3:
            raise ValueError("attention_level doit être compris entre 0 et 3")
        profile = self.profile(now)
        baseline = {
            "mode": "present_only",
            "input_digest": _digest(current_state),
            "priority": current_priority,
        }
        history_aware = {
            "mode": "trajectory_aware",
            "input_digest": _digest(current_state),
            "priority": min(3, current_priority + profile["historical_priority_bonus"]),
            "historical_priority_bonus": profile["historical_priority_bonus"],
            "trajectory_digest": profile["trajectory_digest"],
        }
        return {
            "same_present_input": baseline["input_digest"] == history_aware["input_digest"],
            "baseline": baseline,
            "history_aware": history_aware,
            "priority_changed": baseline["priority"] != history_aware["priority"],
            "profile": profile,
        }

    def close(self) -> None:
        """Fermeture idempotente du moteur (le journal reste à l'appelant)."""
        self._closed = True

    def __enter__(self) -> "TrajectoryEngine":
        self._ensure_open()
        return self

    def __exit__(self, *args) -> None:
        self.close()
