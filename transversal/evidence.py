"""EVIDENCE ENGINE 0.19 — dossiers scientifiques reproductibles.

Produit un dossier JSON + HTML autonome : protocoles cités, résultats
positifs ET négatifs (anomalies, refus, limites d'instruments),
audit d'intégrité, graphe de filiation, usage réel des organes.
Manifeste SHA-256 vérifiable par un tiers sans le laboratoire
(verify_dossier), signable Ed25519 (pur Python RFC 8032,
transversal/ed25519.py) si une graine est fournie explicitement ;
sans clé, signature refusée et déclarée absente. SHA-256 seul ne
prouve pas l'authenticité. Aucun indicateur inventé : chaque nombre
vient d'une collecte ou d'un audit, étiqueté nature=observed/computed.
"""
from __future__ import annotations

import html
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .anomalies import declared_anomalies
from .audit_engine import AuditEngine
from .ed25519 import ED25519_VERSION, fingerprint, public_key_from_seed, sign, verify as ed25519_verify
from .discovery import DiscoveryEngine
from .evidence_model import canonical_hash, canonical_json
from .identity_graph import IdentityGraph

EVIDENCE_VERSION = "evidence-engine-0.19.0"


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
                      anomalies: dict | None = None,
                      signing_seed: bytes | None = None,
                      signer_label: str | None = None) -> dict:
        graph = self.graph.build(audit=True)
        usage = self.discovery.usage_summary(self.registry)
        negative = {
            "integrity_unverified_instances": [
                n for n in graph["nodes"] if n["integrity_unverified"]],
            "status_counts": graph["status_counts"],
            "anomalies_declared": (anomalies if anomalies is not None
                                   else declared_anomalies()),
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
        dossier_hash = canonical_hash(
            {k: v for k, v in dossier.items() if k != "manifest"})
        if signing_seed is not None:
            # Refus explicite si la graine est invalide (ValueError
            # d'ed25519) : jamais de fausse signature.
            public = public_key_from_seed(signing_seed)
            message = signing_message(dossier_hash)
            signature = {
                "algorithm": "Ed25519",
                "implementation": ED25519_VERSION,
                "public_key": public.hex(),
                "public_key_fingerprint": fingerprint(public),
                "signer_label": signer_label,
                "signed_payload": message.decode("utf-8"),
                "signature": sign(signing_seed, message).hex(),
            }
            note = ("signature Ed25519 présente ; l'authenticité "
                    "n'est établie que si la clé publique est obtenue "
                    "par un canal indépendant du dossier")
        else:
            signature = None
            note = ("aucune signature : pas de clé fournie, signature "
                    "refusée plutôt que simulée ; SHA-256 seul ne "
                    "prouve pas l'authenticité")
        dossier["manifest"] = {
            "algorithm": "SHA-256",
            "dossier_hash": dossier_hash,
            "signature": signature,
            "signature_note": note,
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
<p>Signature : {html.escape(str((dossier['manifest'].get('signature') or {}).get('public_key_fingerprint') or 'absente'))}</p>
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


def signing_message(dossier_hash: str) -> bytes:
    """Charge signée canonique, liée au hash du corps du dossier."""
    return f"NEO-MUSE-EVIDENCE-DOSSIER-V1:{dossier_hash}".encode("utf-8")


def verify_dossier(dossier: dict,
                   trusted_public_key: bytes | None = None) -> dict:
    """Vérification par un tiers : hash recalculé + signature si présente.

    ``valid`` = intégrité du corps ET (signature valide si présente).
    ``authenticity`` distingue : ``prouvee_cle_de_confiance`` (clé
    épinglée par l'appelant), ``signature_valide_cle_non_epinglee``
    (cohérente mais émetteur non authentifié),
    ``non_prouvee_sha256_seul`` (aucune signature — SHA-256 seul ne
    prouve pas l'authenticité), ``signature_invalide``.
    """
    manifest = dossier.get("manifest") or {}
    body = {k: v for k, v in dossier.items() if k != "manifest"}
    actual = canonical_hash(body)
    hash_valid = actual == manifest.get("dossier_hash")
    controls = ["dossier_hash_recomputed"]
    signature = manifest.get("signature")
    if not signature:
        return {
            "valid": hash_valid, "hash_valid": hash_valid,
            "expected": manifest.get("dossier_hash"), "actual": actual,
            "algorithm": manifest.get("algorithm"),
            "signature_present": False, "signature_valid": None,
            "authenticity": "non_prouvee_sha256_seul",
            "note": "SHA-256 seul ne prouve pas l'authenticité",
            "controls_executed": controls,
            "verifier_version": EVIDENCE_VERSION,
        }
    controls.append("ed25519_signature_checked")
    try:
        public = bytes.fromhex(signature["public_key"])
        sig = bytes.fromhex(signature["signature"])
        payload_ok = (signature.get("signed_payload")
                      == signing_message(actual).decode("utf-8"))
        sig_valid = bool(payload_ok and hash_valid
                         and ed25519_verify(public,
                                            signing_message(actual), sig))
    except (KeyError, TypeError, ValueError):
        public, sig_valid = b"", False
    if not sig_valid:
        authenticity = "signature_invalide"
    elif trusted_public_key is not None:
        authenticity = ("prouvee_cle_de_confiance"
                        if bytes(trusted_public_key) == public
                        else "signature_valide_autre_cle")
        controls.append("trusted_public_key_compared")
    else:
        authenticity = "signature_valide_cle_non_epinglee"
    return {
        "valid": bool(hash_valid and sig_valid),
        "hash_valid": hash_valid,
        "expected": manifest.get("dossier_hash"), "actual": actual,
        "algorithm": manifest.get("algorithm"),
        "signature_present": True, "signature_valid": sig_valid,
        "public_key_fingerprint": (fingerprint(public)
                                   if len(public) == 32 else None),
        "authenticity": authenticity,
        "note": ("authenticité établie seulement avec une clé "
                 "publique obtenue par un canal indépendant"),
        "controls_executed": controls,
        "verifier_version": EVIDENCE_VERSION,
    }
