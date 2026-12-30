"""EVIDENCE ENGINE 0.18 — dossiers scientifiques reproductibles.

Produit un dossier JSON + HTML autonome : protocoles cités, résultats
positifs ET négatifs (anomalies, refus, limites d'instruments),
audit d'intégrité, graphe de filiation, usage réel des organes.
Manifeste SHA-256 vérifiable par un tiers sans le laboratoire
(verify_dossier). Aucun indicateur inventé : chaque nombre vient
d'une collecte ou d'un audit, étiqueté nature=observed/computed.
"""
from __future__ import annotations

import html
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .audit_engine import AuditEngine
from .discovery import DiscoveryEngine
from .evidence_model import canonical_hash, canonical_json
from .identity_graph import IdentityGraph

EVIDENCE_VERSION = "evidence-engine-0.18.0"


class EvidenceEngine:
    def __init__(self, registry, data_dir: str | Path, store=None):
        self.registry = registry
        self.data_dir = Path(data_dir)
        self.store = store
        self.audit = AuditEngine(self.data_dir)
        self.graph = IdentityGraph(registry, self.data_dir,
                                   audit=self.audit)
        self.discovery = DiscoveryEngine(self.data_dir)

    def build_dossier(self, *, title: str = "Dossier de preuves NEO MUSE",
                      causal_overview: dict | None = None,
                      anomalies: dict | None = None) -> dict:
        graph = self.graph.build(audit=True)
        usage = self.discovery.usage_summary(self.registry)
        negative = {
            "integrity_unverified_instances": [
                n for n in graph["nodes"] if n["integrity_unverified"]],
            "status_counts": graph["status_counts"],
            "anomalies_declared": anomalies,
            "instrument_limits": (
                "aucun instrument neutre validé ; sondes bornées "
                "directionnel/surface après calibration E1-E4 ; "
                "non_observe réservé aux instruments validés"),
            "organ_usage": usage,
        }
        dossier = {
            "dossier_id": str(uuid.uuid4()),
            "title": title,
            "version": EVIDENCE_VERSION,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "counts": graph["counts"],
            "identity_graph": {
                "nodes": graph["nodes"], "relations": graph["relations"],
                "snapshots": graph["snapshots"],
                "status_counts": graph["status_counts"]},
            "causal_overview": causal_overview,
            "negative_results_and_limits": negative,
            "guarantees": {
                "provenance": "source conservée, calculé ≠ brut",
                "filiation": "cohérent ≠ authentifié",
                "contradictions": "anomalies et refus inclus",
                "non_mutation": "collecte et audit en lecture seule",
            },
            "nature": "computed",
        }
        dossier["manifest"] = {
            "algorithm": "SHA-256",
            "dossier_hash": canonical_hash(
                {k: v for k, v in dossier.items() if k != "manifest"}),
            "signature": None,
            "signature_note": ("Ed25519 indisponible sans bibliothèque ; "
                               "hash SHA-256 seulement, écart documenté"),
        }
        if self.store is not None:
            self.store.append("evidence_packages", {
                "dossier_id": dossier["dossier_id"], "title": title,
                "dossier_hash": dossier["manifest"]["dossier_hash"],
                "counts": dossier["counts"]},
                subject_id=dossier["dossier_id"])
        return dossier

    def render_html(self, dossier: dict) -> str:
        counts = dossier["counts"]
        status = dossier["identity_graph"]["status_counts"]
        rows = "".join(
            f"<tr><td>{html.escape(str(k))}</td><td>{v}</td></tr>"
            for k, v in status.items())
        unverified = dossier["negative_results_and_limits"][
            "integrity_unverified_instances"]
        return f"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8">
<title>{html.escape(dossier['title'])}</title>
<style>body{{font-family:system-ui,sans-serif;margin:2rem;max-width:60rem}}
table{{border-collapse:collapse}}td,th{{border:1px solid #888;padding:.3rem .6rem}}
</style></head><body>
<h1>{html.escape(dossier['title'])}</h1>
<p>Généré le {html.escape(dossier['generated_at'])} ·
{dossier['version']} · dossier {dossier['dossier_id']}</p>
<p>Instances matérielles : {counts.get('material')} ·
sources de référence : {counts.get('source_reference')} ·
total registre : {counts.get('total')}</p>
<h2>Statuts de vérification</h2>
<table><tr><th>Statut</th><th>Instances</th></tr>{rows}</table>
<h2>Résultats négatifs et limites</h2>
<p>{html.escape(dossier['negative_results_and_limits']['instrument_limits'])}</p>
<p>Instances integrity_unverified : {len(unverified)} (filiation
référentielle cohérente, provenance non authentifiée).</p>
<h2>Manifeste</h2>
<p>SHA-256 : <code>{dossier['manifest']['dossier_hash']}</code></p>
<p>{html.escape(dossier['manifest']['signature_note'])}</p>
</body></html>"""

    def export(self, out_dir: str | Path, **kwargs) -> dict:
        dossier = self.build_dossier(**kwargs)
        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
        json_path = out / "dossier-preuves.json"
        html_path = out / "dossier-preuves.html"
        json_path.write_text(
            json.dumps(dossier, ensure_ascii=False, indent=2),
            encoding="utf-8")
        html_path.write_text(self.render_html(dossier), encoding="utf-8")
        return {"dossier": dossier, "json_path": str(json_path),
                "html_path": str(html_path)}


def verify_dossier(dossier: dict) -> dict:
    """Vérification par un tiers : recalcule le hash du manifeste."""
    manifest = dossier.get("manifest") or {}
    body = {k: v for k, v in dossier.items() if k != "manifest"}
    actual = canonical_hash(body)
    return {
        "valid": actual == manifest.get("dossier_hash"),
        "expected": manifest.get("dossier_hash"),
        "actual": actual,
        "algorithm": manifest.get("algorithm"),
        "controls_executed": ["dossier_hash_recomputed"],
        "verifier_version": EVIDENCE_VERSION,
    }
