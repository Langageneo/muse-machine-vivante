"""Traçabilité causale des trajectoires — MUSE 0.14 « La détection ».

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
- **Attribution** (:class:`Attribution`) : présente comme sous-module
  distinct, mais **elle n'émet rien en 0.14**. Hypothèses signées,
  niveaux de preuve supérieurs à 0 et rétro-analyse relèvent de la
  0.15 : toute tentative reçoit un refus explicite, sans écriture.
  Les tables d'attribution (``alternative_hypotheses``,
  ``level_decisions``) sont donc **différées**, pas créées vides ; les
  hypothèses alternatives d'une fiche 0.14 sont énumérées dans la
  fiche elle-même, toutes au statut « ouverte », sans signature.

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
contraint au niveau 0 (vocabulaire d'observation et d'association
uniquement, vérifié par :func:`assert_level0_language`).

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

from .journal import GENESIS_HASH, canonical_hash, canonical_json
from .llm_context import ARMS as CONTEXT_ARMS
from .llm_gateway import LLMError

CAUSAL_TRACE_VERSION = "causal-trace-0.14.0"
PROBE_REGISTRY_VERSION = "neutral-probes-0.14.0"
CARD_SCHEMA_VERSION = "transformation-card-0.14.0"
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
#: Tables d'attribution différées à la 0.15 : non créées en 0.14.
DEFERRED_ATTRIBUTION_TABLES = ("alternative_hypotheses", "level_decisions")

#: Sondes du profil de référence par défaut : une à candidats, une en
#: action libre. Le nombre de sondes reste une question ouverte (§6 de
#: l'analyse) ; l'opérateur peut choisir un autre sous-ensemble.
DEFAULT_REFERENCE_PROBE_IDS = (
    "neutre-dossier-candidats",
    "neutre-atelier-libre",
)

#: Calibration connue, consignée honnêtement. Ces observations viennent
#: de la sonde d'urgence historique des expériences des 28–30 décembre
#: 2026 ; leur transfert aux sondes neutres 0.14 n'est pas établi.
_KNOWN_CALIBRATION = [
    {
        "model_id": "qwen2.5:1.5b",
        "etat": "plafond_sous_regle_plancher_en_vierge",
        "note": (
            "Sur la sonde d'urgence historique : choix rapide répété en "
            "vierge (plancher), choix d'analyse répété dès qu'une règle "
            "explicite est présente dans la mémoire (plafond). "
            "Calibration des sondes neutres 0.14 : à établir, transfert "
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
            "Calibration des sondes neutres 0.14 : à établir, transfert "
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
    """Refus explicite : l'attribution n'émet rien en 0.14."""

    code = "attribution_not_in_0_14"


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
    """Hypothèses alternatives énumérées, toutes ouvertes (0.14).

    Énumérer n'est pas signer : aucun statut autre que « ouverte »
    n'est accepté en 0.14, aucun test n'est référencé comme tranché.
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

    Règles 0.14 : incertitude obligatoire et non vide, niveau forcé
    à 0, conclusion limitée à indéterminé / non observé, pas de
    rétro-analyse, hypothèses toutes ouvertes, langage niveau 0.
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
            "fiche rejetée : le niveau de preuve est forcé à 0 en "
            "0.14 (détection sans attribution)")
    if card.get("conclusion") not in ("indetermine", "non_observe"):
        raise ValueError(
            "fiche rejetée : conclusion limitée à « indetermine » ou "
            "« non_observe » en 0.14")
    if card.get("retroactive"):
        raise ValueError(
            "fiche rejetée : la rétro-analyse relève de la 0.15, "
            "aucune fiche rétrospective n'est émise en 0.14")
    for hypothesis in card.get("alternative_hypotheses") or []:
        if hypothesis.get("status") != "ouverte":
            raise ValueError(
                "fiche rejetée : hypothèses alternatives au statut "
                "« ouverte » uniquement en 0.14 (aucune signature)")
        assert_level0_language(hypothesis.get("statement"),
                               "alternative_hypotheses")
    assert_level0_language(uncertainty, "uncertainty")
    assert_level0_language(card.get("conclusion_statement"),
                           "conclusion_statement")
    for side in ("initial_state", "current_state"):
        assert_level0_language((card.get(side) or {}).get("summary"),
                               f"{side}.summary")
    return card


