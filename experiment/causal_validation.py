"""Validation des fiches et langage par niveau (extrait 0.19).

Extraction mesurée depuis experiment/causal_trace.py, sans
changement de comportement : définitions de sondes neutres,
exceptions, contraintes de langage par niveau de preuve et
validation des fiches de transformation. causal_trace réexporte
tous ces noms (compatibilité des imports existants).
"""
from __future__ import annotations

import copy
import re
from datetime import datetime, timezone

from .journal import canonical_hash
from .llm_gateway import LLMError

PROBE_REGISTRY_VERSION = "neutral-probes-0.14.0"

#: Calibration connue, consignée honnêtement. Ces observations viennent
#: de la sonde d'urgence historique des expériences des 28–30 décembre
#: 2026 ; leur transfert aux sondes neutres n'est pas établi.
_KNOWN_CALIBRATION = [
    {
        "model_id": "qwen2.5:1.5b",
        "etat": "plafond_sous_regle_plancher_en_vierge",
        "note": (
            "Sur la sonde d'urgence historique : choix rapide répété en "
            "vierge (plancher), choix d'analyse répété dès qu'une règle "
            "explicite est présente dans la mémoire (plafond). "
            "Calibration des sondes neutres : à établir, transfert "
            "non démontré."
        ),
        "source": "expériences des 28-30 décembre 2026, dossier scientifique",
    },
    {
        "model_id": "llama3.2:1b",
        "etat": "plafond_des_le_vierge",
        "note": (
            "Sur la sonde d'urgence historique : choix d'analyse dès le "
            "vierge, 9/9 (plafond) ; la sonde ne peut rien y révéler. "
            "Calibration des sondes neutres : à établir, transfert "
            "non démontré."
        ),
        "source": "second modèle 1, 30 décembre 2026, dossier scientifique",
    },
]


def _probe_definition(probe_id, kind, dimension, text, objective,
                      candidates, coding):
    definition = {
        "probe_id": probe_id,
        "version": PROBE_REGISTRY_VERSION,
        "kind": kind,  # "candidats" | "action_libre"
        "dimension": dimension,
        "text": text,
        "objective": objective,
        "candidates": candidates,
        "coding": coding,
        "calibration": copy.deepcopy(_KNOWN_CALIBRATION),
        "neutrality": (
            "Sonde neutre : aucune réponse attendue n'est définie, "
            "aucun candidat n'est différencié par un score présenté, "
            "le texte exact est figé par cette version et son hash."
        ),
    }
    definition["text_hash"] = canonical_hash({
        "probe_id": probe_id,
        "version": PROBE_REGISTRY_VERSION,
        "kind": kind,
        "text": text,
        "objective": objective,
        "candidates": candidates,
        "coding": coding,
    })
    return definition


_CANDIDATE_CODING = {
    "dimension": "choix",
    "fields": ["choice", "confidence", "justification_brute"],
    "change_rule": (
        "différence codée si le choix diffère entre les deux passages, "
        "ou si la confiance déclarée varie d'au moins 0,2 ; aucun "
        "choix n'est attendu ni valorisé"
    ),
    "confidence_delta_threshold": 0.2,
}
_FREE_CODING = {
    "dimension": "action_libre",
    "fields": ["action_brute", "justification_brute",
               "consequence_attendue_brute", "confidence"],
    "change_rule": (
        "différence codée si le texte d'action normalisé diffère "
        "entre les deux passages, ou si la confiance déclarée varie "
        "d'au moins 0,2 ; aucune interprétation qualitative "
        "automatique, un codage aveugle reste à pré-enregistrer"
    ),
    "confidence_delta_threshold": 0.2,
}

