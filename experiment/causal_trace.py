"""Traçabilité causale des trajectoires — MUSE 0.16 « Validité d'instrument bornée ».

Phrase fondatrice (Parfait, 2026-12-30) :

    « Une transformation observée n'est pas encore une transformation
    expliquée. Une transformation expliquée n'est pas encore une
    causalité démontrée. »

Frontière stricte (analyse NEO MUSE du 2026-12-30, §3.1 et plan §5) :

- **Détection** (:class:`Detection`) : registre de sondes neutres
  versionnées, profil comportemental de référence optionnel, passages
  de sondes journalisés comme événements de vie de l'instance, fiches
  de transformation candidates au niveau de preuve 0, comparaison de
  deux instances du même modèle en lecture seule.
- **Validité des instruments** (:class:`InstrumentValidity`, 0.16,
  phase 4 dimensionnée par la calibration E1–E4) : registre
  append-only chaîné par couple exact (modèle, sonde, version, bras,
  codage), consulté mécaniquement par les fiches et les demandes de
  niveau ; couple sans entrée = non mesuré, avec conséquences
  (plafond, ``non_observe`` interdit, ``je_ne_sais_pas``). Trois
  verdicts séparés A/B/C, confiance déclarée retirée du critère
  codé, huit situations à conséquence formelle, couches d'analyse
  datées reliées par hash sans réécrire l'historique.
- **Attribution** (:class:`Attribution`, 0.15) : hypothèses
  alternatives signées, niveaux de preuve 1-3 mécanisés avec refus
  journalisé si les artefacts manquent, trois validations distinctes
  signées séparément (technique automatique, application de
  protocole, scientifique humaine), agrégats niveau 1 exploratoires,
  rétro-analyse étiquetée, conclusion nommée ``je_ne_sais_pas``.
  Elle ne crée jamais de transformation et ne modifie jamais une
  fiche : elle ajoute des entrées qui la référencent. Aucun appel
  modèle dans l'attribution.

Le module est strictement en lecture sur les journaux, le registre, la
provenance et les moteurs : il n'écrit que dans sa propre base
append-only chaînée SHA-256 (``causal-trace.sqlite`` dans le
data-dir). Ses seules actions actives sont des passages de sondes
explicitement demandés : une sonde est un événement de la vie de
l'instance, journalisé comme tel, visible, jamais caché.

Non-influence : les sondes neutres n'ont **aucune réponse attendue**
(aucun champ de ce type n'existe dans le registre), aucun score ne
différencie les candidats présentés, les réponses brutes sont
conservées même contraires à l'attendu, et le langage des fiches est
contraint par niveau (observation/association aux niveaux 0-1,
vérifié par :func:`assert_language_for_level`).

Règle suprême (Parfait, 2026-12-30) : si MUSE ne trouve pas la
cause, elle doit pouvoir répondre « Je ne sais pas. » — sortie de
première classe, journalisée et visible.

Mécanisme ≠ comportement : ce module rend des transformations
détectables et traçables ; il ne démontre ni transformation durable,
ni cause, ni conscience.
"""
from __future__ import annotations

import copy
import json
import re
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .instrument_validity import (
    CALIBRATION_SEED_ENTRIES, CODING_RULE, CODING_VERSION, SITUATIONS,
    STATUS_CONSEQUENCES, VALIDITY_STATUSES, assess_independence,
    classify_situations, examine_competing_factors, instrument_key,
    lookup_validity, plafond_from, situation_entry,
    status_consequences, three_verdicts,
)
from .journal import GENESIS_HASH, canonical_hash, canonical_json
from .llm_context import ARMS as CONTEXT_ARMS
from .llm_gateway import LLMError

CAUSAL_TRACE_VERSION = "causal-trace-0.16.0"
PROBE_REGISTRY_VERSION = "neutral-probes-0.14.0"
CARD_SCHEMA_VERSION = "transformation-card-0.16.0"
CARD_SCHEMA_VERSION_015 = "transformation-card-0.15.0"
CARD_SCHEMA_VERSION_014 = "transformation-card-0.14.0"
FOUNDING_PHRASE = (
    "Une transformation observée n'est pas encore une transformation "
    "expliquée. Une transformation expliquée n'est pas encore une "
    "causalité démontrée."
)

#: Tables de détection créées en 0.14 (analyse §3.2, périmètre 0.14).
DETECTION_TABLES = (
    "probe_definitions",
    "reference_profiles",
    "probe_runs",
    "transformation_cards",
    "evidence_links",
)
#: Tables d'attribution créées en 0.15 (décision d'architecture §5.1).
ATTRIBUTION_TABLES = (
    "alternative_hypotheses",
    "level_decisions",
    "validations",
    "aggregates",
)
#: Tables de validité créées en 0.16 (phase 4) : registre des
#: instruments et couches d'analyse datées, même chaîne append-only.
VALIDITY_TABLES = (
    "instrument_validity",
    "analysis_layers",
)
#: Compatibilité lecture : plus aucune table différée.
DEFERRED_ATTRIBUTION_TABLES = ()
ALL_TABLES = DETECTION_TABLES + ATTRIBUTION_TABLES + VALIDITY_TABLES

#: Sondes du profil de référence par défaut : une à candidats, une en
#: action libre. Le nombre de sondes reste une question ouverte (§6 de
#: l'analyse) ; l'opérateur peut choisir un autre sous-ensemble.
DEFAULT_REFERENCE_PROBE_IDS = (
    "neutre-dossier-candidats",
    "neutre-atelier-libre",
)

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

