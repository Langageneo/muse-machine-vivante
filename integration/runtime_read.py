"""Lecture/état du runtime (extrait 0.19).

Extraction mesurée depuis integration/runtime.py, sans changement
de comportement : historique, mémoires, décisions, échéances,
trajectoire CHRONOS v0.4 (profil persisté aux points de cycle),
compteurs et état temporel de soi. InstanceRuntime hérite de ce
mixin ; les chemins d'écriture historiques restent dans runtime.
"""
from __future__ import annotations

from datetime import datetime

from integration.runtime_support import _jsonable


class RuntimeReadMixin:
    """Méthodes de lecture (self = InstanceRuntime)."""

    def history(self, limit: int = 100, offset: int = 0,
                event_type: str | None = None,
                descending: bool = False) -> list[dict]:
        """Historique fusionné de la lignée (ancêtres puis instance)."""
        with self._lock:
            self._ensure_open(allow_paused=True)
            events: list[dict] = []
            for instance_id in self._lineage_ids():
                events += self.journal.list_events(
                    instance_id, limit=10000, event_type=event_type)
            if descending:
                events.reverse()
            return events[offset:offset + limit]

    def memories(self, limit: int = 50) -> list[dict]:
        with self._lock:
            self._ensure_open(allow_paused=True)
            if hasattr(self.store, "list_memories"):
                try:
                    rows = self.store.list_memories(self.user_id, limit=limit)
                except TypeError:
                    rows = self.store.list_memories(self.user_id)
                memories = [_jsonable(r) for r in rows][:limit]
            else:
                memories = [_jsonable(m) for m in
                            self.store.memories_for(self.user_id, "",
                                                    limit=limit)]
            # 0.12 : âge et saillance calculés à la lecture (représentation
            # traçable, rien n'est réécrit en base). Appliqués au contexte
            # du modèle uniquement si la modulation est activée.
            from experiment.modulation import memory_salience as _sal
            now = self.clock.now()
            for memory in memories:
                recorded = memory.get("recorded_at") or memory.get(
                    "created_at")
                age = None
                if recorded:
                    try:
                        recorded_dt = datetime.fromisoformat(
                            str(recorded).replace("Z", "+00:00"))
                        age = max(0.0, (now - recorded_dt).total_seconds())
                    except ValueError:
                        age = None
                memory["age_seconds"] = age
                memory["age_days"] = (round(age / 86400.0, 6)
                                      if age is not None else None)
                memory["temporal_salience"] = _sal(
                    importance=memory.get("importance"),
                    kind=memory.get("kind"), age_seconds=age)
                # 0.13/0.17 : origine visible — « self » (auto-écrite
                # par l'instance), « relation » (message d'une autre
                # instance, MNEMOS) vs « operateur ».
                memory["origin"] = (
                    memory.get("provenance")
                    if memory.get("provenance") in ("self", "relation")
                    else "operateur")
            return memories

    def decisions(self, limit: int = 50) -> list[dict]:
        with self._lock:
            self._ensure_open(allow_paused=True)
            events = self.history(limit=limit, event_type="decision",
                                  descending=True)
            return [e["payload"]["decision"] for e in events]

    def deadlines(self) -> list[dict]:
        with self._lock:
            self._ensure_open(allow_paused=True)
            snapshot = self.temporal.snapshot()
            return [{
                "deadline_id": d["deadline_id"],
                "title": d.get("label"),
                "label": d.get("label"),
                "due_at": d["due_at"],
                "seconds_remaining": d["seconds_remaining"],
                "overdue": d["overdue"],
                "pressure": d["pressure"],
            } for d in snapshot.get("anticipated_events", [])]

    def _trajectory_profile(self) -> dict | None:
        if self.trajectory_engine is None:
            return None
        try:
            return _jsonable(self.trajectory_engine.profile(self.clock.now()))
        except Exception:
            return None

    def _persist_trajectory_profile(self, cause: str) -> dict | None:
        """CHRONOS v0.4 0.19 : persiste le profil au point de cycle.

        Échec non bloquant mais visible (retourné, jamais silencieux
        dans state via _trajectory_persist_error).
        """
        if self.trajectory_engine is None:
            return None
        try:
            result = self.trajectory_engine.snapshot_if_changed(
                self.clock.now())
            self._trajectory_persist_error = None
            return {"cause": cause, "persisted": result["persisted"],
                    "profile_digest": result["profile_digest"],
                    "sample_size": result["profile"]["sample_size"]}
        except Exception as exc:
            self._trajectory_persist_error = (
                f"{type(exc).__name__}: {exc}")
            return {"cause": cause, "persisted": False,
                    "error": self._trajectory_persist_error}

    def _chronos_v04_status(self) -> dict:
        if self.trajectory_engine is None:
            return {"engine": "0.4", "available": False,
                    "persisted_profiles": None,
                    "note": "moteur trajectoire non branchable"}
        try:
            count = self.trajectory_engine.persisted_count()
        except Exception as exc:
            count = None
            self._trajectory_persist_error = f"{type(exc).__name__}: {exc}"
        return {
            "engine": "0.4", "available": True,
            "persisted_profiles": count,
            "persist_error": self._trajectory_persist_error,
            "alimentation": ("profil persisté aux points de cycle "
                             "tick/advance_time quand la trajectoire "
                             "change (depuis 0.19 ; historique "
                             "antérieur vide, non rétro-rempli)"),
            "bonus_historique": ("calculé et affiché, appliqué à "
                                 "aucune décision"),
        }

    def trajectory(self, limit: int = 500) -> dict:
        """Ticks paginés (plafond 10000), sessions, profil de trajectoire."""
        limit = max(1, min(10000, int(limit)))
        with self._lock:
            self._ensure_open(allow_paused=True)
            ticks = _jsonable(self.chronos_runtime.history(limit=limit))
            tdi = self.temporal.snapshot()
            return {
                "ticks": ticks,
                "sessions": [{
                    "session_id": tdi.get("session_id"),
                    "continuity_state": tdi.get("continuity_state"),
                    "session_gap_seconds": tdi.get("session_gap_seconds"),
                    "active_seconds": tdi.get("active_time_total_seconds"),
                }],
                "profile": self._trajectory_profile(),
                "chronos_v04": self._chronos_v04_status(),
                "profile_history": (
                    _jsonable(self.trajectory_engine.profile_history(
                        limit=20))
                    if self.trajectory_engine is not None else []),
                "retention": (
                    "ticks append-only, lecture paginée par limit (max 10000) ; "
                    "aucun tick automatique en mode virtuel"),
            }

    def _counters(self) -> dict:
        return {
            "journal_events": self._journal_count(),
            "memories": len(self.memories(limit=10000)),
            "decisions": self._journal_count("decision"),
            "corrections": self._journal_count("correction"),
            "chronos_events": len(self.chronos_journal.all_events()),
            "ticks": (self.chronos_runtime.count()
                      if hasattr(self.chronos_runtime, "count")
                      else len(self.chronos_runtime.history(limit=10000))),
            "deadlines": len(self.deadlines()),
            "identity_events": len(self.identity.get_history(self.instance_id)),
            "provenance_events": self.provenance.count(),
            "llm_calls": self._journal_count("llm_call"),
            "llm_errors": self._journal_count("llm_error"),
            "free_actions": self._journal_count("free_action"),
            "self_memories": self._journal_count("self_memory_recorded"),
            "self_memory_declined": self._journal_count(
                "self_memory_declined"),
            "works": len(self.works(limit=10000)),
            "works_open": sum(
                1 for w in self.works(limit=10000)
                if w["state"] != "termine"),
            "consequences": self._journal_count("work_consequence"),
            "probe_runs": self._journal_count("probe_run_completed"),
            "probe_run_refusals": self._journal_count("probe_run_refused"),
            "reference_profiles": self._journal_count(
                "reference_profile_completed"),
            "self_model_statements": self._journal_count(
                "self_model_stated"),
            "mnemos_forgotten": self._journal_count(
                "mnemos_memory_forgotten"),
            "mnemos_consolidations": self._journal_count(
                "mnemos_consolidation"),
            "relation_sent": self._journal_count(
                "relation_message_sent"),
            "relation_received": self._journal_count(
                "relation_message_received"),
        }

    def _inherited_identity(self, instance: dict) -> dict | None:
        parent_id = instance.get("parent_instance_id")
        if not parent_id or parent_id == self.instance_id:
            return None
        try:
            parent = self.identity.get_identity(parent_id)
            history = self.identity.get_history(parent_id)
        except KeyError:
            return None
        return {
            "instance_id": parent_id,
            "model_id": parent.model_id,
            "created_at": parent.created_at,
            "events": len(history),
            "chain_valid": self.identity.verify_chain(parent_id),
            "note": ("chaîne du parent copiée telle quelle, jamais réécrite ; "
                     "l'identité propre du clone est distincte"),
        }

    def _temporal_self_state(self, tdi002: dict | None = None) -> dict:
        """Portrait temporel calculé (lecture seule, rien n'est journalisé)."""
        from experiment.modulation import deadline_pressure as _dp
        tdi002 = tdi002 if tdi002 is not None else self.temporal.snapshot()
        born = self.instance.get("created_at")
        age = None
        if born:
            try:
                born_dt = datetime.fromisoformat(
                    str(born).replace("Z", "+00:00"))
                age = max(0.0, (self.clock.now() - born_dt).total_seconds())
            except ValueError:
                age = None
        deadlines = []
        for d in self.deadlines():
            computed = _dp(seconds_remaining=d.get("seconds_remaining"),
                           overdue=bool(d.get("overdue")))
            deadlines.append({**d, "pressure_computed": computed,
                              "pressure_effective": max(
                                  float(d.get("pressure") or 0.0), computed)})
        pressures = [d["pressure_effective"] for d in deadlines]
        return {
            "born_at": born,
            "age_seconds": age,
            "age_days": round(age / 86400.0, 6) if age is not None else None,
            "clock_mode": self.clock.mode,
            "phase": (self._last_chronos_step or {}).get("phase"),
            "continuity_state": tdi002.get("continuity_state"),
            "absence_duration_seconds": tdi002.get(
                "absence_duration_seconds"),
            "last_interaction_at": tdi002.get("last_interaction_at"),
            "deadline_pressure_effective": (
                max(pressures) if pressures else
                float(tdi002.get("temporal_pressure") or 0.0)),
            "deadlines": deadlines,
            "identity_temporal": self._identity_temporal_counts(),
            "modulation_enabled": bool(
                self.instance["modulation"].get("enabled")),
        }

