"""Constantes et helpers du runtime (extrait 0.19).

Extraction mesurée depuis integration/runtime.py, sans changement
de comportement : fichiers de bases, leases, mapping provenance et
helpers purs (_jsonable, _accepts, _parse_instant). runtime
réexporte ces noms.
"""
from __future__ import annotations

import inspect
from dataclasses import asdict, is_dataclass
from datetime import datetime, timezone

from provenance.schemas import EventSource, EventType


DB_FILES = (
    "cognition.sqlite", "chronos.sqlite", "tdi001.sqlite",
    "identity.sqlite", "provenance.sqlite", "experiment.sqlite",
)
# En temps virtuel, un saut d'horloge contrôlé ne doit pas faire expirer le
# lease TDI-002 : l'interruption y est tracée par life_state + journal.
_VIRTUAL_LEASE_SECONDS = 10 * 365.25 * 86400
_REAL_LEASE_SECONDS = 90.0

# Mapping honnête vers l'enum provenance 0.8 ; le type fin vit dans le payload.
_PROVENANCE_MAP = {
    "genesis": (EventType.ORIGIN, EventSource.DECLARED),
    "clone": (EventType.REPRODUCTION, EventSource.IMPORTED),
    "restored_from_snapshot": (EventType.REPRODUCTION, EventSource.IMPORTED),
    "restored": (EventType.EVOLUTION, EventSource.OBSERVED),
    "interaction": (EventType.EVIDENCE, EventSource.DECLARED),
    "memory_recorded": (EventType.EVIDENCE, EventSource.DECLARED),
    "decision": (EventType.EXPERIMENT, EventSource.OBSERVED),
    "correction": (EventType.EXPERIMENT, EventSource.DECLARED),
    "deadline_registered": (EventType.EVIDENCE, EventSource.DECLARED),
    "time_advanced": (EventType.EVIDENCE, EventSource.OBSERVED),
    "absence_detected": (EventType.EVIDENCE, EventSource.OBSERVED),
    "resumed_after_absence": (EventType.EVOLUTION, EventSource.OBSERVED),
    "engine_toggled": (EventType.EVOLUTION, EventSource.DECLARED),
    "paused": (EventType.EVOLUTION, EventSource.DECLARED),
    "resumed": (EventType.EVOLUTION, EventSource.DECLARED),
    "snapshot_created": (EventType.EVIDENCE, EventSource.OBSERVED),
    "divergence_detected": (EventType.EVIDENCE, EventSource.OBSERVED),
    "tick": (EventType.EVIDENCE, EventSource.OBSERVED),
    "llm_call": (EventType.EXPERIMENT, EventSource.OBSERVED),
    "llm_error": (EventType.EXPERIMENT, EventSource.OBSERVED),
    "rule_ranking": (EventType.EVIDENCE, EventSource.OBSERVED),
    "self_snapshot": (EventType.EVIDENCE, EventSource.OBSERVED),
    "free_action": (EventType.EXPERIMENT, EventSource.OBSERVED),
    "self_memory_recorded": (EventType.EVIDENCE, EventSource.OBSERVED),
    "self_memory_declined": (EventType.EVIDENCE, EventSource.OBSERVED),
    "work_created": (EventType.EVIDENCE, EventSource.DECLARED),
    "work_delivered": (EventType.EVIDENCE, EventSource.OBSERVED),
    "work_consequence": (EventType.EVIDENCE, EventSource.OBSERVED),
    "work_accepted": (EventType.EVIDENCE, EventSource.OBSERVED),
    # 0.14 : passages de sonde de détection, événements de vie visibles.
    "probe_run_started": (EventType.EXPERIMENT, EventSource.OBSERVED),
    "probe_run_completed": (EventType.EXPERIMENT, EventSource.OBSERVED),
    "probe_run_refused": (EventType.EXPERIMENT, EventSource.OBSERVED),
    "probe_run_error": (EventType.EXPERIMENT, EventSource.OBSERVED),
    "reference_profile_started": (EventType.EXPERIMENT, EventSource.OBSERVED),
    "reference_profile_completed": (EventType.EXPERIMENT, EventSource.OBSERVED),
    # 0.17 : organes NEO MUSE.
    "self_model_stated": (EventType.EVIDENCE, EventSource.OBSERVED),
    "mnemos_memory_forgotten": (EventType.EVIDENCE, EventSource.DECLARED),
    "mnemos_consolidation": (EventType.EVIDENCE, EventSource.OBSERVED),
    "mnemos_consolidation_declined": (EventType.EVIDENCE, EventSource.OBSERVED),
    "relation_message_sent": (EventType.EVIDENCE, EventSource.OBSERVED),
    "relation_message_received": (EventType.EVIDENCE, EventSource.OBSERVED),
}


def _jsonable(value):
    if is_dataclass(value) and not isinstance(value, type):
        return _jsonable(asdict(value))
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def _accepts(callable_obj, name: str) -> bool:
    try:
        params = inspect.signature(callable_obj).parameters
    except (TypeError, ValueError):
        return False
    return name in params or any(
        p.kind is inspect.Parameter.VAR_KEYWORD for p in params.values()
    )


def _parse_instant(value: str | datetime) -> datetime:
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if not isinstance(value, datetime) or value.tzinfo is None:
        raise ValueError("instant ISO 8601 avec fuseau horaire requis")
    return value.astimezone(timezone.utc)


