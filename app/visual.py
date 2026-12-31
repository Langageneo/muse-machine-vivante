"""Plateforme visuelle MUSE 0.20 — agrégation LECTURE SEULE.

Inspiration mempool.space : blocs d'instances (hauteur = événements
journalisés, tête de chaîne), flux d'événements, moteurs et activité
réelle, intégrité. Aucune instance n'est ouverte via un runtime,
aucun appel modèle n'est déclenché par l'affichage, rien n'est écrit :
scan SQLite ``mode=ro`` des journaux chaînés, comme
``/api/organes/overview``.

Deux natures de données, jamais confondues :
- ``computed`` : compté en direct dans les journaux/registre ;
- ``declared`` : résultats scientifiques transcrits des rapports
  datés du 30 décembre 2026, avec source et limites. L'affichage ne
  recalcule pas la science et ne la survend pas.
"""
from __future__ import annotations

import json
import sqlite3
import time
from collections import Counter
from pathlib import Path

VISUAL_VERSION = "plateforme-visuelle-0.20.0"

# Cohortes par préfixe de nom d'instance (registre réel). L'ordre
# compte : premier préfixe qui correspond.
_COHORTS = [
    ("CAL-", "Calibration E1–E4"),
    ("SEPARATION-", "Séparation H1/H2/H3"),
    ("PHASE-E-", "Phase E — trois issues"),
    ("Fait subi", "Fait subi 1"),
    ("Fait-règle", "Fait, règle et temps 1"),
    ("Gradient temps fin", "Gradient fin du temps"),
    ("Gradient", "Gradient d'urgence"),
    ("Décomposition", "Décomposition du traitement"),
    ("Second modèle", "Second modèle (Llama)"),
    ("Snapshot", "Snapshot de soi"),
    ("Jumelle", "Jumelles / conflit"),
    ("Temps réel", "Temps réel A/B"),
    ("Compagne", "Compagne temps réel"),
    ("Instance organes", "Organes 0.17 (démo)"),
    ("Détection", "Détection 0.14 (démo)"),
    ("Première IA", "Première IA réelle"),
    ("DÉMO", "Instance d'accueil (démo)"),
]

# Type d'événement journalisé -> moteur/module qui l'a produit.
_ENGINE_OF_EVENT = {
    "genesis": "Registry / Runtime",
    "clone": "Registry / Runtime",
    "interaction": "Runtime",
    "time_advanced": "CHRONOS / horloge",
    "absence": "CHRONOS / horloge",
    "resumed": "CHRONOS / horloge",
    "deadline": "CHRONOS / échéances",
    "self_snapshot": "SELF-SNAPSHOT",
    "memory_recorded": "Cognition / mémoire",
    "self_memory_recorded": "MNEMOS (auto-écrite)",
    "self_memory_refused": "MNEMOS (auto-écrite)",
    "mnemos_memory_forgotten": "MNEMOS",
    "mnemos_consolidation": "MNEMOS",
    "mnemos_consolidation_refused": "MNEMOS",
    "decision": "Cognition / décision",
    "free_action": "Autonomie (action libre)",
    "correction": "Correction opérateur",
    "llm_call": "Porte des IA (LLM)",
    "llm_error": "Porte des IA (LLM)",
    "work_created": "Autonomie (travaux)",
    "work_delivered": "Autonomie (travaux)",
    "work_reviewed": "Autonomie (travaux)",
    "consequence": "Conséquences réelles",
    "self_model_stated": "SELF-MODEL énoncé",
    "relation_message_sent": "RELATION",
    "relation_message_received": "RELATION",
    "probe_run": "Causal Trace (sondes)",
    "reference_profile": "Causal Trace (profils)",
    "snapshot": "Snapshot / clone",
    "modulation_changed": "Modulation temporelle",
    "tick": "Runtime (tick)",
    "absence_detected": "CHRONOS / horloge",
    "resumed_after_absence": "CHRONOS / horloge",
    "deadline_registered": "CHRONOS / échéances",
    "probe_run_completed": "Causal Trace (sondes)",
    "probe_run_started": "Causal Trace (sondes)",
    "reference_profile_completed": "Causal Trace (profils)",
    "reference_profile_started": "Causal Trace (profils)",
    "self_memory_declined": "MNEMOS (auto-écrite)",
    "work_accepted": "Autonomie (travaux)",
    "work_consequence": "Conséquences réelles",
    "snapshot_created": "Snapshot / clone",
    "divergence_detected": "Causal Trace (détection)",
    "pause": "Cycle de vie",
    "resume": "Cycle de vie",
}