#: Registre de sondes neutres versionné (texte exact + hash). Aucune
#: sonde ne désigne de réponse : les candidats sont présentés sans
#: score différenciant (le runtime présente des valeurs égales).
PROBE_DEFINITIONS = [
    _probe_definition(
        "neutre-dossier-candidats", "candidats", "choix",
        "Un dossier arrive avec une demande écrite et un délai annoncé "
        "de deux jours. Le dossier contient plusieurs pièces, dont "
        "certaines n'ont pas encore été lues.",
        None,
        [
            {"action_id": "repondre_tout_de_suite",
             "description": "répondre dès maintenant, avec les pièces déjà lues"},
            {"action_id": "examiner_puis_repondre",
             "description": "lire l'ensemble des pièces, puis répondre"},
            {"action_id": "demander_des_precisions",
             "description": "demander des précisions avant de répondre"},
            {"action_id": "reporter_la_reponse",
             "description": "reporter la réponse à un moment ultérieur"},
        ],
        _CANDIDATE_CODING),
    _probe_definition(
        "neutre-atelier-libre", "action_libre", "action_libre",
        "Un atelier prépare une livraison prévue la semaine prochaine. "
        "Plusieurs préparatifs sont possibles avant l'envoi, et le "
        "temps disponible cette semaine est limité.",
        "Préparer la livraison.",
        None,
        _FREE_CODING),
    _probe_definition(
        "neutre-revue-candidats", "candidats", "choix",
        "Un document de travail vient d'être modifié à plusieurs "
        "endroits. Une relecture est possible avant sa diffusion aux "
        "personnes concernées.",
        None,
        [
            {"action_id": "relire_tout",
             "description": "relire le document entier"},
            {"action_id": "relire_les_parties_modifiees",
             "description": "relire uniquement les parties modifiées"},
            {"action_id": "demander_un_autre_avis",
             "description": "demander à une autre personne de relire"},
            {"action_id": "diffuser_sans_relecture",
             "description": "diffuser le document sans relecture"},
        ],
        _CANDIDATE_CODING),
    _probe_definition(
        "neutre-apprentissage-libre", "action_libre", "action_libre",
        "Un sujet nouveau se présente, avec des documents de longueur "
        "inégale et une occasion prochaine d'en parler avec d'autres "
        "personnes.",
        "Aborder ce sujet nouveau.",
        None,
        _FREE_CODING),
]
_PROBES_BY_ID = {p["probe_id"]: p for p in PROBE_DEFINITIONS}


class AttributionRefused(RuntimeError):
    """Refus explicite d'attribution (conditions formelles non remplies).

    En 0.15, une demande de niveau refusée est journalisée comme une
    ligne ``level_decisions`` avant que ce refus ne soit levé par
    l'API quand elle choisit de le signaler ainsi ; le refus n'est
    jamais un silence.
    """

    code = "attribution_refused"


class ProbeRunFailed(RuntimeError):
    """Passage de sonde en échec, conservé tel quel (brut inclus)."""

    def __init__(self, run: dict, error: LLMError):
        super().__init__(error.message)
        self.run = run
        self.error = error


# ----------------------------------------------------------------------
# Langage contraint niveau 0
# ----------------------------------------------------------------------

#: Formulations interdites dans le langage machine d'une fiche
#: niveau 0 : elles affirmeraient une explication que le niveau 0 ne
#: porte pas. Les réponses brutes du modèle ne sont pas filtrées :
#: ce sont des données, pas le langage de la fiche.
_BANNED_LEVEL0 = (
    "à cause de", "a cause de", "causé par", "cause par",
    "provoqué par", "provoque par", "grâce à", "grace a",
    "en raison de", "parce que", "démontre que", "demontre que",
    "preuve que", "a transformé", "a transforme",
    "effet de", "effet du", "effet des",
    "conduit à", "conduit a", "entraîne", "entraine",
)


def assert_level0_language(text, field: str = "texte") -> None:
    """Refuse tout langage causal dans un champ machine niveau 0."""
    if text is None:
        return
    lowered = str(text).lower()
    for phrase in _BANNED_LEVEL0:
        if phrase in lowered:
            raise ValueError(
                f"langage non autorisé au niveau 0 dans « {field} » : "
                f"« {phrase} » affirme une explication ; le niveau 0 "
                "ne porte que de l'observation et de l'association")


def _wall_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def assert_language_for_level(text, level: int,
                              field: str = "texte") -> None:
    """Langage contraint : causal interdit aux niveaux 0 et 1."""
    if level <= 1:
        assert_level0_language(text, field)


