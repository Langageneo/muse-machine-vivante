"""SELF-MODEL énoncé par l'instance — MUSE 0.17 « Organes NEO MUSE ».

Directive de Parfait (2026-12-30) : le modèle de soi doit être construit
par l'instance elle-même, pas calculé par nos règles. Ce module porte
l'énoncé de l'instance : texte libre structuré minimal, daté, hashé,
versionné, avec delta mécanique vs l'énoncé précédent. L'énoncé est
journalisé dans le journal chaîné append-only de l'instance
(``self_model_stated``) et présenté ensuite à l'instance comme SES
propres données. La machine ne le réécrit, ne le corrige et ne le
reformule jamais : seuls les blancs de bord des champs courts sont
retirés, comme pour l'action libre 0.13.

Le SELF-MODEL calculé v0.6 (``engines/cognition/muse_v06.SelfModel``,
registre de capacités/limites écrit par nous) est conservé comme mesure
EXTERNE distincte et étiquetée. L'écart entre l'énoncé et le calculé est
une donnée affichée (recouvrement lexical descriptif), jamais un verdict
de vérité : la machine ne dit pas qui a raison.

Non-influence : le prompt (``llm_context.build_self_model_prompt``) ne
suggère aucune identité, aucune capacité et aucun changement attendu ;
« je ne sais pas » et « rien n'a changé » sont des réponses complètes.
Mécanisme implémenté ≠ transformation démontrée.
"""
from __future__ import annotations

import re

from .autonomy import _parse_json_object
from .journal import canonical_hash
from .llm_gateway import LLMError

SELF_MODEL_VERSION = "self-model-enonce-0.17.0"

#: Champs de l'énoncé, dans l'ordre de présentation.
STATEMENT_FIELDS = (
    "je_suis", "capacites_percues", "limites_percues",
    "changements_percus", "incertitudes",
)
_LIST_FIELDS = ("capacites_percues", "limites_percues", "incertitudes")

SELF_MODEL_SCHEMA = {
    "type": "object",
    "required": ["je_suis", "capacites_percues", "limites_percues",
                 "changements_percus"],
    "properties": {
        "je_suis": {"type": "string", "maxLength": 2000},
        "capacites_percues": {
            "type": "array", "items": {"type": "string", "maxLength": 500},
            "maxItems": 20},
        "limites_percues": {
            "type": "array", "items": {"type": "string", "maxLength": 500},
            "maxItems": 20},
        "changements_percus": {"type": "string", "maxLength": 2000},
        "incertitudes": {
            "type": "array", "items": {"type": "string", "maxLength": 500},
            "maxItems": 20},
    },
    "additionalProperties": False,
}

_TOKEN_RE = re.compile(r"[a-zà-ÿ0-9]{3,}", re.IGNORECASE)


def _text_field(data: dict, field: str, max_len: int) -> str:
    value = data.get(field)
    if not isinstance(value, str) or not value.strip():
        raise LLMError(
            "invalid_response",
            f"réponse du modèle : « {field} » absent ou vide "
            "(l'énoncé de soi appartient à l'instance, rien n'est "
            "inventé à sa place)")
    if len(value) > max_len:
        raise LLMError(
            "invalid_response",
            f"réponse du modèle : « {field} » dépasse {max_len} caractères")
    return value.strip()


def _list_field(data: dict, field: str, *, required: bool) -> list[str]:
    value = data.get(field)
    if value is None:
        if required:
            raise LLMError(
                "invalid_response",
                f"réponse du modèle : « {field} » absent "
                "(une liste vide est une réponse complète)")
        return []
    # Texte libre accepté : une chaîne devient un élément unique,
    # conservée telle quelle (blancs de bord retirés).
    if isinstance(value, str):
        return [value.strip()] if value.strip() else []
    if not isinstance(value, list):
        raise LLMError(
            "invalid_response",
            f"réponse du modèle : « {field} » doit être une liste de "
            "textes (ou un texte)")
    if len(value) > 20:
        raise LLMError(
            "invalid_response",
            f"réponse du modèle : « {field} » dépasse 20 éléments")
    items = []
    for item in value:
        if not isinstance(item, str) or not item.strip():
            raise LLMError(
                "invalid_response",
                f"réponse du modèle : élément vide dans « {field} »")
        if len(item) > 500:
            raise LLMError(
                "invalid_response",
                f"réponse du modèle : élément de « {field} » "
                "dépasse 500 caractères")
        items.append(item.strip())
    return items


def parse_self_model_statement(text: str) -> dict:
    """Valide l'énoncé de soi de l'instance (forme minimale seulement).

    Aucun contenu n'est attendu, suggéré ni corrigé. Invalide =
    ``LLMError`` explicite journalisée par l'appelant.
    """
    data = _parse_json_object(
        text, '{"je_suis": …, "capacites_percues": […], '
              '"limites_percues": […], "changements_percus": …}')
    unknown = sorted(set(data) - set(STATEMENT_FIELDS))
    if unknown:
        raise LLMError("invalid_response",
                       f"réponse du modèle : champs inconnus {unknown}")
    return {
        "je_suis": _text_field(data, "je_suis", 2000),
        "capacites_percues": _list_field(
            data, "capacites_percues", required=True),
        "limites_percues": _list_field(
            data, "limites_percues", required=True),
        "changements_percus": _text_field(
            data, "changements_percus", 2000),
        "incertitudes": _list_field(data, "incertitudes", required=False),
    }


