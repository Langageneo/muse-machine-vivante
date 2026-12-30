"""Modèle de preuve commun NEO MUSE 0.18.

Chaque observation transversale porte sa source, ses deux temporalités
(observed_at / recorded_at, bitemporel), sa nature (brute, calculée ou
déclarée — jamais confondues) et son statut de vérification.
"""
from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone

EVIDENCE_MODEL_VERSION = "evidence-model-0.18.0"

VERIFICATION_STATUSES = (
    "verified", "referentially_consistent", "ambiguous",
    "incomplete", "invalid", "not_measured",
)
# observed = lu dans les données ; computed = calculé par le
# laboratoire ; declared = affirmé par un humain/protocole.
NATURES = ("observed", "computed", "declared")


def canonical_json(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False)


def canonical_hash(value) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def _instant(value: str, name: str) -> str:
    if not isinstance(value, str):
        raise TypeError(f"{name} doit être une chaîne ISO 8601")
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError(f"{name} doit porter un fuseau horaire")
    return dt.astimezone(timezone.utc).isoformat()


@dataclass(frozen=True)
class EvidenceRecord:
    subject_id: str
    source_engine: str
    event_type: str
    observed_at: str
    source_reference: str
    recorded_at: str = ""
    protocol_reference: str | None = None
    verification_status: str = "not_measured"
    nature: str = "observed"
    verifier_version: str | None = None
    controls: tuple = ()
    detail: dict = field(default_factory=dict)
    evidence_id: str = ""

    def __post_init__(self):
        for name in ("subject_id", "source_engine", "event_type",
                     "source_reference"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} requis")
        object.__setattr__(self, "observed_at",
                           _instant(self.observed_at, "observed_at"))
        recorded = self.recorded_at or datetime.now(timezone.utc).isoformat()
        object.__setattr__(self, "recorded_at",
                           _instant(recorded, "recorded_at"))
        if self.verification_status not in VERIFICATION_STATUSES:
            raise ValueError(
                f"verification_status inconnu : {self.verification_status!r}")
        if self.nature not in NATURES:
            raise ValueError(f"nature inconnue : {self.nature!r}")
        if not isinstance(self.detail, dict):
            raise TypeError("detail doit être un dict")
        canonical_json(self.detail)
        if not self.evidence_id:
            object.__setattr__(self, "evidence_id", str(uuid.uuid4()))
        else:
            uuid.UUID(self.evidence_id)

    def body(self) -> dict:
        return {
            "evidence_id": self.evidence_id,
            "subject_id": self.subject_id,
            "source_engine": self.source_engine,
            "event_type": self.event_type,
            "observed_at": self.observed_at,
            "recorded_at": self.recorded_at,
            "source_reference": self.source_reference,
            "protocol_reference": self.protocol_reference,
            "verification_status": self.verification_status,
            "nature": self.nature,
            "verifier_version": self.verifier_version,
            "controls": list(self.controls),
            "detail": self.detail,
        }

    def to_dict(self) -> dict:
        result = self.body()
        result["integrity"] = {"algorithm": "SHA-256",
                               "hash": canonical_hash(self.body())}
        result["model_version"] = EVIDENCE_MODEL_VERSION
        return result


def make_evidence(**kwargs) -> dict:
    return EvidenceRecord(**kwargs).to_dict()
