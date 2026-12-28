from __future__ import annotations

import json
import hashlib
import re
from datetime import datetime, timezone
from dataclasses import dataclass, replace
from enum import Enum
from typing import Any

class EventType(str, Enum):
    ORIGIN = "origin"
    EVOLUTION = "evolution"
    EXPERIMENT = "experiment"
    EVIDENCE = "evidence"
    REPRODUCTION = "reproduction"
    CLAIM = "claim"

class EventSource(str, Enum):
    DECLARED = "declared"
    OBSERVED = "observed"
    IMPORTED = "imported"

class VerificationStatus(str, Enum):
    PENDING = "pending"
    VERIFIED = "verified"
    REJECTED = "rejected"


@dataclass(frozen=True)
class ProvenanceEvent:
    event_id: str
    event_type: EventType
    occurred_at: str
    recorded_at: str
    actor: str
    source: EventSource
    payload: dict[str, Any]
    artifact_refs: tuple[str, ...] = ()
    verification_status: VerificationStatus = VerificationStatus.PENDING
    previous_hash: str | None = None
    event_hash: str | None = None

    def __post_init__(self):
        if not isinstance(self.event_id, str) or not isinstance(self.actor, str):
            raise TypeError("event_id and actor must be strings")
        if not self.event_id.strip() or not self.actor.strip():
            raise ValueError("event_id and actor are required")
        if not isinstance(self.event_type, EventType) or not isinstance(self.source, EventSource):
            raise TypeError("Invalid event type or source")
        if not isinstance(self.verification_status, VerificationStatus):
            raise TypeError("Invalid verification status")
        for name, value in (("occurred_at", self.occurred_at), ("recorded_at", self.recorded_at)):
            if not isinstance(value, str):
                raise TypeError(f"{name} must be a string")
            try:
                dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
            except ValueError as exc:
                raise ValueError(f"Invalid {name} timestamp") from exc
            if dt.tzinfo is None or dt.utcoffset() is None:
                raise ValueError("Timestamps must include a timezone")
            # Normalisation UTC (0.9) : même instant, même représentation,
            # donc même hash quelle que soit l'offset d'origine.
            object.__setattr__(self, name, dt.astimezone(timezone.utc).isoformat())
        if not isinstance(self.payload, dict):
            raise TypeError("payload must be a dictionary")
        json.dumps(self.payload, sort_keys=True, ensure_ascii=False, allow_nan=False)
        if not isinstance(self.artifact_refs, tuple) or any(not isinstance(x, str) or not x.strip() for x in self.artifact_refs):
            raise ValueError("artifact_refs must contain non-empty strings")
        for value in (self.previous_hash, self.event_hash):
            if value is not None and (not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value)):
                raise ValueError("Hashes must be 64 lowercase hexadecimal characters")

    def canonical_payload(self) -> dict[str, Any]:
        return {"event_id": self.event_id, "event_type": self.event_type.value, "occurred_at": self.occurred_at, "recorded_at": self.recorded_at, "actor": self.actor, "source": self.source.value, "payload": self.payload, "artifact_refs": list(self.artifact_refs), "verification_status": self.verification_status.value, "previous_hash": self.previous_hash}

    def to_dict(self) -> dict[str, Any]:
        result = self.canonical_payload()
        result["event_hash"] = self.event_hash
        return result

    def compute_hash(self) -> str:
        encoded = json.dumps(self.canonical_payload(), sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

    def with_hash(self) -> ProvenanceEvent:
        return replace(self, event_hash=self.compute_hash())

    def verify_hash(self) -> bool:
        return self.event_hash is not None and self.event_hash == self.compute_hash()
