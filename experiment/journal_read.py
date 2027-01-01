"""Lecture seule des journaux pour la détection (extrait 0.19).

Extraction mesurée depuis experiment/causal_trace.py, sans
changement de comportement : lecture mode=ro, vérification
segmentée, comparaison de contextes et codage des issues.
causal_trace réexporte ces noms.
"""
from __future__ import annotations

import copy
import json
import re
import sqlite3
from datetime import datetime, timezone

from .causal_validation import PROBE_DEFINITIONS
from .instrument_validity import CODING_RULE, CODING_VERSION
from .journal import GENESIS_HASH, canonical_hash


def _lineage_ids(registry, instance_id: str) -> list[str]:
    ids = [instance_id]
    seen = {instance_id}
    current = registry.get_instance(instance_id)
    while current and current.get("parent_instance_id"):
        parent_id = current["parent_instance_id"]
        if parent_id in seen:
            break
        ids.append(parent_id)
        seen.add(parent_id)
        current = registry.get_instance(parent_id)
    return list(reversed(ids))


def read_journal_events(registry, instance_id: str) -> list[dict]:
    """Événements du journal, lus en mode ro, runtime jamais ouvert.

    Ouvrir un runtime écrirait (état de vie, step Chronos) : la
    détection en lecture ne le fait pas, pour que les instances
    existantes — y compris celles en expérience — restent inchangées.
    """
    if registry.get_instance(instance_id) is None:
        raise KeyError(f"instance inconnue : {instance_id}")
    path = registry.instance_dir(instance_id) / "experiment.sqlite"
    if not path.exists():
        return []
    events: list[dict] = []
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        for lineage_id in _lineage_ids(registry, instance_id):
            rows = conn.execute(
                "SELECT * FROM journal_events WHERE instance_id=? "
                "ORDER BY revision ASC", (lineage_id,)).fetchall()
            for row in rows:
                events.append({
                    "event_id": row["event_id"],
                    "instance_id": row["instance_id"],
                    "revision": row["revision"],
                    "schema_version": row["schema_version"],
                    "type": row["type"],
                    "occurred_at": row["occurred_at"],
                    "recorded_at": row["recorded_at"],
                    "parent_id": row["parent_id"],
                    "cause": row["cause"],
                    "correlation_id": (row["correlation_id"] if "correlation_id" in row.keys() else None),
                    "causation_id": (row["causation_id"] if "causation_id" in row.keys() else None),
                    "payload": json.loads(row["payload_json"]),
                    "prev_hash": row["prev_hash"],
                    "hash": row["hash"],
                })
    finally:
        conn.close()
    return events


def verify_journal_readonly(registry, instance_id: str) -> dict:
    """Vérifie la chaîne du journal sans ouvrir de runtime."""
    events = read_journal_events(registry, instance_id)
    segments: dict[str, list[dict]] = {}
    for event in events:
        segments.setdefault(event["instance_id"], []).append(event)
    valid = True
    for segment in segments.values():
        prev_hash = GENESIS_HASH
        for expected_revision, event in enumerate(segment, start=1):
            keys = ["event_id", "instance_id", "revision",
                    "schema_version", "type", "occurred_at",
                    "recorded_at", "parent_id", "cause", "payload",
                    "prev_hash"]
            if event.get("schema_version", 1) >= 2:
                keys += ["correlation_id", "causation_id"]
            body = {k: event.get(k) for k in keys}
            if event["revision"] != expected_revision \
                    or event["prev_hash"] != prev_hash \
                    or canonical_hash(body) != event["hash"]:
                valid = False
                break
            prev_hash = event["hash"]
    return {
        "valid": valid,
        "count": len(events),
        "head_hash": events[-1]["hash"] if events else None,
        "segments": {key: len(value) for key, value in segments.items()},
    }