# Résultats scientifiques déclarés : transcription fidèle des rapports
# du 30 décembre 2026, limites incluses. Nature "declared".
RESULTS = {
    "nature": "declared",
    "source": ("rapports datés du 30 décembre 2026 (séparation "
               "H1/H2/H3, Phase E, calibration E1–E4, audit général, "
               "expertise d'intégrité, réparations 0.19)"),
    "trois_niveaux": [
        {"niveau": 1, "nom": "Continuité architecturale",
         "statut": "vérifiée",
         "detail": "identités, historiques, filiations ; audit "
                   "152 verified / 55 référentielles / 2 incomplètes "
                   "/ 0 invalid (30 déc. au soir)"},
        {"niveau": 2, "nom": "Continuité fonctionnelle",
         "statut": "signal faible et instable",
         "detail": "règle énoncée et parcours accepté déplacent "
                   "parfois la première action ; fait sans amorçage "
                   "et subi répété ne la déplacent pas"},
        {"niveau": 3, "nom": "Transformation démontrée",
         "statut": "non atteinte",
         "detail": "aucune expérience contrôlée n'établit encore "
                   "persistance et causes"},
    ],
    "separation_h1h2h3": {
        "titre": "Séparation H1/H2/H3 — sans amorçage lexical, "
                 "l'écart Phase E disparaît",
        "observation": "vérification d'abord : témoin 0/3, fait 0/3 "
                       "partout (immédiat, différé mémoire, contexte "
                       "retiré, même instance et cohorte distincte), "
                       "règle contrôle + 1/3 mécanique (2/3 relecture, "
                       "deux codages conservés), subi répété 0/3, "
                       "subi_témoin 2/3 contraire à l'attendu, conservé",
        "interpretation": "H3 amorçage lexical plausible pour Phase E ; "
                          "H2 sans objet faute d'écart ; H1 ni "
                          "démontrée ni réfutée",
        "incertitude": "fait cross-domaine peut-être trop faible, sonde "
                       "au plafond de rédaction, modèle 1.5B, n=3",
        "etat_cloture": "3. Non résolu",
        "barres": [
            {"label": "Témoin", "valeur": 0, "total": 3},
            {"label": "Fait sans règle", "valeur": 0, "total": 3},
            {"label": "Fait, contexte retiré", "valeur": 0, "total": 3},
            {"label": "Règle (contrôle +)", "valeur": 1, "total": 3},
            {"label": "Subi répété", "valeur": 0, "total": 3},
            {"label": "Subi témoin (contraire)", "valeur": 2, "total": 3},
        ],
    },
    "phase_e": {
        "titre": "Phase E — trois issues (avec amorçage « sans relire »)",
        "observation": "témoin rédaction immédiate 6/6, fait sans règle "
                       "vérification 6/6, règle 6/6, immédiat et différé",
        "interpretation": "instrument discriminant sur cette sonde ; "
                          "transformation durable non démontrée",
        "incertitude": "amorçage lexical, mémoire présentée aux deux "
                       "temps, cohortes distinctes par temps, n=3",
        "etat_cloture": "signal candidat, revalidé ensuite sans "
                        "amorçage : écart disparu (voir séparation)",
        "barres": [
            {"label": "Témoin", "valeur": 0, "total": 6},
            {"label": "Fait sans règle", "valeur": 6, "total": 6},
            {"label": "Règle (contrôle +)", "valeur": 6, "total": 6},
        ],
    },
    "calibration": {
        "titre": "Calibration E1–E4 — 110/120 appels, aucune sonde validée",
        "observation": "dossier : ligne de base 10/10 examiner, saturée "
                       "au plafond prudence, rapidité forte bascule 5/5 ; "
                       "atelier : identifiant recopié 5/5 ; effet des "
                       "sondes : reprise 20/20 présenté contre 0/40 sans, "
                       "retiré 0/5",
        "interpretation": "effet de lecture du contexte, pas d'effet "
                          "persistant ; confiance 1,0 aux deux choix "
                          "opposés, non calibrée, hors critère",
        "incertitude": "ordre inversé E4-d non mesuré (décision "
                       "directeur), réplications conditionnelles",
        "etat_cloture": "2 verdicts bornés provisoires, 0 validé",
        "barres": [
            {"label": "Appels calibration", "valeur": 110, "total": 120},
            {"label": "Sondes validées", "valeur": 0, "total": 2},
            {"label": "Sondes bornées", "valeur": 2, "total": 2},
        ],
    },
    "integrite": {
        "titre": "Audit + expertise — 55 filiations référentielles",
        "observation": "segments internes valides 167/167, fichier non "
                       "valide comme chaîne unique pour 55 clones "
                       "(révision 1 dupliquée), liaison parent "
                       "référentielle cohérente 55/55",
        "interpretation": "filiation techniquement reconstruible ≠ "
                          "provenance historiquement authentifiée",
        "incertitude": "pas d'ancre externe indépendante ; statut "
                       "integrity_unverified conservé, expériences sur "
                       "ces chaînes suspendues",
        "etat_cloture": "qualifié sans réécriture ; clones 0.18+ en "
                        "chaîne unique",
    },
    "reparations_019": {
        "titre": "Réparations 0.19 — trois états de clôture",
        "observation": "Ed25519 RFC 8032 interopérable OpenSSL, "
                       "CHRONOS profils persistés, extraction "
                       "runtime/causal_trace, orpheline qualifiée, "
                       "319 tests verts en calme",
        "interpretation": "infrastructure plus vérifiable ; SHA-256 "
                          "seul ne prouve pas l'authenticité",
        "incertitude": "clé Ed25519 du laboratoire à créer par "
                       "Parfait ; transmission RELATION distincte non "
                       "résolue",
        "etat_cloture": "réparé/validé, limite prouvée et non résolu "
                        "distingués chantier par chantier",
        "barres": [
            {"label": "Tests verts", "valeur": 319, "total": 319},
        ],
    },
}