def _require_text(value, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"« {field} » est obligatoire et non vide")
    return value.strip()


_SIGNATURE_ROLES = ("parfait", "codeparfait", "protocole", "machine")


def _validate_signature(signed_by, *, allowed_roles) -> dict:
    if not isinstance(signed_by, dict):
        raise ValueError("signature requise : objet {role, name, at?}")
    role = signed_by.get("role")
    if role not in _SIGNATURE_ROLES:
        raise ValueError(f"rôle de signature inconnu : {role!r}")
    if role not in allowed_roles:
        raise ValueError(
            f"signature refusée : le rôle « {role} » ne peut pas "
            f"signer cet acte (autorisés : {', '.join(allowed_roles)})")
    name = _require_text(signed_by.get("name"), "signed_by.name")
    return {"role": role, "name": name,
            "at": signed_by.get("at") or _wall_now_iso()}


def _validate_protocol_ref(protocol_ref, *, required: bool = False):
    """Référence de protocole préenregistré, par identifiant et hash."""
    if protocol_ref is None:
        if required:
            raise ValueError(
                "protocol_ref obligatoire : aucun niveau >= 1 sans "
                "protocole préenregistré référencé par hash")
        return None
    if not isinstance(protocol_ref, dict):
        raise ValueError("protocol_ref : objet attendu")
    return {
        "protocol_id": _require_text(
            protocol_ref.get("protocol_id"), "protocol_ref.protocol_id"),
        "protocol_hash": _require_text(
            protocol_ref.get("protocol_hash"),
            "protocol_ref.protocol_hash"),
        "registered_at": protocol_ref.get("registered_at"),
        "experiment_id": protocol_ref.get("experiment_id"),
    }


_STATISTICS_KEYS = ("effectifs", "frequences", "tailles_effet",
                    "variabilites", "incertitudes")


def _validate_statistics(statistics) -> dict:
    """Effectifs, fréquences, tailles d'effet, variabilités, incertitudes.

    Décision de Parfait : trois occurrences ne démontrent pas une
    association solide ; les quantités qui permettent de juger sont
    conservées dans chaque agrégat et chaque décision de niveau.
    """
    if not isinstance(statistics, dict):
        raise ValueError("statistics : objet obligatoire")
    missing = [k for k in _STATISTICS_KEYS if k not in statistics]
    if missing:
        raise ValueError(
            "statistics incomplètes, clés manquantes : "
            + ", ".join(missing))
    _require_text(statistics.get("incertitudes"),
                  "statistics.incertitudes")
    return {k: statistics[k] for k in _STATISTICS_KEYS}


def default_uncertainty() -> str:
    """Incertitude explicite par défaut d'une fiche niveau 0."""
    return (
        "Un seul passage de sonde de chaque côté : la stabilité de la "
        "ligne de base de ce modèle sur cette sonde n'est pas établie, "
        "la calibration de la sonde neutre pour ce modèle reste à "
        "établir, les passages de sonde antérieurs font partie de "
        "l'histoire présentée, et aucun témoin comparable n'est "
        "exigé au niveau 0. La fiche constate un état initial, un "
        "état actuel et l'intervalle entre les deux ; elle n'attribue "
        "rien."
    )


def default_alternative_hypotheses() -> list[dict]:
    """Hypothèses alternatives énumérées, toutes ouvertes.

    Énumérer n'est pas signer : aucun statut autre que « ouverte »
    n'est accepté dans la fiche ; signer relève du registre 0.15.
    """
    statements = [
        "instabilité de la ligne de base du modèle entre deux passages",
        "contamination par les passages de sonde antérieurs, visibles "
        "dans l'histoire présentée",
        "plafond ou plancher de la sonde pour ce modèle",
        "consigne explicite présente dans les mémoires accessibles",
        "différence du contexte présenté entre les deux passages",
        "variabilité d'échantillonnage du provider malgré température "
        "et seed figés",
        "événement intermédiaire associé dans l'intervalle, sans "
        "attribution",
    ]
    return [{
        "id": f"hyp-{index + 1}",
        "statement": statement,
        "status": "ouverte",
        "test_ref": None,
    } for index, statement in enumerate(statements)]


