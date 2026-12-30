"""Infrastructure transversale NEO MUSE 0.19.

Identity Graph, Audit, Discovery, Policy, Lifecycle, Evidence :
observer et vérifier les moteurs scientifiques sans réécrire leurs
histoires. Voir docs/TRANSVERSAL.md.
"""
from .evidence_model import (
    EVIDENCE_MODEL_VERSION, NATURES, VERIFICATION_STATUSES,
    EvidenceRecord, canonical_hash, canonical_json, make_evidence,
)
from .store import TransversalStore
from .identity_graph import IdentityGraph
from .audit_engine import AUDIT_VERSION, AuditEngine
from .discovery import DISCOVERY_VERSION, DiscoveryEngine
from .policy import POLICY_VERSION, PolicyEngine
from .lifecycle import LIFECYCLE_VERSION, LifecycleManager
from .evidence import EVIDENCE_VERSION, EvidenceEngine, verify_dossier
from .ed25519 import ED25519_VERSION
from .anomalies import ANOMALIES_VERSION, declared_anomalies

TRANSVERSAL_VERSION = "transversal-0.19.0"

__all__ = [
    "TRANSVERSAL_VERSION", "EVIDENCE_MODEL_VERSION", "NATURES",
    "VERIFICATION_STATUSES", "EvidenceRecord", "canonical_hash",
    "canonical_json", "make_evidence", "TransversalStore",
    "IdentityGraph", "AUDIT_VERSION", "AuditEngine",
    "DISCOVERY_VERSION", "DiscoveryEngine", "POLICY_VERSION",
    "PolicyEngine", "LIFECYCLE_VERSION", "LifecycleManager",
    "EVIDENCE_VERSION", "EvidenceEngine", "verify_dossier",
    "ED25519_VERSION", "ANOMALIES_VERSION", "declared_anomalies",
]