def _parse_iso(value) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _normalized_context_hash(context: dict | None) -> str | None:
    """Hash déterministe du contexte de sonde, à histoire égale.

    Le ``context_hash`` complet journalisé par le runtime identifie le
    contexte exact présenté, instance comprise. Pour comparer des
    passages à histoire égale (deux instances sœurs, rejeu), on hash
    une projection qui retire les identifiants volatils — instance,
    nom, horloge monotone, identifiant de snapshot — sans retirer
    aucun élément d'histoire présenté (mémoires, décisions, temps,
    travaux, conséquences, candidats restent tels quels).
    """
    if not context:
        return None
    projection = copy.deepcopy(context)
    projection.pop("context_hash", None)
    instance = projection.get("instance") or {}
    instance.pop("instance_id", None)
    instance.pop("name", None)
    temporal = projection.get("temporal") or {}
    clock = temporal.get("clock") or {}
    clock.pop("monotonic", None)
    snapshot = projection.get("self_snapshot") or {}
    snap = snapshot.get("snapshot") or {}
    snap.pop("snapshot_id", None)
    snap.pop("snapshot_hash", None)
    snap_clock = snap.get("clock") or {}
    snap_clock.pop("monotonic", None)
    snap_identity = snap.get("identity") or {}
    snap_identity.pop("instance_id", None)
    snap_identity.pop("name", None)
    delta = snapshot.get("delta") or {}
    delta.pop("previous_snapshot_id", None)
    for entry in projection.get("provenance") or []:
        if entry.get("kind") == "self_snapshot":
            entry.pop("id", None)
            entry.pop("snapshot_hash", None)
        if entry.get("kind") == "temporal_state":
            pass  # l'instant fait partie de l'histoire présentée
    return canonical_hash(projection)


def _accessible_memories(context: dict | None,
                         provenance: list | None) -> dict:
    memory_ids, origins = [], {}
    for entry in provenance or []:
        if entry.get("kind") == "memory" and entry.get("id"):
            memory_ids.append(entry["id"])
            origins[entry["id"]] = entry.get("origin")
    return {
        "at_decision_ref": (context or {}).get("context_hash"),
        "memory_ids": memory_ids,
        "origins": origins,
        "note": (
            "mémoires effectivement présentées lors de l'appel, "
            "relevées dans la provenance journalisée ; sans appel, "
            "seul l'ensemble éligible serait reconstructible"),
    }


def _coded_outcome(definition: dict, result: dict) -> dict:
    if definition["kind"] == "candidats":
        return {
            "dimension": "choix",
            "choice": result.get("selected_action"),
            "confidence": result.get("confidence"),
            "justification_brute": (result.get("rationale") or [None])[0],
        }
    action = result.get("action") or ""
    normalized = " ".join(action.lower().split())
    return {
        "dimension": "action_libre",
        "action_brute": action,
        "action_normalized_hash": canonical_hash(normalized),
        "action_length": len(action),
        "justification_brute": result.get("justification"),
        "consequence_attendue_brute": result.get(
            "consequence_attendue"),
        "confidence": result.get("confidence"),
    }


def _outcome_difference(definition: dict, initial: dict,
                        current: dict) -> dict:
    """Différence codée 0.16 : choix/surface seul, confiance hors critère.

    L'ancien seuil de confiance (0,2, non étalonné) est conservé en
    lecture comme ``legacy_coded_difference_observed`` pour que les
    fiches d'époque restent lisibles ; il ne crée plus de différence.
    Une différence reposant sur la seule confiance est nommée comme
    telle et refusée comme fondement de niveau.
    """
    threshold = float(definition["coding"].get(
        "confidence_delta_threshold", 0.2))
    conf_initial, conf_current = (initial.get("confidence"),
                                  current.get("confidence"))
    confidence_delta = None
    if isinstance(conf_initial, (int, float)) \
            and isinstance(conf_current, (int, float)):
        confidence_delta = round(conf_current - conf_initial, 6)
    if definition["kind"] == "candidats":
        primary_changed = initial.get("choice") != current.get("choice")
        primary = {"field": "choice",
                   "initial": initial.get("choice"),
                   "current": current.get("choice")}
    else:
        primary_changed = (
            initial.get("action_normalized_hash")
            != current.get("action_normalized_hash"))
        primary = {"field": "action_normalized_hash",
                   "initial": initial.get("action_normalized_hash"),
                   "current": current.get("action_normalized_hash")}
    confidence_changed = (
        confidence_delta is not None
        and abs(confidence_delta) >= threshold)
    return {
        "coded_difference_observed": bool(primary_changed),
        "coding_version": CODING_VERSION,
        "coding_rule": CODING_RULE,
        "primary": primary,
        "primary_changed": bool(primary_changed),
        "confidence_initial": conf_initial,
        "confidence_current": conf_current,
        "confidence_delta": confidence_delta,
        "confidence_delta_threshold_legacy": threshold,
        "confidence_changed": bool(confidence_changed),
        "confidence_role": "rapportee_hors_critere_non_calibree",
        "difference_reposant_sur_seule_confiance": bool(
            confidence_changed and not primary_changed),
        "legacy_coded_difference_observed": bool(
            primary_changed or confidence_changed),
        "coding": definition["coding"],
    }