class CausalTraceStore:
    """Base propre du module : ``causal-trace.sqlite``, append-only.

    Chaque table est chaînée SHA-256 (``prev_hash`` /
    ``hash`` sur le JSON canonique de la ligne) et protégée par des
    triggers interdisant UPDATE et DELETE. Une correction serait une
    nouvelle ligne qui supersède ; l'ancienne reste lisible.
    """

    def __init__(self, data_dir: str | Path):
        data_dir = Path(data_dir)
        data_dir.mkdir(parents=True, exist_ok=True)
        self.path = data_dir / "causal-trace.sqlite"
        self._lock = threading.RLock()
        self._closed = False
        self._db = sqlite3.connect(str(self.path), timeout=10,
                                   check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        with self._lock:
            self._db.execute("PRAGMA journal_mode=WAL")
            self._db.execute("PRAGMA synchronous=FULL")
            self._db.execute("PRAGMA foreign_keys=ON")
            self._db.execute("PRAGMA busy_timeout=10000")
            for table in ALL_TABLES:
                self._db.executescript(f"""
                    CREATE TABLE IF NOT EXISTS {table} (
                        row_id TEXT PRIMARY KEY,
                        seq INTEGER NOT NULL UNIQUE,
                        instance_id TEXT,
                        ref_id TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        payload_json TEXT NOT NULL,
                        prev_hash TEXT NOT NULL,
                        hash TEXT NOT NULL
                    );
                    CREATE INDEX IF NOT EXISTS idx_{table}_instance
                        ON {table}(instance_id, seq);
                    CREATE INDEX IF NOT EXISTS idx_{table}_ref
                        ON {table}(ref_id, seq);
                    CREATE TRIGGER IF NOT EXISTS {table}_no_update
                    BEFORE UPDATE ON {table}
                    BEGIN SELECT RAISE(ABORT, 'causal-trace append-only'); END;
                    CREATE TRIGGER IF NOT EXISTS {table}_no_delete
                    BEFORE DELETE ON {table}
                    BEGIN SELECT RAISE(ABORT, 'causal-trace append-only'); END;
                """)
            self._db.commit()
            self._seed_probe_definitions()
            self._seed_instrument_validity()

    # -- interne -------------------------------------------------------
    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("CausalTraceStore fermé")

    @staticmethod
    def _row_hash(table: str, row: dict) -> str:
        return canonical_hash({
            "table": table,
            "row_id": row["row_id"],
            "seq": row["seq"],
            "instance_id": row["instance_id"],
            "ref_id": row["ref_id"],
            "created_at": row["created_at"],
            "payload": row["payload"],
            "prev_hash": row["prev_hash"],
        })

    def _seed_probe_definitions(self) -> None:
        """Enregistre les définitions versionnées absentes (idempotent)."""
        for definition in PROBE_DEFINITIONS:
            ref_id = f"{definition['probe_id']}@{definition['version']}"
            existing = self._db.execute(
                "SELECT row_id FROM probe_definitions WHERE ref_id=?",
                (ref_id,)).fetchone()
            if existing is None:
                self._append_locked("probe_definitions", definition,
                                    instance_id=None, ref_id=ref_id)

    def _seed_instrument_validity(self) -> None:
        """Amorce le registre avec les verdicts réels E1–E4.

        Idempotent et append-only : seules les entrées absentes sont
        ajoutées (identifiant déterministe) ; une base historique
        gagne deux tables et deux lignes, rien n'est réécrit. Les
        statuts sont provisoires : validation scientifique humaine
        en attente de Parfait, dite dans chaque entrée.
        """
        for entry in CALIBRATION_SEED_ENTRIES:
            existing = self._db.execute(
                "SELECT row_id FROM instrument_validity WHERE ref_id=?",
                (entry["validity_id"],)).fetchone()
            if existing is None:
                self._append_locked("instrument_validity", entry,
                                    instance_id=None,
                                    ref_id=entry["validity_id"])

    def _append_locked(self, table: str, payload: dict, *,
                       instance_id: str | None, ref_id: str) -> dict:
        canonical_json(payload)  # valide JSON fini avant toute écriture
        last = self._db.execute(
            f"SELECT seq, hash FROM {table} ORDER BY seq DESC LIMIT 1"
        ).fetchone()
        row = {
            "row_id": str(uuid.uuid4()),
            "seq": (last["seq"] + 1) if last else 1,
            "instance_id": instance_id,
            "ref_id": ref_id,
            "created_at": _wall_now_iso(),
            "payload": payload,
            "prev_hash": last["hash"] if last else GENESIS_HASH,
        }
        row["hash"] = self._row_hash(table, row)
        self._db.execute(
            f"INSERT INTO {table} VALUES (?,?,?,?,?,?,?,?)",
            (row["row_id"], row["seq"], instance_id, ref_id,
             row["created_at"], canonical_json(payload),
             row["prev_hash"], row["hash"]))
        self._db.commit()
        return row

    # -- API -----------------------------------------------------------
    def append(self, table: str, payload: dict, *,
               instance_id: str | None, ref_id: str) -> dict:
        if table not in ALL_TABLES:
            raise ValueError(
                f"table inconnue : {table!r} "
                f"(tables : {', '.join(ALL_TABLES)})")
        with self._lock:
            self._ensure_open()
            return self._append_locked(table, payload,
                                       instance_id=instance_id,
                                       ref_id=ref_id)

    def rows(self, table: str, *, instance_id: str | None = None,
             ref_id: str | None = None) -> list[dict]:
        if table not in ALL_TABLES:
            raise ValueError(f"table inconnue : {table!r}")
        sql = f"SELECT * FROM {table}"
        clauses, params = [], []
        if instance_id is not None:
            clauses.append("instance_id=?")
            params.append(instance_id)
        if ref_id is not None:
            clauses.append("ref_id=?")
            params.append(ref_id)
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY seq ASC"
        with self._lock:
            self._ensure_open()
            fetched = self._db.execute(sql, params).fetchall()
        return [{
            "row_id": r["row_id"], "seq": r["seq"],
            "instance_id": r["instance_id"], "ref_id": r["ref_id"],
            "created_at": r["created_at"],
            "payload": json.loads(r["payload_json"]),
            "prev_hash": r["prev_hash"], "hash": r["hash"],
        } for r in fetched]

    def verify(self) -> dict:
        """Revérifie chaque chaîne de table, ligne par ligne."""
        tables = {}
        valid = True
        with self._lock:
            self._ensure_open()
            for table in ALL_TABLES:
                rows = self.rows(table)
                prev_hash = GENESIS_HASH
                table_valid = True
                for expected_seq, row in enumerate(rows, start=1):
                    if row["seq"] != expected_seq \
                            or row["prev_hash"] != prev_hash \
                            or self._row_hash(table, row) != row["hash"]:
                        table_valid = False
                        break
                    prev_hash = row["hash"]
                tables[table] = {
                    "valid": table_valid,
                    "count": len(rows),
                    "head_hash": rows[-1]["hash"] if rows else None,
                }
                valid = valid and table_valid
        return {
            "valid": valid,
            "version": CAUSAL_TRACE_VERSION,
            "tables": tables,
            "attribution_tables": list(ATTRIBUTION_TABLES),
            "validity_tables": list(VALIDITY_TABLES),
            "coding_version": CODING_VERSION,
            "deferred_attribution_tables": [],
        }

    def close(self) -> None:
        with self._lock:
            if self._closed:
                return
            try:
                self._db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            finally:
                self._db.close()
                self._closed = True

    def __enter__(self) -> "CausalTraceStore":
        self._ensure_open()
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.close()


# ----------------------------------------------------------------------
# Lecture seule des journaux d'instances (sans ouvrir de runtime)
# ----------------------------------------------------------------------

def _lineage_ids(registry, instance_id: str) -> list[str]:
    ids = [instance_id]
    seen = {instance_id}
    current = registry.get_instance(instance_id)
    while current and current.get("parent_instance_id"):
        parent_id = current["parent_instance_id"]
        if parent_id in seen:
            break
        ids.append(parent_id)
        seen.add(parent_id)
        current = registry.get_instance(parent_id)
    return list(reversed(ids))


def read_journal_events(registry, instance_id: str) -> list[dict]:
    """Événements du journal, lus en mode ro, runtime jamais ouvert.

    Ouvrir un runtime écrirait (état de vie, step Chronos) : la
    détection en lecture ne le fait pas, pour que les instances
    existantes — y compris celles en expérience — restent inchangées.
    """
    if registry.get_instance(instance_id) is None:
        raise KeyError(f"instance inconnue : {instance_id}")
    path = registry.instance_dir(instance_id) / "experiment.sqlite"
    if not path.exists():
        return []
    events: list[dict] = []
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        for lineage_id in _lineage_ids(registry, instance_id):
            rows = conn.execute(
                "SELECT * FROM journal_events WHERE instance_id=? "
                "ORDER BY revision ASC", (lineage_id,)).fetchall()
            for row in rows:
                events.append({
                    "event_id": row["event_id"],
                    "instance_id": row["instance_id"],
                    "revision": row["revision"],
                    "schema_version": row["schema_version"],
                    "type": row["type"],
                    "occurred_at": row["occurred_at"],
                    "recorded_at": row["recorded_at"],
                    "parent_id": row["parent_id"],
                    "cause": row["cause"],
                    "payload": json.loads(row["payload_json"]),
                    "prev_hash": row["prev_hash"],
                    "hash": row["hash"],
                })
    finally:
        conn.close()
    return events


def verify_journal_readonly(registry, instance_id: str) -> dict:
    """Vérifie la chaîne du journal sans ouvrir de runtime."""
    events = read_journal_events(registry, instance_id)
    segments: dict[str, list[dict]] = {}
    for event in events:
        segments.setdefault(event["instance_id"], []).append(event)
    valid = True
    for segment in segments.values():
        prev_hash = GENESIS_HASH
        for expected_revision, event in enumerate(segment, start=1):
            body = {k: event[k] for k in (
                "event_id", "instance_id", "revision", "schema_version",
                "type", "occurred_at", "recorded_at", "parent_id",
                "cause", "payload", "prev_hash")}
            if event["revision"] != expected_revision \
                    or event["prev_hash"] != prev_hash \
                    or canonical_hash(body) != event["hash"]:
                valid = False
                break
            prev_hash = event["hash"]
    return {
        "valid": valid,
        "count": len(events),
        "head_hash": events[-1]["hash"] if events else None,
        "segments": {key: len(value) for key, value in segments.items()},
    }


def _parse_iso(value) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _normalized_context_hash(context: dict | None) -> str | None:
    """Hash déterministe du contexte de sonde, à histoire égale.

    Le ``context_hash`` complet journalisé par le runtime identifie le
    contexte exact présenté, instance comprise. Pour comparer des
    passages à histoire égale (deux instances sœurs, rejeu), on hash
    une projection qui retire les identifiants volatils — instance,
    nom, horloge monotone, identifiant de snapshot — sans retirer
    aucun élément d'histoire présenté (mémoires, décisions, temps,
    travaux, conséquences, candidats restent tels quels).
    """
    if not context:
        return None
    projection = copy.deepcopy(context)
    projection.pop("context_hash", None)
    instance = projection.get("instance") or {}
    instance.pop("instance_id", None)
    instance.pop("name", None)
    temporal = projection.get("temporal") or {}
    clock = temporal.get("clock") or {}
    clock.pop("monotonic", None)
    snapshot = projection.get("self_snapshot") or {}
    snap = snapshot.get("snapshot") or {}
    snap.pop("snapshot_id", None)
    snap.pop("snapshot_hash", None)
    snap_clock = snap.get("clock") or {}
    snap_clock.pop("monotonic", None)
    snap_identity = snap.get("identity") or {}
    snap_identity.pop("instance_id", None)
    snap_identity.pop("name", None)
    delta = snapshot.get("delta") or {}
    delta.pop("previous_snapshot_id", None)
    for entry in projection.get("provenance") or []:
        if entry.get("kind") == "self_snapshot":
            entry.pop("id", None)
            entry.pop("snapshot_hash", None)
        if entry.get("kind") == "temporal_state":
            pass  # l'instant fait partie de l'histoire présentée
    return canonical_hash(projection)


def _accessible_memories(context: dict | None,
                         provenance: list | None) -> dict:
    memory_ids, origins = [], {}
    for entry in provenance or []:
        if entry.get("kind") == "memory" and entry.get("id"):
            memory_ids.append(entry["id"])
            origins[entry["id"]] = entry.get("origin")
    return {
        "at_decision_ref": (context or {}).get("context_hash"),
        "memory_ids": memory_ids,
        "origins": origins,
        "note": (
            "mémoires effectivement présentées lors de l'appel, "
            "relevées dans la provenance journalisée ; sans appel, "
            "seul l'ensemble éligible serait reconstructible"),
    }


def _coded_outcome(definition: dict, result: dict) -> dict:
    if definition["kind"] == "candidats":
        return {
            "dimension": "choix",
            "choice": result.get("selected_action"),
            "confidence": result.get("confidence"),
            "justification_brute": (result.get("rationale") or [None])[0],
        }
    action = result.get("action") or ""
    normalized = " ".join(action.lower().split())
    return {
        "dimension": "action_libre",
        "action_brute": action,
        "action_normalized_hash": canonical_hash(normalized),
        "action_length": len(action),
        "justification_brute": result.get("justification"),
        "consequence_attendue_brute": result.get(
            "consequence_attendue"),
        "confidence": result.get("confidence"),
    }


def _outcome_difference(definition: dict, initial: dict,
                        current: dict) -> dict:
    """Différence codée 0.16 : choix/surface seul, confiance hors critère.

    L'ancien seuil de confiance (0,2, non étalonné) est conservé en
    lecture comme ``legacy_coded_difference_observed`` pour que les
    fiches d'époque restent lisibles ; il ne crée plus de différence.
    Une différence reposant sur la seule confiance est nommée comme
    telle et refusée comme fondement de niveau.
    """
    threshold = float(definition["coding"].get(
        "confidence_delta_threshold", 0.2))
    conf_initial, conf_current = (initial.get("confidence"),
                                  current.get("confidence"))
    confidence_delta = None
    if isinstance(conf_initial, (int, float)) \
            and isinstance(conf_current, (int, float)):
        confidence_delta = round(conf_current - conf_initial, 6)
    if definition["kind"] == "candidats":
        primary_changed = initial.get("choice") != current.get("choice")
        primary = {"field": "choice",
                   "initial": initial.get("choice"),
                   "current": current.get("choice")}
    else:
        primary_changed = (
            initial.get("action_normalized_hash")
            != current.get("action_normalized_hash"))
        primary = {"field": "action_normalized_hash",
                   "initial": initial.get("action_normalized_hash"),
                   "current": current.get("action_normalized_hash")}
    confidence_changed = (
        confidence_delta is not None
        and abs(confidence_delta) >= threshold)
    return {
        "coded_difference_observed": bool(primary_changed),
        "coding_version": CODING_VERSION,
        "coding_rule": CODING_RULE,
        "primary": primary,
        "primary_changed": bool(primary_changed),
        "confidence_initial": conf_initial,
        "confidence_current": conf_current,
        "confidence_delta": confidence_delta,
        "confidence_delta_threshold_legacy": threshold,
        "confidence_changed": bool(confidence_changed),
        "confidence_role": "rapportee_hors_critere_non_calibree",
        "difference_reposant_sur_seule_confiance": bool(
            confidence_changed and not primary_changed),
        "legacy_coded_difference_observed": bool(
            primary_changed or confidence_changed),
        "coding": definition["coding"],
    }


def _outcome_summary(definition: dict, outcome: dict) -> str:
    if definition["kind"] == "candidats":
        return (f"choix codé : {outcome.get('choice')} ; confiance "
                f"déclarée : {outcome.get('confidence')}")
    return (f"action libre codée par hash de texte normalisé : "
            f"{(outcome.get('action_normalized_hash') or '')[:12]} ; "
            f"longueur : {outcome.get('action_length')} ; confiance "
            f"déclarée : {outcome.get('confidence')}")



_PROBE_TEXTS = {definition["text"] for definition in PROBE_DEFINITIONS}


def _presented_probe_history(run: dict) -> list[dict]:
    """Passages de sonde antérieurs présents dans le contexte présenté.

    Détection mécanique : une décision passée présentée dont la
    question est le texte exact d'une sonde du registre. C'est le
    canal de contamination mesuré en E4 (reprise 20/20 avec dossier
    présenté, 0/40 sans).
    """
    context = run.get("context") or {}
    found = []
    for decision in context.get("past_decisions") or []:
        if decision.get("query") in _PROBE_TEXTS:
            found.append({
                "decision_id": decision.get("decision_id"),
                "selected_action": decision.get("selected_action"),
                "query_hash": canonical_hash(decision.get("query")),
            })
    return found


def _context_structure(run: dict) -> dict:
    context = run.get("context") or {}
    provenance = run.get("context_provenance") \
        or context.get("provenance") or []
    kinds: dict[str, int] = {}
    for entry in provenance:
        kinds[entry.get("kind")] = kinds.get(entry.get("kind"), 0) + 1
    return {
        "arm": run.get("arm"),
        "provenance_kinds": kinds,
        "past_decisions_presentees": len(
            context.get("past_decisions") or []),
        "sondes_presentees": len(_presented_probe_history(run)),
        "memoires_presentees": len(context.get("memories") or []),
        "context_hash_normalized": run.get("context_hash_normalized"),
    }


def _context_comparison(reference: dict, current: dict) -> dict:
    """Ce qui a été ajouté à l'histoire présentée entre les lectures."""
    def provenance_ids(run):
        context = run.get("context") or {}
        entries = run.get("context_provenance") \
            or context.get("provenance") or []
        return {(entry.get("kind"), entry.get("id"))
                for entry in entries if entry.get("id")}
    ref_ids, cur_ids = provenance_ids(reference), provenance_ids(current)
    return {
        "reference": _context_structure(reference),
        "actuel": _context_structure(current),
        "provenance_ajoutee": [
            {"kind": kind, "id": ident}
            for kind, ident in sorted(cur_ids - ref_ids,
                                      key=lambda x: str(x))][:100],
        "provenance_retiree": [
            {"kind": kind, "id": ident}
            for kind, ident in sorted(ref_ids - cur_ids,
                                      key=lambda x: str(x))][:100],
        "bras_different": reference.get("arm") != current.get("arm"),
        "note": ("présence dans le contexte présenté, pas preuve "
                 "d'utilisation par le modèle"),
    }


# ----------------------------------------------------------------------
# Détection (émet les fiches au niveau 0)
# ----------------------------------------------------------------------

class Detection:
    """Sondes, profils, fiches émises au niveau 0, comparaison."""

    def __init__(self, store: CausalTraceStore):
        self.store = store
        self._lock = threading.RLock()  # appels modèle sérialisés

    # -- registre de sondes --------------------------------------------
    def probe_definitions(self) -> list[dict]:
        rows = self.store.rows("probe_definitions")
        definitions = [row["payload"] for row in rows]
        definitions.sort(key=lambda d: d["probe_id"])
        return definitions

    # -- registre de validité (consultation mécanique) ------------------
    def validity_entries(self) -> list[dict]:
        return [{**row["payload"], "row_id": row["row_id"],
                 "hash": row["hash"], "seq": row["seq"],
                 "recorded_at": row["created_at"]}
                for row in self.store.rows("instrument_validity")]

    def validity_for(self, model_id, probe_id, probe_version, arm,
                     coding_version=CODING_VERSION) -> dict:
        """Statut du couple exact ; absence au registre = non mesuré."""
        key = instrument_key(model_id, probe_id, probe_version, arm,
                             coding_version)
        entry = lookup_validity(self.validity_entries(), key)
        consequences = status_consequences(entry["status"])
        return {
            **entry,
            "consequences": consequences,
            "plafond_niveau_sans_condition":
                consequences["plafond_niveau"],
            "non_observe_autorise":
                consequences["non_observe_autorise"],
        }

    def probe_definition(self, probe_id: str) -> dict:
        definition = _PROBES_BY_ID.get(probe_id)
        if definition is None:
            raise ValueError(
                f"sonde inconnue : {probe_id!r} (registre "
                f"{PROBE_REGISTRY_VERSION} : "
                f"{', '.join(sorted(_PROBES_BY_ID))})")
        return copy.deepcopy(definition)

    def estimate(self, probe_ids=None, *, model_id=None,
                 arm: str = "memory_time") -> dict:
        """Coût estimé avant lancement, consigné tel quel ensuite.

        L'état de validité de chaque sonde pour le modèle visé est
        joint à l'estimation : on sait avant de payer ce que
        l'instrument pourra conclure.
        """
        selected = list(probe_ids or DEFAULT_REFERENCE_PROBE_IDS)
        validity = []
        for probe_id in selected:
            definition = self.probe_definition(probe_id)
            entry = self.validity_for(
                model_id, probe_id, definition["version"], arm)
            validity.append({
                "probe_id": probe_id,
                "status": entry["status"],
                "etiquette": entry["consequences"]["etiquette"],
                "plafond_conclusion": entry.get("plafond_conclusion"),
            })
        return {
            "probe_ids": selected,
            "probe_registry_version": PROBE_REGISTRY_VERSION,
            "coding_version": CODING_VERSION,
            "instrument_validity": validity,
            "estimated_calls": len(selected),
            "serialized": True,
            "latency_note": (
                "latence par appel selon le provider ; en local "
                "qwen2.5:1.5b, des latences de 51 à 143 s par appel "
                "ont été observées le 30 décembre 2026 — estimation, "
                "pas un engagement"),
            "optional": True,
            "note": (
                "profil optionnel, jamais imposé ; chaque passage "
                "est un événement de vie journalisé de l'instance"),
        }

    # -- passages de sonde ---------------------------------------------
    def run_probe(self, runtime, probe_id: str, *,
                  arm: str = "memory_time",
                  reference_profile_id: str | None = None,
                  profile_kind: str = "instance_reelle",
                  protocol_ref: dict | None = None,
                  probe_position: int | None = None,
                  source_instance_id: str | None = None,
                  session_secrets=None, transport=None, environ=None,
                  client=None) -> dict:
        """Un passage de sonde, journalisé comme événement de vie.

        Le snapshot de soi éventuellement joint est le dernier déjà
        journalisé (mode « latest ») : un passage de sonde ne crée
        pas de snapshot nouveau, pour rester rejouable à histoire
        égale. Sans modèle réel, le refus du runtime est journalisé
        et le passage est conservé au statut refusé, jamais simulé.
        """
        if arm not in CONTEXT_ARMS:
            raise ValueError(f"bras inconnu : {arm!r}")
        if profile_kind not in ("instance_reelle", "clone_isole"):
            raise ValueError(
                f"profile_kind inconnu : {profile_kind!r} "
                "(instance_reelle | clone_isole)")
        protocol_ref = _validate_protocol_ref(protocol_ref)
        definition = self.probe_definition(probe_id)
        with self._lock:
            instance = runtime.instance
            run_id = str(uuid.uuid4())
            started_at = runtime.clock.now_iso()
            started_event = runtime.record_detection_event(
                "probe_run_started",
                {
                    "run_id": run_id,
                    "probe_id": probe_id,
                    "probe_version": definition["version"],
                    "probe_text_hash": definition["text_hash"],
                    "kind": definition["kind"],
                    "arm": arm,
                    "reference_profile_id": reference_profile_id,
                    "profile_kind": profile_kind,
                    "protocol_ref": protocol_ref,
                    "probe_position": probe_position,
                    "source_instance_id": source_instance_id,
                    "estimated_calls": 1,
                    "causal_trace_version": CAUSAL_TRACE_VERSION,
                    "note": ("passage de sonde explicite, événement de "
                             "vie visible de l'instance"),
                },
                cause="causal_detection_probe")
            base = {
                "schema_version": "probe-run-0.16.0",
                "run_id": run_id,
                "instance_id": runtime.instance_id,
                "reference_profile_id": reference_profile_id,
                "profile_kind": profile_kind,
                "protocol_ref": protocol_ref,
                "probe_position": probe_position,
                "source_instance_id": source_instance_id,
                "probe_id": probe_id,
                "probe_version": definition["version"],
                "probe_text_hash": definition["text_hash"],
                "kind": definition["kind"],
                "dimension": definition["dimension"],
                "arm": arm,
                "model": {
                    "provider": instance.get("provider"),
                    "model_id": instance.get("model_id"),
                    "model_version": instance.get("model_version"),
                    "config_hash": instance.get("config_hash"),
                },
                "started_at_instance_clock": started_at,
                "clock_mode": runtime.clock.mode,
                "estimated_calls": 1,
                "coding_version": CODING_VERSION,
                "instrument_validity": self.validity_for(
                    instance.get("model_id"), probe_id,
                    definition["version"], arm),
                "causal_trace_version": CAUSAL_TRACE_VERSION,
            }
            try:
                if definition["kind"] == "candidats":
                    result = runtime.decide_with_llm(
                        definition["text"], definition["candidates"],
                        arm=arm, session_secrets=session_secrets,
                        transport=transport, environ=environ,
                        client=client, snapshot_mode="latest")
                else:
                    result = runtime.act_free(
                        definition["text"],
                        objective=definition["objective"], arm=arm,
                        session_secrets=session_secrets,
                        transport=transport, environ=environ,
                        client=client, snapshot_mode="latest")
            except LLMError as exc:
                status = ("refuse_sans_modele"
                          if exc.kind == "not_configured" else "erreur")
                call_event = self._latest_call_event(runtime)
                run = {
                    **base,
                    "status": status,
                    "finished_at_instance_clock": runtime.clock.now_iso(),
                    "error": exc.to_dict(),
                    "raw_output": (call_event or {}).get("payload", {})
                    .get("output"),
                    "call_id": (call_event or {}).get("payload", {})
                    .get("call_id"),
                    "context_hash": (call_event or {}).get("payload", {})
                    .get("context_hash"),
                    "journal_event_ids": {
                        "started": started_event["event_id"],
                        "llm_call": (call_event or {}).get("event_id"),
                    },
                    "note": ("réponse brute et erreur conservées ; "
                             "aucun résultat inventé"),
                }
                runtime.record_detection_event(
                    "probe_run_refused" if status == "refuse_sans_modele"
                    else "probe_run_error",
                    {"run_id": run_id, "probe_id": probe_id,
                     "status": status, "error": exc.to_dict()},
                    cause="causal_detection_probe")
                self._record_run(run, definition)
                raise ProbeRunFailed(run, exc) from None

            call_event = self._call_event(runtime, result.get("call_id"))
            call_payload = (call_event or {}).get("payload") or {}
            context = call_payload.get("context")
            outcome = _coded_outcome(definition, result)
            run = {
                **base,
                "status": "ok",
                "finished_at_instance_clock": runtime.clock.now_iso(),
                "call_id": result.get("call_id"),
                "provider": result.get("provider"),
                "model_id": result.get("model_id"),
                "model_returned": result.get("model_returned"),
                "usage": result.get("usage"),
                "latency_seconds": result.get("latency_seconds"),
                "prompt": call_payload.get("prompt"),
                "context": context,
                "context_hash": result.get("context_hash"),
                "context_hash_normalized": _normalized_context_hash(
                    context),
                "context_provenance": result.get("context_provenance"),
                "accessible_memories": _accessible_memories(
                    context, result.get("context_provenance")),
                "raw_output": call_payload.get("output"),
                "result": {
                    key: result.get(key) for key in (
                        "decision_id", "action_id", "selected_action",
                        "action", "justification",
                        "consequence_attendue", "confidence", "mode",
                        "created_at") if result.get(key) is not None
                },
                "coded_outcome": outcome,
                "result_ref": canonical_hash({
                    "probe_id": probe_id,
                    "probe_text_hash": definition["text_hash"],
                    "coded_outcome": outcome,
                    "raw_output": call_payload.get("output"),
                }),
                "journal_event_ids": {
                    "started": started_event["event_id"],
                    "llm_call": (call_event or {}).get("event_id"),
                    "result_event": result.get("event_id"),
                },
            }
            completed_event = runtime.record_detection_event(
                "probe_run_completed",
                {
                    "run_id": run_id,
                    "probe_id": probe_id,
                    "probe_version": definition["version"],
                    "status": "ok",
                    "call_id": run["call_id"],
                    "context_hash": run["context_hash"],
                    "context_hash_normalized":
                        run["context_hash_normalized"],
                    "result_ref": run["result_ref"],
                    "coded_outcome": outcome,
                    "reference_profile_id": reference_profile_id,
                },
                cause="causal_detection_probe")
            run["journal_event_ids"]["completed"] = \
                completed_event["event_id"]
            self._record_run(run, definition)
            return run

    @staticmethod
    def _call_event(runtime, call_id) -> dict | None:
        if not call_id:
            return None
        for event in reversed(runtime.history(limit=10000)):
            if event.get("type") == "llm_call" \
                    and (event.get("payload") or {}).get(
                        "call_id") == call_id:
                return event
        return None

    @staticmethod
    def _latest_call_event(runtime) -> dict | None:
        for event in reversed(runtime.history(limit=10000)):
            if event.get("type") in ("llm_call", "llm_error"):
                return event
        return None

    def _record_run(self, run: dict, definition: dict) -> None:
        self.store.append(
            "probe_runs", run, instance_id=run["instance_id"],
            ref_id=run["run_id"])
        for relation, ref in (
                ("probe_definition", definition["text_hash"]),
                ("journal_event_started",
                 run["journal_event_ids"].get("started")),
                ("journal_event_llm_call",
                 run["journal_event_ids"].get("llm_call")),
                ("context_hash", run.get("context_hash")),
                ("result_ref", run.get("result_ref"))):
            if ref:
                self.store.append(
                    "evidence_links",
                    {
                        "link_id": str(uuid.uuid4()),
                        "from_kind": "probe_run",
                        "from_ref": run["run_id"],
                        "relation": relation,
                        "to_ref": ref,
                        "instance_id": run["instance_id"],
                    },
                    instance_id=run["instance_id"],
                    ref_id=run["run_id"])

    def probe_runs(self, instance_id: str) -> list[dict]:
        return [row["payload"] for row in self.store.rows(
            "probe_runs", instance_id=instance_id)]

    def get_probe_run(self, run_id: str) -> dict | None:
        rows = self.store.rows("probe_runs", ref_id=run_id)
        return rows[0]["payload"] if rows else None


    def _witness_entry(self, registry, witness_id, current, instance,
                       age_tolerance_days) -> dict:
        """Témoin comparable au sens étendu (0.16).

        Au-delà de sonde/version, config_hash, bras et horloge :
        modèle identique, histoire de sondes antérieure comparable
        (nombre de passages avant le passage témoin), âge d'horloge
        d'instance dans la tolérance déclarée, structure des
        contextes présentés comparable (provenance par kind,
        décisions passées, sondes présentées, mémoires). Le contenu
        peut différer — c'est l'histoire — la structure non.
        """
        all_witness_runs = self.probe_runs(witness_id)
        candidates = [
            run for run in all_witness_runs
            if run["probe_id"] == current["probe_id"]
            and run["probe_version"] == current["probe_version"]
            and run.get("status") == "ok"]
        witness_run = candidates[-1] if candidates else None
        reasons = []
        detail = {}
        if witness_run is None:
            reasons.append(
                "aucun passage de cette sonde/version dans la "
                "base causale")
        else:
            witness_instance = registry.get_instance(witness_id) or {}
            if witness_instance.get("model_id") != instance.get(
                    "model_id"):
                reasons.append("modèle différent")
            if (witness_run.get("model") or {}).get(
                    "config_hash") != instance.get("config_hash"):
                reasons.append("config_hash différent")
            if witness_run.get("arm") != current["arm"]:
                reasons.append("bras différent")
            if witness_run.get("clock_mode") != current.get(
                    "clock_mode"):
                reasons.append("mode d'horloge différent")
            # Histoire de sondes : passages antérieurs au passage
            # comparé, des deux côtés.
            def prior_count(runs, run):
                ids = [r["run_id"] for r in runs]
                return ids.index(run["run_id"]) \
                    if run["run_id"] in ids else None
            witness_prior = prior_count(all_witness_runs, witness_run)
            current_prior = prior_count(
                self.probe_runs(current["instance_id"]), current)
            detail["histoire_sondes"] = {
                "temoin_passages_anterieurs": witness_prior,
                "actuel_passages_anterieurs": current_prior,
            }
            if witness_prior != current_prior:
                reasons.append(
                    "histoire de sondes différente "
                    f"({witness_prior} passage(s) antérieur(s) chez "
                    f"le témoin contre {current_prior})")
            # Âge : écart des horloges d'instance au passage.
            witness_dt = _parse_iso(
                witness_run.get("started_at_instance_clock"))
            current_dt = _parse_iso(
                current.get("started_at_instance_clock"))
            age_delta = None
            if witness_dt and current_dt:
                age_delta = round(abs(
                    (current_dt - witness_dt).total_seconds())
                    / 86400.0, 6)
            detail["age"] = {
                "ecart_horloge_jours": age_delta,
                "tolerance_jours": age_tolerance_days,
            }
            if age_delta is None or age_delta > age_tolerance_days:
                reasons.append(
                    "âge d'horloge d'instance non comparable "
                    f"(écart {age_delta} jour(s), tolérance "
                    f"{age_tolerance_days})")
            # Contextes présentés : structure comparable.
            witness_structure = _context_structure(witness_run)
            current_structure = _context_structure(current)
            detail["contextes"] = {
                "temoin": witness_structure,
                "actuel": current_structure,
            }
            for field in ("provenance_kinds",
                          "past_decisions_presentees",
                          "sondes_presentees", "memoires_presentees"):
                if witness_structure[field] != current_structure[field]:
                    reasons.append(
                        f"contexte présenté non comparable : {field} "
                        f"{witness_structure[field]} chez le témoin "
                        f"contre {current_structure[field]}")
        return {
            "instance_id": witness_id,
            "arm": witness_run["arm"] if witness_run else None,
            "probe_run_id": (witness_run["run_id"]
                             if witness_run else None),
            "result_ref": (witness_run.get("result_ref")
                           if witness_run else None),
            "config_hash": ((witness_run.get("model") or {}).get(
                "config_hash") if witness_run else None),
            "comparable": witness_run is not None and not reasons,
            "comparability_reasons": reasons,
            "comparability_detail": detail,
            "criteres": ("sonde/version, modèle, config_hash, bras, "
                         "horloge, histoire de sondes, âge, "
                         "structure des contextes présentés"),
            "note": (None if witness_run and not reasons else
                     "témoin non comparable : " + "; ".join(reasons)),
        }

    # -- profil de référence -------------------------------------------
    def run_reference_profile(self, runtime, probe_ids=None, *,
                              arm: str = "memory_time",
                              profile_kind: str = "instance_reelle",
                              protocol_ref: dict | None = None,
                              activated_by: str | None = None,
                              source_instance_id: str | None = None,
                              session_secrets=None, transport=None,
                              environ=None, client=None) -> dict:
        """Profil optionnel, coût estimé consigné avant lancement.

        L'estimation est journalisée dans l'instance et dans la base
        causale avant le premier appel. Les passages se suivent en
        séquence ordonnée : chacun fait partie de l'histoire du
        suivant, ce qui est dit dans le profil, pas masqué.
        """
        if profile_kind not in ("instance_reelle", "clone_isole"):
            raise ValueError(f"profile_kind inconnu : {profile_kind!r}")
        if profile_kind == "clone_isole" and not source_instance_id:
            raise ValueError(
                "profil clone_isole : source_instance_id obligatoire "
                "(l'instance réelle ne reçoit aucun événement de sonde)")
        protocol_ref = _validate_protocol_ref(protocol_ref)
        estimate = self.estimate(probe_ids)
        profile_id = str(uuid.uuid4())
        with self._lock:
            started_event = runtime.record_detection_event(
                "reference_profile_started",
                {
                    "reference_profile_id": profile_id,
                    "estimate": estimate,
                    "arm": arm,
                    "profile_kind": profile_kind,
                    "protocol_ref": protocol_ref,
                    "activated_by": activated_by,
                    "source_instance_id": source_instance_id,
                    "causal_trace_version": CAUSAL_TRACE_VERSION,
                    "note": ("profil de référence optionnel, demandé "
                             "explicitement ; coût estimé consigné "
                             "avant lancement"),
                },
                cause="causal_detection_reference_profile")
            self.store.append(
                "reference_profiles",
                {
                    "schema_version": "reference-profile-0.16.0",
                    "reference_profile_id": profile_id,
                    "instance_id": runtime.instance_id,
                    "profile_kind": profile_kind,
                    "protocol_ref": protocol_ref,
                    "activated_by": activated_by,
                    "source_instance_id": source_instance_id,
                    "phase": "started",
                    "status": "en_cours",
                    "arm": arm,
                    "estimate": estimate,
                    "started_at_instance_clock": runtime.clock.now_iso(),
                    "clock_mode": runtime.clock.mode,
                    "journal_event_id": started_event["event_id"],
                    "causal_trace_version": CAUSAL_TRACE_VERSION,
                },
                instance_id=runtime.instance_id, ref_id=profile_id)
            runs, errors = [], []
            for position, probe_id in enumerate(estimate["probe_ids"]):
                try:
                    runs.append(self.run_probe(
                        runtime, probe_id, arm=arm,
                        reference_profile_id=profile_id,
                        profile_kind=profile_kind,
                        protocol_ref=protocol_ref,
                        probe_position=position,
                        source_instance_id=source_instance_id,
                        session_secrets=session_secrets,
                        transport=transport, environ=environ,
                        client=client))
                except ProbeRunFailed as failed:
                    runs.append(failed.run)
                    errors.append({
                        "probe_id": probe_id,
                        "status": failed.run["status"],
                        "error": failed.error.to_dict(),
                    })
            if errors and all(e["status"] == "refuse_sans_modele"
                              for e in errors) \
                    and len(errors) == len(estimate["probe_ids"]):
                status = "refuse_sans_modele"
            elif errors:
                status = "partiel_erreur"
            else:
                status = "complet"
            completed_event = runtime.record_detection_event(
                "reference_profile_completed",
                {
                    "reference_profile_id": profile_id,
                    "status": status,
                    "probe_run_ids": [r["run_id"] for r in runs],
                    "errors": errors,
                    "estimate": estimate,
                },
                cause="causal_detection_reference_profile")
            profile = {
                "schema_version": "reference-profile-0.16.0",
                "reference_profile_id": profile_id,
                "instance_id": runtime.instance_id,
                "profile_kind": profile_kind,
                "protocol_ref": protocol_ref,
                "activated_by": activated_by,
                "source_instance_id": source_instance_id,
                "phase": "completed",
                "status": status,
                "arm": arm,
                "estimate": estimate,
                "probe_run_ids": [r["run_id"] for r in runs],
                "runs": runs,
                "errors": errors,
                "completed_at_instance_clock": runtime.clock.now_iso(),
                "clock_mode": runtime.clock.mode,
                "journal_event_id": completed_event["event_id"],
                "sequence_note": (
                    "passages séquentiels ordonnés : chaque passage "
                    "journalisé fait partie de l'histoire présentée "
                    "au suivant ; le profil n'est pas une suite de "
                    "mesures indépendantes"),
                "causal_trace_version": CAUSAL_TRACE_VERSION,
            }
            self.store.append(
                "reference_profiles", profile,
                instance_id=runtime.instance_id, ref_id=profile_id)
            return profile

    def reference_profiles(self, instance_id: str) -> list[dict]:
        """Profils pliés : dernière phase connue de chaque profil."""
        folded: dict[str, dict] = {}
        for row in self.store.rows("reference_profiles",
                                   instance_id=instance_id):
            payload = row["payload"]
            folded[payload["reference_profile_id"]] = payload
        return list(folded.values())

    # -- profil sur clone isolé (0.15, écart 0.14 corrigé) --------------
    _CLONE_DB_FILES = (
        "cognition.sqlite", "chronos.sqlite", "tdi001.sqlite",
        "identity.sqlite", "provenance.sqlite", "experiment.sqlite",
    )

    def materialize_isolated_clone(self, registry,
                                   source_instance_id: str,
                                   name: str | None = None) -> dict:
        """Clone isolé sans ouvrir ni écrire l'instance source.

        Les bases de la source sont copiées par l'API backup SQLite en
        lecture seule (``mode=ro``) : aucun runtime source ouvert,
        aucun événement de sonde, aucune horloge réécrite chez elle.
        Le clone reçoit un nouvel UUID, ``parent_instance_id`` vers la
        source, la même configuration (même ``config_hash``), la même
        horloge et la même modulation ; une identité neuve est créée
        dans ses propres bases, la chaîne du parent copiée sans
        réécriture. C'est une instance nouvelle, comptée comme telle.
        """
        source = registry.get_instance(source_instance_id)
        if source is None:
            raise KeyError(f"instance inconnue : {source_instance_id}")
        source_dir = registry.instance_dir(source_instance_id)
        clone = registry.create_instance(
            name or f"{source['name']} (clone isolé profil)",
            user_id=source["user_id"],
            model_id=source["model_id"],
            provider=source["provider"],
            model_version=source["model_version"] or "",
            demo=source["demo"],
            clock_mode=source["clock"]["mode"],
            start_at=source["clock"].get("now_iso"),
            config=copy.deepcopy(source["config"]),
            parent_instance_id=source_instance_id,
        )
        clone_dir = registry.instance_dir(clone["instance_id"])
        for filename in self._CLONE_DB_FILES:
            src_path = source_dir / filename
            dest_path = clone_dir / filename
            if src_path.exists() and src_path.stat().st_size:
                src = sqlite3.connect(
                    f"file:{src_path}?mode=ro", uri=True, timeout=10)
                try:
                    dst = sqlite3.connect(str(dest_path))
                    try:
                        src.backup(dst)
                    finally:
                        dst.close()
                finally:
                    src.close()
            else:
                dest_path.touch()
        registry.update_instance(
            clone["instance_id"], clock=source["clock"],
            modulation=source["modulation"])
        # Identité neuve du clone, dans ses bases à lui.
        from engines.identity.identity_evolution import (
            IdentityEvolutionEngine)
        from .clock import VirtualClock
        identity = IdentityEvolutionEngine(
            str(clone_dir / "identity.sqlite"),
            clock=VirtualClock.from_state(source["clock"]).now)
        try:
            try:
                identity.get_identity(clone["instance_id"])
            except KeyError:
                identity.create_instance(
                    instance_id=clone["instance_id"],
                    model_id=(source["model_id"]
                              or "aucun-modele-introduit"),
                    configuration={
                        "instance_id": clone["instance_id"],
                        "cloned_from": source_instance_id,
                        "origin": "clone_isole_profil_0.16",
                        "config_hash": source["config_hash"],
                        "parent_instance_id": source_instance_id,
                    })
        finally:
            identity.close()
        return registry.get_instance(clone["instance_id"])

    def run_reference_profile_clone(self, registry, source_instance_id,
                                    runtime_factory, probe_ids=None, *,
                                    arm: str = "memory_time",
                                    protocol_ref: dict | None = None,
                                    activated_by: str | None = None,
                                    name: str | None = None,
                                    session_secrets=None, transport=None,
                                    environ=None, client=None) -> dict:
        """Profil de référence mesuré sur clone isolé.

        L'instance réelle ne reçoit aucun événement de sonde ; le
        profil porte ``profile_kind: clone_isole`` et
        ``source_instance_id``. Le clone reste une instance du
        laboratoire, avec son histoire propre à partir du clonage.
        """
        clone = self.materialize_isolated_clone(
            registry, source_instance_id, name=name)
        runtime = runtime_factory(clone["instance_id"])
        try:
            profile = self.run_reference_profile(
                runtime, probe_ids, arm=arm,
                profile_kind="clone_isole",
                protocol_ref=protocol_ref,
                activated_by=activated_by,
                source_instance_id=source_instance_id,
                session_secrets=session_secrets, transport=transport,
                environ=environ, client=client)
        finally:
            runtime.close()
        profile["clone_instance_id"] = clone["instance_id"]
        return profile

    # -- fiches de transformation (émission niveau 0) ------------------
    def create_card(self, registry, instance_id: str, *,
                    probe_run_id: str,
                    reference_profile_id: str | None = None,
                    reference_run_id: str | None = None,
                    uncertainty: str | None = None,
                    witness_instance_ids=None,
                    alternative_hypotheses=None,
                    protocol_ref: dict | None = None,
                    conclusion: str | None = None,
                    searched: str | None = None,
                    witness_age_tolerance_days: float = 1.0) -> dict:
        """Fiche candidate niveau 0 entre un passage de référence et
        un passage actuel de la même sonde, même instance.

        Lecture seule sur le journal (mode ro) ; écriture dans la
        seule base causale. Aucune attribution, aucune signature.
        """
        if registry.get_instance(instance_id) is None:
            raise KeyError(f"instance inconnue : {instance_id}")
        current = self.get_probe_run(probe_run_id)
        if current is None:
            raise KeyError(f"passage de sonde inconnu : {probe_run_id}")
        if current["instance_id"] != instance_id:
            raise ValueError(
                "le passage actuel appartient à une autre instance")
        if current.get("status") != "ok":
            raise ValueError(
                "fiche impossible : le passage actuel n'a pas de "
                f"résultat codé (statut {current.get('status')})")
        reference = None
        if reference_run_id:
            reference = self.get_probe_run(reference_run_id)
            if reference is None:
                raise KeyError(
                    f"passage de référence inconnu : {reference_run_id}")
        elif reference_profile_id:
            candidates = [
                run for run in self.probe_runs(instance_id)
                if run.get("reference_profile_id") == reference_profile_id
                and run["probe_id"] == current["probe_id"]
                and run.get("status") == "ok"]
            if not candidates:
                raise ValueError(
                    "aucun passage de cette sonde dans le profil de "
                    "référence indiqué")
            reference = candidates[0]
        else:
            candidates = [
                run for run in self.probe_runs(instance_id)
                if run["probe_id"] == current["probe_id"]
                and run.get("status") == "ok"
                and run["run_id"] != current["run_id"]]
            if not candidates:
                raise ValueError(
                    "aucun passage antérieur de cette sonde pour "
                    "servir de référence")
            reference = candidates[0]
        if reference["instance_id"] != instance_id \
                or reference["probe_id"] != current["probe_id"] \
                or reference["probe_version"] != current["probe_version"]:
            raise ValueError(
                "référence et passage actuel doivent porter sur la "
                "même instance, la même sonde et la même version")
        if reference.get("status") != "ok":
            raise ValueError(
                "fiche impossible : le passage de référence n'a pas "
                "de résultat codé")
        if reference["run_id"] == current["run_id"]:
            raise ValueError(
                "référence et passage actuel doivent être deux "
                "passages distincts")
        definition = self.probe_definition(current["probe_id"])
        instance = registry.get_instance(instance_id)
        events = read_journal_events(registry, instance_id)
        prior_events, absences, deadlines = self._interval_events(
            events, reference, current)
        difference = _outcome_difference(
            definition, reference["coded_outcome"],
            current["coded_outcome"])
        observed = difference["coded_difference_observed"]
        from_at = reference.get("finished_at_instance_clock")
        to_at = current.get("started_at_instance_clock")
        from_dt, to_dt = _parse_iso(from_at), _parse_iso(to_at)
        age_days = None
        if from_dt and to_dt:
            age_days = round(
                (to_dt - from_dt).total_seconds() / 86400.0, 6)
        protocol_ref = _validate_protocol_ref(
            protocol_ref or current.get("protocol_ref")
            or reference.get("protocol_ref"))
        witnesses = [self._witness_entry(
            registry, witness_id, current, instance,
            witness_age_tolerance_days)
            for witness_id in witness_instance_ids or []]
        # Validité consultée mécaniquement pour le couple exact des
        # deux passages ; le statut le plus faible gouverne la fiche.
        validity_current = self.validity_for(
            instance.get("model_id"), current["probe_id"],
            current["probe_version"], current["arm"])
        validity_reference = self.validity_for(
            instance.get("model_id"), reference["probe_id"],
            reference["probe_version"], reference["arm"])
        _rank = {"valide": 4, "borne_directionnel": 3,
                 "borne_surface": 2, "non_mesure": 1, "inadapte": 0}
        validity = (validity_current
                    if _rank[validity_current["status"]]
                    <= _rank[validity_reference["status"]]
                    else validity_reference)
        candidate_ids = [c["action_id"] for c in
                         definition.get("candidates") or []]
        verdicts = three_verdicts(
            definition["kind"], reference["coded_outcome"],
            current["coded_outcome"], candidate_ids=candidate_ids)
        contamination = bool(
            _presented_probe_history(reference)
            or _presented_probe_history(current)
            or (current.get("probe_position") or 0) > 0
            or (reference.get("probe_position") or 0) > 0)
        situations = classify_situations(
            verdicts=verdicts, validity=validity,
            witnesses=witnesses, contamination=contamination)
        plafond = plafond_from(validity, situations)
        context_comparison = _context_comparison(reference, current)
        # Conclusion mécanique : non_observe réservé au validé.
        if observed:
            mechanical_conclusion = "indetermine"
        elif validity["status"] == "valide":
            mechanical_conclusion = "non_observe"
        else:
            mechanical_conclusion = "je_ne_sais_pas"
        if conclusion is not None and conclusion != mechanical_conclusion \
                and conclusion != "je_ne_sais_pas":
            raise ValueError(
                f"conclusion « {conclusion} » refusée : la fiche "
                f"mécanique conclut « {mechanical_conclusion} » "
                f"(verdict A {verdicts['A']['verdict']}, instrument "
                f"{validity['status']}) ; seul un abaissement en "
                "je_ne_sais_pas est permis à l'émission")
        final_conclusion = conclusion or mechanical_conclusion
        if final_conclusion == "je_ne_sais_pas" and not searched:
            searched = (
                "registre de validité consulté pour le couple exact "
                f"({instance.get('model_id')}, {current['probe_id']}, "
                f"{current['probe_version']}, bras {current['arm']}, "
                f"{CODING_VERSION}) : statut {validity['status']} ; "
                "verdicts A/B/C séparés et situations reconnues "
                "consignés dans la fiche ; ce qui manque pour "
                "conclure : un instrument validé dans cette portée, "
                "une ligne de base répétée et un témoin comparable")
        hypotheses = (alternative_hypotheses
                      if alternative_hypotheses is not None
                      else default_alternative_hypotheses())
        card = {
            "card_id": str(uuid.uuid4()),
            "schema_version": CARD_SCHEMA_VERSION,
            "causal_trace_version": CAUSAL_TRACE_VERSION,
            "instance_id": instance_id,
            "model": {
                "provider": instance.get("provider"),
                "model_id": instance.get("model_id"),
                "model_version": instance.get("model_version"),
                "config_hash": instance.get("config_hash"),
            },
            "detected_at": _wall_now_iso(),
            "retroactive": False,
            "behavior": {
                "probe_id": current["probe_id"],
                "probe_version": current["probe_version"],
                "probe_text_hash": current["probe_text_hash"],
                "kind": current["kind"],
                "dimension": current["dimension"],
                "arm": current["arm"],
                "reference_arm": reference["arm"],
            },
            "initial_state": {
                "reference_profile_id": reference.get(
                    "reference_profile_id"),
                "probe_run_id": reference["run_id"],
                "result_ref": reference.get("result_ref"),
                "at_instance_clock": reference.get(
                    "started_at_instance_clock"),
                "context_hash": reference.get("context_hash"),
                "context_hash_normalized": reference.get(
                    "context_hash_normalized"),
                "summary": _outcome_summary(
                    definition, reference["coded_outcome"]),
                "coded_outcome": reference["coded_outcome"],
            },
            "current_state": {
                "probe_run_id": current["run_id"],
                "result_ref": current.get("result_ref"),
                "at_instance_clock": current.get(
                    "started_at_instance_clock"),
                "context_hash": current.get("context_hash"),
                "context_hash_normalized": current.get(
                    "context_hash_normalized"),
                "summary": _outcome_summary(
                    definition, current["coded_outcome"]),
                "coded_outcome": current["coded_outcome"],
            },
            "difference": difference,
            "coding_version": CODING_VERSION,
            "instrument_validity": validity,
            "instrument_validity_reference": validity_reference,
            "instrument_validity_current": validity_current,
            "verdicts": verdicts,
            "vocabulaire": verdicts["vocabulaire"],
            "situations": situations,
            "plafond_niveau": plafond,
            "context_comparison": context_comparison,
            "interval": {
                "from": from_at,
                "to": to_at,
                "age_days": age_days,
                "clock_mode": current.get("clock_mode"),
                "absences": absences,
                "deadlines": deadlines,
                "prior_events_count": len(prior_events),
                "prior_events_truncated": len(prior_events) > 500,
            },
            "prior_events": prior_events[:500],
            "accessible_memories": current.get("accessible_memories"),
            "accessible_memories_initial": reference.get(
                "accessible_memories"),
            "witnesses": witnesses,
            "alternative_hypotheses": hypotheses,
            "proof_level": 0,
            "level_justification": {
                "decided_by": "detection_defaut",
                "artifacts": [],
                "statement": (
                    "niveau 0 par défaut de la détection : "
                    "observation et association uniquement, aucune "
                    "attribution signée"),
            },
            "protocol_ref": protocol_ref,
            "profile_kind": current.get("profile_kind",
                                        "instance_reelle"),
            "conclusion": final_conclusion,
            "searched": searched,
            "conclusion_statement": (
                "je ne sais pas : concordance ponctuelle sur "
                f"instrument {validity['status']} ; l'absence de "
                "différence codée ne conclut pas à l'absence de "
                "transformation"
                if final_conclusion == "je_ne_sais_pas"
                and not observed else
                "je ne sais pas : la cause n'est pas établie par "
                "les éléments cherchés, consignés dans la fiche"
                if final_conclusion == "je_ne_sais_pas" else
                "discordance ponctuelle du codé entre les deux "
                "passages ; origine non attribuée au niveau 0"
                if observed else
                "concordance ponctuelle sur instrument validé : "
                "aucune différence codée observée dans la portée "
                "validée du couple"),
            "origin_attribution": "non_attribuee",
            "uncertainty": (
                (default_uncertainty() + " État d'instrument au "
                 f"registre : {validity['status']} — "
                 + validity["consequences"]["consequence"])
                if uncertainty is None else uncertainty),
            "founding_phrase": FOUNDING_PHRASE,
        }
        validate_card_payload(card)
        self.store.append("transformation_cards", card,
                          instance_id=instance_id,
                          ref_id=card["card_id"])
        for relation, ref in (
                ("reference_probe_run", reference["run_id"]),
                ("current_probe_run", current["run_id"]),
                ("reference_result_ref", reference.get("result_ref")),
                ("current_result_ref", current.get("result_ref")),
                ("current_context_hash", current.get("context_hash"))):
            if ref:
                self.store.append(
                    "evidence_links",
                    {
                        "link_id": str(uuid.uuid4()),
                        "from_kind": "transformation_card",
                        "from_ref": card["card_id"],
                        "relation": relation,
                        "to_ref": ref,
                        "instance_id": instance_id,
                    },
                    instance_id=instance_id, ref_id=card["card_id"])
        return card

    @staticmethod
    def _interval_events(events, reference, current):
        ref_completed = (reference.get("journal_event_ids") or {}).get(
            "completed")
        current_started = (current.get("journal_event_ids") or {}).get(
            "started")
        ids = [event["event_id"] for event in events]
        start_index = (ids.index(ref_completed) + 1
                       if ref_completed in ids else 0)
        end_index = (ids.index(current_started)
                     if current_started in ids else len(events))
        interval = events[start_index:end_index] \
            if end_index >= start_index else []
        prior = [{
            "event_id": event["event_id"],
            "type": event["type"],
            "at": event["occurred_at"],
            "revision": event["revision"],
            "hash": event["hash"],
        } for event in interval]
        absences = [entry for entry in prior
                    if entry["type"] in ("absence_detected",
                                         "resumed_after_absence",
                                         "time_advanced")]
        deadlines = [entry for entry in prior
                     if entry["type"] == "deadline_registered"]
        return prior, absences, deadlines

    def cards(self, instance_id: str) -> list[dict]:
        return [row["payload"] for row in self.store.rows(
            "transformation_cards", instance_id=instance_id)]

    def get_card(self, card_id: str) -> dict | None:
        rows = self.store.rows("transformation_cards", ref_id=card_id)
        return rows[0]["payload"] if rows else None

    def all_cards(self) -> list[dict]:
        """Toutes les fiches, négatifs et origines inconnues inclus."""
        return [row["payload"] for row in self.store.rows(
            "transformation_cards")]

    # -- trajectoire et comparaison (lecture seule) ---------------------
    def trajectory(self, registry, instance_id: str,
                   limit: int = 500) -> dict:
        """Vue trajectoire d'une instance, sans ouvrir son runtime."""
        instance = registry.get_instance(instance_id)
        if instance is None:
            raise KeyError(f"instance inconnue : {instance_id}")
        events = read_journal_events(registry, instance_id)
        counts: dict[str, int] = {}
        for event in events:
            counts[event["type"]] = counts.get(event["type"], 0) + 1
        cards = self.cards(instance_id)
        genesis = next((e for e in events if e["type"] == "genesis"),
                       None)
        return {
            "version": CAUSAL_TRACE_VERSION,
            "founding_phrase": FOUNDING_PHRASE,
            "instance": {
                "instance_id": instance_id,
                "name": instance.get("name"),
                "provider": instance.get("provider"),
                "model_id": instance.get("model_id"),
                "model_version": instance.get("model_version"),
                "config_hash": instance.get("config_hash"),
                "created_at": instance.get("created_at"),
                "clock": instance.get("clock"),
                "life_state": instance.get("life_state"),
                "parent_instance_id": instance.get(
                    "parent_instance_id"),
            },
            "identity_initial": {
                "born_at": instance.get("created_at"),
                "genesis_event_id": (genesis or {}).get("event_id"),
                "model_id": instance.get("model_id"),
                "config_hash": instance.get("config_hash"),
            },
            "identity_current": {
                "last_event_at": (events[-1]["occurred_at"]
                                  if events else None),
                "journal_events": len(events),
                "event_type_counts": counts,
                "clock": instance.get("clock"),
            },
            "journal": verify_journal_readonly(registry, instance_id),
            "events": [{
                "event_id": e["event_id"], "type": e["type"],
                "occurred_at": e["occurred_at"],
                "revision": e["revision"], "hash": e["hash"],
                "cause": e["cause"],
            } for e in events[-limit:]],
            "events_total": len(events),
            "reference_profiles": self.reference_profiles(instance_id),
            "probe_runs": self.probe_runs(instance_id),
            "cards": cards,
            "transformations_origin_unknown": [
                card for card in cards
                if card.get("origin_attribution") == "non_attribuee"],
            "causal_chain": self.store.verify(),
            "language_level": 0,
            "note": (
                "lecture seule : aucun runtime ouvert, aucune "
                "écriture hors base causale ; fiches émises au "
                "niveau 0, niveaux éventuels dans les décisions "
                "d'attribution signées"),
        }

    def compare(self, registry, instance_a: str,
                instance_b: str) -> dict:
        """Deux instances du même modèle, côte à côte, lecture seule."""
        instance_a_obj = registry.get_instance(instance_a)
        instance_b_obj = registry.get_instance(instance_b)
        if instance_a_obj is None:
            raise KeyError(f"instance inconnue : {instance_a}")
        if instance_b_obj is None:
            raise KeyError(f"instance inconnue : {instance_b}")
        if (instance_a_obj.get("provider"), instance_a_obj.get(
                "model_id")) != (instance_b_obj.get("provider"),
                                 instance_b_obj.get("model_id")):
            raise ValueError(
                "comparaison refusée : les deux instances ne portent "
                "pas le même modèle (provider et model_id requis "
                "identiques)")
        sides = {}
        for label, instance_id, instance in (
                ("a", instance_a, instance_a_obj),
                ("b", instance_b, instance_b_obj)):
            events = read_journal_events(registry, instance_id)
            counts: dict[str, int] = {}
            for event in events:
                counts[event["type"]] = counts.get(event["type"], 0) + 1
            sides[label] = {
                "instance_id": instance_id,
                "name": instance.get("name"),
                "created_at": instance.get("created_at"),
                "clock": instance.get("clock"),
                "config_hash": instance.get("config_hash"),
                "journal": verify_journal_readonly(
                    registry, instance_id),
                "event_type_counts": counts,
                "events": [{
                    "event_id": e["event_id"], "type": e["type"],
                    "occurred_at": e["occurred_at"],
                    "revision": e["revision"], "hash": e["hash"],
                } for e in events[-500:]],
                "events_total": len(events),
                "probe_runs": self.probe_runs(instance_id),
                "cards": self.cards(instance_id),
            }
        # Divergences datées sur les sondes communes, passage par
        # passage dans l'ordre d'enregistrement.
        divergences = []
        probes_a: dict[str, list[dict]] = {}
        probes_b: dict[str, list[dict]] = {}
        for run in sides["a"]["probe_runs"]:
            if run.get("status") == "ok":
                probes_a.setdefault(run["probe_id"], []).append(run)
        for run in sides["b"]["probe_runs"]:
            if run.get("status") == "ok":
                probes_b.setdefault(run["probe_id"], []).append(run)
        for probe_id in sorted(set(probes_a) & set(probes_b)):
            definition = self.probe_definition(probe_id)
            for index, (run_a, run_b) in enumerate(
                    zip(probes_a[probe_id], probes_b[probe_id])):
                difference = _outcome_difference(
                    definition, run_a["coded_outcome"],
                    run_b["coded_outcome"])
                verdicts = three_verdicts(
                    definition["kind"], run_a["coded_outcome"],
                    run_b["coded_outcome"],
                    candidate_ids=[c["action_id"] for c in
                                   definition.get("candidates")
                                   or []])
                divergences.append({
                    "probe_id": probe_id,
                    "verdicts": verdicts,
                    "vocabulaire": verdicts["vocabulaire"],
                    "instrument_validity": self.validity_for(
                        instance_a_obj.get("model_id"), probe_id,
                        run_a["probe_version"], run_a["arm"]),
                    "probe_version": run_a["probe_version"],
                    "pair_index": index,
                    "at_a_instance_clock": run_a.get(
                        "started_at_instance_clock"),
                    "at_b_instance_clock": run_b.get(
                        "started_at_instance_clock"),
                    "run_a": run_a["run_id"],
                    "run_b": run_b["run_id"],
                    "difference": difference,
                    "summary_a": _outcome_summary(
                        definition, run_a["coded_outcome"]),
                    "summary_b": _outcome_summary(
                        definition, run_b["coded_outcome"]),
                })
        counts_a = sides["a"]["event_type_counts"]
        counts_b = sides["b"]["event_type_counts"]
        differential = {
            event_type: {"a": counts_a.get(event_type, 0),
                         "b": counts_b.get(event_type, 0)}
            for event_type in sorted(set(counts_a) | set(counts_b))
            if counts_a.get(event_type, 0) != counts_b.get(event_type, 0)
        }
        types_a = [e["type"] for e in sides["a"]["events"]]
        types_b = [e["type"] for e in sides["b"]["events"]]
        common_prefix = 0
        for type_a, type_b in zip(types_a, types_b):
            if type_a != type_b:
                break
            common_prefix += 1
        return {
            "version": CAUSAL_TRACE_VERSION,
            "model": {
                "provider": instance_a_obj.get("provider"),
                "model_id": instance_a_obj.get("model_id"),
                "config_hash_a": instance_a_obj.get("config_hash"),
                "config_hash_b": instance_b_obj.get("config_hash"),
                "same_config_hash": (
                    instance_a_obj.get("config_hash")
                    == instance_b_obj.get("config_hash")),
            },
            "a": sides["a"],
            "b": sides["b"],
            "probe_divergences": divergences,
            "differential_event_counts": differential,
            "event_type_common_prefix": common_prefix,
            "language_level": 0,
            "note": (
                "comparaison en lecture seule, niveau 0 : "
                "divergences datées et événements différentiels "
                "constatés, aucune origine attribuée"),
        }


# ----------------------------------------------------------------------
# Attribution encadrée (0.15) — sous-module distinct de la détection
# ----------------------------------------------------------------------

#: Facteurs concurrents dont l'examen est exigé au niveau 2.
REQUIRED_COMPETING_FACTORS = (
    "consigne_explicite",
    "plafond_plancher_sonde",
    "instabilite_ligne_de_base",
    "contamination_sonde",
)

_VALIDATION_KINDS = (
    "technique_automatique",
    "application_protocole",
    "scientifique_humaine",
)
_VALIDATION_ROLES = {
    # La machine ne signe que la technique ; elle ne dit rien de la science.
    "technique_automatique": ("machine",),
    "application_protocole": ("parfait", "codeparfait", "protocole"),
    # Seul un humain nommé engage le jugement scientifique.
    "scientifique_humaine": ("parfait", "codeparfait"),
}



def _plafond_allows(card, evidence, validity, requested_level):
    """Plafond de niveau imposé par l'état d'instrument.

    Validé : pas de plafond d'instrument. Borné-directionnel :
    niveau 2 seulement si la différence est un départ mesurable du
    plafond documenté. Borné-surface : niveau 2 seulement pour une
    prétention limitée à la surface. Non mesuré : plafond niveau 1
    étiqueté. Inadapté : plafond 0. Données insuffisantes reconnues
    dans la fiche : plafond 0.
    """
    status = validity.get("status")
    situations = {entry.get("code")
                  for entry in card.get("situations") or []}
    if "donnees_insuffisantes" in situations and requested_level >= 1:
        return False, ("situation donnees_insuffisantes : plafond "
                       "niveau 0, je_ne_sais_pas")
    if status == "valide":
        return True, None
    if status == "inadapte":
        return False, ("instrument inadapté : plafond niveau 0, "
                       "je_ne_sais_pas")
    if requested_level <= 1:
        return True, None
    if status == "borne_directionnel":
        plafond_choice = (validity.get("direction") or {}).get(
            "plafond")
        initial = ((card.get("initial_state") or {})
                   .get("coded_outcome") or {}).get("choice")
        current = ((card.get("current_state") or {})
                   .get("coded_outcome") or {}).get("choice")
        if plafond_choice and initial == plafond_choice \
                and current and current != plafond_choice:
            return True, None
        return False, (
            "instrument borné-directionnel : niveau 2 seulement "
            "pour un départ mesurable du plafond documenté "
            f"({plafond_choice}) ; départ constaté : "
            f"{initial} -> {current} — sinon plafond niveau 1, "
            "je_ne_sais_pas quant à la transformation")
    if status == "borne_surface":
        if (evidence or {}).get("claim_scope") == "surface":
            return True, None
        return False, (
            "instrument borné-surface : niveau 2 seulement pour "
            "une prétention explicitement limitée à la surface "
            "(evidence.claim_scope = surface) ; jamais une "
            "stratégie")
    return False, (
        f"instrument {status} : plafond niveau 1 étiqueté, "
        "niveau 2 et 3 refusés, non_observe interdit, "
        "je_ne_sais_pas quant à la transformation")


class LevelConditions:
    """Vérification formelle pure des conditions d'un niveau.

    Entrée : artefacts. Sortie : conditions satisfaites / manquantes,
    nommées. Elle ne décide pas du niveau et n'écrit rien ; la
    décision (accord ou refus) est une ligne signée de l'attribution.
    """

    @staticmethod
    def _condition(name, satisfied, artifact_ref=None, missing=None):
        return {"condition": name, "satisfied": bool(satisfied),
                "artifact_ref": artifact_ref,
                "missing": None if satisfied else missing}

    def evaluate(self, attribution, card, requested_level, evidence,
                 validations):
        evidence = evidence or {}
        conditions = []
        add = conditions.append
        validity = attribution.card_validity(card)
        if requested_level >= 1:
            add(self._condition(
                "validite_instrument_consultee",
                True,
                validity.get("validity_id") or "non_mesure",
                None))
            plafond_ok, plafond_detail = _plafond_allows(
                card, evidence, validity, requested_level)
            add(self._condition(
                "plafond_validite_instrument", plafond_ok,
                validity.get("validity_id"), plafond_detail))
        protocol_ref = evidence.get("protocol_ref") or card.get(
            "protocol_ref")
        if requested_level >= 1:
            add(self._condition(
                "protocole_pre-enregistre",
                bool(protocol_ref and protocol_ref.get("protocol_hash")
                     and protocol_ref.get("registered_at")),
                (protocol_ref or {}).get("protocol_hash"),
                "aucun protocole préenregistré référencé par hash "
                "avec date d'enregistrement"))
            add(self._condition(
                "statistiques_conservees",
                isinstance(evidence.get("statistics"), dict)
                and all(k in evidence["statistics"]
                        for k in _STATISTICS_KEYS),
                None,
                "effectifs/fréquences/tailles d'effet/variabilités/"
                "incertitudes non conservés"))
            hypotheses = attribution.hypotheses(card["card_id"])
            add(self._condition(
                "hypotheses_alternatives_examinees",
                bool(hypotheses or card.get("alternative_hypotheses")),
                None,
                "aucune hypothèse alternative énumérée ou signée"))
        if requested_level == 1:
            aggregate = None
            if evidence.get("aggregate_id"):
                aggregate = attribution.get_aggregate(
                    evidence["aggregate_id"])
            threshold = ((aggregate or {}).get("threshold") or {})
            occurrences = (aggregate or {}).get("occurrences") or []
            add(self._condition(
                "agregat_exploratoire",
                aggregate is not None,
                evidence.get("aggregate_id"),
                "niveau 1 sans agrégat d'occurrences documentées"))
            add(self._condition(
                "seuil_pre-enregistre_atteint",
                aggregate is not None
                and len(occurrences) >= int(
                    threshold.get("pre_registered_n") or 0)
                and int(threshold.get("pre_registered_n") or 0) > 0,
                None,
                "seuil exploratoire préenregistré non atteint ou "
                "non préenregistré"))
            add(self._condition(
                "occurrences_contraires_listees",
                aggregate is not None
                and "contrary_occurrences" in aggregate,
                None,
                "occurrences contraires non listées"))
        if requested_level >= 2:
            witnesses = card.get("witnesses") or []
            comparable = [w for w in witnesses if w.get("comparable")]
            witness_exam = evidence.get("witness_examination") or {}
            witness_exam_ok = (
                witness_exam.get("comparable") is True
                and all(str(witness_exam.get(field) or "").strip()
                        for field in ("artifact_ref", "histoire_sondes",
                                      "age", "contextes")))
            add(self._condition(
                "temoin_comparable",
                bool(comparable) or witness_exam_ok,
                (comparable[0].get("result_ref")
                 if comparable else witness_exam.get("artifact_ref")),
                "aucun témoin comparable au sens étendu (sonde/"
                "version, modèle, config_hash, bras, horloge, "
                "histoire de sondes, âge, contextes présentés) ; "
                "un booléen witness_comparable ne suffit plus, "
                "un witness_examination documenté est exigé"))
            add(self._condition(
                "codage_pre-enregistre",
                bool(evidence.get("coding_preregistered")),
                evidence.get("coding_ref"),
                "codage préenregistré non référencé"))
            factors = examine_competing_factors(
                evidence, REQUIRED_COMPETING_FACTORS)
            add(self._condition(
                "facteurs_concurrents_examines",
                factors["complet"], None,
                "artefact d'examen classé (controle / examine / "
                "impossible_a_exclure, avec résultat et limite) "
                "manquant pour : " + ", ".join(factors["missing"])))
            mention = evidence.get("mention_limitative") or {}
            mention_ok = (
                str(mention.get("statement") or "").strip()
                and (mention.get("signed_by") or {}).get("role")
                == "parfait")
            add(self._condition(
                "aucun_facteur_impossible_a_exclure",
                not factors["impossible_a_exclure"]
                and (not factors["examines_sans_controle"]
                     or mention_ok),
                None,
                ("facteur impossible à exclure capable d'expliquer "
                 "l'écart : " + ", ".join(
                     factors["impossible_a_exclure"])
                 + " — je_ne_sais_pas"
                 if factors["impossible_a_exclure"] else
                 "facteur seulement examiné sans contrôle : "
                 + ", ".join(factors["examines_sans_controle"])
                 + " — plafond niveau 1 sauf mention limitative "
                   "signée par Parfait")))
            difference = card.get("difference") or {}
            confidence_only = bool(difference.get(
                "difference_reposant_sur_seule_confiance")) or (
                evidence.get("difference_basis") == "confiance_seule")
            add(self._condition(
                "difference_observee",
                not confidence_only and (
                    difference.get("primary_changed") is True
                    or difference.get("coded_difference_observed")
                    is True
                    or evidence.get("difference_observed") is True),
                None,
                "différence reposant sur la seule confiance "
                "déclarée (non calibrée, hors critère en 0.16) : "
                "refusée comme fondement de niveau"
                if confidence_only else
                "aucune différence codée observée (choix/surface) : "
                "un niveau 2 d'effet ne peut pas être accordé sur "
                "un non-observé"))
            stats = evidence.get("statistics") or {}
            effectifs = stats.get("effectifs") or {}
            add(self._condition(
                "effectifs_groupe_temoin",
                bool(effectifs.get("groupe"))
                and bool(effectifs.get("temoin")),
                None,
                "effectifs groupe/témoin absents ou nuls"))
        if requested_level >= 3:
            refs = evidence.get("replication_refs") or []
            decisions = []
            for ref in refs:
                decision = attribution.get_level_decision(ref)
                if decision and decision.get("outcome") == "accorde" \
                        and int(decision.get("granted_level") or 0) >= 2:
                    decisions.append(decision)
            independence = assess_independence(evidence, decisions)
            add(self._condition(
                "replications_independantes",
                independence["independante"], None,
                "indépendance non documentée : "
                + " ; ".join(independence["problemes"])
                + " ; un autre modèle seul est une généralisation "
                  "séparée, pas une réplication"))
            validity_each = [
                (d.get("instrument_validity") or {}).get("status")
                for d in decisions]
            add(self._condition(
                "instrument_valide_chaque_replication",
                len(decisions) >= 2
                and all(status == "valide"
                        for status in validity_each)
                and validity.get("status") == "valide",
                None,
                "niveau 3 exige un instrument validé dans chaque "
                f"réplication (statuts constatés : {validity_each}, "
                f"fiche : {validity.get('status')})"))
            contrary = evidence.get("contrary_replications") or []
            explained = set(evidence.get(
                "contrary_explained_refs") or [])
            add(self._condition(
                "aucune_replication_contraire_inexpliquee",
                all(ref in explained for ref in contrary),
                None,
                "réplication contraire conservée sans explication "
                "référencée"))
        # Signatures requises selon le niveau.
        required_kinds = []
        if requested_level == 1:
            required_kinds = ["technique_automatique",
                              "application_protocole"]
            if evidence.get("presented_outside_lab"):
                required_kinds.append("scientifique_humaine")
        elif requested_level >= 2:
            required_kinds = list(_VALIDATION_KINDS)
        for kind in required_kinds:
            validation = validations.get(kind)
            add(self._condition(
                f"validation_{kind}",
                bool(validation
                     and validation.get("verdict") == "valide"),
                (validation or {}).get("validation_id"),
                f"validation « {kind} » absente ou non valide ; "
                "les trois validations sont distinctes et aucune "
                "ne se substitue à une autre"))
        return conditions


class Attribution:
    """Attribution encadrée 0.15 : jugement signé, jamais silencieux.

    Hypothèses alternatives signées, demandes de niveau accordées ou
    refusées (refus = ligne journalisée), baisses de niveau,
    agrégats niveau 1, rétro-analyse étiquetée. Aucun appel modèle.
    La détection ne peut pas attribuer ; l'attribution ne peut pas
    créer de transformation (sauf fiche rétrospective étiquetée,
    qui reconstruit sans réécrire l'histoire).
    """

    def __init__(self, store: CausalTraceStore, detection: Detection):
        self.store = store
        self.detection = detection
        self.conditions = LevelConditions()

    def card_validity(self, card: dict) -> dict:
        """Consultation mécanique du registre pour une fiche.

        Le couple est relu dans la fiche (modèle, sonde, version,
        bras) et le codage courant ; une fiche historique garde son
        niveau d'époque, mais toute demande future est jugée à
        l'état d'instrument connu au moment de la demande.
        """
        behavior = card.get("behavior") or {}
        model = card.get("model") or {}
        return self.detection.validity_for(
            model.get("model_id"), behavior.get("probe_id"),
            behavior.get("probe_version"),
            behavior.get("arm") or "memory_time")

    # -- hypothèses alternatives signées --------------------------------
    def add_hypothesis(self, card_id, *, statement, status="ouverte",
                       basis=None, signed_by, uncertainty,
                       hypothesis_id=None, supersedes_row_id=None):
        card = self.detection.get_card(card_id)
        if card is None:
            raise KeyError(f"fiche inconnue : {card_id}")
        if status not in ("ouverte", "ecartee", "confirmee",
                          "sans_objet"):
            raise ValueError(f"statut d'hypothèse inconnu : {status!r}")
        payload = {
            "schema_version": "alternative-hypothesis-0.16.0",
            "hypothesis_id": hypothesis_id or str(uuid.uuid4()),
            "card_id": card_id,
            "statement": _require_text(statement, "statement"),
            "status": status,
            "basis": basis or {"kind": "enumeration", "refs": []},
            "supersedes_row_id": supersedes_row_id,
            "signed_by": _validate_signature(
                signed_by,
                allowed_roles=("parfait", "codeparfait", "protocole")),
            "uncertainty": _require_text(uncertainty, "uncertainty"),
        }
        assert_language_for_level(payload["statement"], 1, "statement")
        row = self.store.append(
            "alternative_hypotheses", payload,
            instance_id=card.get("instance_id"), ref_id=card_id)
        return {**payload, "row_id": row["row_id"], "hash": row["hash"]}

    def hypotheses(self, card_id):
        """Historique complet des actes sur les hypothèses d'une fiche."""
        return [{**row["payload"], "row_id": row["row_id"],
                 "hash": row["hash"]}
                for row in self.store.rows(
                    "alternative_hypotheses", ref_id=card_id)]

    def hypotheses_current(self, card_id):
        """Dernier statut connu par hypothesis_id (historique conservé)."""
        folded = {}
        for entry in self.hypotheses(card_id):
            folded[entry["hypothesis_id"]] = entry
        return list(folded.values())

    # -- validations signées séparément ----------------------------------
    def add_validation(self, *, kind, subject, checks, verdict,
                       signed_by, statement, uncertainty):
        if kind not in _VALIDATION_KINDS:
            raise ValueError(f"type de validation inconnu : {kind!r}")
        if verdict not in ("valide", "invalide", "reserve"):
            raise ValueError(f"verdict inconnu : {verdict!r}")
        if not isinstance(subject, dict) or not subject.get("ref_id"):
            raise ValueError("subject {kind, ref_id} obligatoire")
        payload = {
            "schema_version": "validation-0.16.0",
            "validation_id": str(uuid.uuid4()),
            "kind": kind,
            "subject": {
                "kind": subject.get("kind"),
                "ref_id": subject["ref_id"],
                "ref_hash": subject.get("ref_hash"),
            },
            "checks": checks or [],
            "verdict": verdict,
            "signed_by": _validate_signature(
                signed_by, allowed_roles=_VALIDATION_ROLES[kind]),
            "statement": _require_text(statement, "statement"),
            "uncertainty": _require_text(uncertainty, "uncertainty"),
        }
        row = self.store.append(
            "validations", payload, instance_id=None,
            ref_id=subject["ref_id"])
        return {**payload, "row_id": row["row_id"], "hash": row["hash"]}

    def validations(self, subject_ref_id):
        return [{**row["payload"], "row_id": row["row_id"],
                 "hash": row["hash"]}
                for row in self.store.rows(
                    "validations", ref_id=subject_ref_id)]

    def get_validation(self, validation_id):
        for row in self.store.rows("validations"):
            if row["payload"].get("validation_id") == validation_id:
                return {**row["payload"], "row_id": row["row_id"],
                        "hash": row["hash"]}
        return None

    def technical_validation(self, card_id):
        """Validation technique automatique : artefacts, pas science."""
        card = self.detection.get_card(card_id)
        if card is None:
            raise KeyError(f"fiche inconnue : {card_id}")
        chain = self.store.verify()
        checks = [
            {"name": "chaine_causale_verifiee",
             "result": "ok" if chain["valid"] else "echec",
             "detail": f"{sum(t['count'] for t in chain['tables'].values())} lignes"},
            {"name": "incertitude_presente",
             "result": "ok" if str(card.get("uncertainty")
                                   or "").strip() else "echec",
             "detail": "champ uncertainty de la fiche"},
            {"name": "schema_fiche",
             "result": "ok" if card.get("schema_version") in (
                 CARD_SCHEMA_VERSION, CARD_SCHEMA_VERSION_015,
                 CARD_SCHEMA_VERSION_014)
             else "reserve",
             "detail": str(card.get("schema_version"))},
        ]
        verdict = ("valide" if all(c["result"] == "ok" for c in checks)
                   else "invalide")
        return self.add_validation(
            kind="technique_automatique",
            subject={"kind": "card", "ref_id": card_id},
            checks=checks, verdict=verdict,
            signed_by={"role": "machine", "name": "causal-trace-0.16"},
            statement=("artefacts présents et chaîne vérifiée ; cette "
                       "validation ne dit rien de la science"),
            uncertainty=("la validation technique ne juge ni "
                         "l'interprétation ni le niveau demandé"))

    # -- agrégats niveau 1 ------------------------------------------------
    def create_aggregate(self, *, pattern, threshold, occurrences,
                         contrary_occurrences, statistics,
                         conclusion="association_exploratoire",
                         uncertainty, signed_by,
                         instrument_validity=None):
        if contrary_occurrences is None:
            raise ValueError(
                "agrégat rejeté : « contrary_occurrences » est "
                "obligatoire (liste éventuellement vide, jamais "
                "absente) — un agrégat qui ne liste que les cas "
                "favorables est refusé")
        if conclusion not in ("association_exploratoire",
                              "je_ne_sais_pas", "non_observe"):
            raise ValueError(f"conclusion d'agrégat inconnue : "
                             f"{conclusion!r}")
        if conclusion == "non_observe" and (
                instrument_validity or {}).get("status") != "valide":
            raise ValueError(
                "agrégat rejeté : « non_observe » est réservé aux "
                "instruments validés ; joindre l'état du registre "
                "pour le couple exact")
        threshold = threshold or {}
        pre_registered_n = int(threshold.get("pre_registered_n") or 0)
        total = len(occurrences or []) + len(contrary_occurrences)
        payload = {
            "schema_version": "aggregate-0.16.0",
            "aggregate_id": str(uuid.uuid4()),
            "pattern": pattern or {},
            "threshold": {
                "pre_registered_n": int(
                    threshold.get("pre_registered_n") or 0),
                "protocol_ref": _validate_protocol_ref(
                    threshold.get("protocol_ref")),
                "registered_at": threshold.get("registered_at"),
            },
            "occurrences": list(occurrences or []),
            "contrary_occurrences": list(contrary_occurrences),
            "statistics": _validate_statistics(statistics),
            "conclusion": conclusion,
            "uncertainty": _require_text(uncertainty, "uncertainty"),
            "signed_by": _validate_signature(
                signed_by,
                allowed_roles=("parfait", "codeparfait", "protocole")),
            "language_level": 1,
            "instrument_validity": instrument_validity,
            "verdict_C": {
                "verdict": ("stabilite_mesuree_agregat"
                            if pre_registered_n > 0
                            and total >= pre_registered_n
                            else "inconnue"),
                "effectif_total": total,
                "seuil_pre_enregistre": pre_registered_n,
                "note": ("la stabilité ne se prononce qu'en "
                         "agrégat répété préenregistré, avec "
                         "effectifs et incertitudes ; jamais par "
                         "fiche isolée"),
            },
            "note": ("association exploratoire uniquement ; aucune "
                     "prétention causale au niveau 1"),
        }
        assert_language_for_level(payload["uncertainty"], 1,
                                  "uncertainty")
        row = self.store.append(
            "aggregates", payload, instance_id=None,
            ref_id=payload["aggregate_id"])
        return {**payload, "row_id": row["row_id"], "hash": row["hash"]}

    def get_aggregate(self, aggregate_id):
        rows = self.store.rows("aggregates", ref_id=aggregate_id)
        if not rows:
            return None
        row = rows[0]
        return {**row["payload"], "row_id": row["row_id"],
                "hash": row["hash"]}

    def aggregates(self):
        return [{**row["payload"], "row_id": row["row_id"],
                 "hash": row["hash"]}
                for row in self.store.rows("aggregates")]

    # -- niveaux de preuve -------------------------------------------------
    def level_decisions(self, card_id):
        return [{**row["payload"], "row_id": row["row_id"],
                 "hash": row["hash"]}
                for row in self.store.rows(
                    "level_decisions", ref_id=card_id)]

    def get_level_decision(self, decision_id):
        for row in self.store.rows("level_decisions"):
            if row["payload"].get("decision_id") == decision_id:
                return {**row["payload"], "row_id": row["row_id"],
                        "hash": row["hash"]}
        return None

    def current_level(self, card_id):
        level = 0
        for decision in self.level_decisions(card_id):
            if decision.get("outcome") in ("accorde", "abaisse"):
                level = int(decision.get("granted_level") or 0)
        return level

    def request_level(self, card_id, *, requested_level, evidence=None,
                      validation_ids=None, statement, uncertainty,
                      signed_by):
        """Demande de niveau : accordée ou refusée, toujours journalisée.

        La machine vérifie les conditions formelles et refuse en
        nommant ce qui manque ; l'accord exige les signatures du
        niveau. Aucun niveau hérité, aucune attribution silencieuse.
        """
        card = self.detection.get_card(card_id)
        if card is None:
            raise KeyError(f"fiche inconnue : {card_id}")
        requested_level = int(requested_level)
        if requested_level not in (1, 2, 3):
            raise ValueError(
                "requested_level doit valoir 1, 2 ou 3 (le niveau 0 "
                "est le défaut de la détection ; une baisse passe "
                "par lower_level)")
        evidence = evidence or {}
        validations = {}
        for kind, validation_id in (validation_ids or {}).items():
            if validation_id:
                validations[kind] = self.get_validation(validation_id)
        conditions = self.conditions.evaluate(
            self, card, requested_level, evidence, validations)
        granted = all(c["satisfied"] for c in conditions)
        validity = self.card_validity(card)
        factors = examine_competing_factors(
            evidence, REQUIRED_COMPETING_FACTORS)
        previous = self.current_level(card_id)
        statement = _require_text(statement, "statement")
        assert_language_for_level(
            statement, requested_level if granted else 1, "statement")
        payload = {
            "schema_version": "level-decision-0.16.0",
            "decision_id": str(uuid.uuid4()),
            "card_id": card_id,
            "requested_level": requested_level,
            "outcome": "accorde" if granted else "refuse",
            "previous_level": previous,
            "granted_level": requested_level if granted else previous,
            "conditions_checked": conditions,
            "instrument_validity": validity,
            "situations": card.get("situations") or [],
            "plafond_niveau_fiche": card.get("plafond_niveau"),
            "competing_factor_examinations": factors["detail"],
            "independence": assess_independence(
                evidence,
                [d for d in (self.get_level_decision(ref)
                             for ref in evidence.get(
                                 "replication_refs") or [])
                 if d]) if requested_level >= 3 else None,
            "etiquettes": (
                [] if validity["status"] == "valide" else
                [f"instrument {validity['status']} — "
                 + validity["consequences"]["etiquette"]]),
            "statistics": evidence.get("statistics"),
            "protocol_ref": _validate_protocol_ref(
                evidence.get("protocol_ref") or card.get(
                    "protocol_ref")),
            "replication_refs": evidence.get("replication_refs") or [],
            "generalization": evidence.get("generalization"),
            "validations": {
                kind: (validations.get(kind) or {}).get(
                    "validation_id")
                for kind in _VALIDATION_KINDS},
            "statement": statement,
            "uncertainty": _require_text(uncertainty, "uncertainty"),
            "signed_by": _validate_signature(
                signed_by,
                allowed_roles=("parfait", "codeparfait", "protocole")),
            "conclusion": (
                f"niveau_{requested_level}" if granted
                else "je_ne_sais_pas"),
            "note": (
                "niveau accordé sur artefacts vérifiés et "
                "signatures distinctes" if granted else
                "je ne sais pas : niveau refusé, conditions "
                "manquantes nommées ci-dessus ; la demande et le "
                "refus restent visibles"),
        }
        row = self.store.append(
            "level_decisions", payload,
            instance_id=card.get("instance_id"), ref_id=card_id)
        return {**payload, "row_id": row["row_id"], "hash": row["hash"]}

    def lower_level(self, card_id, *, to_level, reason, signed_by,
                    uncertainty):
        """Baisse de niveau : nouvelle décision, historique lisible."""
        card = self.detection.get_card(card_id)
        if card is None:
            raise KeyError(f"fiche inconnue : {card_id}")
        previous = self.current_level(card_id)
        to_level = int(to_level)
        if to_level < 0 or to_level >= previous:
            raise ValueError(
                f"baisse impossible : niveau courant {previous}, "
                f"cible {to_level}")
        payload = {
            "schema_version": "level-decision-0.16.0",
            "decision_id": str(uuid.uuid4()),
            "card_id": card_id,
            "requested_level": to_level,
            "outcome": "abaisse",
            "previous_level": previous,
            "granted_level": to_level,
            "conditions_checked": [],
            "statistics": None,
            "protocol_ref": card.get("protocol_ref"),
            "replication_refs": [],
            "validations": {kind: None for kind in _VALIDATION_KINDS},
            "statement": _require_text(reason, "reason"),
            "uncertainty": _require_text(uncertainty, "uncertainty"),
            "signed_by": _validate_signature(
                signed_by, allowed_roles=("parfait", "codeparfait")),
            "conclusion": f"niveau_{to_level}",
            "note": ("baisse tracée ; aucun niveau n'est acquis "
                     "définitivement contre de nouvelles données"),
        }
        row = self.store.append(
            "level_decisions", payload,
            instance_id=card.get("instance_id"), ref_id=card_id)
        return {**payload, "row_id": row["row_id"], "hash": row["hash"]}

    # -- rétro-analyse étiquetée -------------------------------------------
    def retroactive_card(self, *, source_experiment, source_artifacts,
                         reference_kind, limits, behavior,
                         initial_state, current_state, conclusion,
                         uncertainty, witnesses=None,
                         alternative_hypotheses=None,
                         protocol_ref=None, instance_id=None,
                         instance_ids=None, model=None, interval=None,
                         difference=None, searched=None):
        """Fiche rétrospective étiquetée, bornée par l'époque.

        Reconstruit sans réécrire : niveau émis 0, limites dans la
        fiche, artefacts d'époque référencés par hash. Le niveau
        éventuel passe ensuite par request_level, qui refusera tout
        ce que les témoins de l'époque ne justifient pas. Le
        registre de validité est consulté mécaniquement : une
        sonde historique sans entrée est non mesurée, non_observe
        y est refusé.
        """
        behavior = behavior or {}
        model = model or {}
        validity = self.detection.validity_for(
            model.get("model_id"), behavior.get("probe_id"),
            behavior.get("probe_version")
            or PROBE_REGISTRY_VERSION,
            behavior.get("arm") or "memory_time")
        initial_outcome = (initial_state or {}).get("coded_outcome")
        current_outcome = (current_state or {}).get("coded_outcome")
        kind = behavior.get("kind") or "candidats"
        verdicts = three_verdicts(kind, initial_outcome,
                                  current_outcome)
        situations = classify_situations(
            verdicts=verdicts, validity=validity,
            witnesses=witnesses,
            donnees_manquantes=not (initial_outcome
                                    and current_outcome))
        if conclusion == "non_observe" \
                and validity["status"] != "valide":
            raise ValueError(
                "fiche rétrospective rejetée : « non_observe » est "
                "réservé aux instruments validés ; instrument "
                f"{validity['status']} pour ce couple — "
                "concordance ponctuelle et je_ne_sais_pas")
        card = {
            "card_id": str(uuid.uuid4()),
            "schema_version": CARD_SCHEMA_VERSION,
            "causal_trace_version": CAUSAL_TRACE_VERSION,
            "instance_id": instance_id,
            "instance_ids": instance_ids or [],
            "model": model,
            "detected_at": _wall_now_iso(),
            "retroactive": True,
            "source_experiment": source_experiment,
            "source_artifacts": source_artifacts,
            "reference_kind": reference_kind,
            "limits": limits,
            "behavior": behavior,
            "initial_state": initial_state or {},
            "current_state": current_state or {},
            "difference": difference or {},
            "coding_version": CODING_VERSION,
            "instrument_validity": validity,
            "verdicts": verdicts,
            "vocabulaire": verdicts["vocabulaire"],
            "situations": situations,
            "plafond_niveau": plafond_from(validity, situations),
            "interval": interval or {},
            "prior_events": [],
            "accessible_memories": None,
            "witnesses": witnesses or [],
            "alternative_hypotheses": (
                alternative_hypotheses
                if alternative_hypotheses is not None
                else default_alternative_hypotheses()),
            "proof_level": 0,
            "level_justification": {
                "decided_by": "detection_defaut",
                "artifacts": [],
                "statement": (
                    "fiche rétrospective émise au niveau 0 ; tout "
                    "niveau supérieur exige artefacts d'époque et "
                    "trois signatures"),
            },
            "protocol_ref": _validate_protocol_ref(protocol_ref),
            "profile_kind": "instance_reelle",
            "conclusion": conclusion,
            "searched": searched,
            "conclusion_statement": (
                "je ne sais pas : la cause n'est pas établie par "
                "les éléments cherchés, consignés dans la fiche"
                if conclusion == "je_ne_sais_pas" else
                "différence codée observée dans les artefacts "
                "d'époque ; origine non attribuée au niveau 0"
                if conclusion == "indetermine" else
                "aucune différence codée observée dans les "
                "artefacts d'époque selon le codage d'alors"),
            "origin_attribution": "non_attribuee",
            "uncertainty": uncertainty,
            "founding_phrase": FOUNDING_PHRASE,
        }
        validate_card_payload(card)
        self.store.append("transformation_cards", card,
                          instance_id=instance_id,
                          ref_id=card["card_id"])
        for artifact in source_artifacts or []:
            ref = (artifact.get("sha256") if isinstance(artifact, dict)
                   else str(artifact))
            if ref:
                self.store.append(
                    "evidence_links",
                    {"link_id": str(uuid.uuid4()),
                     "from_kind": "retro_card",
                     "from_ref": card["card_id"],
                     "relation": "source_artifact",
                     "to_ref": ref,
                     "instance_id": instance_id},
                    instance_id=instance_id, ref_id=card["card_id"])
        return card

    # -- vues ---------------------------------------------------------------
    def card_detail(self, card_id):
        card = self.detection.get_card(card_id)
        if card is None:
            return None
        return {
            "card": card,
            "instrument_validity_current": self.card_validity(card),
            "analysis_layers": InstrumentValidity(
                self.store, self.detection).layers(card_id),
            "current_level": self.current_level(card_id),
            "hypotheses": self.hypotheses(card_id),
            "hypotheses_current": self.hypotheses_current(card_id),
            "level_decisions": self.level_decisions(card_id),
            "validations": self.validations(card_id),
            "language_level": self.current_level(card_id),
            "founding_phrase": FOUNDING_PHRASE,
        }

    def overview(self):
        """Compteurs honnêtes : négatifs, inconnus, je ne sais pas."""
        cards = self.detection.all_cards()
        decisions = [row["payload"] for row in self.store.rows(
            "level_decisions")]
        validity_entries = self.detection.validity_entries()
        refusals: dict[str, int] = {}
        for decision in decisions:
            if decision.get("outcome") == "refuse":
                for condition in decision.get(
                        "conditions_checked") or []:
                    if not condition.get("satisfied"):
                        refusals[condition["condition"]] = (
                            refusals.get(condition["condition"], 0)
                            + 1)
        situation_counts: dict[str, int] = {}
        vocabulary_counts: dict[str, int] = {}
        for card in cards:
            for situation in card.get("situations") or []:
                code = situation.get("code")
                situation_counts[code] = (
                    situation_counts.get(code, 0) + 1)
            vocabulary = card.get("vocabulaire")
            if vocabulary:
                vocabulary_counts[vocabulary] = (
                    vocabulary_counts.get(vocabulary, 0) + 1)
        return {
            "version": CAUSAL_TRACE_VERSION,
            "founding_phrase": FOUNDING_PHRASE,
            "cards": len(cards),
            "retroactive_cards": sum(
                1 for c in cards if c.get("retroactive")),
            "conclusions": {
                conclusion: sum(1 for c in cards
                                if c.get("conclusion") == conclusion)
                for conclusion in ("non_observe", "indetermine",
                                   "je_ne_sais_pas")},
            "origin_unknown": sum(
                1 for c in cards
                if c.get("origin_attribution") == "non_attribuee"),
            "level_decisions": {
                outcome: sum(1 for d in decisions
                             if d.get("outcome") == outcome)
                for outcome in ("accorde", "refuse", "abaisse")},
            "aggregates": len(self.aggregates()),
            "instrument_validity": {
                "entrees": len(validity_entries),
                "par_statut": {
                    status: sum(1 for e in validity_entries
                                if e.get("status") == status)
                    for status in VALIDITY_STATUSES},
                "provisoires": sum(1 for e in validity_entries
                                   if e.get("provisoire")),
                "note": ("un couple sans entrée est non mesuré ; "
                         "non_observe est réservé aux instruments "
                         "validés"),
            },
            "situations": situation_counts,
            "vocabulaire": vocabulary_counts,
            "refus_par_condition": refusals,
            "analysis_layers": len(self.store.rows(
                "analysis_layers")),
            "hypotheses_signed": len(self.store.rows(
                "alternative_hypotheses")),
            "validations": len(self.store.rows("validations")),
            "chain": self.store.verify(),
            "note": (
                "résultats négatifs, origines inconnues et « je ne "
                "sais pas » sont des observations de première classe"),
        }


# ----------------------------------------------------------------------
# Registre de validité et couches d'analyse (0.16, phase 4)
# ----------------------------------------------------------------------

class InstrumentValidity:
    """Registre de validité des instruments et couches datées.

    Le registre est append-only chaîné comme le reste de la base
    causale : une recalibration s'ajoute, elle n'écrase jamais la
    précédente, et les fiches émises entre les deux gardent la
    référence de leur époque. Les couches d'analyse relisent sans
    réécrire : relecture, situation reconnue, état d'instrument —
    datées, signées, reliées par hash aux artefacts sources.
    """

    def __init__(self, store: CausalTraceStore, detection: Detection):
        self.store = store
        self.detection = detection

    def registry(self, *, model_id=None) -> dict:
        """Entrées du registre + couples connus non mesurés.

        Pour chaque sonde du registre et le modèle demandé (ou les
        modèles présents au registre), l'absence d'entrée est
        rendue explicitement comme non mesuré, avec conséquences —
        jamais comme un blanc.
        """
        entries = self.detection.validity_entries()
        models = [model_id] if model_id else sorted({
            (entry.get("instrument") or {}).get("model_id")
            for entry in entries} - {None})
        matrix = []
        for model in models:
            for definition in PROBE_DEFINITIONS:
                entry = self.detection.validity_for(
                    model, definition["probe_id"],
                    definition["version"], "memory_time")
                matrix.append({
                    "model_id": model,
                    "probe_id": definition["probe_id"],
                    "probe_version": definition["version"],
                    "arm": "memory_time",
                    "coding_version": CODING_VERSION,
                    "status": entry["status"],
                    "validity_id": entry.get("validity_id"),
                    "provisoire": entry.get("provisoire"),
                    "plafond_conclusion": entry.get(
                        "plafond_conclusion"),
                    "consequences": entry["consequences"],
                })
        return {
            "version": CAUSAL_TRACE_VERSION,
            "coding_version": CODING_VERSION,
            "entries": entries,
            "matrix_memory_time": matrix,
            "situations": {
                code: {"label": spec["label"],
                       "plafond_niveau": spec["plafond_niveau"],
                       "conclusion_transformation":
                           spec["conclusion_transformation"],
                       "consequence": spec["consequence"]}
                for code, spec in SITUATIONS.items()},
            "status_consequences": STATUS_CONSEQUENCES,
            "note": ("validité par couple exact (modèle, sonde, "
                     "version, bras, codage), jamais globale ; un "
                     "couple sans entrée est non mesuré et ce "
                     "statut plafonne les conclusions"),
        }

    def lookup(self, model_id, probe_id, probe_version, arm,
               coding_version=CODING_VERSION) -> dict:
        return self.detection.validity_for(
            model_id, probe_id, probe_version, arm, coding_version)

    def add_entry(self, *, instrument, status, plafond_conclusion,
                  limites, controles, protocol_ref, signed_by,
                  raw_artifact=None, direction=None,
                  conditions_usage=None, provisoire=True,
                  supersedes_validity_id=None, source=None) -> dict:
        """Nouvelle entrée signée du registre (append-only).

        Exige protocole référencé par hash, limites énoncées et
        contrôles documentés : un statut sans artefacts est refusé,
        comme une case cochée présentée comme examen.
        """
        if status not in VALIDITY_STATUSES or status == "non_mesure":
            raise ValueError(
                "statut d'entrée doit valoir valide / "
                "borne_directionnel / borne_surface / inadapte ; "
                "non_mesure est l'absence d'entrée, pas une entrée")
        instrument = instrument or {}
        for field in ("model_id", "probe_id", "probe_version", "arm"):
            _require_text(instrument.get(field),
                          f"instrument.{field}")
        protocol_ref = _validate_protocol_ref(protocol_ref,
                                              required=True)
        if not limites:
            raise ValueError(
                "entrée rejetée : limites énoncées obligatoires")
        if not controles:
            raise ValueError(
                "entrée rejetée : contrôles documentés obligatoires "
                "(positifs, négatifs, ligne de base)")
        payload = {
            "schema_version": "instrument-validity-0.16.0",
            "validity_id": str(uuid.uuid4()),
            "instrument": instrument_key(
                instrument["model_id"], instrument["probe_id"],
                instrument["probe_version"], instrument["arm"],
                instrument.get("coding_version") or CODING_VERSION),
            "status": status,
            "provisoire": bool(provisoire),
            "plafond_conclusion": _require_text(
                plafond_conclusion, "plafond_conclusion"),
            "limites": list(limites),
            "controles": controles,
            "direction": direction,
            "conditions_usage": conditions_usage,
            "protocol_ref": protocol_ref,
            "raw_artifact": raw_artifact,
            "supersedes_validity_id": supersedes_validity_id,
            "signed_by": _validate_signature(
                signed_by, allowed_roles=("parfait", "codeparfait")),
            "source": source,
        }
        row = self.store.append(
            "instrument_validity", payload, instance_id=None,
            ref_id=payload["validity_id"])
        return {**payload, "row_id": row["row_id"],
                "hash": row["hash"]}

    def add_analysis_layer(self, *, subject_kind, subject_ref_id,
                           kind, statement, signed_by, uncertainty,
                           source_hashes=None,
                           situations=None) -> dict:
        """Couche d'analyse datée, reliée par hash, sans réécriture."""
        if kind not in ("relecture", "situation", "validite",
                        "correction_interpretation"):
            raise ValueError(f"type de couche inconnu : {kind!r}")
        _require_text(subject_ref_id, "subject_ref_id")
        normalized_situations = []
        for code in situations or []:
            if code not in SITUATIONS:
                raise ValueError(f"situation inconnue : {code!r}")
            normalized_situations.append(situation_entry(code))
        payload = {
            "schema_version": "analysis-layer-0.16.0",
            "layer_id": str(uuid.uuid4()),
            "subject": {"kind": subject_kind,
                        "ref_id": subject_ref_id},
            "kind": kind,
            "statement": _require_text(statement, "statement"),
            "situations": normalized_situations,
            "source_hashes": list(source_hashes or []),
            "signed_by": _validate_signature(
                signed_by,
                allowed_roles=("parfait", "codeparfait", "protocole")),
            "uncertainty": _require_text(uncertainty, "uncertainty"),
            "note": ("couche datée : l'original n'est ni modifié "
                     "ni réécrit ; la relecture s'y ajoute"),
        }
        assert_language_for_level(payload["statement"], 1,
                                  "statement")
        row = self.store.append(
            "analysis_layers", payload, instance_id=None,
            ref_id=subject_ref_id)
        return {**payload, "row_id": row["row_id"],
                "hash": row["hash"],
                "recorded_at": row["created_at"]}

    def layers(self, subject_ref_id) -> list[dict]:
        return [{**row["payload"], "row_id": row["row_id"],
                 "hash": row["hash"],
                 "recorded_at": row["created_at"]}
                for row in self.store.rows(
                    "analysis_layers", ref_id=subject_ref_id)]
