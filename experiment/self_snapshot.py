"""Snapshot de soi temporel — MUSE 0.13 « L'autonomie » (né en 0.12).

Mécanisme : l'instance se voit elle-même dans son état, réel ou virtuel.
Un snapshot de soi est un portrait daté et journalisé — horloge, âge,
phase, continuité, absence, pression d'échéance, compteurs, saillance
des mémoires principales, identité — présenté à l'instance comme des
DONNÉES dans son contexte, avec le delta par rapport au snapshot
précédent : c'est ainsi qu'elle peut percevoir son propre devenir, pas
seulement un état figé.

Aucune conscience scriptée : la machine présente une représentation ;
elle n'écrit ni « tu es consciente » ni la conclusion à en tirer. Ce que
l'instance en fait — références à son âge, son absence, sa phase — est
une observation à relever, pas un effet garanti.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from .journal import canonical_hash

SNAPSHOT_VERSION = "self-snapshot-0.13.0"


def self_snapshot_enabled(modulation: dict | None) -> bool:
    """Réglage effectif d'ablation du snapshot de soi (0.13).

    Clé explicite ``self_snapshot_enabled`` si présente ; sinon (anciennes
    instances, jamais réécrites) le snapshot suit la modulation, comme
    en 0.12 — défaut inchangé.
    """
    modulation = modulation or {}
    if "self_snapshot_enabled" in modulation:
        return bool(modulation["self_snapshot_enabled"])
    return bool(modulation.get("enabled"))


def _parse(value) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def build_self_snapshot(*, instance: dict, clock: dict,
                        temporal_self: dict, counters: dict,
                        memories: list[dict],
                        modulation: dict) -> dict:
    """Portrait daté de l'instance, hashé, prêt à journaliser."""
    top_memories = []
    for memory in memories[:8]:
        salience = memory.get("temporal_salience") or {}
        top_memories.append({
            "memory_id": memory.get("memory_id"),
            "kind": memory.get("kind"),
            "importance": memory.get("importance"),
            "age_days": memory.get("age_days"),
            "salience": salience.get("salience"),
        })
    top_memories.sort(key=lambda m: -(m["salience"] or 0.0))
    snapshot = {
        "snapshot_version": SNAPSHOT_VERSION,
        "snapshot_id": str(uuid.uuid4()),
        "taken_at": clock.get("now_iso"),
        "identity": {
            "instance_id": instance.get("instance_id"),
            "name": instance.get("name"),
            "provider": instance.get("provider"),
            "model_id": instance.get("model_id"),
            "born_at": instance.get("created_at"),
            "demo": bool(instance.get("demo")),
        },
        "clock": {
            "mode": clock.get("mode"),
            "now_iso": clock.get("now_iso"),
            "monotonic": clock.get("monotonic"),
            "age_seconds": temporal_self.get("age_seconds"),
            "age_days": temporal_self.get("age_days"),
        },
        "state": {
            "phase": temporal_self.get("phase"),
            "continuity_state": temporal_self.get("continuity_state"),
            "absence_duration_seconds": temporal_self.get(
                "absence_duration_seconds"),
            "last_interaction_at": temporal_self.get("last_interaction_at"),
            "deadline_pressure_effective": temporal_self.get(
                "deadline_pressure_effective"),
            "deadlines": temporal_self.get("deadlines", []),
        },
        "counters": dict(counters),
        "identity_temporal": temporal_self.get("identity_temporal", {}),
        "top_memories_by_salience": top_memories,
        "modulation": {
            "enabled": bool((modulation or {}).get("enabled")),
            "policy_version": (modulation or {}).get("policy_version"),
            "self_snapshot_enabled": self_snapshot_enabled(modulation),
        },
    }
    snapshot["snapshot_hash"] = canonical_hash(snapshot)
    return snapshot


def snapshot_delta(previous: dict | None, current: dict) -> dict | None:
    """Différence entre deux snapshots de soi : le devenir, en quantités."""
    if not previous:
        return None
    prev_at = _parse(previous.get("taken_at"))
    curr_at = _parse(current.get("taken_at"))
    elapsed = None
    if prev_at and curr_at:
        elapsed = round((curr_at - prev_at).total_seconds(), 3)
    prev_state = previous.get("state") or {}
    curr_state = current.get("state") or {}
    prev_pressure = prev_state.get("deadline_pressure_effective")
    curr_pressure = curr_state.get("deadline_pressure_effective")
    counters_delta = {}
    for key, value in (current.get("counters") or {}).items():
        before = (previous.get("counters") or {}).get(key)
        if isinstance(value, (int, float)) and isinstance(before, (int, float)):
            counters_delta[key] = value - before
    prev_salience = {m["memory_id"]: m.get("salience")
                     for m in previous.get("top_memories_by_salience", [])}
    salience_changes = []
    for memory in current.get("top_memories_by_salience", []):
        before = prev_salience.get(memory["memory_id"])
        if before is not None and memory.get("salience") is not None:
            salience_changes.append({
                "memory_id": memory["memory_id"],
                "salience_before": before,
                "salience_now": memory["salience"],
                "delta": round(memory["salience"] - before, 6),
                "age_days_now": memory.get("age_days"),
            })
    return {
        "previous_snapshot_id": previous.get("snapshot_id"),
        "previous_taken_at": previous.get("taken_at"),
        "elapsed_seconds": elapsed,
        "elapsed_days": (round(elapsed / 86400.0, 6)
                         if elapsed is not None else None),
        "phase_before": prev_state.get("phase"),
        "phase_now": curr_state.get("phase"),
        "phase_changed": prev_state.get("phase") != curr_state.get("phase"),
        "continuity_before": prev_state.get("continuity_state"),
        "continuity_now": curr_state.get("continuity_state"),
        "deadline_pressure_before": prev_pressure,
        "deadline_pressure_now": curr_pressure,
        "deadline_pressure_delta": (
            round(curr_pressure - prev_pressure, 6)
            if isinstance(prev_pressure, (int, float))
            and isinstance(curr_pressure, (int, float)) else None),
        "absence_duration_seconds_now": curr_state.get(
            "absence_duration_seconds"),
        "counters_delta": counters_delta,
        "salience_changes": salience_changes,
    }
