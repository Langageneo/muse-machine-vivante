"""Plateforme visuelle MUSE 0.23 — agrégation LECTURE SEULE.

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

import hashlib
import json
import sqlite3
import statistics
import threading
import time
from datetime import datetime, timezone
from collections import Counter
from pathlib import Path

VISUAL_VERSION = "plateforme-visuelle-0.25.1"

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


# ---------------------------------------------------------------------------
# 0.21 — plateforme MUSE identité Nuit lagune.
#
# Un seul snapshot lecture seule alimente toutes les pages : blocs (toutes
# les instances), événements, moteurs, cohortes, séries, anomalies,
# recherche. Le snapshot est invalidé par empreinte de fichiers (stat des
# journaux + WAL + registre) : le flux SSE ne rescanne que si quelque
# chose a réellement changé sur disque, et n'émet que le diff.
# ---------------------------------------------------------------------------

# Catalogue des moteurs réels du code. « usage » est déclaré (rapports
# datés) ; l'activité est comptée dans les journaux quand le moteur y
# journalise, sinon étiquetée non mesurée ici — jamais inventée.
ENGINE_CATALOG = [
    {"name": "CHRONOS / horloge", "module": "engines/chronos + experiment/clock.py",
     "role": "horloges réelle/virtuelle, absences, reprises, profils de trajectoire v0.4",
     "usage": "réel et causal depuis 0.12 ; profils v0.4 persistés depuis 0.19, historique antérieur vide non rétro-rempli ; bonus calculé, appliqué à aucune décision"},
    {"name": "CHRONOS / échéances", "module": "engines/temporal (TDI)",
     "role": "échéances et pression temporelle",
     "usage": "réel ; échéance seule sans effet comportemental observé (décomposition 1)"},
    {"name": "Porte des IA (LLM)", "module": "experiment/llm_gateway.py",
     "role": "appels modèle réel journalisés (prompt, contexte, latence, usage)",
     "usage": "réel ; aucun mock, refus explicite sans modèle"},
    {"name": "Cognition / mémoire", "module": "engines/cognition",
     "role": "mémoires opérateur, saillance décroissante avec l'âge",
     "usage": "réel ; contenu explicite = effet de consigne démontré niveau 2"},
    {"name": "MNEMOS (auto-écrite)", "module": "experiment/mnemos.py",
     "role": "mémoire que l'instance écrit elle-même, ou refuse",
     "usage": "mécanisme réel ; refus 8/9 au fait subi 1, usage hors démo quasi nul"},
    {"name": "MNEMOS", "module": "experiment/mnemos.py",
     "role": "oubli et consolidation explicites journalisés, disponibilité à T",
     "usage": "mécanisme réel ; 0 oubli / 0 consolidation dans les journaux vivants au 30 déc., démo 0.19/0.20 seulement"},
    {"name": "RELATION", "module": "experiment/relation.py",
     "role": "messages entre instances, journalisés des deux côtés, émettrice attribuée",
     "usage": "mécanisme réel ; transmission distincte non résolue (recopie/ambigu), réplication nécessaire"},
    {"name": "SELF-MODEL énoncé", "module": "experiment/self_model.py",
     "role": "l'instance énonce ce qu'elle croit être ; jamais corrigé par la machine",
     "usage": "réel mais rare : énoncés en démo organes uniquement au 30 déc."},
    {"name": "SELF-SNAPSHOT", "module": "experiment/self_snapshot.py",
     "role": "portrait temporel de soi daté/hashé présenté à l'instance, delta vs précédent",
     "usage": "réel ; aucun effet comportemental observé sur sonde plafond (snapshot 1)"},
    {"name": "Causal Trace (sondes)", "module": "experiment/causal_trace.py",
     "role": "sondes neutres, profils de référence, fiches de transformation niveau 0",
     "usage": "réel ; aucune sonde validée, 2 verdicts bornés provisoires"},
    {"name": "Causal Trace (profils)", "module": "experiment/causal_trace.py",
     "role": "profils comportementaux de référence, clone isolé vs instance réelle",
     "usage": "réel ; les sondes contaminent, effet de lecture mesuré, pas d'effet persistant"},
    {"name": "Causal Trace (détection)", "module": "experiment/causal_trace.py",
     "role": "détection et attribution encadrée niveaux 0–3 signés, « je ne sais pas »",
     "usage": "réel ; 1 niveau 2 accordé (consigne), refus journalisés"},
    {"name": "Autonomie (action libre)", "module": "experiment/autonomy.py",
     "role": "actions proposées par l'instance sans candidats imposés",
     "usage": "réel depuis 0.13 ; sondes neutres en action libre"},
    {"name": "Autonomie (travaux)", "module": "experiment/autonomy.py",
     "role": "travaux à livrer, revues, conséquences réelles dans la machine",
     "usage": "réel ; fait subi unique et répété sans effet observé"},
    {"name": "Conséquences réelles", "module": "experiment/autonomy.py",
     "role": "temps perdu mesuré sur l'horloge, travail à refaire, sans règle énoncée",
     "usage": "réel ; 86 400 s perdues par cycle subi"},
    {"name": "Cognition / décision", "module": "engines/cognition",
     "role": "décisions candidates journalisées (mode encadré historique)",
     "usage": "réel ; choix encadré, pas autonomie"},
    {"name": "Correction opérateur", "module": "integration/runtime.py",
     "role": "corrections humaines journalisées comme événements de vie",
     "usage": "réel ; transmet une leçon explicite, confondue avec consigne"},
    {"name": "Registry / Runtime", "module": "experiment/registry.py + integration/runtime.py",
     "role": "identités UUID, genèse, clones, cycle de vie",
     "usage": "réel ; 55 clones historiques à filiation référentielle"},
    {"name": "Runtime", "module": "integration/runtime.py",
     "role": "interactions et orchestration des moteurs",
     "usage": "réel"},
    {"name": "Runtime (tick)", "module": "integration/runtime.py",
     "role": "battements, comptes MNEMOS au tick",
     "usage": "réel ; tick Compagne quotidien sans appel modèle"},
    {"name": "Snapshot / clone", "module": "experiment/registry.py",
     "role": "copies hashées, clones isolés, restauration",
     "usage": "réel ; indépendance d'écriture ≠ indépendance expérimentale"},
    {"name": "Modulation temporelle", "module": "experiment/modulation.py",
     "role": "pression, saillance, temporal_fit effectif journalisés",
     "usage": "mécanisme réel ; ablation sans effet comportemental observé"},
    {"name": "Cycle de vie", "module": "transversal/lifecycle.py",
     "role": "états opérationnel / expérimental / conservation séparés",
     "usage": "réel depuis 0.18 ; transitions append-only"},
    {"name": "Identité (Identity Evolution)", "module": "engines/identity",
     "role": "chaîne d'identité propre à l'instance",
     "usage": "alimentée ; vérifiée par l'audit transversal, pas comptée dans journal_events"},
    {"name": "Provenance", "module": "provenance/",
     "role": "chaîne de provenance des artefacts et événements",
     "usage": "alimentée ; vérifiée par l'audit transversal, pas comptée dans journal_events"},
    {"name": "Transversal (audit, policy, evidence)", "module": "transversal/",
     "role": "identity graph, audit indépendant, policy refus par défaut, dossiers de preuves signables Ed25519",
     "usage": "réel depuis 0.18/0.19 ; observe et vérifie sans réécrire ; clé Ed25519 du laboratoire à créer par Parfait"},
]

_SNAP_LOCK = threading.Lock()
_SNAP: dict = {"fingerprint": None, "value": None, "at": 0.0}


def _cohort(name: str) -> str:
    for prefix, label in _COHORTS:
        if name.startswith(prefix):
            return label
    return "Autres instances"


def _engine_of(etype: str) -> str:
    return _ENGINE_OF_EVENT.get(etype, "Autre / non cartographié")


def _parse_iso(value):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _fingerprint(data_dir: Path) -> str:
    """Empreinte bon marché : stat des bases qui alimentent la plateforme.

    Aucune lecture de contenu : si rien n'a changé sur disque, le
    snapshot en cache reste vrai et le flux SSE n'émet rien.
    """
    parts = []
    candidates = [data_dir / "registry.sqlite",
                  data_dir / "registry.sqlite-wal",
                  data_dir / "causal-trace.sqlite",
                  data_dir / "causal-trace.sqlite-wal",
                  data_dir / "transversal.sqlite",
                  data_dir / "transversal.sqlite-wal"]
    inst_root = data_dir / "instances"
    if inst_root.is_dir():
        for child in sorted(inst_root.iterdir()):
            candidates.append(child / "experiment.sqlite")
            candidates.append(child / "experiment.sqlite-wal")
    for path in candidates:
        try:
            st = path.stat()
            parts.append(f"{path.name}:{st.st_size}:{st.st_mtime_ns}")
        except OSError:
            parts.append(f"{path.name}:-")
    return hashlib.sha256("|".join(parts).encode()).hexdigest()


def _segment_status(rows: list[dict], own_id: str) -> dict:
    """Intégrité du journal seul, mêmes règles que l'audit transversal.

    verified = chaîne unique valide ; referentially_consistent =
    segments valides, liaison parent référentielle (les 55 clones
    historiques, integrity_unverified) ; incomplete = aucune base ;
    invalid = segment cassé ; ambiguous = liaison non cohérente.
    L'audit complet (identity + provenance) reste l'onglet Transversal.
    """
    from experiment.journal import GENESIS_HASH, EventJournal
    if not rows:
        return {"status": "incomplete", "integrity_unverified": False,
                "segments": 0, "global_single_chain": False}
    segments: dict[str, list[dict]] = {}
    for row in rows:
        segments.setdefault(row["instance_id"], []).append(row)

    def segment_valid(events):
        first = events[0]
        if first["revision"] == 1:
            prev = GENESIS_HASH
        elif first["type"] in ("clone", "restored_from_snapshot") and \
                first["payload"].get("parent_journal_head") == \
                first["prev_hash"]:
            prev = first["prev_hash"]
        else:
            return False
        expected = first["revision"]
        for event in events:
            if event["revision"] != expected or \
                    event["prev_hash"] != prev or \
                    EventJournal._event_hash(event) != event["hash"]:
                return False
            prev = event["hash"]
            expected += 1
        return True

    segments_valid = all(segment_valid(ev) for ev in segments.values())
    prev = GENESIS_HASH
    global_valid = True
    for expected, event in enumerate(rows, start=1):
        if event["revision"] != expected or event["prev_hash"] != prev:
            global_valid = False
            break
        prev = event["hash"]
    own = segments.get(own_id, [])
    link_kind, link_consistent = "none", None
    if own and own[0]["type"] in ("clone", "restored_from_snapshot"):
        payload = own[0]["payload"]
        parent_head = payload.get("parent_journal_head")
        parent_segment = segments.get(payload.get("parent_instance_id"), [])
        copied_head = parent_segment[-1]["hash"] if parent_segment else None
        by_prev = own[0]["prev_hash"] == parent_head and \
            parent_head != GENESIS_HASH
        link_kind = "prev_hash" if by_prev else "referential"
        link_consistent = bool(parent_head) and parent_head == copied_head
    if not segments_valid:
        status = "invalid"
    elif global_valid and link_kind in ("none", "prev_hash"):
        status = "verified"
    elif link_consistent:
        status = "referentially_consistent"
    else:
        status = "ambiguous"
    return {"status": status,
            "integrity_unverified": status == "referentially_consistent",
            "segments": len(segments),
            "global_single_chain": global_valid,
            "link_kind": link_kind}


def _summarize(value, depth=0):
    """Résumé de payload : structure conservée, textes longs tronqués."""
    if isinstance(value, str):
        return value if len(value) <= 240 else value[:240] + "…[tronqué]"
    if isinstance(value, dict):
        if depth >= 3:
            return {"…": f"{len(value)} clés"}
        return {k: _summarize(v, depth + 1)
                for k, v in list(value.items())[:30]}
    if isinstance(value, list):
        return [_summarize(v, depth + 1) for v in value[:10]] + \
            (["…"] if len(value) > 10 else [])
    return value


def _scan_instance(data_dir: Path, inst: dict) -> tuple[dict, list[dict]]:
    iid = inst["instance_id"]
    name = inst.get("name") or iid
    clock = inst.get("clock") or {}
    if isinstance(clock, str):
        try:
            clock = json.loads(clock)
        except ValueError:
            clock = {}
    journal = Path(data_dir) / "instances" / iid / "experiment.sqlite"
    rows: list[dict] = []
    if journal.exists() and journal.stat().st_size > 0:
        db = sqlite3.connect(f"file:{journal}?mode=ro", uri=True, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            for r in db.execute(
                    "SELECT * FROM journal_events ORDER BY revision, rowid"):
                try:
                    payload = json.loads(r["payload_json"])
                except (ValueError, TypeError):
                    payload = {}
                rows.append({
                    "event_id": r["event_id"],
                    "instance_id": r["instance_id"],
                    "revision": r["revision"],
                    "schema_version": r["schema_version"],
                    "type": r["type"],
                    "occurred_at": r["occurred_at"],
                    "recorded_at": r["recorded_at"],
                    "parent_id": r["parent_id"],
                    "cause": r["cause"],
                    "correlation_id": (r["correlation_id"] if "correlation_id" in r.keys() else None),
                    "causation_id": (r["causation_id"] if "causation_id" in r.keys() else None),
                    "payload": payload if isinstance(payload, dict) else {},
                    "prev_hash": r["prev_hash"],
                    "hash": r["hash"],
                })
        except sqlite3.Error:
            rows = []
        finally:
            db.close()
    own = [r for r in rows if r["instance_id"] == iid]
    integrity = _segment_status(rows, iid)
    created = _parse_iso(inst.get("virtual_created_at")
                         or inst.get("created_at"))
    clock_now = _parse_iso((clock or {}).get("now_iso"))
    age = None
    if created and clock_now:
        age = max(0.0, (clock_now - created).total_seconds())
    events = []
    for r in own:
        events.append({
            "instance_id": iid, "name": name, "cohort": _cohort(name),
            "event_id": r["event_id"], "revision": r["revision"],
            "type": r["type"], "engine": _engine_of(r["type"]),
            "occurred_at": r["occurred_at"],
            "recorded_at": r["recorded_at"],
            "hash": r["hash"], "prev_hash": r["prev_hash"],
            "cause": r["cause"],
            "correlation_id": r.get("correlation_id"),
            "causation_id": r.get("causation_id"),
        })
    block = {
        "instance_id": iid, "name": name, "cohort": _cohort(name),
        "life_state": inst.get("life_state"),
        "operational_state": inst.get("operational_state"),
        "experimental_state": inst.get("experimental_state"),
        "conservation_state": inst.get("conservation_state"),
        "model_id": inst.get("model_id") or None,
        "provider": inst.get("provider") or None,
        "clock_mode": (clock or {}).get("mode"),
        "clock_now": (clock or {}).get("now_iso"),
        "kind": inst.get("instance_kind") or "material",
        "demo": bool(inst.get("demo")),
        "parent_instance_id": inst.get("parent_instance_id"),
        "created_at": inst.get("created_at"),
        "virtual_created_at": inst.get("virtual_created_at"),
        "registered_at_real": inst.get("registered_at_real"),
        "updated_at": inst.get("updated_at"),
        "age_seconds_instance_clock": age,
        "height": len(own),
        "total_rows": len(rows),
        "head_hash": own[-1]["hash"] if own else None,
        "head_hash_short": (own[-1]["hash"][:12] if own else None),
        "last_event_type": own[-1]["type"] if own else None,
        "last_recorded_at": own[-1]["recorded_at"] if own else None,
        "integrity": integrity["status"],
        "integrity_unverified": integrity["integrity_unverified"],
        "segments": integrity["segments"],
        "global_single_chain": integrity["global_single_chain"],
        "event_types": dict(Counter(r["type"] for r in own)),
    }
    # Détail événement : payload résumé gardé dans le snapshot interne.
    for event, raw in zip(events, own):
        event["_payload"] = raw["payload"]
        event["_schema_version"] = raw["schema_version"]
        event["_parent_id"] = raw["parent_id"]
    return block, events


def _causal_counts(data_dir: Path) -> dict:
    """Comptes Causal Trace lus en mode=ro, sans ouvrir de store."""
    path = Path(data_dir) / "causal-trace.sqlite"
    out = {"nature": "computed", "disponible": False}
    if not path.exists():
        return out
    try:
        db = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=10)
        try:
            tables = {r[0] for r in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
            def count(table):
                if table not in tables:
                    return None
                return db.execute(
                    f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            out.update({
                "disponible": True,
                "cartes": count("transformation_cards"),
                "profils": count("reference_profiles"),
                "sondes_executees": count("probe_runs"),
                "definitions_sondes": count("probe_definitions"),
                "hypotheses_signees": count("alternative_hypotheses"),
                "validations": count("validations"),
                "agregats": count("aggregates"),
            })
            def payloads(table):
                if table not in tables:
                    return []
                out_rows = []
                for (raw,) in db.execute(
                        f"SELECT payload_json FROM {table}"):
                    try:
                        out_rows.append(json.loads(raw))
                    except (ValueError, TypeError):
                        pass
                return out_rows
            decisions = payloads("level_decisions")
            out["decisions_niveau"] = dict(Counter(
                d.get("outcome") or "inconnu" for d in decisions))
            cards = payloads("transformation_cards")
            out["conclusions"] = dict(Counter(
                c.get("conclusion") or "inconnue" for c in cards))
            validity = payloads("instrument_validity")
            out["validite_par_statut"] = dict(Counter(
                v.get("status") or "inconnu" for v in validity))
            out["validite_entrees"] = len(validity)
            out["validite_provisoires"] = sum(
                1 for v in validity if v.get("provisoire"))
        finally:
            db.close()
    except sqlite3.Error:
        return {"nature": "computed", "disponible": False}
    return out


def snapshot(registry, data_dir: Path, *, force: bool = False) -> dict:
    """Snapshot complet lecture seule, invalidé par empreinte disque."""
    data_dir = Path(data_dir)
    fingerprint = _fingerprint(data_dir)
    with _SNAP_LOCK:
        if not force and _SNAP["value"] is not None and \
                _SNAP["fingerprint"] == fingerprint:
            return _SNAP["value"]
    instances = registry.list_instances(include_demo=True)
    blocks, all_events = [], []
    for inst in instances:
        block, events = _scan_instance(data_dir, inst)
        blocks.append(block)
        all_events.extend(events)
    blocks.sort(key=lambda b: (-b["height"], b["name"]))
    # Flux trié par horloge d'instance (virtuelle incluse, étiquetée).
    all_events.sort(key=lambda e: (e["recorded_at"] or "",
                                   e["revision"]), reverse=True)
    cohorts: Counter = Counter(b["cohort"] for b in blocks)
    states: Counter = Counter(b["life_state"] or "inconnu" for b in blocks)
    models: Counter = Counter(b["model_id"] or "aucun modèle"
                              for b in blocks)
    clocks: Counter = Counter(b["clock_mode"] or "inconnu" for b in blocks)
    integrity: Counter = Counter(b["integrity"] for b in blocks)
    event_types: Counter = Counter(e["type"] for e in all_events)
    engines: Counter = Counter(e["engine"] for e in all_events)
    latencies = []
    latency_by_model: dict[str, list] = {}
    for e in all_events:
        if e["type"] == "llm_call":
            value = e["_payload"].get("latency_seconds")
            if isinstance(value, (int, float)):
                latencies.append(float(value))
                model = e["_payload"].get("model_id") or "inconnu"
                latency_by_model.setdefault(model, []).append(float(value))

    def latency_stats(values):
        if not values:
            return None
        ordered = sorted(values)
        return {
            "n": len(values),
            "moyenne_s": round(statistics.fmean(values), 2),
            "mediane_s": round(statistics.median(values), 2),
            "p95_s": round(ordered[min(len(ordered) - 1,
                                        int(0.95 * len(ordered)))], 2),
            "max_s": round(max(values), 2),
        }

    value = {
        "version": VISUAL_VERSION,
        "nature": "computed",
        "lecture_seule": True,
        "generated_at_real": datetime.now(timezone.utc).isoformat(),
        "fingerprint": fingerprint,
        "note": ("compté en direct dans le registre et les journaux "
                 "chaînés (SQLite mode=ro) ; l'affichage ne déclenche "
                 "aucun appel modèle et n'écrit rien ; recorded_at "
                 "est l'horloge de l'instance, virtuelle incluse ; "
                 "l'intégrité affichée est celle du journal, l'audit "
                 "complet identity+provenance est dans Transversal"),
        "totals": {
            "instances": len(blocks),
            "material": sum(1 for b in blocks
                            if b["kind"] != "source_reference"),
            "source_reference": sum(1 for b in blocks
                                    if b["kind"] == "source_reference"),
            "events": len(all_events),
            "cohorts": len(cohorts),
            "event_types": len(event_types),
            "engines_actifs": len(engines),
            "integrity_unverified": integrity.get(
                "referentially_consistent", 0),
        },
        "cohorts": [{"label": k, "count": v}
                    for k, v in cohorts.most_common()],
        "states": [{"label": k, "count": v}
                   for k, v in states.most_common()],
        "models": [{"label": k, "count": v}
                   for k, v in models.most_common()],
        "clocks": [{"label": k, "count": v}
                   for k, v in clocks.most_common()],
        "integrity": [{"label": k, "count": v}
                      for k, v in integrity.most_common()],
        "engines": [{"label": k, "events": v}
                    for k, v in engines.most_common()],
        "event_types": [{"label": k, "count": v}
                        for k, v in event_types.most_common()],
        "latency_llm": latency_stats(latencies),
        "latency_by_model": {k: latency_stats(v)
                             for k, v in latency_by_model.items()},
        "causal": _causal_counts(data_dir),
        "blocks": blocks,
        "events": all_events,
        "results": RESULTS,
    }
    with _SNAP_LOCK:
        _SNAP.update(fingerprint=fingerprint, value=value,
                     at=time.monotonic())
    return value


def _public_event(event: dict) -> dict:
    return {k: v for k, v in event.items() if not k.startswith("_")}


def visual_overview(registry, data_dir: Path) -> dict:
    snap = snapshot(registry, data_dir)
    out = {k: v for k, v in snap.items() if k != "events"}
    out["blocks_total"] = len(snap["blocks"])
    out["flux"] = [_public_event(e) for e in snap["events"][:60]]
    out["blocks"] = [dict(b, head_hash=b["head_hash_short"])
                     for b in snap["blocks"]]
    return out


def _page(items, offset, limit):
    offset = max(0, int(offset or 0))
    limit = min(500, max(1, int(limit or 60)))
    return {"total": len(items), "offset": offset, "limit": limit,
            "items": items[offset:offset + limit]}


def visual_blocks(registry, data_dir, query: dict) -> dict:
    snap = snapshot(registry, data_dir)
    items = list(snap["blocks"])
    q = (query.get("q") or "").lower()
    for key, field in (("cohort", "cohort"), ("state", "life_state"),
                       ("model", "model_id"), ("integrity", "integrity"),
                       ("clock", "clock_mode"), ("kind", "kind")):
        wanted = query.get(key)
        if wanted:
            items = [b for b in items if str(b.get(field)) == wanted]
    if q:
        items = [b for b in items if q in b["name"].lower()
                 or q in b["instance_id"].lower()
                 or q in (b["head_hash"] or "").lower()
                 or q in b["cohort"].lower()]
    sort = query.get("sort") or "height"
    if sort == "name":
        items.sort(key=lambda b: b["name"].lower())
    elif sort == "recent":
        items.sort(key=lambda b: b["last_recorded_at"] or "",
                   reverse=True)
    elif sort == "age":
        items.sort(key=lambda b: -(b["age_seconds_instance_clock"] or 0))
    else:
        items.sort(key=lambda b: (-b["height"], b["name"]))
    page = _page(items, query.get("offset"), query.get("limit") or 209)
    page["facets"] = {
        "cohorts": snap["cohorts"], "states": snap["states"],
        "models": snap["models"], "integrity": snap["integrity"],
        "clocks": snap["clocks"],
    }
    return page


def visual_events(registry, data_dir, query: dict) -> dict:
    snap = snapshot(registry, data_dir)
    items = snap["events"]
    for key, field in (("type", "type"), ("engine", "engine"),
                       ("instance_id", "instance_id"),
                       ("cohort", "cohort")):
        wanted = query.get(key)
        if wanted:
            items = [e for e in items if str(e.get(field)) == wanted]
    q = (query.get("q") or "").lower()
    if q:
        items = [e for e in items if q in e["name"].lower()
                 or q in e["type"].lower() or q in e["hash"].lower()
                 or q in e["instance_id"].lower()]
    if (query.get("sort") or "recent") == "ancien":
        items = list(reversed(items))
    page = _page([_public_event(e) for e in items],
                 query.get("offset"), query.get("limit") or 60)
    page["facets"] = {"types": snap["event_types"],
                      "engines": snap["engines"]}
    page["note"] = ("tri par recorded_at, horloge de l'instance, "
                    "virtuelle incluse")
    return page


def visual_event_detail(registry, data_dir, query: dict) -> dict | None:
    snap = snapshot(registry, data_dir)
    iid = query.get("instance_id") or ""
    try:
        revision = int(query.get("revision") or 0)
    except ValueError:
        return None
    for event in snap["events"]:
        if event["instance_id"] == iid and event["revision"] == revision:
            detail = _public_event(event)
            detail["schema_version"] = event["_schema_version"]
            detail["parent_id"] = event["_parent_id"]
            detail["payload_resume"] = _summarize(event["_payload"])
            detail["payload_cles"] = sorted(event["_payload"].keys())
            detail["note"] = ("payload résumé, textes longs tronqués ; "
                              "le brut complet est dans le journal "
                              "chaîné de l'instance")
            return detail
    return None


def _engine_rows(snap: dict) -> list[dict]:
    by_name: dict[str, dict] = {}
    for meta in ENGINE_CATALOG:
        by_name[meta["name"]] = dict(meta, events=0, instances=set(),
                                     types=Counter(), last=None,
                                     series=Counter())
    for event in snap["events"]:
        row = by_name.setdefault(event["engine"], {
            "name": event["engine"], "module": "non cartographié",
            "role": "type d'événement sans moteur déclaré dans le catalogue",
            "usage": "à cartographier, pas inventé",
            "events": 0, "instances": set(), "types": Counter(),
            "last": None, "series": Counter()})
        row["events"] += 1
        row["instances"].add(event["instance_id"])
        row["types"][event["type"]] += 1
        day = (event["recorded_at"] or "")[:10]
        if day:
            row["series"][day] += 1
        if row["last"] is None or \
                (event["recorded_at"] or "") > (row["last"]["recorded_at"]
                                                or ""):
            row["last"] = _public_event(event)
    rows = []
    for row in by_name.values():
        rows.append({
            "name": row["name"], "module": row["module"],
            "role": row["role"], "usage": row["usage"],
            "events": row["events"],
            "instances_touchees": len(row["instances"]),
            "types": [{"label": k, "count": v}
                      for k, v in row["types"].most_common()],
            "dernier_evenement": row["last"],
            "serie_jours": [{"date": k, "count": v}
                            for k, v in sorted(row["series"].items())],
            "mesure": ("journalisé dans journal_events" if row["events"]
                       else "aucun événement journal_events ; activité "
                            "non mesurée ici, voir usage déclaré"),
        })
    rows.sort(key=lambda r: (-r["events"], r["name"]))
    return rows


def visual_engines(registry, data_dir) -> dict:
    snap = snapshot(registry, data_dir)
    return {"version": VISUAL_VERSION, "nature": "computed+declared",
            "note": ("activité comptée dans les journaux ; rôle et "
                     "usage réel vs démo déclarés depuis les rapports "
                     "datés, jamais confondus"),
            "engines": _engine_rows(snap)}


def visual_engine_detail(registry, data_dir, query: dict) -> dict | None:
    snap = snapshot(registry, data_dir)
    name = query.get("name") or ""
    for row in _engine_rows(snap):
        if row["name"] == name:
            row = dict(row)
            row["evenements_recents"] = [
                _public_event(e) for e in snap["events"]
                if e["engine"] == name][:60]
            return row
    return None


def visual_cohorts(registry, data_dir, query: dict) -> dict:
    snap = snapshot(registry, data_dir)
    wanted = query.get("name")
    cohorts = []
    for entry in snap["cohorts"]:
        label = entry["label"]
        blocks = [b for b in snap["blocks"] if b["cohort"] == label]
        events = [e for e in snap["events"] if e["cohort"] == label]
        cohorts.append({
            "label": label, "instances": len(blocks),
            "events": len(events),
            "hauteur_max": max((b["height"] for b in blocks), default=0),
            "integrity": dict(Counter(b["integrity"] for b in blocks)),
            "models": dict(Counter(b["model_id"] or "aucun modèle"
                                   for b in blocks)),
            "states": dict(Counter(b["life_state"] or "inconnu"
                                   for b in blocks)),
            "types": [{"label": k, "count": v} for k, v in
                      Counter(e["type"] for e in events).most_common()],
        })
    if wanted:
        for cohort in cohorts:
            if cohort["label"] == wanted:
                cohort = dict(cohort)
                cohort["blocks"] = [b for b in snap["blocks"]
                                    if b["cohort"] == wanted]
                cohort["evenements_recents"] = [
                    _public_event(e) for e in snap["events"]
                    if e["cohort"] == wanted][:60]
                return cohort
        return {"label": wanted, "instances": 0, "events": 0,
                "blocks": [], "evenements_recents": []}
    return {"cohorts": cohorts}


def visual_series(registry, data_dir, query: dict) -> dict:
    """Séries par jour/heure d'horloge d'instance, étiquetées virtuelles."""
    snap = snapshot(registry, data_dir)
    granularity = query.get("granularity") or "day"
    width = 13 if granularity == "hour" else 10
    total: Counter = Counter()
    by_engine: dict[str, Counter] = {}
    by_type: Counter = Counter()
    for event in snap["events"]:
        stamp = (event["recorded_at"] or "")[:width]
        if len(stamp) < width:
            continue
        total[stamp] += 1
        by_engine.setdefault(event["engine"], Counter())[stamp] += 1
        by_type[event["type"]] += 1
    points = [{"date": day, "count": total[day]} for day in sorted(total)]
    top_engines = [name for name, _ in
                   Counter(e["engine"] for e in snap["events"]).most_common(6)]
    return {
        "granularity": granularity,
        "nature": "computed",
        "note": ("recorded_at est l'horloge de chaque instance : les "
                 "dates virtuelles futures sont réelles dans leur "
                 "temps propre, pas dans le temps réel du laboratoire ; "
                 "registered_at_real est inconnu pour l'historique"),
        "points": points,
        "par_moteur": {name: [{"date": d, "count": by_engine[name][d]}
                              for d in sorted(by_engine[name])]
                       for name in top_engines},
        "latency_llm": snap["latency_llm"],
        "latency_by_model": snap["latency_by_model"],
    }


def visual_anomalies(registry, data_dir) -> dict:
    snap = snapshot(registry, data_dir)
    try:
        from transversal.anomalies import declared_anomalies
        declared = declared_anomalies()
    except Exception:
        declared = {"version": None, "nature": "declared",
                    "anomalies": []}
    flagged = [b for b in snap["blocks"]
               if b["integrity"] != "verified"]
    return {
        "nature": "computed+declared",
        "declarees": declared,
        "comptees": {
            "integrity_unverified": [b for b in flagged
                                     if b["integrity_unverified"]],
            "incompletes": [b for b in flagged
                            if b["integrity"] == "incomplete"],
            "invalides": [b for b in flagged
                          if b["integrity"] == "invalid"],
            "ambigues": [b for b in flagged
                         if b["integrity"] == "ambiguous"],
        },
        "note": ("55 clones integrity_unverified conservés sans "
                 "réécriture, expériences sur ces chaînes suspendues ; "
                 "filiation reconstruite ≠ provenance authentifiée"),
    }


def visual_search(registry, data_dir, query: dict) -> dict:
    snap = snapshot(registry, data_dir)
    q = (query.get("q") or "").strip().lower()
    if not q:
        return {"q": q, "blocks": [], "events": [], "cohorts": [],
                "engines": []}
    blocks = [b for b in snap["blocks"]
              if q in b["name"].lower() or q in b["instance_id"].lower()
              or q in (b["head_hash"] or "").lower()
              or q in b["cohort"].lower()][:30]
    events = [_public_event(e) for e in snap["events"]
              if q in e["hash"].lower() or q in e["type"].lower()
              or q in e["name"].lower()
              or q in (e.get("correlation_id") or "").lower()][:30]
    cohorts = [c for c in snap["cohorts"] if q in c["label"].lower()]
    engines = [r for r in _engine_rows(snap)
               if q in r["name"].lower() or q in r["module"].lower()]
    return {"q": q, "blocks": blocks, "events": events,
            "cohorts": cohorts,
            "engines": [{k: r[k] for k in ("name", "module", "events")}
                        for r in engines]}


def visual_correlation(registry, data_dir, query: dict) -> dict:
    """Fil complet d'une opération (0.24), toutes instances confondues.

    Succession (révision/prev_hash) et causation mécanique
    (causation_id) sont rendues séparément ; les événements
    antérieurs à 0.24 portent null, jamais reconstruits.
    """
    snap = snapshot(registry, data_dir)
    cid = (query.get("id") or query.get("correlation_id") or "").strip()
    events = [e for e in snap["events"]
              if e.get("correlation_id") == cid]
    events.sort(key=lambda e: (e["recorded_at"] or "", e["revision"]))
    return {
        "version": VISUAL_VERSION,
        "correlation_id": cid or None,
        "nature": "computed",
        "events": [_public_event(e) for e in events],
        "instances": sorted({e["instance_id"] for e in events}),
        "engines_traversed": sorted({e["engine"] for e in events}),
        "note": ("causation_id = production mécanique "
                 "intra-opération ; révision/prev_hash = succession "
                 "seule ; antérieurs à 0.24 : correlation null"),
    }


def stream_events(registry, data_dir, *, max_seconds: float = 3600.0):
    """Générateur SSE : hello, update (diff réel), heartbeat.

    Ne rescanne que si l'empreinte disque change ; n'émet que les
    nouveaux événements, blocs modifiés et totaux. Aucune écriture,
    aucun appel modèle. Le serveur borne la durée et gère la
    déconnexion ; le client EventSource reconnecte tout seul.
    """
    data_dir = Path(data_dir)
    snap = snapshot(registry, data_dir)
    seen = {(e["instance_id"], e["revision"], e["hash"])
            for e in snap["events"]}
    block_state = {b["instance_id"]: (b["height"], b["head_hash"],
                                      b["integrity"])
                   for b in snap["blocks"]}
    yield {"event": "hello", "data": {
        "version": VISUAL_VERSION, "totals": snap["totals"],
        "fingerprint": snap["fingerprint"],
        "generated_at_real": snap["generated_at_real"],
        "note": "flux lecture seule ; diffs réels uniquement"}}
    started = time.monotonic()
    last_heartbeat = started
    while time.monotonic() - started < max_seconds:
        time.sleep(1.5)
        fingerprint = _fingerprint(data_dir)
        now = time.monotonic()
        if fingerprint != snap["fingerprint"]:
            new_snap = snapshot(registry, data_dir)
            new_events = [e for e in new_snap["events"]
                          if (e["instance_id"], e["revision"], e["hash"])
                          not in seen]
            seen.update((e["instance_id"], e["revision"], e["hash"])
                        for e in new_snap["events"])
            changed = []
            for block in new_snap["blocks"]:
                state = (block["height"], block["head_hash"],
                         block["integrity"])
                if block_state.get(block["instance_id"]) != state:
                    changed.append(block)
                    block_state[block["instance_id"]] = state
            snap = new_snap
            yield {"event": "update", "data": {
                "totals": snap["totals"],
                "fingerprint": snap["fingerprint"],
                "generated_at_real": snap["generated_at_real"],
                "nouveaux_evenements": [_public_event(e)
                                        for e in new_events[:50]],
                "blocs_modifies": changed[:50],
            }}
            last_heartbeat = now
        elif now - last_heartbeat >= 15:
            last_heartbeat = now
            yield {"event": "heartbeat", "data": {
                "totals": snap["totals"],
                "generated_at_real": datetime.now(
                    timezone.utc).isoformat()}}
