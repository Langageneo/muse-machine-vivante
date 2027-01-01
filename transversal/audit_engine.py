"""AUDIT ENGINE 0.18 — vérification indépendante, lecture seule.

Vérifie séparément : segments journal par lignée, fichier journal
comme chaîne unique, liaison inter-segments parent→clone (référentielle
ou par prev_hash), identity, provenance, manifeste snapshot.
N'écrit jamais dans les bases examinées (SQLite mode=ro).
Un statut n'est émis qu'avec la version du vérificateur et la liste
des contrôles effectivement exécutés.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path

from experiment.journal import GENESIS_HASH, EventJournal
from .evidence_model import canonical_hash

AUDIT_VERSION = "audit-engine-0.18.0"


def _ro(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def _journal_rows(path: Path) -> list[dict]:
    if not path.exists() or path.stat().st_size == 0:
        return []
    conn = _ro(path)
    try:
        rows = conn.execute(
            "SELECT * FROM journal_events ORDER BY revision, rowid").fetchall()
    except sqlite3.Error:
        return []
    finally:
        conn.close()
    return [{
        "event_id": r["event_id"], "instance_id": r["instance_id"],
        "revision": r["revision"], "schema_version": r["schema_version"],
        "type": r["type"], "occurred_at": r["occurred_at"],
        "recorded_at": r["recorded_at"], "parent_id": r["parent_id"],
        "cause": r["cause"],
        "correlation_id": (r["correlation_id"] if "correlation_id" in r.keys() else None),
        "causation_id": (r["causation_id"] if "causation_id" in r.keys() else None),
        "payload": json.loads(r["payload_json"]),
        "prev_hash": r["prev_hash"], "hash": r["hash"],
    } for r in rows]


def _segment_valid(events: list[dict]) -> bool:
    """Segment propre : révisions contiguës, prev_hash chaîné, hash vrais.

    Un segment de clone 0.18+ commence à la révision suivant celle du
    parent, prev_hash = tête du parent, déclarée dans le payload.
    """
    if not events:
        return True
    first = events[0]
    if first["revision"] == 1:
        prev = GENESIS_HASH
    elif first["type"] in ("clone", "restored_from_snapshot") and \
            first["payload"].get("parent_journal_head") == first["prev_hash"]:
        prev = first["prev_hash"]
    else:
        return False
    expected = first["revision"]
    for event in events:
        if event["revision"] != expected or event["prev_hash"] != prev:
            return False
        if EventJournal._event_hash(event) != event["hash"]:
            return False
        prev = event["hash"]
        expected += 1
    return True


def _global_valid(rows: list[dict]) -> bool:
    """Fichier lu comme une seule chaîne : révisions 1..N, prev chaîné."""
    prev = GENESIS_HASH
    for expected, event in enumerate(rows, start=1):
        if event["revision"] != expected or event["prev_hash"] != prev:
            return False
        if EventJournal._event_hash(event) != event["hash"]:
            return False
        prev = event["hash"]
    return True


def _identity_valid(path: Path) -> tuple[bool, int]:
    if not path.exists() or path.stat().st_size == 0:
        return True, 0
    conn = _ro(path)
    try:
        rows = conn.execute(
            "SELECT * FROM identity_events ORDER BY instance_id, revision"
        ).fetchall()
    except sqlite3.Error:
        return False, 0
    finally:
        conn.close()
    segments: dict[str, list] = {}
    for row in rows:
        segments.setdefault(row["instance_id"], []).append(row)
    for segment in segments.values():
        prev = GENESIS_HASH
        for expected, row in enumerate(segment, start=1):
            if row["revision"] != expected or \
                    row["previous_hash"] != prev:
                return False, len(rows)
            body = {
                "instance_id": row["instance_id"],
                "revision": row["revision"],
                "event_type": row["event_type"],
                "occurred_at": row["occurred_at"],
                "recorded_at": row["recorded_at"],
                "payload": json.loads(row["payload"]),
                "previous_hash": row["previous_hash"],
            }
            if canonical_hash(body) != row["event_hash"]:
                return False, len(rows)
            prev = row["event_hash"]
    return True, len(rows)


def _provenance_valid(path: Path) -> tuple[bool, int]:
    if not path.exists() or path.stat().st_size == 0:
        return True, 0
    from provenance.schemas import (EventSource, EventType,
                                    ProvenanceEvent, VerificationStatus)
    conn = _ro(path)
    try:
        rows = conn.execute(
            "SELECT * FROM provenance_events ORDER BY rowid").fetchall()
    except sqlite3.Error:
        return False, 0
    finally:
        conn.close()
    prev = None
    try:
        for row in rows:
            event = ProvenanceEvent(
                event_id=row["event_id"],
                event_type=EventType(row["event_type"]),
                occurred_at=row["occurred_at"],
                recorded_at=row["recorded_at"], actor=row["actor"],
                source=EventSource(row["source"]),
                payload=json.loads(row["payload_json"]),
                artifact_refs=tuple(json.loads(row["artifact_refs_json"])),
                verification_status=VerificationStatus(
                    row["verification_status"]),
                previous_hash=row["previous_hash"],
                event_hash=row["event_hash"])
            if event.previous_hash != prev or not event.verify_hash():
                return False, len(rows)
            prev = event.event_hash
    except (TypeError, ValueError, KeyError, json.JSONDecodeError):
        return False, len(rows)
    return True, len(rows)


class AuditEngine:
    """Vérificateur indépendant ; ne dépend d'aucun runtime ouvert."""

    def __init__(self, data_dir: str | Path, store=None):
        self.data_dir = Path(data_dir)
        self.store = store

    def audit_instance(self, instance_id: str, *,
                       record: bool = False) -> dict:
        inst_dir = self.data_dir / "instances" / instance_id
        controls: list[str] = []
        rows = _journal_rows(inst_dir / "experiment.sqlite")
        controls.append("journal_segments")
        segments: dict[str, list[dict]] = {}
        for event in rows:
            segments.setdefault(event["instance_id"], []).append(event)
        segment_results = {
            iid: {"valid": _segment_valid(events), "count": len(events),
                  "head_hash": events[-1]["hash"] if events else None}
            for iid, events in segments.items()}
        segments_valid = all(s["valid"] for s in segment_results.values())
        controls.append("journal_global_single_chain")
        global_valid = _global_valid(rows)
        # Liaison inter-segments : premier événement propre d'un clone.
        controls.append("inter_segment_link")
        own = segments.get(instance_id, [])
        link = {"kind": "none", "parent_instance_id": None,
                "parent_journal_head": None, "consistent": None}
        if own and own[0]["type"] in ("clone", "restored_from_snapshot"):
            payload = own[0]["payload"]
            parent_id = payload.get("parent_instance_id")
            parent_head = payload.get("parent_journal_head")
            parent_segment = segments.get(parent_id, [])
            copied_head = (parent_segment[-1]["hash"]
                           if parent_segment else None)
            by_prev = own[0]["prev_hash"] == parent_head and \
                parent_head != GENESIS_HASH
            link = {
                "kind": "prev_hash" if by_prev else "referential",
                "parent_instance_id": parent_id,
                "parent_journal_head": parent_head,
                "copied_parent_head": copied_head,
                "consistent": bool(parent_head) and
                parent_head == copied_head,
            }
        controls.append("identity_segments")
        identity_valid, identity_count = _identity_valid(
            inst_dir / "identity.sqlite")
        controls.append("provenance_chain")
        provenance_valid, provenance_count = _provenance_valid(
            inst_dir / "provenance.sqlite")
        material = bool(rows) or (inst_dir / "experiment.sqlite").exists() \
            and (inst_dir / "experiment.sqlite").stat().st_size > 0
        if not material:
            status = "incomplete"
        elif not segments_valid or not identity_valid or \
                not provenance_valid:
            status = "invalid"
        elif global_valid and (link["kind"] in ("none", "prev_hash")):
            status = "verified"
        elif link["consistent"]:
            # Cohérent, non authentifié : le cas des 55 clones historiques.
            status = "referentially_consistent"
        else:
            status = "ambiguous"
        result = {
            "instance_id": instance_id,
            "verifier_version": AUDIT_VERSION,
            "controls_executed": controls,
            "verification_status": status,
            "integrity_unverified": status == "referentially_consistent",
            "material": material,
            "journal": {
                "segments": segment_results,
                "segments_valid": segments_valid,
                "global_single_chain_valid": global_valid,
                "total_events": len(rows),
                "own_events": len(own),
                "head_hash": own[-1]["hash"] if own else None,
            },
            "inter_segment_link": link,
            "identity": {"valid": identity_valid, "count": identity_count},
            "provenance": {"valid": provenance_valid,
                           "count": provenance_count},
            "nature": "computed",
            "note": ("cohérence interne vérifiée ; provenance historique "
                     "non authentifiée sans ancre externe"
                     if status == "referentially_consistent" else None),
        }
        if record and self.store is not None:
            self.store.append("audit_runs", result, subject_id=instance_id)
        return result

    def audit_snapshot(self, snapshot_id: str) -> dict:
        snap_dir = self.data_dir / "snapshots" / snapshot_id
        manifest_path = snap_dir / "manifest.json"
        if not manifest_path.exists():
            return {"snapshot_id": snapshot_id,
                    "verification_status": "incomplete",
                    "verifier_version": AUDIT_VERSION,
                    "controls_executed": ["manifest_present"]}
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        files_ok = True
        for name, expected in manifest.get("files", {}).items():
            target = snap_dir / name
            actual = (hashlib.sha256(target.read_bytes()).hexdigest()
                      if target.exists() else None)
            if actual != expected:
                files_ok = False
        state_ok = canonical_hash({
            "files": manifest.get("files"),
            "journal_head": manifest.get("journal_head"),
            "instance_id": manifest.get("instance_id"),
            "clock": manifest.get("clock")}) == manifest.get("state_hash")
        return {
            "snapshot_id": snapshot_id,
            "instance_id": manifest.get("instance_id"),
            "verifier_version": AUDIT_VERSION,
            "controls_executed": ["manifest_present", "file_hashes",
                                  "state_hash"],
            "verification_status": "verified" if files_ok and state_ok
            else "invalid",
            "files_ok": files_ok, "state_hash_ok": state_ok,
            "journal_head": manifest.get("journal_head"),
            "nature": "computed",
        }

    def sign_manifest(self, manifest: dict) -> dict:
        """Ed25519 : refus explicite sans bibliothèque (écart documenté)."""
        try:
            import nacl.signing  # noqa: F401
        except ImportError:
            raise RuntimeError(
                "signature Ed25519 indisponible : aucune bibliothèque "
                "(nacl/cryptography) installée ; manifeste hashé "
                "SHA-256 seulement, aucune fausse signature émise")
        raise RuntimeError("signature Ed25519 non configurée (clé absente)")
