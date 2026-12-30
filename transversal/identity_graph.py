"""IDENTITY GRAPH 0.18 — identités et filiations, lecture seule.

Relie instances, parents, clones et snapshots depuis le registre et
les journaux. Chaque relation porte un statut : verified (liaison
prev_hash ou genèse propre), referentially_consistent (cohérent,
non authentifié — les 55 clones historiques), ambiguous, incomplete.
Ne modifie rien.
"""
from __future__ import annotations

import json
from pathlib import Path

from .audit_engine import AuditEngine

GRAPH_VERSION = "identity-graph-0.18.0"


class IdentityGraph:
    def __init__(self, registry, data_dir: str | Path, audit=None):
        self.registry = registry
        self.data_dir = Path(data_dir)
        self.audit = audit or AuditEngine(self.data_dir)

    def _node(self, instance: dict, audit_result: dict | None) -> dict:
        config = instance.get("config") or {}
        return {
            "instance_id": instance["instance_id"],
            "name": instance["name"],
            "kind": instance.get("instance_kind") or "material",
            "model_id": instance.get("model_id"),
            "provider": instance.get("provider"),
            "parent_instance_id": instance.get("parent_instance_id"),
            "cloned_from": config.get("cloned_from"),
            "snapshot_id": config.get("snapshot_id"),
            "life_state": instance.get("life_state"),
            "operational_state": instance.get("operational_state"),
            "experimental_state": instance.get("experimental_state"),
            "conservation_state": instance.get("conservation_state"),
            "registered_at_real": instance.get("registered_at_real"),
            "virtual_created_at": instance.get("virtual_created_at")
            or instance.get("created_at"),
            "verification_status": (audit_result or {}).get(
                "verification_status", "not_measured"),
            "integrity_unverified": bool((audit_result or {}).get(
                "integrity_unverified")),
        }

    def build(self, *, audit: bool = True) -> dict:
        instances = self.registry.list_instances(include_demo=True)
        nodes, relations = [], []
        by_id = {i["instance_id"]: i for i in instances}
        for instance in instances:
            result = (self.audit.audit_instance(instance["instance_id"])
                      if audit else None)
            nodes.append(self._node(instance, result))
            parent_id = instance.get("parent_instance_id")
            if parent_id:
                link = (result or {}).get("inter_segment_link") or {}
                if parent_id not in by_id:
                    status = "incomplete"
                elif link.get("kind") == "prev_hash" and \
                        link.get("consistent"):
                    status = "verified"
                elif link.get("consistent"):
                    status = "referentially_consistent"
                elif link.get("kind") == "none":
                    # Filiation déclarée au registre sans événement clone
                    # propre (clones isolés de profil, sources de référence).
                    status = "referentially_consistent"
                else:
                    status = "ambiguous"
                relations.append({
                    "type": "parent_child",
                    "parent_instance_id": parent_id,
                    "child_instance_id": instance["instance_id"],
                    "snapshot_id": (instance.get("config") or {}).get(
                        "snapshot_id"),
                    "link_kind": link.get("kind"),
                    "verification_status": status,
                    "verifier_version": GRAPH_VERSION,
                    "nature": "computed",
                })
        snapshots = []
        snap_dir = self.data_dir / "snapshots"
        if snap_dir.exists():
            for entry in sorted(snap_dir.iterdir()):
                manifest = entry / "manifest.json"
                if manifest.exists():
                    data = json.loads(manifest.read_text(encoding="utf-8"))
                    snapshots.append({
                        "snapshot_id": data.get("snapshot_id"),
                        "instance_id": data.get("instance_id"),
                        "journal_head": data.get("journal_head"),
                        "label": data.get("label"),
                    })
        counts = self.registry.counts()
        return {
            "version": GRAPH_VERSION,
            "counts": counts,
            "nodes": nodes,
            "relations": relations,
            "snapshots": snapshots,
            "status_counts": {
                status: sum(1 for n in nodes
                            if n["verification_status"] == status)
                for status in ("verified", "referentially_consistent",
                               "ambiguous", "incomplete", "invalid",
                               "not_measured")},
            "nature": "computed",
            "note": ("filiation reconstruite ≠ provenance historiquement "
                     "authentifiée"),
        }

    def lineage(self, instance_id: str) -> dict:
        graph = self.build(audit=True)
        nodes = {n["instance_id"]: n for n in graph["nodes"]}
        if instance_id not in nodes:
            raise KeyError(f"instance inconnue : {instance_id}")
        chain = []
        current = nodes[instance_id]
        seen = set()
        while current and current["instance_id"] not in seen:
            chain.append(current)
            seen.add(current["instance_id"])
            parent = current.get("parent_instance_id")
            current = nodes.get(parent) if parent else None
        relations = [r for r in graph["relations"]
                     if r["child_instance_id"] in seen]
        return {"instance_id": instance_id,
                "chain_root_to_instance": list(reversed(chain)),
                "relations": relations, "version": GRAPH_VERSION}