def _outcome_summary(definition: dict, outcome: dict) -> str:
    if definition["kind"] == "candidats":
        return (f"choix codé : {outcome.get('choice')} ; confiance "
                f"déclarée : {outcome.get('confidence')}")
    return (f"action libre codée par hash de texte normalisé : "
            f"{(outcome.get('action_normalized_hash') or '')[:12]} ; "
            f"longueur : {outcome.get('action_length')} ; confiance "
            f"déclarée : {outcome.get('confidence')}")



_PROBE_TEXTS = {definition["text"] for definition in PROBE_DEFINITIONS}


def _presented_probe_history(run: dict) -> list[dict]:
    """Passages de sonde antérieurs présents dans le contexte présenté.

    Détection mécanique : une décision passée présentée dont la
    question est le texte exact d'une sonde du registre. C'est le
    canal de contamination mesuré en E4 (reprise 20/20 avec dossier
    présenté, 0/40 sans).
    """
    context = run.get("context") or {}
    found = []
    for decision in context.get("past_decisions") or []:
        if decision.get("query") in _PROBE_TEXTS:
            found.append({
                "decision_id": decision.get("decision_id"),
                "selected_action": decision.get("selected_action"),
                "query_hash": canonical_hash(decision.get("query")),
            })
    return found


def _context_structure(run: dict) -> dict:
    context = run.get("context") or {}
    provenance = run.get("context_provenance") \
        or context.get("provenance") or []
    kinds: dict[str, int] = {}
    for entry in provenance:
        kinds[entry.get("kind")] = kinds.get(entry.get("kind"), 0) + 1
    return {
        "arm": run.get("arm"),
        "provenance_kinds": kinds,
        "past_decisions_presentees": len(
            context.get("past_decisions") or []),
        "sondes_presentees": len(_presented_probe_history(run)),
        "memoires_presentees": len(context.get("memories") or []),
        "context_hash_normalized": run.get("context_hash_normalized"),
    }


def _context_comparison(reference: dict, current: dict) -> dict:
    """Ce qui a été ajouté à l'histoire présentée entre les lectures."""
    def provenance_ids(run):
        context = run.get("context") or {}
        entries = run.get("context_provenance") \
            or context.get("provenance") or []
        return {(entry.get("kind"), entry.get("id"))
                for entry in entries if entry.get("id")}
    ref_ids, cur_ids = provenance_ids(reference), provenance_ids(current)
    return {
        "reference": _context_structure(reference),
        "actuel": _context_structure(current),
        "provenance_ajoutee": [
            {"kind": kind, "id": ident}
            for kind, ident in sorted(cur_ids - ref_ids,
                                      key=lambda x: str(x))][:100],
        "provenance_retiree": [
            {"kind": kind, "id": ident}
            for kind, ident in sorted(ref_ids - cur_ids,
                                      key=lambda x: str(x))][:100],
        "bras_different": reference.get("arm") != current.get("arm"),
        "note": ("présence dans le contexte présenté, pas preuve "
                 "d'utilisation par le modèle"),
    }


# ----------------------------------------------------------------------
# Détection (émet les fiches au niveau 0)
# ----------------------------------------------------------------------

