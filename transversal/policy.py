"""POLICY ENGINE 0.18 — refus par défaut, RBAC + ABAC léger.

Permissions granulaires : consulter, cloner, expérimenter,
administrer, exporter. Autorisations temporaires (just-in-time)
avec expiration ; chaque décision est journalisée dans la base
transversale append-only. Séparation des rôles humains :
directeur (tout), operateur (consulter/expérimenter/exporter),
auditeur (consulter/exporter), aucun rôle = refus.
ABAC : une instance integrity_unverified/suspendue refuse
« expérimenter » et « cloner » même à un rôle autorisé, sauf
dérogation temporaire explicite du directeur.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

POLICY_VERSION = "policy-engine-0.18.0"

PERMISSIONS = ("consulter", "cloner", "experimenter", "administrer",
               "exporter")
ROLES = {
    "directeur": set(PERMISSIONS),
    "operateur": {"consulter", "experimenter", "exporter"},
    "auditeur": {"consulter", "exporter"},
    "instance": {"consulter"},
}
# Actions bloquées par attribut sur instance suspendue/non vérifiée.
_SUSPENDED_BLOCKS = {"experimenter", "cloner"}


class PolicyEngine:
    def __init__(self, store=None):
        self.store = store
        self._grants: list[dict] = []  # autorisations temporaires (session)

    def grant_temporary(self, *, subject: str, permission: str,
                        granted_by_role: str, minutes: float,
                        instance_id: str | None = None,
                        reason: str = "") -> dict:
        if permission not in PERMISSIONS:
            raise ValueError(f"permission inconnue : {permission!r}")
        if granted_by_role != "directeur":
            raise PermissionError(
                "seul le directeur accorde une autorisation temporaire")
        if minutes <= 0:
            raise ValueError("durée positive requise")
        grant = {
            "subject": subject, "permission": permission,
            "instance_id": instance_id, "reason": reason,
            "granted_by_role": granted_by_role,
            "expires_at": (datetime.now(timezone.utc)
                           + timedelta(minutes=float(minutes))).isoformat(),
        }
        self._grants.append(grant)
        self._journal("grant_temporary", grant, instance_id)
        return grant

    def _active_grant(self, subject: str, permission: str,
                      instance_id: str | None) -> dict | None:
        now = datetime.now(timezone.utc)
        for grant in self._grants:
            if grant["subject"] != subject or \
                    grant["permission"] != permission:
                continue
            if grant["instance_id"] not in (None, instance_id):
                continue
            if datetime.fromisoformat(grant["expires_at"]) > now:
                return grant
        return None

    def decide(self, *, subject: str, role: str | None, permission: str,
               instance_id: str | None = None,
               instance_suspended: bool = False,
               integrity_unverified: bool = False) -> dict:
        """Refus par défaut ; décision journalisée, jamais silencieuse."""
        reasons: list[str] = []
        allowed = False
        if permission not in PERMISSIONS:
            reasons.append(f"permission inconnue : {permission}")
        elif role not in ROLES:
            reasons.append("aucun rôle reconnu : refus par défaut")
        elif permission not in ROLES[role]:
            reasons.append(f"rôle {role} sans permission {permission}")
        else:
            allowed = True
            reasons.append(f"rôle {role} autorise {permission}")
        grant = self._active_grant(subject, permission, instance_id)
        if grant and not allowed:
            allowed = True
            reasons.append("autorisation temporaire du directeur active")
        if allowed and permission in _SUSPENDED_BLOCKS and \
                (instance_suspended or integrity_unverified) and not grant:
            allowed = False
            reasons.append(
                "instance suspendue/integrity_unverified : "
                f"{permission} refusé sans dérogation temporaire "
                "explicite du directeur")
        decision = {
            "version": POLICY_VERSION, "subject": subject, "role": role,
            "permission": permission, "instance_id": instance_id,
            "allowed": allowed, "reasons": reasons,
            "temporary_grant": bool(grant),
            "decided_at": datetime.now(timezone.utc).isoformat(),
            "nature": "computed",
        }
        self._journal("policy_decision", decision, instance_id)
        return decision

    def _journal(self, kind: str, payload: dict,
                 instance_id: str | None) -> None:
        if self.store is not None:
            self.store.append("policy_decisions",
                              {"kind": kind, **payload},
                              subject_id=instance_id)
