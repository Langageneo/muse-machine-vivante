"""Autonomie de l'instance — MUSE 0.13 « L'autonomie ».

Directive de Parfait (2026-12-30) : les décisions, comportements,
identités et mémoires des instances ne doivent pas être prédéfinis par
nos paramètres écrits. Dialogue, objectifs et travaux oui ; script non.

Ce module porte les schémas minimaux des réponses libres du modèle :

- **action libre** : situation + objectif présentés, aucun candidat
  imposé ; l'instance propose sa propre action en texte libre structuré
  minimal (``action``, ``justification``, ``consequence_attendue``,
  ``confidence`` optionnelle déclarée par elle).
- **mémoire auto-écrite** : après un événement, l'instance écrit
  elle-même ce qu'elle retient (texte libre, importance choisie par
  elle), ou choisit de ne rien retenir (``retenir: false``).

Validation stricte, même esprit que la décision structurée 0.11 :
réponse invalide = erreur explicite journalisée par l'appelant, jamais
d'action ni de mémoire inventée, jamais de reformulation machine du
texte de l'instance (seuls les blancs de bord sont retirés pour les
champs courts ; le contenu de mémoire est conservé tel quel).

Mécanisme implémenté ≠ comportement démontré : ce module ouvre des
possibilités traçables ; ce que l'instance en fait reste à observer.
"""
from __future__ import annotations

import json
import re

from .llm_gateway import LLMError

AUTONOMY_VERSION = "autonomy-0.13.0"

FREE_ACTION_SCHEMA = {
    "type": "object",
    "required": ["action", "justification", "consequence_attendue"],
    "properties": {
        "action": {"type": "string", "maxLength": 2000},
        "justification": {"type": "string", "maxLength": 2000},
        "consequence_attendue": {"type": "string", "maxLength": 2000},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
    },
    "additionalProperties": False,
}

SELF_MEMORY_SCHEMA = {
    "type": "object",
    "required": ["retenir"],
    "properties": {
        "retenir": {"type": "boolean"},
        "contenu": {"type": "string", "maxLength": 4000},
        "importance": {"type": "integer", "minimum": 1, "maximum": 5},
        "raison": {"type": "string", "maxLength": 1000},
    },
    "additionalProperties": False,
}

#: États réels d'un travail dans l'environnement de l'instance.
WORK_STATES = ("a_faire", "livre", "a_refaire", "termine")
#: Constats possibles de l'opérateur/environnement sur une livraison.
WORK_OUTCOMES = ("erreur", "accepte")


def _parse_json_object(text: str, expected: str) -> dict:
    raw = (text or "").strip()
    fenced = re.match(r"^```(?:json)?\s*(.*?)\s*```$", raw, re.DOTALL)
    if fenced:
        raw = fenced.group(1).strip()
    try:
        data = json.loads(raw)
    except ValueError:
        raise LLMError(
            "invalid_response",
            f"réponse du modèle non conforme : JSON attendu {expected}"
        ) from None
    if not isinstance(data, dict):
        raise LLMError("invalid_response",
                       "réponse du modèle : objet JSON attendu")
    return data


def _required_text(data: dict, field: str, max_len: int) -> str:
    value = data.get(field)
    if not isinstance(value, str) or not value.strip():
        raise LLMError(
            "invalid_response",
            f"réponse du modèle : « {field} » absent ou vide")
    if len(value) > max_len:
        raise LLMError(
            "invalid_response",
            f"réponse du modèle : « {field} » dépasse {max_len} caractères")
    return value.strip()


def parse_free_action(text: str) -> dict:
    """Valide une action libre proposée par l'instance elle-même.

    Aucun candidat n'est imposé en amont ; ici on ne vérifie que la
    forme minimale. Invalide = ``LLMError`` explicite, rien d'inventé.
    """
    data = _parse_json_object(
        text, '{"action": …, "justification": …, '
              '"consequence_attendue": …}')
    unknown = sorted(set(data) - {"action", "justification",
                                  "consequence_attendue", "confidence"})
    if unknown:
        raise LLMError("invalid_response",
                       f"réponse du modèle : champs inconnus {unknown}")
    parsed = {
        "action": _required_text(data, "action", 2000),
        "justification": _required_text(data, "justification", 2000),
        "consequence_attendue": _required_text(
            data, "consequence_attendue", 2000),
        "confidence": None,
    }
    if "confidence" in data and data["confidence"] is not None:
        confidence = data["confidence"]
        if (isinstance(confidence, bool)
                or not isinstance(confidence, (int, float))
                or not 0.0 <= float(confidence) <= 1.0):
            raise LLMError(
                "invalid_response",
                "confidence du modèle doit être un nombre entre 0 et 1")
        parsed["confidence"] = float(confidence)
    return parsed


def parse_self_memory(text: str) -> dict:
    """Valide le choix de mémoire de l'instance (retenir ou non).

    ``retenir: false`` est un choix légitime et complet : aucune
    mémoire n'est créée. ``retenir: true`` exige le texte exact de
    l'instance et l'importance qu'elle choisit (entier 1–5).
    """
    data = _parse_json_object(
        text, '{"retenir": true, "contenu": …, "importance": 1..5} '
              'ou {"retenir": false}')
    unknown = sorted(set(data) - {"retenir", "contenu", "importance",
                                  "raison"})
    if unknown:
        raise LLMError("invalid_response",
                       f"réponse du modèle : champs inconnus {unknown}")
    retenir = data.get("retenir")
    if not isinstance(retenir, bool):
        raise LLMError(
            "invalid_response",
            "réponse du modèle : « retenir » booléen requis "
            "(le choix de retenir ou non appartient à l'instance)")
    raison = data.get("raison")
    if raison is not None:
        if not isinstance(raison, str) or len(raison) > 1000:
            raise LLMError(
                "invalid_response",
                "réponse du modèle : « raison » texte ≤ 1000 caractères")
        raison = raison.strip() or None
    if not retenir:
        contenu = data.get("contenu")
        if contenu not in (None, ""):
            raise LLMError(
                "invalid_response",
                "réponse du modèle incohérente : retenir=false avec un "
                "contenu ; aucun choix n'est interprété à sa place")
        return {"retenir": False, "contenu": None, "importance": None,
                "raison": raison}
    contenu = data.get("contenu")
    if not isinstance(contenu, str) or not contenu.strip():
        raise LLMError(
            "invalid_response",
            "réponse du modèle : « contenu » absent ou vide alors que "
            "retenir=true")
    if len(contenu) > 4000:
        raise LLMError(
            "invalid_response",
            "réponse du modèle : « contenu » dépasse 4000 caractères")
    importance = data.get("importance")
    if (isinstance(importance, bool) or not isinstance(importance, int)
            or not 1 <= importance <= 5):
        raise LLMError(
            "invalid_response",
            "réponse du modèle : « importance » entier entre 1 et 5 "
            "requis (choisie par l'instance)")
    # Texte conservé tel quel : aucune reformulation machine.
    return {"retenir": True, "contenu": contenu,
            "importance": importance, "raison": raison}