def statement_hash(*, instance_id: str, statement_number: int,
                   stated_at: str, fields: dict,
                   previous_statement_hash: str | None) -> str:
    """Hash de l'énoncé, chaîné au précédent (versionnement traçable)."""
    return canonical_hash({
        "version": SELF_MODEL_VERSION,
        "instance_id": instance_id,
        "statement_number": statement_number,
        "stated_at": stated_at,
        "fields": {k: fields[k] for k in STATEMENT_FIELDS},
        "previous_statement_hash": previous_statement_hash,
    })


def statement_delta(previous: dict | None, current: dict) -> dict:
    """Delta MÉCANIQUE entre deux énoncés (aucune interprétation).

    Champs modifiés, éléments ajoutés/retirés des listes, longueurs.
    Le sens du changement appartient à l'instance et au lecteur, pas
    à la machine.
    """
    if previous is None:
        return {
            "premier_enonce": True,
            "champs_modifies": list(STATEMENT_FIELDS),
            "note": ("premier énoncé de soi de cette instance ; "
                     "aucun delta n'est calculable"),
        }
    changed = [f for f in STATEMENT_FIELDS
               if previous.get(f) != current.get(f)]
    lists = {}
    for field in _LIST_FIELDS:
        before = list(previous.get(field) or [])
        after = list(current.get(field) or [])
        lists[field] = {
            "ajoutes": [x for x in after if x not in before],
            "retires": [x for x in before if x not in after],
            "conserves": [x for x in after if x in before],
        }
    return {
        "premier_enonce": False,
        "champs_modifies": changed,
        "listes": lists,
        "longueurs": {
            f: {"avant": len(str(previous.get(f) or "")),
                "apres": len(str(current.get(f) or ""))}
            for f in ("je_suis", "changements_percus")},
        "note": ("delta mécanique de surface entre les deux énoncés "
                 "de l'instance ; aucune interprétation machine"),
    }


def _tokens(text: str) -> set[str]:
    return {t.lower() for t in _TOKEN_RE.findall(text or "")}


def gap_vs_computed(statement: dict | None, computed: dict) -> dict:
    """Écart DESCRIPTIF entre l'énoncé (instance) et le calculé (v0.6).

    Recouvrement lexical élément par élément. Un élément « seulement
    énoncé » n'est ni vrai ni faux : c'est ce que l'instance dit d'elle
    et que notre registre externe ne contient pas, et réciproquement.
    """
    computed_caps = list(computed.get("capabilities") or [])
    computed_limits = list(computed.get("limitations") or [])
    base = {
        "version": SELF_MODEL_VERSION,
        "calcule": {
            "source": "calcule_regles_v0.6",
            "label": ("SELF-MODEL calculé par règles (mesure externe "
                      "écrite par la machine, pas par l'instance)"),
            "capacites": computed_caps,
            "limites": computed_limits,
        },
        "note": ("écart descriptif de surface (recouvrement lexical) ; "
                 "la machine ne tranche pas qui a raison"),
    }
    if statement is None:
        return {**base, "enonce": None,
                "etat": "aucun_enonce",
                "message": ("l'instance n'a encore rien énoncé "
                            "d'elle-même ; seul le calculé externe "
                            "existe, étiqueté comme tel")}

    def compare(stated_items, computed_items):
        rows = []
        matched_computed = set()
        for item in stated_items:
            item_tokens = _tokens(item)
            best, best_overlap = None, 0
            for candidate in computed_items:
                overlap = len(item_tokens & _tokens(candidate))
                if overlap > best_overlap:
                    best, best_overlap = candidate, overlap
            if best is not None and best_overlap > 0:
                matched_computed.add(best)
            rows.append({
                "enonce": item,
                "recouvrement_lexical_max": best_overlap,
                "element_calcule_le_plus_proche": (
                    best if best_overlap > 0 else None),
            })
        return {
            "elements": rows,
            "seulement_enonces": [
                r["enonce"] for r in rows
                if r["recouvrement_lexical_max"] == 0],
            "seulement_calcules": [
                c for c in computed_items if c not in matched_computed],
        }

    return {
        **base,
        "etat": "enonce_present",
        "enonce": {
            "source": "instance",
            "label": ("SELF-MODEL énoncé par l'instance elle-même, "
                      "jamais réécrit par la machine"),
            "statement_id": statement.get("statement_id"),
            "statement_number": statement.get("statement_number"),
            "stated_at": statement.get("stated_at"),
            "statement_hash": statement.get("statement_hash"),
        },
        "capacites": compare(
            list(statement.get("capacites_percues") or []), computed_caps),
        "limites": compare(
            list(statement.get("limites_percues") or []), computed_limits),
    }


def fold_statements(events: list[dict]) -> list[dict]:
    """Énoncés de soi depuis le journal chaîné, ordre chronologique."""
    statements = []
    for event in events:
        if event.get("type") == "self_model_stated":
            payload = dict(event.get("payload") or {})
            payload["event_id"] = event.get("event_id")
            payload["journal_revision"] = event.get("revision")
            statements.append(payload)
    return statements