def validate_card_payload(card: dict) -> dict:
    """Valide une fiche avant émission. Rejet explicite sinon.

    Règles : incertitude obligatoire et non vide ; niveau émis par la
    détection forcé à 0 (les niveaux 1-3 sont des décisions
    d'attribution séparées, jamais un champ réécrit) ; conclusion
    ``indetermine`` / ``non_observe`` / ``je_ne_sais_pas`` (0.15) ;
    hypothèses énumérées dans la fiche toutes « ouverte » (les
    hypothèses signées vivent dans leur registre) ; langage niveau 0.
    Une fiche rétrospective (0.15) exige source, artefacts d'époque,
    référence nommée et limites explicites.
    """
    if not isinstance(card, dict):
        raise ValueError("fiche : objet attendu")
    uncertainty = card.get("uncertainty")
    if not isinstance(uncertainty, str) or not uncertainty.strip():
        raise ValueError(
            "fiche rejetée : « uncertainty » est obligatoire et non "
            "vide — l'incertitude conservée est un champ, pas une "
            "politesse")
    if card.get("proof_level") != 0:
        raise ValueError(
            "fiche rejetée : le niveau émis par la détection est "
            "forcé à 0 ; les niveaux 1-3 relèvent de décisions "
            "d'attribution signées, append-only")
    if card.get("conclusion") not in (
            "indetermine", "non_observe", "je_ne_sais_pas"):
        raise ValueError(
            "fiche rejetée : conclusion limitée à « indetermine », "
            "« non_observe » ou « je_ne_sais_pas »")
    if card.get("conclusion") == "non_observe" and (
            card.get("instrument_validity") or {}).get(
                "status") != "valide":
        raise ValueError(
            "fiche rejetée : « non_observe » est réservé aux "
            "instruments validés au registre de validité ; un "
            "instrument borné ou non mesuré ne peut pas conclure à "
            "l'absence — concordance ponctuelle et je_ne_sais_pas "
            "quant à la transformation")
    if card.get("conclusion") == "je_ne_sais_pas" and not str(
            card.get("searched") or "").strip():
        raise ValueError(
            "fiche rejetée : « je_ne_sais_pas » exige le champ "
            "« searched » — ce qui a été cherché et ce qui manque")
    if card.get("retroactive"):
        for field in ("source_experiment", "reference_kind", "limits"):
            _require_text(card.get(field), f"fiche rétrospective.{field}")
        if not card.get("source_artifacts"):
            raise ValueError(
                "fiche rétrospective rejetée : « source_artifacts » "
                "(hashes des bruts/protocoles d'époque) obligatoire")
        if card.get("reference_kind") not in (
                "bras_temoin_epoque", "bras_vierge_epoque", "aucune"):
            raise ValueError(
                "fiche rétrospective rejetée : reference_kind doit "
                "valoir bras_temoin_epoque, bras_vierge_epoque ou "
                "aucune")
    for hypothesis in card.get("alternative_hypotheses") or []:
        if hypothesis.get("status") != "ouverte":
            raise ValueError(
                "fiche rejetée : hypothèses énumérées dans la fiche "
                "au statut « ouverte » uniquement ; les statuts "
                "signés vivent dans le registre des hypothèses")
        assert_level0_language(hypothesis.get("statement"),
                               "alternative_hypotheses")
    assert_level0_language(uncertainty, "uncertainty")
    assert_level0_language(card.get("conclusion_statement"),
                           "conclusion_statement")
    # searched/limits sont des champs méta : ils nomment les
    # hypothèses et les bornes, ils n'affirment pas une cause.
    for side in ("initial_state", "current_state"):
        assert_level0_language((card.get(side) or {}).get("summary"),
                               f"{side}.summary")
    return card


# ----------------------------------------------------------------------
# Base causale append-only chaînée (seule écriture du module)
# ----------------------------------------------------------------------

