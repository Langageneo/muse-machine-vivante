"""DISCOVERY ENGINE 0.18 — collecte multicanale en lecture seule.

Adaptateurs normalisés par moteur (CHRONOS, MNEMOS via journal,
RELATION via journal, SELF-MODEL, runtime/journal, provenance,
cognition, TDI, identity). Source originale conservée sur chaque
enregistrement ; déduplication par empreinte sans effacement
(les doublons sont comptés et référencés, jamais supprimés).
N'écrit jamais dans les bases sources (mode=ro).
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from .evidence_model import canonical_hash, make_evidence

DISCOVERY_VERSION = "discovery-engine-0.18.0"

# moteur -> (fichier, table, colonne temps ou None, filtre optionnel)
_ADAPTERS = {
    "runtime_journal": ("experiment.sqlite", "journal_events",
                        "occurred_at", None),
    "chronos": ("chronos.sqlite", "events", None, None),
    "cognition": ("cognition.sqlite", "events", None, None),
    "tdi001": ("tdi001.sqlite", "temporal_events", None, None),
    "identity": ("identity.sqlite", "identity_events", "occurred_at", None),
    "provenance": ("provenance.sqlite", "provenance_events",
                   "occurred_at", None),
}
_JOURNAL_FILTERS = {
    "mnemos": ("mnemos_memory_forgotten", "mnemos_consolidation",
               "mnemos_consolidation_declined", "self_memory_recorded",
               "self_memory_declined"),
    "relation": ("relation_message_sent", "relation_message_received"),
    "self_model": ("self_model_stated",),
}


def _ro(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


class DiscoveryEngine:
    def __init__(self, data_dir: str | Path):
        self.data_dir = Path(data_dir)

    def engines(self) -> list[str]:
        return sorted(list(_ADAPTERS) + list(_JOURNAL_FILTERS))

    def collect_instance(self, instance_id: str, *,
                         engines: list[str] | None = None,
                         limit_per_engine: int = 200) -> dict:
        inst_dir = self.data_dir / "instances" / instance_id
        wanted = engines or self.engines()
        records, duplicates = [], []
        seen: dict[str, str] = {}
        per_engine: dict[str, dict] = {}
        for engine in wanted:
            found = self._collect_engine(inst_dir, instance_id, engine,
                                         limit_per_engine)
            kept = 0
            for record in found:
                fingerprint = record["integrity"]["hash"]
                if fingerprint in seen:
                    duplicates.append({
                        "evidence_id": record["evidence_id"],
                        "duplicate_of": seen[fingerprint],
                        "source_engine": engine,
                        "note": "doublon référencé, non effacé"})
                    continue
                seen[fingerprint] = record["evidence_id"]
                records.append(record)
                kept += 1
            per_engine[engine] = {"collected": len(found), "kept": kept}
        return {
            "version": DISCOVERY_VERSION,
            "instance_id": instance_id,
            "per_engine": per_engine,
            "records": records,
            "duplicates": duplicates,
            "nature": "observed",
            "note": "collecte lecture seule ; sources originales conservées",
        }

    def _collect_engine(self, inst_dir: Path, instance_id: str,
                        engine: str, limit: int) -> list[dict]:
        if engine in _JOURNAL_FILTERS:
            return self._journal_filtered(inst_dir, instance_id, engine,
                                          _JOURNAL_FILTERS[engine], limit)
        if engine not in _ADAPTERS:
            raise ValueError(f"moteur inconnu : {engine!r}")
        filename, table, time_col, _ = _ADAPTERS[engine]
        path = inst_dir / filename
        if not path.exists() or path.stat().st_size == 0:
            return []
        conn = _ro(path)
        try:
            columns = [r[1] for r in conn.execute(
                f"PRAGMA table_info({table})")]
            if not columns:
                return []
            rows = conn.execute(
                f"SELECT * FROM {table} ORDER BY rowid DESC LIMIT ?",
                (int(limit),)).fetchall()
        except sqlite3.Error:
            return []
        finally:
            conn.close()
        records = []
        for row in reversed(rows):
            data = {k: row[k] for k in row.keys()}
            observed = None
            for candidate in (time_col, "occurred_at", "recorded_at",
                              "created_at", "timestamp"):
                if candidate and data.get(candidate):
                    observed = str(data[candidate])
                    break
            if not observed:
                continue  # pas de temps lisible : pas d'enregistrement inventé
            try:
                records.append(make_evidence(
                    subject_id=instance_id, source_engine=engine,
                    event_type=str(data.get("type") or
                                   data.get("event_type") or table),
                    observed_at=observed,
                    source_reference=f"{filename}:{table}:"
                                     f"{data.get('event_id') or canonical_hash(data)[:16]}",
                    verification_status="not_measured",
                    nature="observed",
                    detail={"row_hash": canonical_hash(
                        {k: str(v)[:200] for k, v in data.items()})}))
            except (TypeError, ValueError):
                continue
        return records

    def _journal_filtered(self, inst_dir: Path, instance_id: str,
                          engine: str, types: tuple,
                          limit: int) -> list[dict]:
        path = inst_dir / "experiment.sqlite"
        if not path.exists() or path.stat().st_size == 0:
            return []
        conn = _ro(path)
        try:
            marks = ",".join("?" * len(types))
            rows = conn.execute(
                f"SELECT * FROM journal_events WHERE instance_id=? "
                f"AND type IN ({marks}) ORDER BY revision DESC LIMIT ?",
                (instance_id, *types, int(limit))).fetchall()
        except sqlite3.Error:
            return []
        finally:
            conn.close()
        return [make_evidence(
            subject_id=instance_id, source_engine=engine,
            event_type=row["type"], observed_at=row["occurred_at"],
            recorded_at=row["recorded_at"],
            source_reference=f"experiment.sqlite:journal_events:"
                             f"{row['event_id']}",
            verification_status="not_measured", nature="observed",
            detail={"revision": row["revision"], "hash": row["hash"],
                    "payload": json.loads(row["payload_json"])})
            for row in reversed(rows)]

    def usage_summary(self, registry) -> dict:
        """Usage réel quantifié MNEMOS/RELATION/SELF-MODEL (journal)."""
        totals = {engine: 0 for engine in _JOURNAL_FILTERS}
        instances_with = {engine: 0 for engine in _JOURNAL_FILTERS}
        for instance in registry.list_instances(include_demo=True):
            iid = instance["instance_id"]
            for engine, types in _JOURNAL_FILTERS.items():
                found = self._journal_filtered(
                    self.data_dir / "instances" / iid, iid, engine, types,
                    10000)
                totals[engine] += len(found)
                if found:
                    instances_with[engine] += 1
        return {"version": DISCOVERY_VERSION, "events": totals,
                "instances_with_events": instances_with,
                "nature": "computed",
                "note": "usage journalisé vivant ; tests et lectures API "
                        "sans événement non comptés"}
