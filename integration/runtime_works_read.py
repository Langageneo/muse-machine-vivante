"""Lecture des travaux/conséquences du runtime (extrait 0.19).

Extraction mesurée depuis integration/runtime.py, sans changement
de comportement : fold lecture seule du journal. InstanceRuntime
hérite de ce mixin ; l'écriture des travaux reste dans runtime.
"""
from __future__ import annotations

import json

from integration.runtime_support import _jsonable, _parse_instant


class WorksReadMixin:
    """Méthodes de lecture des travaux (self = InstanceRuntime)."""

    def _works_fold(self) -> tuple[dict, list[dict]]:
        works: dict[str, dict] = {}
        consequences: list[dict] = []
        for event in self.history(limit=10000):
            payload = event.get("payload") or {}
            kind = event.get("type")
            if kind == "work_created":
                work = dict(payload["work"])
                work.setdefault("deliveries", [])
                work.setdefault("consequences", [])
                works[work["work_id"]] = work
            elif kind == "work_delivered":
                delivery = payload["delivery"]
                work = works.get(delivery["work_id"])
                if work is not None:
                    work["state"] = "livre"
                    work["attempts"] = delivery["attempt"]
                    work["last_delivery_at"] = delivery["delivered_at"]
                    work["deliveries"].append(delivery)
            elif kind == "work_consequence":
                consequence = payload["consequence"]
                consequences.append(consequence)
                work = works.get(consequence["work_id"])
                if work is not None:
                    work["state"] = "a_refaire"
                    work["cycle_started_at"] = consequence["constat_at"]
                    work["consequences"].append(consequence)
            elif kind == "work_accepted":
                work = works.get(payload["work_id"])
                if work is not None:
                    work["state"] = "termine"
                    work["completed_at"] = payload["accepted_at"]
        return works, consequences

    def _work_view(self, work: dict) -> dict:
        view = json.loads(json.dumps(work, ensure_ascii=False))
        now = self.clock.now()
        created = _parse_instant(view["created_at"])
        view["age_seconds"] = round(
            max(0.0, (now - created).total_seconds()), 3)
        if view.get("due_at"):
            due = _parse_instant(view["due_at"])
            remaining = (due - now).total_seconds()
            view["seconds_remaining"] = round(remaining, 3)
            view["overdue"] = bool(
                remaining < 0 and view["state"] != "termine")
            from experiment.modulation import deadline_pressure as _dp
            view["pressure"] = _dp(
                seconds_remaining=remaining, overdue=view["overdue"])
        else:
            view["seconds_remaining"] = None
            view["overdue"] = False
            view["pressure"] = 0.0
        return view

    def works(self, limit: int = 100) -> list[dict]:
        """Travaux de l'instance, état réel, récents d'abord."""
        with self._lock:
            self._ensure_open(allow_paused=True)
            works, _ = self._works_fold()
            ordered = sorted(works.values(),
                             key=lambda w: w["created_at"], reverse=True)
            return [self._work_view(w) for w in ordered[:limit]]

    def get_work(self, work_id: str) -> dict | None:
        with self._lock:
            self._ensure_open(allow_paused=True)
            works, _ = self._works_fold()
            work = works.get(work_id)
            return self._work_view(work) if work else None

    def consequences(self, limit: int = 50) -> list[dict]:
        """Conséquences vécues, récentes d'abord (faits, pas règles)."""
        with self._lock:
            self._ensure_open(allow_paused=True)
            _, consequences = self._works_fold()
            return list(reversed(consequences))[:limit]

