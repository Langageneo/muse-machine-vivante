"""Infrastructure transversale NEO MUSE 0.18.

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

TRANSVERSAL_VERSION = "transversal-0.18.0"

__all__ = [
    "TRANSVERSAL_VERSION", "EVIDENCE_MODEL_VERSION", "NATURES",
    "VERIFICATION_STATUSES", "EvidenceRecord", "canonical_hash",
    "canonical_json", "make_evidence", "TransversalStore",
    "IdentityGraph", "AUDIT_VERSION", "AuditEngine",
    "DISCOVERY_VERSION", "DiscoveryEngine", "POLICY_VERSION",
    "PolicyEngine", "LIFECYCLE_VERSION", "LifecycleManager",
    "EVIDENCE_VERSION", "EvidenceEngine", "verify_dossier",
]
