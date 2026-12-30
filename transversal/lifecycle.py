"""LIFECYCLE MANAGEMENT 0.18 — trois états séparés, append-only.

- opérationnel : created / active / paused / interrupted / archived /
  retired (le « running » historique sans processus est clarifié :
  active exige un runtime ouvert, vérifié par l'appelant)
- expérimental : libre / en_protocole / suspendu / temoin_protege
- conservation : vivant / archive / retire_operationnel
Transitions explicites, journalisées dans la base transversale ;
aucune réécriture de l'historique d'instance.
"""
from __future__ import annotations

LIFECYCLE_VERSION = "lifecycle-0.18.0"

OPERATIONAL = ("created", "active", "paused", "interrupted",
               "archived", "retired")
EXPERIMENTAL = ("libre", "en_protocole", "suspendu", "temoin_protege")
CONSERVATION = ("vivant", "archive", "retire_operationnel")

_TRANSITIONS = {
    "operational": {
        "created": {"active", "paused", "archived", "retired"},
        "active": {"paused", "interrupted", "archived", "retired"},
        "paused": {"active", "archived", "retired"},
        "interrupted": {"active", "paused", "archived", "retired"},
        "archived": {"retired"},
        "retired": set(),
    },
    "experimental": {
        "libre": {"en_protocole", "suspendu", "temoin_protege"},
        "en_protocole": {"libre", "suspendu"},
        "suspendu": {"libre", "en_protocole"},
        "temoin_protege": {"libre"},
    },
    "conservation": {
        "vivant": {"archive", "retire_operationnel"},
        "archive": {"retire_operationnel"},
        "retire_operationnel": set(),
    },
}
_DOMAINS = {"operational": OPERATIONAL, "experimental": EXPERIMENTAL,
            "conservation": CONSERVATION}


class LifecycleManager:
    def __init__(self, registry, store=None):
        self.registry = registry
        self.store = store

    def states(self, instance_id: str, *,
               runtime_open: bool = False) -> dict:
        instance = self.registry.get_instance(instance_id)
        if instance is None:
            raise KeyError(f"instance inconnue : {instance_id}")
        operational = instance.get("operational_state")
        if not operational:
            # Dérivation honnête depuis l'ancien life_state, sans écrire.
            operational = {
                "created": "created", "paused": "paused",
                "interrupted": "interrupted",
                "running": "active" if runtime_open else "paused",
            }.get(instance.get("life_state"), "created")
        return {
            "instance_id": instance_id,
            "kind": instance.get("instance_kind") or "material",
            "operational_state": operational,
            "operational_derived": not instance.get("operational_state"),
            "runtime_open": bool(runtime_open),
            "experimental_state": instance.get("experimental_state")
            or "libre",
            "conservation_state": instance.get("conservation_state")
            or "vivant",
            "legacy_life_state": instance.get("life_state"),
            "version": LIFECYCLE_VERSION,
        }

    def transition(self, instance_id: str, *, domain: str, to_state: str,
                   actor: str, reason: str = "") -> dict:
        if domain not in _DOMAINS:
            raise ValueError(f"domaine inconnu : {domain!r}")
        if to_state not in _DOMAINS[domain]:
            raise ValueError(f"état inconnu pour {domain} : {to_state!r}")
        if not actor or not actor.strip():
            raise ValueError("actor requis")
        current = self.states(instance_id)
        from_state = current[f"{domain}_state"]
        if to_state != from_state and \
                to_state not in _TRANSITIONS[domain].get(from_state, set()):
            raise ValueError(
                f"transition {domain} interdite : "
                f"{from_state} -> {to_state}")
        self.registry.update_instance(
            instance_id, **{f"{domain}_state": to_state})
        record = {
            "version": LIFECYCLE_VERSION, "instance_id": instance_id,
            "domain": domain, "from_state": from_state,
            "to_state": to_state, "actor": actor, "reason": reason,
            "nature": "declared",
        }
        if self.store is not None:
            stored = self.store.append("lifecycle_transitions", record,
                                       subject_id=instance_id)
            record["record_id"] = stored["record_id"]
            record["hash"] = stored["hash"]
        return record

    def history(self, instance_id: str) -> list[dict]:
        if self.store is None:
            return []
        return self.store.list_records("lifecycle_transitions",
                                       subject_id=instance_id)