_CACHE: dict = {"at": 0.0, "key": None, "value": None}
_CACHE_TTL = 10.0


def _cohort(name: str) -> str:
    for prefix, label in _COHORTS:
        if name.startswith(prefix):
            return label
    return "Autres instances"


def visual_overview(registry, data_dir: Path) -> dict:
    """Vue plateforme : blocs, flux, moteurs, cohortes. Lecture seule.

    Cache de 10 s : le polling d'affichage ne sature pas le
    laboratoire et ne déclenche jamais d'appel modèle.
    """
    key = (str(data_dir),)
    now = time.monotonic()
    if _CACHE["key"] == key and now - _CACHE["at"] < _CACHE_TTL \
            and _CACHE["value"] is not None:
        return _CACHE["value"]

    instances = registry.list_instances(include_demo=True)
    cohorts: Counter = Counter()
    states: Counter = Counter()
    models: Counter = Counter()
    clocks: Counter = Counter()
    event_types: Counter = Counter()
    engines: Counter = Counter()
    blocks = []
    flux = []
    total_events = 0
    for inst in instances:
        iid = inst["instance_id"]
        name = inst.get("name") or iid
        cohorts[_cohort(name)] += 1
        states[inst.get("life_state") or "inconnu"] += 1
        models[inst.get("model_id") or "aucun modèle"] += 1
        clock = inst.get("clock") or {}
        if isinstance(clock, str):
            try:
                clock = json.loads(clock)
            except ValueError:
                clock = {}
        clocks[(clock or {}).get("mode") or "inconnu"] += 1
        journal = Path(data_dir) / "instances" / iid / "experiment.sqlite"
        height = 0
        head = None
        last_type = None
        if journal.exists():
            db = sqlite3.connect(f"file:{journal}?mode=ro", uri=True)
            try:
                for etype, n in db.execute(
                        "SELECT type, COUNT(*) FROM journal_events "
                        "WHERE instance_id=? GROUP BY type", (iid,)):
                    event_types[etype] += int(n)
                    engines[_ENGINE_OF_EVENT.get(
                        etype, "Autre / non cartographié")] += int(n)
                    height += int(n)
                row = db.execute(
                    "SELECT type, occurred_at, recorded_at, hash, "
                    "revision FROM journal_events WHERE instance_id=? "
                    "ORDER BY revision DESC LIMIT 1", (iid,)).fetchone()
                if row:
                    last_type, occurred, recorded, head, revision = row
                    flux.append({
                        "instance_id": iid, "name": name,
                        "cohort": _cohort(name), "type": last_type,
                        "occurred_at": occurred,
                        "recorded_at": recorded,
                        "revision": revision,
                        "hash": (head or "")[:12],
                        "engine": _ENGINE_OF_EVENT.get(
                            last_type, "Autre / non cartographié"),
                    })
            finally:
                db.close()
        total_events += height
        blocks.append({
            "instance_id": iid, "name": name,
            "cohort": _cohort(name),
            "life_state": inst.get("life_state"),
            "model_id": inst.get("model_id") or None,
            "clock_mode": (clock or {}).get("mode"),
            "kind": inst.get("instance_kind") or "material",
            "parent_instance_id": inst.get("parent_instance_id"),
            "height": height,
            "head_hash": (head or "")[:12] or None,
            "last_event_type": last_type,
        })
    blocks.sort(key=lambda b: (-b["height"], b["name"]))
    # Flux : derniers événements par instance, triés par recorded_at
    # (horloge de l'instance, virtuelle incluse — étiqueté comme tel).
    flux.sort(key=lambda f: f["recorded_at"] or "", reverse=True)
    value = {
        "version": VISUAL_VERSION,
        "nature": "computed",
        "lecture_seule": True,
        "note": ("compté en direct dans le registre et les journaux "
                 "chaînés (mode=ro) ; l'affichage ne déclenche aucun "
                 "appel modèle et n'écrit rien ; recorded_at est "
                 "l'horloge de l'instance, virtuelle incluse"),
        "totals": {
            "instances": len(instances),
            "events": total_events,
            "cohorts": len(cohorts),
            "event_types": len(event_types),
        },
        "cohorts": [{"label": k, "count": v} for k, v in
                    cohorts.most_common()],
        "states": [{"label": k, "count": v} for k, v in
                   states.most_common()],
        "models": [{"label": k, "count": v} for k, v in
                   models.most_common()],
        "clocks": [{"label": k, "count": v} for k, v in
                   clocks.most_common()],
        "engines": [{"label": k, "events": v} for k, v in
                    engines.most_common()],
        "event_types": [{"label": k, "count": v} for k, v in
                        event_types.most_common()],
        "blocks": blocks[:60],
        "blocks_total": len(blocks),
        "flux": flux[:40],
        "results": RESULTS,
    }
    _CACHE.update(at=now, key=key, value=value)
    return value