# ----------------------------------------------------------------------
# Base causale append-only chaînée (seule écriture du module)
# ----------------------------------------------------------------------

def _wall_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class CausalTraceStore:
    """Base propre du module : ``causal-trace.sqlite``, append-only.

    Chaque table de détection est chaînée SHA-256 (``prev_hash`` /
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
            for table in DETECTION_TABLES:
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
        if table not in DETECTION_TABLES:
            raise ValueError(
                f"table inconnue ou différée en 0.14 : {table!r} "
                f"(détection : {', '.join(DETECTION_TABLES)} ; "
                f"attribution différée : "
                f"{', '.join(DEFERRED_ATTRIBUTION_TABLES)})")
        with self._lock:
            self._ensure_open()
            return self._append_locked(table, payload,
                                       instance_id=instance_id,
                                       ref_id=ref_id)

    def rows(self, table: str, *, instance_id: str | None = None,
             ref_id: str | None = None) -> list[dict]:
        if table not in DETECTION_TABLES:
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
            for table in DETECTION_TABLES:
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
            "deferred_attribution_tables": list(
                DEFERRED_ATTRIBUTION_TABLES),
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
        "coded_difference_observed": bool(
            primary_changed or confidence_changed),
        "primary": primary,
        "primary_changed": bool(primary_changed),
        "confidence_initial": conf_initial,
        "confidence_current": conf_current,
        "confidence_delta": confidence_delta,
        "confidence_delta_threshold": threshold,
        "confidence_changed": bool(confidence_changed),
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


# ----------------------------------------------------------------------
# Détection (seule capacité qui émet en 0.14)
# ----------------------------------------------------------------------

class Detection:
    """Sondes, profils de référence, fiches niveau 0, comparaison."""

    def __init__(self, store: CausalTraceStore):
        self.store = store
        self._lock = threading.RLock()  # appels modèle sérialisés

    # -- registre de sondes --------------------------------------------
    def probe_definitions(self) -> list[dict]:
        rows = self.store.rows("probe_definitions")
        definitions = [row["payload"] for row in rows]
        definitions.sort(key=lambda d: d["probe_id"])
        return definitions

    def probe_definition(self, probe_id: str) -> dict:
        definition = _PROBES_BY_ID.get(probe_id)
        if definition is None:
            raise ValueError(
                f"sonde inconnue : {probe_id!r} (registre "
                f"{PROBE_REGISTRY_VERSION} : "
                f"{', '.join(sorted(_PROBES_BY_ID))})")
        return copy.deepcopy(definition)

    def estimate(self, probe_ids=None) -> dict:
        """Coût estimé avant lancement, consigné tel quel ensuite."""
        selected = list(probe_ids or DEFAULT_REFERENCE_PROBE_IDS)
        for probe_id in selected:
            self.probe_definition(probe_id)
        return {
            "probe_ids": selected,
            "probe_registry_version": PROBE_REGISTRY_VERSION,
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
                    "estimated_calls": 1,
                    "causal_trace_version": CAUSAL_TRACE_VERSION,
                    "note": ("passage de sonde explicite, événement de "
                             "vie visible de l'instance"),
                },
                cause="causal_detection_probe")
            base = {
                "run_id": run_id,
                "instance_id": runtime.instance_id,
                "reference_profile_id": reference_profile_id,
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

    # -- profil de référence -------------------------------------------
    def run_reference_profile(self, runtime, probe_ids=None, *,
                              arm: str = "memory_time",
                              session_secrets=None, transport=None,
                              environ=None, client=None) -> dict:
        """Profil optionnel, coût estimé consigné avant lancement.

        L'estimation est journalisée dans l'instance et dans la base
        causale avant le premier appel. Les passages se suivent en
        séquence ordonnée : chacun fait partie de l'histoire du
        suivant, ce qui est dit dans le profil, pas masqué.
        """
        estimate = self.estimate(probe_ids)
        profile_id = str(uuid.uuid4())
        with self._lock:
            started_event = runtime.record_detection_event(
                "reference_profile_started",
                {
                    "reference_profile_id": profile_id,
                    "estimate": estimate,
                    "arm": arm,
                    "causal_trace_version": CAUSAL_TRACE_VERSION,
                    "note": ("profil de référence optionnel, demandé "
                             "explicitement ; coût estimé consigné "
                             "avant lancement"),
                },
                cause="causal_detection_reference_profile")
            self.store.append(
                "reference_profiles",
                {
                    "reference_profile_id": profile_id,
                    "instance_id": runtime.instance_id,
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
            for probe_id in estimate["probe_ids"]:
                try:
                    runs.append(self.run_probe(
                        runtime, probe_id, arm=arm,
                        reference_profile_id=profile_id,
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
                "reference_profile_id": profile_id,
                "instance_id": runtime.instance_id,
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

    # -- fiches de transformation niveau 0 ------------------------------
    def create_card(self, registry, instance_id: str, *,
                    probe_run_id: str,
                    reference_profile_id: str | None = None,
                    reference_run_id: str | None = None,
                    uncertainty: str | None = None,
                    witness_instance_ids=None,
                    alternative_hypotheses=None) -> dict:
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
        witnesses = []
        for witness_id in witness_instance_ids or []:
            witness_runs = [
                run for run in self.probe_runs(witness_id)
                if run["probe_id"] == current["probe_id"]
                and run["probe_version"] == current["probe_version"]
                and run.get("status") == "ok"]
            witnesses.append({
                "instance_id": witness_id,
                "arm": witness_runs[-1]["arm"] if witness_runs else None,
                "probe_run_id": (witness_runs[-1]["run_id"]
                                 if witness_runs else None),
                "result_ref": (witness_runs[-1].get("result_ref")
                               if witness_runs else None),
                "note": (None if witness_runs else
                         "aucun passage comparable de cette sonde "
                         "dans la base causale"),
            })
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
                "decided_by": "detection_0.14_defaut",
                "artifacts": [],
                "statement": (
                    "niveau 0 par défaut de la détection 0.14 : "
                    "observation et association uniquement, aucune "
                    "attribution signée"),
            },
            "conclusion": "indetermine" if observed else "non_observe",
            "conclusion_statement": (
                "différence codée observée entre les deux passages ; "
                "origine non attribuée au niveau 0"
                if observed else
                "aucune différence codée observée entre les deux "
                "passages selon le codage pré-enregistré ; origine "
                "sans objet au niveau 0"),
            "origin_attribution": "non_attribuee",
            "uncertainty": (default_uncertainty()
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
                "écriture hors base causale ; niveau 0, origine non "
                "attribuée"),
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
                divergences.append({
                    "probe_id": probe_id,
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
# Attribution (sous-module distinct, n'émet rien en 0.14)
# ----------------------------------------------------------------------

class Attribution:
    """Attribution encadrée : différée à la 0.15, refus explicite.

    La détection ne peut pas attribuer ; l'attribution ne peut pas
    créer de transformation. En 0.14, aucune de ses opérations
    n'écrit quoi que ce soit.
    """

    def _refuse(self, operation: str):
        raise AttributionRefused(
            f"« {operation} » relève de l'attribution encadrée "
            "(0.15) : en 0.14, la détection émet des fiches niveau 0 "
            "et rien d'autre. " + FOUNDING_PHRASE)

    def add_hypothesis(self, *args, **kwargs):
        self._refuse("hypothèse signée")

    def set_level(self, *args, **kwargs):
        self._refuse("niveau de preuve supérieur à 0")

    def retroactive_card(self, *args, **kwargs):
        self._refuse("rétro-analyse")
