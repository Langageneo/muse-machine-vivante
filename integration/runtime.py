"""InstanceRuntime — le runtime vivant de MUSE 0.17 « Organes NEO MUSE ».

0.17 ajoute trois organes réels, dans l'ordre décidé par Parfait :
SELF-MODEL énoncé par l'instance elle-même (jamais réécrit par la
machine ; le calculé v0.6 reste une mesure externe étiquetée, écart
affiché), MNEMOS (origine operateur/self/relation, disponibilité à
instant T reconstructible, oubli/consolidation explicites journalisés
jamais silencieux) et RELATION (instances qui se parlent, canal
journalisé des deux côtés, émettrice attribuée, relations
persistantes). Tout vit dans le journal chaîné append-only existant :
aucune nouvelle base, aucune migration, aucune réécriture des
instances historiques — un clone emporte ses organes avec son journal.

0.14 ajoute, côté runtime, la seule journalisation des passages de
sonde de détection (experiment/causal_trace.py) comme événements de
vie visibles ; le module causal lui-même reste en lecture sur les
moteurs et n'écrit que dans sa propre base.

Il alimente réellement tous les moteurs à chaque fait significatif :
cognition (mémoire/correction, classement par règles hors décision),
TDI-002 (interaction, échéances,
heartbeat, sessions), TDI-001 (événements), Chronos (journal + step/ticks +
trajectoire), identity (``record_event``), provenance (``append``) et le
journal unifié chaîné. Une horloge unique (virtuelle ou réelle) est injectée
partout où les moteurs l'acceptent.

Atomicité inter-moteurs : chaque opération ouvre une intention outbox avant
les écritures moteurs et la complète après le journal. Une intention restée
``pending`` à la réouverture devient un événement ``divergence_detected``
visible dans ``state().health`` — jamais une divergence silencieuse.

Clone/identité : le clone copie les bases (snapshot vérifié par hash) puis
crée une NOUVELLE identité pour le nouvel UUID, dont la configuration
référence le parent et le head du journal copié. La chaîne identity du
parent, copiée telle quelle, n'est jamais réécrite ni falsifiée : elle reste
vérifiable sous l'ancien UUID et ``state()`` l'expose comme héritage tracé.

Ticks/rétention : aucun tick automatique en mode virtuel (pas de boucle 1 s) ;
``tick()`` et ``advance_time()`` sont explicites. En mode réel, seul un
thread heartbeat TDI-002 (renouvellement de lease) tourne, arrêté proprement
à ``close()``. L'historique des ticks est append-only et lu de façon paginée
(``trajectory(limit)``, plafond 10000).
"""
from __future__ import annotations

import hashlib
import inspect
import json
import math
import shutil
import sqlite3
import threading
import uuid
from dataclasses import asdict, is_dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from engines.chronos.chronos import Event as ChronosEvent, SQLiteJournal
try:  # nom 0.9 ; repli sur le nom 0.8 tant que l'adaptation n'est pas finie
    from engines.chronos.chronos_v03 import TemporalRuntime as ChronosRuntime
except ImportError:  # pragma: no cover
    from engines.chronos.chronos_v03_fixed import ChronosRuntime  # type: ignore
try:
    from engines.chronos.chronos_v04 import TrajectoryEngine
except Exception:  # moteur trajectoire pas encore branchable : état honnête
    TrajectoryEngine = None  # type: ignore
from engines.cognition.muse_v06 import Candidate, CognitionEngine, SelfModel, Store
from engines.identity.identity_evolution import IdentityEvolutionEngine
from engines.temporal.tdi_001 import TemporalLedger
from engines.temporal.tdi_002 import TemporalDynamicsEngine
from experiment.clock import VirtualClock
from experiment.autonomy import (
    AUTONOMY_VERSION,
    WORK_OUTCOMES,
    parse_free_action,
    parse_self_memory,
)
from experiment.llm_context import (
    ARMS as LLM_ARMS,
    build_ask_prompt,
    build_context,
    build_decision_prompt,
    build_free_action_prompt,
    build_mnemos_consolidation_prompt,
    build_relation_prompt,
    build_self_memory_prompt,
    build_self_model_prompt,
)
from experiment.mnemos import (
    MNEMOS_VERSION,
    parse_consolidation,
    excluded_summary as mnemos_excluded_summary,
    mnemos_state as _mnemos_state,
    parse_instant as _mnemos_parse_instant,
)
from experiment.relation_exchange import analyze_exchange
from experiment.relation import (
    RELATION_VERSION,
    fold_relations,
    parse_relation_message,
    relations_context_summary,
)
from experiment.self_model import (
    SELF_MODEL_VERSION,
    fold_statements,
    gap_vs_computed,
    parse_self_model_statement,
    statement_delta,
    statement_hash,
)
from experiment.llm_gateway import (
    LLMConfig,
    LLMError,
    LLMProviderClient,
    LLMResult,
    make_client,
    new_call_id,
    parse_structured_decision,
    redact_secrets,
)
from experiment.correlation import (CORRELATION_VERSION, new_correlation_id,
                                    trace_block)
from experiment.journal import (EventJournal, MissingDatabaseError,
                                canonical_hash, canonical_json)
from experiment.modulation import (
    POLICY_VERSION as MODULATION_POLICY_VERSION,
    compute_adjustments,
    modulation_provenance,
)
from experiment.registry import InstanceRegistry
from experiment.self_snapshot import (
    build_self_snapshot,
    self_snapshot_enabled,
    snapshot_delta,
)
from provenance.ledger import ProvenanceLedger
from provenance.schemas import EventSource, EventType, ProvenanceEvent
from integration.runtime_works_read import WorksReadMixin
from integration.runtime_read import RuntimeReadMixin
from integration.runtime_support import (  # noqa: F401 (réexport 0.19)
    DB_FILES, _PROVENANCE_MAP, _REAL_LEASE_SECONDS,
    _VIRTUAL_LEASE_SECONDS, _accepts, _jsonable, _parse_instant,
)

class InstanceRuntime(WorksReadMixin, RuntimeReadMixin):
    """Une instance vivante : moteurs ouverts, horloge, journal, outbox."""

    def __init__(self, registry: InstanceRegistry, instance_id: str):
        self.registry = registry
        self.instance_id = instance_id
        instance = registry.get_instance(instance_id)
        if instance is None:
            raise KeyError(f"instance inconnue : {instance_id}")
        self._lock = threading.RLock()
        self._closed = False
        self._interrupted = False
        self._crashed = False
        self._crash_after: str | None = None  # injection de crash (tests)
        self._heartbeat_stop = threading.Event()
        self._heartbeat_thread: threading.Thread | None = None
        self._heartbeat_error: str | None = None
        self._last_chronos_step: dict | None = None
        self._correlation_stack: list[dict] = []  # 0.24 fil commun

        self.clock = VirtualClock.from_state(instance["clock"])
        self.user_id = instance["user_id"]
        self.dir = registry.instance_dir(instance_id)
        previous_life_state = instance["life_state"]

        # 0.25 (volet base) : constat matériel AVANT d'ouvrir le
        # moindre moteur (les ouvrir crée les fichiers). Instance
        # existante incomplète = erreur explicite nommée, aucune
        # base recréée vide, aucune fausse genèse. Seule la fiche
        # fraîche « created » sans aucun fichier naît légitimement.
        material = registry.material_state(instance_id)
        self._material_state_at_open = material
        if material["instance_kind"] != "material":
            raise MissingDatabaseError(
                f"instance {instance_id} de type "
                f"{material['instance_kind']} : source de référence "
                "sans vie matérielle, ouverture en runtime refusée "
                "(aucune genèse fabriquée)",
                instance_id=instance_id,
                status="source_reference_sans_vie_materielle")
        if material["degraded"]:
            lost = material["missing"] + material["empty"]
            raise MissingDatabaseError(
                f"base(s) manquante(s) ou vide(s) sur l'instance "
                f"existante {instance_id} : {', '.join(lost)} "
                f"(preuves d'existence : "
                f"{'; '.join(material['evidence_reasons'])}) — "
                "ouverture refusée, rien recréé en silence, "
                "restauration requise",
                missing=lost, instance_id=instance_id)
        self.dir.mkdir(parents=True, exist_ok=True)

        self.journal = None
        self.store = None
        self.cognition = None
        self.temporal = None      # TDI-002 (dans cognition.sqlite, comme 0.8)
        self.tdi001 = None
        self.chronos_journal = None
        self.chronos_runtime = None
        self.trajectory_engine = None
        self._trajectory_persist_error = None
        self.identity = None
        self.provenance = None
        try:
            self.journal = EventJournal(
                self.dir / "experiment.sqlite", self.clock,
                must_exist=material["existing_evidence"])
            store_kwargs = {}
            if _accepts(Store.__init__, "clock"):
                store_kwargs["clock"] = self.clock.now
            self.store = Store(str(self.dir / "cognition.sqlite"), **store_kwargs)
            self.cognition = CognitionEngine(self.store, SelfModel(
                ["temporal event logging", "user-scoped memory",
                 "auditable rule ranking (not an AI)"],
                ["no subjective-experience evidence",
                 "no autonomous model training",
                 "keyword retrieval is not semantic understanding",
                 "rule ranking is not a model decision"],
            ))
            lease = (_VIRTUAL_LEASE_SECONDS if self.clock.mode == "virtual"
                     else _REAL_LEASE_SECONDS)
            self.temporal = TemporalDynamicsEngine(
                str(self.dir / "cognition.sqlite"),
                wall_clock=self.clock.now,
                monotonic_clock=self.clock.monotonic,
                user_id=self.user_id,
                lease_seconds=lease,
            )
            self.tdi001 = TemporalLedger(
                str(self.dir / "tdi001.sqlite"),
                wall_clock=self.clock.now,
                monotonic_clock=self.clock.monotonic,
            )
            self.chronos_journal = SQLiteJournal(str(self.dir / "chronos.sqlite"))
            self.chronos_runtime = ChronosRuntime(self.chronos_journal)
            if TrajectoryEngine is not None:
                try:
                    self.trajectory_engine = TrajectoryEngine(
                        self.chronos_journal, self.chronos_runtime)
                except Exception:
                    self.trajectory_engine = None
            self.identity = IdentityEvolutionEngine(
                str(self.dir / "identity.sqlite"), clock=self.clock.now)
            self.provenance = ProvenanceLedger(str(self.dir / "provenance.sqlite"))

            # Genèse seulement si aucun journal hérité : un clone porte le
            # journal du parent (sous l'UUID du parent) + son événement clone.
            is_new = self._journal_count() == 0
            if is_new and material["existing_evidence"]:
                raise MissingDatabaseError(
                    f"journal sans événement de la lignée sur "
                    f"l'instance existante {instance_id} — histoire "
                    "perdue ou fichier étranger, aucune genèse "
                    "fabriquée",
                    missing=("experiment.sqlite",),
                    instance_id=instance_id)
            if is_new:
                self._genesis(instance)
            self._reconcile_outbox()
            if previous_life_state == "interrupted" and not is_new:
                self._feed_fact(
                    "restored",
                    {"previous_life_state": "interrupted",
                     "restored_at": self.clock.now_iso()},
                    cause="reopen_after_interruption",
                )
            self.registry.update_instance(
                self.instance_id, life_state="running", clock=self.clock.state())
            self._last_chronos_step = self.chronos_runtime.step(self.clock.now())
            if self.clock.mode == "real":
                self._start_heartbeat()
        except Exception:
            self._close_components(clean=True)
            self._closed = True
            raise

    # ------------------------------------------------------------------
    # Genèse, réconciliation, alimentation secondaire
    # ------------------------------------------------------------------
    def _identity_configuration(self, instance: dict, extra: dict | None = None) -> dict:
        config = {
            "instance_id": self.instance_id,
            "model_id": instance["model_id"],
            "provider": instance["provider"],
            "model_version": instance["model_version"],
            "user_id": instance["user_id"],
            "demo": instance["demo"],
            "config": instance["config"],
            "config_hash": instance["config_hash"],
            "parent_instance_id": instance["parent_instance_id"],
            "clock_mode": instance["clock"]["mode"],
        }
        if extra:
            config.update(extra)
        return config

    def _ensure_identity(self, instance: dict, extra: dict | None = None) -> bool:
        """Crée l'identité du nouvel UUID si absente. Retourne True si créée."""
        try:
            self.identity.get_identity(self.instance_id)
            return False
        except KeyError:
            self.identity.create_instance(
                instance_id=self.instance_id,
                # Sentinelle explicite, pas un modèle : l'identité existe
                # avant l'introduction d'une vraie IA.
                model_id=instance["model_id"] or "aucun-modele-introduit",
                configuration=self._identity_configuration(instance, extra),
            )
            return True

    def _genesis(self, instance: dict) -> None:
        self._ensure_identity(instance)
        payload = {
            "instance_id": self.instance_id,
            "name": instance["name"],
            "model_id": instance["model_id"],
            "provider": instance["provider"],
            "model_version": instance["model_version"],
            "demo": instance["demo"],
            "config_hash": instance["config_hash"],
            "parent_instance_id": instance["parent_instance_id"],
            "clock": self.clock.state(),
        }
        self._feed_fact("genesis", payload, cause="instance_creation",
                        identity_event=False, tdi002_event="instance_genesis")

    def _lineage_ids(self) -> list[str]:
        """UUID de la lignée, ancêtres d'abord, instance courante en dernier.

        Le journal copié lors d'un clone garde l'UUID du parent dans ses
        événements (chaîne jamais réécrite) ; la lecture fusionne les
        segments de la lignée, reliés par parent_journal_head.
        """
        ids = [self.instance_id]
        seen = {self.instance_id}
        current = self.registry.get_instance(self.instance_id)
        while current and current.get("parent_instance_id"):
            parent_id = current["parent_instance_id"]
            if parent_id in seen:
                break
            ids.append(parent_id)
            seen.add(parent_id)
            current = self.registry.get_instance(parent_id)
        return list(reversed(ids))

    def _journal_count(self, event_type: str | None = None) -> int:
        return sum(self.journal.count(i, event_type) for i in self._lineage_ids())

    def _journal_head(self) -> str | None:
        for instance_id in reversed(self._lineage_ids()):
            head = self.journal.head_hash(instance_id)
            if head:
                return head
        return None

    def _journal_verify(self) -> dict:
        segments = []
        valid = True
        total = 0
        for instance_id in self._lineage_ids():
            verify = self.journal.verify(instance_id)
            segments.append({"instance_id": instance_id, **verify})
            valid = valid and verify["valid"]
            total += verify["count"]
        global_check = self.journal.verify_global()
        return {"valid": valid, "count": total,
                "head_hash": self._journal_head(),
                "empty": total == 0, "segments": segments,
                "global_single_chain_valid": global_check["valid"],
                "contract": ("segments+liaison ; global vrai pour clones "
                             "0.18+, référentiel pour clones historiques")}

    def _scan_organ_orphans(self, correlation_id: str) -> dict:
        """Lignes d'organes portant ce fil, constatées avant divergence.

        Lecture seule générique (tables/colonnes texte) : les
        écritures partielles de l'opération interrompue sont
        qualifiées telles quelles, jamais réconciliées en silence
        ni effacées. Limite honnête : une écriture d'organe sans le
        correlation_id (ex. TDI-002 direct) reste invisible ici.
        """
        found: dict = {}
        pattern = "%" + correlation_id.replace("\\", "\\\\") \
            .replace("%", "\\%").replace("_", "\\_") + "%"
        for name in DB_FILES:
            if name == "experiment.sqlite":
                continue
            path = self.dir / name
            if not path.is_file():
                continue
            try:
                conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
                try:
                    tables = [r[0] for r in conn.execute(
                        "SELECT name FROM sqlite_master WHERE "
                        "type='table' AND name NOT LIKE 'sqlite_%'")]
                    for table in tables:
                        cols = [r[1] for r in conn.execute(
                            f'PRAGMA table_info("{table}")')
                            if not r[2] or any(
                                token in r[2].upper() for token in
                                ("CHAR", "TEXT", "CLOB"))]
                        if not cols:
                            continue
                        where = " OR ".join(
                            f'CAST("{col}" AS TEXT) LIKE ? ESCAPE \'\\\''
                            for col in cols)
                        count = conn.execute(
                            f'SELECT COUNT(*) FROM "{table}" WHERE {where}',
                            [pattern] * len(cols)).fetchone()[0]
                        if count:
                            found.setdefault(name, {})[table] = int(count)
                finally:
                    conn.close()
            except sqlite3.Error as exc:
                found[name] = {"erreur_scan": f"{type(exc).__name__}: {exc}"}
        return found

    def _reconcile_outbox(self) -> None:
        pending = []
        for instance_id in self._lineage_ids():
            pending += self.journal.outbox_pending(instance_id)
        for intent in pending:
            # 0.25 : la divergence hérite du fil de l'intention
            # interrompue (pas un nouveau fil) : correlation_thread
            # retrouve la tentative. Orphelins d'organes constatés
            # AVANT les écritures de la divergence elle-même.
            origin_cid = intent["payload"].get("correlation_id")
            orphans = (self._scan_organ_orphans(origin_cid)
                       if origin_cid else {})
            journal_before = (len(self.journal.correlation_thread(
                origin_cid)) if origin_cid else 0)
            self._feed_fact(
                "divergence_detected",
                {
                    "intent_id": intent["intent_id"],
                    "action": intent["action"],
                    "intent_payload": intent["payload"],
                    "correlation_id_origine": origin_cid,
                    "journal_events_avant_divergence": journal_before,
                    "organ_orphans_avant_divergence": orphans,
                    "orphelins_qualification": (
                        "qualifiés_non_réconciliés : écritures "
                        "d'organes constatées par correlation_id, "
                        "conservées telles quelles, ni complétées ni "
                        "effacées ; une écriture sans correlation_id "
                        "reste invisible à ce scan"
                        if origin_cid else
                        "intention antérieure à 0.24 sans "
                        "correlation_id : orphelins non cherchables "
                        "par fil, divergence sous fil neuf qualifié"),
                    "detail": ("écriture inter-moteurs interrompue avant "
                               "journalisation complète ; état à inspecter"),
                },
                cause="outbox_reconciliation",
                correlation_id=origin_cid,
            )
            self.journal.outbox_mark(
                intent["intent_id"], "diverged",
                detail="divergence journalisée à la réouverture")

    def _provenance_append(self, fine_type: str, payload: dict,
                           actor: str, artifact_refs: tuple = ()) -> None:
        event_type, source = _PROVENANCE_MAP.get(
            fine_type, (EventType.EVIDENCE, EventSource.OBSERVED))
        now = self.clock.now_iso()
        self.provenance.append(ProvenanceEvent(
            event_id=str(uuid.uuid4()),
            event_type=event_type,
            occurred_at=now,
            recorded_at=now,
            actor=actor,
            source=source,
            payload={"fine_type": fine_type, "instance_id": self.instance_id,
                     **_jsonable(payload)},
            artifact_refs=tuple(r for r in artifact_refs if r),
        ))

    def _chronos_append(self, fine_type: str, key: str, data: dict | None = None,
                        chronos_type: str = "fact") -> None:
        now = self.clock.now_iso()
        payload = {"key": key, "fine_type": fine_type, **(data or {})}
        if chronos_type == "artifact":
            payload.setdefault("uses", [])
        if chronos_type in ("start", "stop"):
            # 0.25 : le bloc de corrélation survit à start/stop
            # (avant : chronos alimenté mais fil perdu, couverture
            # surdéclarée dans organs_fed).
            payload = {"fine_type": fine_type}
            if data and data.get("correlation") is not None:
                payload["correlation"] = data["correlation"]
        self.chronos_journal.append(ChronosEvent(
            id=str(uuid.uuid4()), type=chronos_type,
            occurred_at=now, recorded_at=now,
            source="muse-runtime", data=_jsonable(payload), nature="observed",
        ))

    def _feed_fact(self, event_type: str, payload: dict, *, cause: str | None = None,
                   parent_id: str | None = None, actor: str | None = None,
                   identity_event: bool = True,
                   chronos_type: str = "fact", chronos_key: str | None = None,
                   chronos_data: dict | None = None,
                   tdi002_event: str | None = None,
                   artifact_refs: tuple = (),
                   chain_seed: dict | None = None,
                   causation_id: str | None = None,
                   causation_kind: str | None = None,
                   correlation_id: str | None = None) -> dict:
        """Alimente identity + provenance + Chronos + TDI-001 (+TDI-002) puis journal.

        0.24 : le correlation_id de l'opération en cours (ou né ici
        pour un fait isolé) traverse tous les organes alimentés.
        0.25 (causation honnête) : ``causation_kind`` étiquette le
        lien réellement établi par le mécanisme, sans le survendre —
        ``declenchement_direct`` seulement quand l'appelant désigne
        explicitement l'événement dont le contenu a produit celui-ci
        (sortie modèle parsée/rejetée, délivrance RELATION) ;
        ``orchestration`` quand un ``parent_id`` explicite est posé
        (parent_id et causation_id coïncident alors, jamais en
        contradiction) ; sinon ``precedent_intra_operation`` pour le
        précédent événement du fil, production non prouvée.
        """
        payload = _jsonable(payload)
        frame = self._correlation_stack[-1] if self._correlation_stack else None
        # 0.25 (volet base) : correlation_id explicite = rattachement
        # à un fil existant (divergence -> fil de l'intention
        # interrompue) ; le frame ne fournit causation/opération que
        # s'il porte le même fil.
        if correlation_id is None:
            correlation_id = (frame["correlation_id"] if frame
                              else new_correlation_id())
        same_frame = frame if frame and \
            frame["correlation_id"] == correlation_id else None
        if causation_id is not None:
            causation_kind = causation_kind or "precedent_intra_operation"
        elif parent_id is not None:
            causation_id = parent_id
            causation_kind = causation_kind or "orchestration"
        elif same_frame and same_frame["last_event_id"]:
            causation_id = same_frame["last_event_id"]
            causation_kind = causation_kind or "precedent_intra_operation"
        elif causation_kind is not None:
            raise ValueError(
                "causation_kind sans causation_id ni parent_id : "
                "étiquette sans événement désigné refusée")
        operation = same_frame["action"] if same_frame else event_type

        # 0.25 (volet base) : organs_fed CONSTATÉ, pas déclaré.
        # Chaque organe n'entre dans la liste qu'au moment de son
        # écriture réelle pour ce fait ; la copie portée par un
        # organe liste les organes alimentés jusqu'à lui inclus, le
        # journal (dernier) porte la liste complète constatée. Un
        # organe non alimenté (identity à la genèse, TDI-002 sans
        # événement) n'apparaît nulle part. Les écritures directes
        # hors _feed_fact (store, record_interaction) ne sont pas
        # comptées : elles ne portent pas ce bloc.
        fed: list[str] = []

        def _payload() -> dict:
            block = trace_block(
                correlation_id, causation_id, operation,
                causation_kind=causation_kind,
                parent_correlation_id=(
                    same_frame.get("parent_correlation_id")
                    if same_frame else None),
                link=same_frame.get("link") if same_frame else None)
            block["organs_fed"] = list(fed)
            block["organs_fed_scope"] = "fait_constate_par_ecriture"
            return {**payload, "correlation": block}

        def _write(organ: str, write) -> None:
            fed.append(organ)
            try:
                write(_payload())
            except Exception:
                fed.remove(organ)
                raise

        if identity_event:
            _write("identity", lambda p: self.identity.record_event(
                self.instance_id, event_type.upper(), p))
        _write("provenance", lambda p: self._provenance_append(
            event_type, p, actor or "muse-runtime", artifact_refs))
        _write("chronos", lambda p: self._chronos_append(
            event_type, chronos_key or f"{event_type}:{uuid.uuid4()}",
            {**(chronos_data or {}), "correlation": p["correlation"]},
            chronos_type))
        _write("tdi001", lambda p: self.tdi001.record_event(
            event_type, p))
        if tdi002_event:
            _write("tdi002", lambda p: self.temporal.record_event(
                tdi002_event, p))
        fed.append("journal")
        try:
            event = self.journal.append(
                self.instance_id, event_type, _payload(),
                parent_id=parent_id, cause=cause,
                correlation_id=correlation_id, causation_id=causation_id,
                chain_seed=chain_seed)
        except Exception:
            fed.remove("journal")
            raise
        if same_frame is not None:
            same_frame["last_event_id"] = event["event_id"]
        return event

    def _begin(self, action: str, payload: dict, *,
               correlation_id: str | None = None,
               link: str | None = None,
               parent_correlation_id: str | None = None) -> str:
        # 0.24 : naissance du fil à l'opération ; une opération
        # imbriquée hérite du fil parent (décision -> appel modèle),
        # RELATION peut partager explicitement le fil des deux côtés.
        # 0.25 (scope) : le lien nommé du scope englobant (fil parent
        # distinct ou traversée d'instance) est hérité par les
        # intentions imbriquées du même fil, pour que chaque
        # événement porte le lien, pas seulement le premier.
        enclosing = (self._correlation_stack[-1]
                     if self._correlation_stack else None)
        if correlation_id is None:
            correlation_id = (enclosing["correlation_id"] if enclosing
                              else new_correlation_id())
        same_thread = (enclosing is not None
                       and enclosing["correlation_id"] == correlation_id)
        last = enclosing["last_event_id"] if same_thread else None
        if link is None and same_thread:
            link = enclosing.get("link")
            parent_correlation_id = enclosing.get(
                "parent_correlation_id")
        intent_id = self.journal.outbox_begin(
            self.instance_id, action,
            {**_jsonable(payload), "correlation_id": correlation_id,
             "correlation_version": CORRELATION_VERSION})
        self._correlation_stack.append({
            "intent_id": intent_id, "action": action,
            "correlation_id": correlation_id, "last_event_id": last,
            "parent_correlation_id": parent_correlation_id,
            "link": link})
        return intent_id

    def _pop_correlation(self, intent_id: str) -> None:
        for i in range(len(self._correlation_stack) - 1, -1, -1):
            if self._correlation_stack[i]["intent_id"] == intent_id:
                frame = self._correlation_stack.pop(i)
                # Le dernier événement ne remonte que dans le même
                # fil : un fil distinct imbriqué ne doit pas devenir
                # le prédécesseur mécanique du fil parent.
                if (self._correlation_stack and frame["last_event_id"]
                        and self._correlation_stack[-1]["correlation_id"]
                        == frame["correlation_id"]):
                    self._correlation_stack[-1]["last_event_id"] = \
                        frame["last_event_id"]
                return

    def _operation_scope(self, action: str, *,
                         correlation_id: str | None = None,
                         link: str | None = None):
        """Fil parent d'une opération composée (snapshot+appel+action).

        0.25 (scope) : par défaut le scope hérite du fil englobant
        (même correlation_id, prédécesseur mécanique hérité, dernier
        événement remonté à la sortie) ou en ouvre un nouveau. Un
        ``correlation_id`` explicite différent ouvre un fil distinct
        relié par un lien nommé (``link``, défaut
        ``explicit_scope``) vers le fil englobant : relié, jamais
        fusionné en silence. Aucune corrélation rétroactive : le
        scope ne vaut que pour les événements émis dedans.
        """
        import contextlib
        @contextlib.contextmanager
        def scope():
            enclosing = (self._correlation_stack[-1]
                         if self._correlation_stack else None)
            if correlation_id is None:
                cid = (enclosing["correlation_id"] if enclosing
                       else new_correlation_id())
                parent_cid = (enclosing.get("parent_correlation_id")
                              if enclosing else None)
                frame_link = link or (enclosing.get("link")
                                      if enclosing else None)
                last = (enclosing["last_event_id"] if enclosing
                        else None)
            else:
                cid = correlation_id
                if enclosing and enclosing["correlation_id"] == cid:
                    parent_cid = enclosing.get("parent_correlation_id")
                    frame_link = link or enclosing.get("link")
                    last = enclosing["last_event_id"]
                else:
                    parent_cid = (enclosing["correlation_id"]
                                  if enclosing else None)
                    frame_link = link or (
                        "explicit_scope" if enclosing else None)
                    last = None
            frame = {"intent_id": None, "action": action,
                     "correlation_id": cid, "last_event_id": last,
                     "parent_correlation_id": parent_cid,
                     "link": frame_link}
            self._correlation_stack.append(frame)
            try:
                yield cid
            finally:
                if frame in self._correlation_stack:
                    self._correlation_stack.remove(frame)
                if (self._correlation_stack and frame["last_event_id"]
                        and self._correlation_stack[-1]["correlation_id"]
                        == cid):
                    self._correlation_stack[-1]["last_event_id"] = \
                        frame["last_event_id"]
        return scope()

    def operation_scope(self, action: str, *,
                        correlation_id: str | None = None,
                        link: str | None = None):
        """Scope public d'opération de vie composée (0.25).

        Déclare explicitement qu'une suite d'opérations (ex.
        avance CHRONOS → tick → snapshot → appel modèle → action)
        est une même opération composée : un seul correlation_id
        la traverse. Sans ce scope, chaque opération garde son fil
        propre — la machine ne fusionne jamais d'elle-même des
        opérations distinctes. ``correlation_id`` explicite
        différent = fil distinct relié par lien nommé (``link``).
        Rend le correlation_id du scope.
        """
        if not isinstance(action, str) or not action.strip():
            raise ValueError("action de scope requise")
        return self._operation_scope(
            action.strip(), correlation_id=correlation_id, link=link)

    @property
    def current_correlation_id(self) -> str | None:
        """Fil de l'opération en cours, ou None hors opération."""
        if self._correlation_stack:
            return self._correlation_stack[-1]["correlation_id"]
        return None

    def _maybe_crash(self) -> None:
        if self._crash_after == "engine_write":
            self._crash_after = None
            self._crashed = True
            raise RuntimeError("simulated crash")

    def _finish(self, intent_id: str) -> None:
        self.journal.outbox_complete(intent_id)
        self._pop_correlation(intent_id)

    def _fail(self, intent_id: str, exc: Exception) -> None:
        self._pop_correlation(intent_id)
        if not self._crashed:
            try:
                self.journal.outbox_mark(
                    intent_id, "failed", detail=f"{type(exc).__name__}: {exc}")
            except Exception:
                pass

    # ------------------------------------------------------------------
    # Accès de base
    # ------------------------------------------------------------------
    @property
    def instance(self) -> dict:
        instance = self.registry.get_instance(self.instance_id)
        if instance is None:
            raise KeyError(f"instance inconnue : {self.instance_id}")
        return instance

    def _ensure_open(self, *, allow_paused: bool = False) -> None:
        if self._closed:
            raise RuntimeError("InstanceRuntime fermé")
        if self._crashed:
            raise RuntimeError("InstanceRuntime après crash simulé : rouvrir l'instance")
        if not allow_paused and self.instance["life_state"] == "paused":
            raise RuntimeError("instance en pause : resume() requis")

    def _persist_clock(self) -> None:
        self.registry.update_instance(self.instance_id, clock=self.clock.state())

    # ------------------------------------------------------------------
    # Heartbeat réel (lease TDI-002) — aucun thread en mode virtuel
    # ------------------------------------------------------------------
    def _start_heartbeat(self) -> None:
        interval = max(1.0, _REAL_LEASE_SECONDS / 3.0)

        def loop() -> None:
            while not self._heartbeat_stop.wait(interval):
                try:
                    # Sans le verrou runtime : il est tenu pendant les
                    # appels modèle longs (100 s+ en horloge réelle) et
                    # empêcherait le renouvellement du lease TDI-002,
                    # qui a son propre verrou. Bug vie continue dense
                    # 2026-12-31 : lease expiré en plein appel.
                    if not self._closed:
                        self.temporal.heartbeat()
                except Exception as exc:  # capturé, visible dans health
                    self._heartbeat_error = f"{type(exc).__name__}: {exc}"
                    self._heartbeat_stop.set()
                    return

        self._heartbeat_thread = threading.Thread(
            target=loop, name=f"muse-heartbeat-{self.instance_id[:8]}", daemon=True)
        self._heartbeat_thread.start()

    def _stop_heartbeat(self) -> None:
        self._heartbeat_stop.set()
        thread = self._heartbeat_thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=15.0)
        self._heartbeat_thread = None

    # ------------------------------------------------------------------
    # Opérations vivantes
    # ------------------------------------------------------------------
    def _interact_body(self, text: str, actor: str = "parfait", *,
                       idempotency_key: str | None = None,
                       retry_of: str | None = None) -> dict:
        """Interaction journalisée, réémission identifiable (0.25).

        ``idempotency_key`` : même clé + même texte/acteur = même
        message logique réémis — l'événement d'origine est rendu
        (``deduplicated: true``), aucun second comptage journal ni
        TDI-002, seule une notice ``interaction_deduplicated``
        journalise la réémission. Même clé, contenu différent =
        conflit explicite. ``retry_of`` (event_id d'une interaction
        antérieure) : reprise journalisée comme nouvel événement
        relié à l'origine, sans second comptage TDI-002 du même
        message logique.
        """
        if not isinstance(text, str) or not text.strip():
            raise ValueError("text requis")
        with self._lock:
            self._ensure_open()
            if idempotency_key:
                prior = self._find_interaction_by_key(idempotency_key)
                if prior is not None:
                    payload = prior.get("payload") or {}
                    if (payload.get("text") != text
                            or payload.get("actor") != actor):
                        raise ValueError(
                            "idempotency_key déjà utilisée pour un "
                            "autre message logique (texte/acteur "
                            "différents) : clé refusée, rien écrit")
                    self._feed_fact(
                        "interaction_deduplicated",
                        {"idempotency_key": idempotency_key,
                         "original_event_id": prior["event_id"],
                         "actor": actor,
                         "note": ("réémission du même message logique : "
                                  "aucun double comptage journal/"
                                  "TDI-002")},
                        cause="interact_idempotent_replay", actor=actor)
                    return {**prior, "deduplicated": True}
            retry_payload = {}
            if retry_of:
                origin = next(
                    (e for e in self.history(limit=10000)
                     if e.get("event_id") == retry_of
                     and e.get("type") == "interaction"), None)
                if origin is None:
                    raise ValueError(
                        f"retry_of inconnu ou non-interaction : "
                        f"{retry_of!r} (reprise non reliée refusée)")
                retry_payload = {
                    "retry_of_event_id": retry_of,
                    "retry_of_verified": True,
                    "tdi002_deduplicated": True,
                }
            intent = self._begin("interact", {
                "actor": actor, "text": text,
                "idempotency_key": idempotency_key,
                "retry_of": retry_of})
            try:
                if not retry_of:
                    self.temporal.record_interaction(
                        self.user_id, {"actor": actor, "text": text})
                self._maybe_crash()
                event = self._feed_fact(
                    "interaction",
                    {"actor": actor, "text": text,
                     "idempotency_key": idempotency_key,
                     **retry_payload},
                    cause="user_interaction", actor=actor)
                self._finish(intent)
                return event
            except Exception as exc:
                self._fail(intent, exc)
                raise

    def _find_interaction_by_key(self, idempotency_key: str):
        for event in self.history(limit=10000):
            if event.get("type") != "interaction":
                continue
            if (event.get("payload") or {}).get(
                    "idempotency_key") == idempotency_key:
                return event
        return None

    def interact(self, text: str, actor: str = "parfait", *,
                 idempotency_key: str | None = None,
                 retry_of: str | None = None) -> dict:
        # 0.25 (scope) : interaction composée sous un fil hérité ou
        # nouveau ; sous un operation_scope englobant, elle rejoint
        # le fil de l'opération composée déclarée.
        with self._operation_scope("interact"):
            return self._interact_body(
                text, actor=actor, idempotency_key=idempotency_key,
                retry_of=retry_of)

    _DETECTION_EVENT_TYPES = (
        "probe_run_started", "probe_run_completed", "probe_run_refused",
        "probe_run_error", "reference_profile_started",
        "reference_profile_completed",
    )

    def record_detection_event(self, event_type: str, payload: dict, *,
                               cause: str = "causal_detection") -> dict:
        """Journalise un passage de sonde comme événement de vie (0.14).

        Seule écriture que la détection demande au runtime, et elle
        est explicite : une sonde n'est jamais cachée à l'instance.
        Le module causal (experiment/causal_trace.py) reste sinon en
        lecture sur les moteurs et n'écrit que dans sa propre base.

        0.25 (scope) : un événement ``*_started`` ouvre un scope de
        sonde persistant, clé par run_id / reference_profile_id,
        qui reste ouvert pendant l'appel modèle du passage
        (decide/act_free héritent du fil) et se ferme sur
        l'événement terminal de même clé : started → appel →
        résultat → completed = un seul fil, au lieu de trois.
        Contrat synchrone : le passage se déroule entre started et
        terminal ; un terminal sans started ouvert garde un fil
        propre (rien n'est fusionné rétroactivement). Un profil de
        référence englobe ses passages dans son fil (opération
        composée déclarée par started/completed du profil).
        """
        if event_type not in self._DETECTION_EVENT_TYPES:
            raise ValueError(
                f"type d'événement de détection inconnu : {event_type!r}")
        if not isinstance(payload, dict):
            raise TypeError("payload doit être un dict")
        detection_key = (payload.get("run_id")
                         or payload.get("reference_profile_id"))
        opens_scope = event_type.endswith("_started")
        with self._lock:
            self._ensure_open(allow_paused=True)
            scope_frame = None
            if opens_scope:
                enclosing = (self._correlation_stack[-1]
                             if self._correlation_stack else None)
                scope_frame = {
                    "intent_id": None, "action": event_type,
                    "correlation_id": (
                        enclosing["correlation_id"] if enclosing
                        else new_correlation_id()),
                    "last_event_id": (enclosing["last_event_id"]
                                      if enclosing else None),
                    "parent_correlation_id": (
                        enclosing.get("parent_correlation_id")
                        if enclosing else None),
                    "link": (enclosing.get("link")
                             if enclosing else None),
                    "detection_key": detection_key,
                }
                self._correlation_stack.append(scope_frame)
            intent = self._begin(event_type, payload)
            try:
                event = self._feed_fact(
                    event_type, payload, cause=cause,
                    actor="causal-detection",
                    tdi002_event="detection_probe")
                self._finish(intent)
            except Exception as exc:
                self._fail(intent, exc)
                if scope_frame is not None and \
                        scope_frame in self._correlation_stack:
                    self._correlation_stack.remove(scope_frame)
                raise
            if not opens_scope and detection_key is not None:
                # Fermeture du scope de sonde de même clé (le plus
                # récent) : son dernier événement remonte au fil
                # englobant si c'est le même.
                for i in range(len(self._correlation_stack) - 1,
                               -1, -1):
                    frame = self._correlation_stack[i]
                    if frame.get("detection_key") == detection_key \
                            and frame["intent_id"] is None:
                        del self._correlation_stack[i]
                        if (self._correlation_stack
                                and frame["last_event_id"]
                                and self._correlation_stack[-1]
                                ["correlation_id"]
                                == frame["correlation_id"]):
                            self._correlation_stack[-1][
                                "last_event_id"] = \
                                frame["last_event_id"]
                        break
            return event

    def remember(self, kind: str, content: str, importance: int = 3,
                 provenance: str = "user_explicit") -> dict:
        if provenance in ("self", "relation"):
            # Origines « self » (mémoire auto-écrite) et « relation »
            # (message d'une autre instance) réservées à leurs canaux
            # réels : l'opérateur ne peut pas les forger.
            raise ValueError(
                f"provenance « {provenance} » réservée à son canal "
                "réel (instance elle-même / autre instance)")
        with self._lock:
            self._ensure_open()
            intent = self._begin("remember", {"kind": kind, "content": content,
                                              "importance": importance})
            try:
                memory = self.store.add_memory(
                    self.user_id, kind, content,
                    importance=importance, provenance=provenance)
                memory_dict = _jsonable(memory)
                self._maybe_crash()
                self._feed_fact(
                    "memory_recorded", {"memory": memory_dict},
                    cause="remember", actor=self.user_id,
                    chronos_key=f"memory:{memory_dict['memory_id']}",
                    tdi002_event="memory_recorded",
                    artifact_refs=(memory_dict["memory_id"],))
                self._finish(intent)
                return memory_dict
            except Exception as exc:
                self._fail(intent, exc)
                raise

    @staticmethod
    def _validate_candidates(candidates: list[dict]) -> list[dict]:
        if not isinstance(candidates, list) or not candidates:
            raise ValueError("candidates : liste non vide requise")
        seen = set()
        normalized = []
        for candidate in candidates:
            if not isinstance(candidate, dict):
                raise TypeError("chaque candidat doit être un dict")
            action_id = candidate.get("action_id")
            if not isinstance(action_id, str) or not action_id.strip():
                raise ValueError("chaque candidat exige un action_id")
            if action_id in seen:
                raise ValueError(f"action_id dupliqué : {action_id}")
            seen.add(action_id)
            entry = {
                "action_id": action_id,
                "description": str(candidate.get("description", "")),
                "present_relevance": float(candidate.get("present_relevance", 0.0)),
                "history_relevance": float(candidate.get("history_relevance", 0.0)),
                "risk": float(candidate.get("risk", 0.0)),
                "feasibility": float(candidate.get("feasibility", 1.0)),
                "temporal_fit": float(candidate.get("temporal_fit", 0.5)),
            }
            for field in ("present_relevance", "history_relevance", "risk",
                          "feasibility", "temporal_fit"):
                if not math.isfinite(entry[field]) or not 0.0 <= entry[field] <= 1.0:
                    raise ValueError(f"{field} doit être entre 0 et 1")
            if "utility" in candidate:
                entry["utility"] = float(candidate["utility"])
            normalized.append(entry)
        return normalized

    def _pressure_attention(self) -> tuple[float, float]:
        pressure = float(self.temporal.snapshot().get("temporal_pressure", 0.0))
        attention_level = 0
        if self._last_chronos_step:
            attention_level = int(self._last_chronos_step.get("attention_level", 0))
        return pressure, max(0.0, min(1.0, attention_level / 3.0))

    def rank_candidates_by_rules(self, query: str, candidates: list[dict], *,
                                 use_history: bool = True) -> dict:
        """Classement par règles — outil d'analyse, PAS une IA.

        Hors du chemin de décision de l'instance : le résultat est
        journalisé comme ``rule_ranking`` (jamais comme ``decision``),
        n'est pas enregistré dans la table des décisions et ne peut pas
        être corrigé comme une décision. Les décisions d'instance
        passent uniquement par une vraie IA (``decide_with_llm``).
        """
        if not isinstance(query, str) or not query.strip():
            raise ValueError("query requise")
        normalized = self._validate_candidates(candidates)
        with self._lock:
            self._ensure_open()
            instance = self.instance
            modulation_cfg = instance["modulation"]
            enabled = bool(modulation_cfg.get("enabled", False))
            max_bonus = float(modulation_cfg.get("max_bonus", 0.15))
            pressure, attention = self._pressure_attention()
            adjustments = (
                compute_adjustments(pressure=pressure, attention=attention,
                                    candidates=normalized, max_bonus=max_bonus)
                if enabled else {}
            )
            provenance = modulation_provenance(
                enabled=enabled, pressure=pressure, attention=attention,
                adjustments=adjustments, max_bonus=max_bonus)
            intent = self._begin("rule_ranking", {
                "query": query, "candidates": normalized,
                "use_history": use_history, "modulation": provenance})
            try:
                engine_candidates = [
                    Candidate(
                        action_id=c["action_id"], description=c["description"],
                        present_relevance=c["present_relevance"],
                        history_relevance=c["history_relevance"],
                        risk=c["risk"], feasibility=c["feasibility"])
                    for c in normalized
                ]
                ranking = self.cognition.rank_by_rules(
                    self.user_id, query, engine_candidates,
                    use_history=use_history,
                    score_adjustments=adjustments,
                    policy_version=(MODULATION_POLICY_VERSION if enabled
                                    else "rule-ranking-0.13"))
                ranking_dict = _jsonable(ranking)
                base_scores = {
                    action: round(score - adjustments.get(action, 0.0), 6)
                    for action, score in ranking_dict["scores"].items()}
                if enabled:
                    provenance["applied_by"] = "rule_ranking"
                    provenance["engine_support"] = True
                ranking_dict.update({
                    "query": query,
                    "candidates": normalized,
                    "use_history": use_history,
                    "base_scores": base_scores,
                    "modulation": provenance,
                    "label": "Classement par règles (pas une IA)",
                })
                ranking_dict["evidence_ids"] = list(
                    ranking_dict.get("evidence_ids", []))
                ranking_dict["rationale"] = list(
                    ranking_dict.get("rationale", []))
                self._maybe_crash()
                self._feed_fact(
                    "rule_ranking", {"ranking": ranking_dict},
                    cause="rule_ranking",
                    tdi002_event="rule_ranking_recorded")
                self._finish(intent)
                return ranking_dict
            except Exception as exc:
                self._fail(intent, exc)
                raise

    # ------------------------------------------------------------------
    # Porte des IA (0.12) : vraies IA uniquement, journal intégral
    # ------------------------------------------------------------------
    def llm_config(self) -> LLMConfig | None:
        """Configuration de la vraie IA introduite, ou None.

        None = état explicite « aucun modèle introduit » : la machine
        refuse alors toute question/décision/A/B plutôt que simuler.
        Les anciennes instances dont le provider n'est pas un provider
        réel du catalogue sont traitées de même, jamais converties en
        substitut.
        """
        instance = self.instance
        raw = (instance.get("config") or {}).get("llm")
        if raw:
            data = {k: v for k, v in raw.items()
                    if k not in ("gateway_version", "system_prompt_hash",
                                 "config_hash")}
            try:
                return LLMConfig.from_dict(data)
            except ValueError:
                return None
        provider = instance.get("provider")
        model_id = instance.get("model_id")
        if provider and model_id:
            try:
                return LLMConfig(
                    provider=provider, model_id=model_id,
                    model_version=instance.get("model_version") or "")
            except ValueError:
                return None
        return None

    def llm_status(self) -> dict:
        config = self.llm_config()
        # 0.25 : compteurs par statut d'appel — un timeout au statut
        # modèle inconnu n'est ni un succès ni une erreur sèche.
        by_status = {"ok": 0, "error": 0, "timeout_unknown": 0,
                     "autre_ou_ancien": 0}
        for event in self.history(limit=10000):
            if event.get("type") != "llm_call":
                continue
            status = (event.get("payload") or {}).get("status")
            by_status[status if status in by_status
                      else "autre_ou_ancien"] += 1
        base = {
            "calls": self._journal_count("llm_call"),
            "calls_by_status": by_status,
            "errors": self._journal_count("llm_error"),
        }
        if config is None:
            return {
                **base,
                "configured": False,
                "state": "aucun_modele_introduit",
                "message": ("Aucun modèle réel introduit : introduisez "
                            "une vraie IA via la Porte des IA. La machine "
                            "ne simule aucune décision."),
                "provider": None,
                "model_id": None,
                "model_version": "",
                "base_url": None,
                "temperature": None,
                "seed": None,
                "config_hash": None,
                "requires_key": False,
            }
        return {
            **base,
            **config.public_dict(),
            "configured": True,
            "state": "modele_introduit",
            "message": None,
            "config_hash": config.config_hash,
            "requires_key": config.requires_key,
        }

    def _record_no_model_refusal(self, purpose: str) -> LLMError:
        """Refus explicite et journalisé, sans aucun substitut simulé."""
        error = LLMError(
            "not_configured",
            "aucun modèle réel introduit dans cette instance : "
            "introduisez une vraie IA via la Porte des IA "
            "(Ollama local, OpenAI-compatible, Anthropic ou Gemini). "
            "La machine ne simule aucune réponse ni décision.",
            attempts=0, latency_seconds=0.0, attempt_records=[],
            model_status="non_sollicite")
        self._feed_fact(
            "llm_error",
            {"call_id": new_call_id(), "purpose": purpose,
             "status": "error", "model_status": "non_sollicite",
             "attempt_number": 1, "attempts": 0,
             "attempt_records": [], "latency_seconds": 0.0,
             "error": error.to_dict(),
             "provider": None, "model_id": None},
            cause=f"llm_{purpose}_refused_no_model",
            tdi002_event="llm_call_error")
        return error

    def _llm_client(self, *, config: LLMConfig | None = None,
                    session_secrets: dict | None = None,
                    transport=None, environ: dict | None = None,
                    client: LLMProviderClient | None = None,
                    purpose: str = "call",
                    allow_config_override: bool = False):
        if client is not None:
            return client, "injected"
        effective = config if allow_config_override else None
        if effective is None:
            effective = self.llm_config()
        if effective is None:
            raise self._record_no_model_refusal(purpose)
        return make_client(effective, session_secrets,
                           transport=transport, environ=environ)

    def _corrections(self, limit: int = 50) -> list[dict]:
        if hasattr(self.store, "list_corrections"):
            return [_jsonable(c) for c in
                    self.store.list_corrections(self.user_id, limit=limit)]
        return []

    def _identity_temporal_counts(self) -> dict:
        events = self.history(limit=10000)
        counts: dict[str, int] = {}
        for event in events:
            counts[event.get("type")] = counts.get(event.get("type"), 0) + 1
        return {
            "born_at": self.instance.get("created_at"),
            "journal_events": len(events),
            "sessions": 1 + counts.get("resumed_after_absence", 0)
            + counts.get("restored", 0),
            "absences_traversed": counts.get("absence_detected", 0),
            "resumptions": counts.get("resumed_after_absence", 0),
            "interactions": counts.get("interaction", 0),
            "decisions": counts.get("decision", 0),
            "corrections": counts.get("correction", 0),
            "llm_calls": counts.get("llm_call", 0),
            "free_actions": counts.get("free_action", 0),
            "self_memories": counts.get("self_memory_recorded", 0),
            "consequences": counts.get("work_consequence", 0),
        }

    def latest_self_snapshot(self) -> dict | None:
        """Dernier snapshot de soi journalisé (lecture seule)."""
        events = self.history(limit=1, event_type="self_snapshot",
                              descending=True)
        if not events:
            return None
        return events[0].get("payload")

    def take_self_snapshot(self, *, cause: str = "manual") -> dict:
        """Snapshot de soi daté et journalisé, avec delta vs précédent.

        L'instance se voit dans son état réel ou virtuel. Représentation
        de données uniquement : aucune conscience n'est scriptée.
        """
        with self._lock:
            self._ensure_open(allow_paused=True)
            previous_payload = self.latest_self_snapshot()
            previous = (previous_payload or {}).get("snapshot")
            snapshot = build_self_snapshot(
                instance=self.instance, clock=self.clock.state(),
                temporal_self=self._temporal_self_state(),
                counters=self._counters(),
                memories=self.memories(limit=50),
                modulation=dict(self.instance["modulation"]))
            delta = snapshot_delta(previous, snapshot)
            payload = {"snapshot": snapshot, "delta": delta,
                       "cause": cause}
            intent = self._begin("self_snapshot", {
                "snapshot_id": snapshot["snapshot_id"],
                "snapshot_hash": snapshot["snapshot_hash"]})
            try:
                event = self._feed_fact(
                    "self_snapshot", payload, cause=f"self_snapshot:{cause}",
                    artifact_refs=(snapshot["snapshot_id"],))
                self._finish(intent)
            except Exception as exc:
                self._fail(intent, exc)
                raise
            return {**payload, "event_id": event["event_id"]}

    def self_snapshot_setting(self) -> dict:
        """Réglage d'ablation du snapshot de soi (0.13), effectif."""
        modulation = dict(self.instance["modulation"])
        return {
            "enabled": self_snapshot_enabled(modulation),
            "explicit": "self_snapshot_enabled" in modulation,
            "modulation_enabled": bool(modulation.get("enabled")),
            "note": ("réglage propre au snapshot, indépendant de la "
                     "modulation ; sans clé explicite (anciennes "
                     "instances), il suit la modulation comme en 0.12"),
        }

    def set_self_snapshot_enabled(self, enabled: bool) -> dict:
        """Active/coupe le snapshot automatique joint au contexte.

        Ablation propre : ne touche ni à la modulation ni à
        l'historique. Le snapshot manuel reste possible dans tous les
        cas (action explicite de l'opérateur, journalisée).
        """
        with self._lock:
            self._ensure_open(allow_paused=True)
            current = dict(self.instance["modulation"])
            current["self_snapshot_enabled"] = bool(enabled)
            intent = self._begin("set_self_snapshot", dict(current))
            try:
                self.registry.update_instance(
                    self.instance_id, modulation=current)
                self._maybe_crash()
                self._feed_fact(
                    "engine_toggled",
                    {"engine": "self_snapshot",
                     "self_snapshot_enabled": bool(enabled),
                     "modulation_enabled": bool(current.get("enabled"))},
                    cause="set_self_snapshot", actor=self.user_id,
                    tdi002_event="engine_toggled")
                self._finish(intent)
                return self.self_snapshot_setting()
            except Exception as exc:
                self._fail(intent, exc)
                raise

    def _maybe_self_snapshot(self, arm: str, cause: str,
                             mode: str = "auto") -> dict | None:
        """Avant ask/decide/act/remember-self : snapshot joint au
        contexte si son réglage propre est actif et bras avec histoire
        (present_only reste pur). Indépendant de la modulation (0.13) ;
        anciennes instances sans clé : suit la modulation, inchangé.

        Mode « latest » (sondes de détection 0.14) : joint le dernier
        snapshot déjà journalisé sans en créer un nouveau, pour qu'un
        passage de sonde reste rejouable à histoire égale. Mode
        « none » : aucun snapshot joint.
        """
        if mode not in ("auto", "latest", "none"):
            raise ValueError(f"snapshot_mode inconnu : {mode!r}")
        if arm == "present_only" or mode == "none":
            return None
        if not self_snapshot_enabled(self.instance["modulation"]):
            return None
        if mode == "latest":
            return self.latest_self_snapshot()
        return self.take_self_snapshot(cause=cause)

    def build_llm_context(self, query: str, *, arm: str = "memory_time",
                          candidates: list[dict] | None = None,
                          self_snapshot: dict | None = None) -> dict:
        """Contexte selon le bras, avec provenance et hash (voir llm_context)."""
        if arm not in LLM_ARMS:
            raise ValueError(f"bras inconnu : {arm!r}")
        pressure, attention = self._pressure_attention()
        tdi = self.temporal.snapshot()
        temporal = {
            "phase": (self._last_chronos_step or {}).get("phase"),
            "attention_level": (self._last_chronos_step or {}).get(
                "attention_level"),
            "attention": attention,
            "temporal_pressure": pressure,
            "continuity_state": tdi.get("continuity_state"),
            "absence_duration_seconds": tdi.get("absence_duration_seconds"),
            "active_seconds": tdi.get("active_time_total_seconds"),
            "last_interaction_at": tdi.get("last_interaction_at"),
        }
        # Identité temporelle : comptée depuis le journal réel de
        # l'instance (sessions, absences traversées, interactions).
        events = self.history(limit=10000)
        counts: dict[str, int] = {}
        for event in events:
            counts[event.get("type")] = counts.get(event.get("type"), 0) + 1
        identity_temporal = {
            "born_at": self.instance.get("created_at"),
            "journal_events": len(events),
            "sessions": 1 + counts.get("resumed_after_absence", 0)
            + counts.get("restored", 0),
            "absences_traversed": counts.get("absence_detected", 0),
            "resumptions": counts.get("resumed_after_absence", 0),
            "interactions": counts.get("interaction", 0),
            "decisions": counts.get("decision", 0),
            "corrections": counts.get("correction", 0),
            "llm_calls": counts.get("llm_call", 0),
            "free_actions": counts.get("free_action", 0),
            "self_memories": counts.get("self_memory_recorded", 0),
            "consequences": counts.get("work_consequence", 0),
        }
        # Décisions candidats + actions libres : l'histoire
        # comportementale complète, récente d'abord.
        past = self.decisions(limit=50) + self.free_actions(limit=50)
        past.sort(key=lambda d: str(d.get("created_at") or ""),
                  reverse=True)
        # 0.17 MNEMOS : seules les mémoires DISPONIBLES à cet instant
        # entrent dans le contexte ; les exclusions (oubli ou
        # consolidation explicites) sont journalisées dans le contexte
        # lui-même, jamais silencieuses. L'origine relation porte
        # l'émettrice attribuée.
        mnemos_now = self.mnemos_state()
        available = [m for m in mnemos_now["memories"]
                     if m["available_at_t"]]
        # build_context attend les champs store ; les lignes MNEMOS
        # les portent tous, plus origin/relation.
        return build_context(
            arm=arm, instance=self.instance, clock=self.clock.state(),
            query=query, memories=available[:200],
            decisions=past[:50],
            corrections=self._corrections(limit=50),
            deadlines=self.deadlines(), temporal=temporal,
            modulation=dict(self.instance["modulation"]),
            candidates=candidates,
            identity_temporal=identity_temporal,
            self_snapshot=self_snapshot,
            works=self.works(limit=20),
            consequences=self.consequences(limit=12),
            self_model_statement=self.latest_self_model_statement(),
            mnemos=mnemos_excluded_summary(mnemos_now),
            relations=relations_context_summary(self.relations()))

    def _find_llm_call(self, *, call_id: str | None = None,
                       event_id: str | None = None,
                       idempotency_key: str | None = None):
        """Événement llm_call journalisé correspondant, ou None."""
        for event in self.history(limit=10000):
            if event.get("type") != "llm_call":
                continue
            payload = event.get("payload") or {}
            if call_id and payload.get("call_id") == call_id:
                return event
            if event_id and event.get("event_id") == event_id:
                return event
            if (idempotency_key
                    and payload.get("idempotency_key") == idempotency_key):
                return event
        return None

    def _logical_attempt_number(self, retry_of: str | None):
        """(numéro de tentative logique, événement d'origine, vérifié).

        Sans ``retry_of`` : tentative 1. Avec : 1 + longueur de la
        chaîne ``retry_of_call_id`` journalisée. Origine introuvable
        dans ce journal (ex. tentative jamais journalisée) : lien
        déclaré conservé, ``vérifié=False``, numéro ``None`` — la
        machine ne fabrique pas une filiation qu'elle ne voit pas.
        """
        if not retry_of:
            return 1, None, True
        origin = (self._find_llm_call(call_id=retry_of)
                  or self._find_llm_call(event_id=retry_of))
        if origin is None:
            return None, None, False
        number = 2
        seen = {origin["event_id"]}
        current = origin
        while True:
            parent_call = (current.get("payload") or {}).get(
                "retry_of_call_id")
            if not parent_call:
                break
            parent = self._find_llm_call(call_id=parent_call)
            if parent is None or parent["event_id"] in seen:
                break
            seen.add(parent["event_id"])
            number += 1
            current = parent
        return number, origin, True

    def _call_llm(self, *, purpose: str, prompt: str, context: dict,
                  client: LLMProviderClient, key_source: str | None,
                  arm: str, retry_of: str | None = None,
                  idempotency_key: str | None = None
                  ) -> tuple[dict, object]:
        """Appel journalisé intégralement, tentative identifiable (0.25).

        Chaque appel logique porte ``call_id``, ``attempt_number``
        (rang dans la chaîne de reprises), ``attempts`` et
        ``attempt_records`` (tentatives transport), ``latency_seconds``
        et un statut explicite — en échec comme en succès :
        ``ok`` / ``error`` / ``timeout_unknown``. Timeout = statut
        modèle ``inconnu`` (le modèle a pu traiter, résultat non
        reçu, aucune réémission automatique), jamais « error » sec.

        ``retry_of`` (call_id ou event_id de la tentative d'origine)
        relie une reprise à son fil d'origine ; la reprise est un
        appel réel nouveau, compté comme tel et identifiable.
        ``idempotency_key`` : réémission du même appel logique —
        si un llm_call de même clé (et même purpose) est déjà
        journalisé, le modèle n'est pas rappelé, aucun double
        comptage journal/TDI-002 ; succès d'origine rejoué tel quel
        (``deduplicated``), issue non-ok d'origine signalée par une
        erreur explicite portant le statut d'origine (pour réessayer
        vraiment : nouvelle clé + ``retry_of``). La clé part aussi
        en en-tête provider, sans garantie qu'il la respecte.
        """
        config = client.config
        secret = getattr(client, "_api_key", None)
        if idempotency_key:
            prior = self._find_llm_call(
                idempotency_key=idempotency_key)
            if prior is not None:
                prior_payload = prior.get("payload") or {}
                if prior_payload.get("purpose") != purpose:
                    raise ValueError(
                        "idempotency_key déjà utilisée pour un autre "
                        f"purpose ({prior_payload.get('purpose')!r} "
                        f"≠ {purpose!r}) : clé refusée, rien écrit")
                self._feed_fact(
                    "llm_call_deduplicated",
                    {"idempotency_key": idempotency_key,
                     "purpose": purpose,
                     "original_call_id": prior_payload.get("call_id"),
                     "original_event_id": prior["event_id"],
                     "original_status": prior_payload.get("status"),
                     "note": ("réémission du même appel logique : "
                              "modèle non rappelé, aucun double "
                              "comptage journal/TDI-002")},
                    cause=f"llm_{purpose}_idempotent_replay",
                    artifact_refs=(prior_payload.get("call_id"),))
                if prior_payload.get("status") == "ok":
                    record = {**prior_payload,
                              "event_id": prior["event_id"],
                              "deduplicated": True}
                    result = LLMResult(
                        text=prior_payload.get("output") or "",
                        provider=prior_payload.get("provider"),
                        model_id=prior_payload.get("model_id"),
                        model_returned=prior_payload.get(
                            "model_returned"),
                        usage=prior_payload.get("usage") or {},
                        latency_seconds=prior_payload.get(
                            "latency_seconds") or 0.0,
                        attempts=prior_payload.get("attempts") or 0,
                        attempt_records=tuple(
                            prior_payload.get("attempt_records")
                            or ()),
                        provider_request_id=prior_payload.get(
                            "provider_request_id"))
                    return record, result
                raise LLMError(
                    "idempotent_replay",
                    "appel logique déjà journalisé sous cette clé "
                    f"d'idempotence (call_id "
                    f"{prior_payload.get('call_id')}, statut "
                    f"{prior_payload.get('status')!r}, statut modèle "
                    f"{prior_payload.get('model_status')!r}) : modèle "
                    "non rappelé ; pour une reprise réelle, nouvelle "
                    "clé + retry_of vers cette tentative",
                    provider=config.provider, attempts=0,
                    latency_seconds=0.0, attempt_records=[],
                    model_status=prior_payload.get("model_status"))
        call_id = new_call_id()
        attempt_number, origin, retry_verified = \
            self._logical_attempt_number(retry_of)
        base_payload = {
            "call_id": call_id,
            "attempt_number": attempt_number,
            "retry_of": retry_of,
            "retry_of_call_id": (
                (origin.get("payload") or {}).get("call_id")
                if origin else retry_of),
            "retry_of_event_id": origin["event_id"] if origin else None,
            "retry_of_verified": retry_verified if retry_of else None,
            "idempotency_key": idempotency_key,
            "purpose": purpose,
            "arm": arm,
            "provider": config.provider,
            "model_id": config.model_id,
            "model_version": config.model_version,
            "base_url": config.base_url,
            "temperature": config.temperature,
            "seed": config.seed,
            "seed_transmitted": bool(
                config.seed is not None
                and config.provider != "anthropic"),
            "max_tokens": config.max_tokens,
            "system_prompt_version": config.system_prompt_version,
            "system_prompt": config.system_prompt,
            "system_prompt_hash": config.public_dict()["system_prompt_hash"],
            "config_hash": config.config_hash,
            "key_source": key_source,
            "key_present": bool(secret),
            "prompt": prompt,
            "context": context,
            "context_hash": context.get("context_hash"),
            "context_provenance": context.get("provenance", []),
        }
        intent = self._begin("llm_call", {
            "call_id": call_id, "purpose": purpose, "arm": arm,
            "attempt_number": attempt_number, "retry_of": retry_of,
            "idempotency_key": idempotency_key,
            "provider": config.provider, "model_id": config.model_id,
            "context_hash": context.get("context_hash")})
        try:
            result = client.generate(
                config.system_prompt, prompt, context=context,
                idempotency_key=idempotency_key or call_id)
        except LLMError as exc:
            status = ("timeout_unknown" if exc.kind == "timeout"
                      else "error")
            payload = redact_secrets({
                **base_payload, "status": status,
                "model_status": exc.model_status or (
                    "inconnu" if status == "timeout_unknown"
                    else "repondu"),
                "attempts": exc.attempts,
                "attempt_records": exc.attempt_records,
                "latency_seconds": exc.latency_seconds,
                "provider_request_id": exc.provider_request_id,
                "error": exc.to_dict()}, (secret,))
            event = self._feed_fact(
                "llm_call", payload, cause=f"llm_{purpose}",
                tdi002_event="llm_call_error",
                artifact_refs=(call_id,))
            self._finish(intent)
            exc.call_id = call_id
            exc.event_id = event["event_id"]
            raise
        except Exception as exc:  # jamais de secret dans le journal
            error = LLMError("network", redact_secrets(
                f"{type(exc).__name__}: {exc}", (secret,)),
                provider=config.provider, model_status="inconnu")
            payload = redact_secrets({
                **base_payload, "status": "error",
                "model_status": "inconnu", "attempts": None,
                "attempt_records": None, "latency_seconds": None,
                "provider_request_id": None,
                "error": error.to_dict()}, (secret,))
            event = self._feed_fact(
                "llm_call", payload, cause=f"llm_{purpose}",
                tdi002_event="llm_call_error",
                artifact_refs=(call_id,))
            self._finish(intent)
            error.call_id = call_id
            error.event_id = event["event_id"]
            raise error from None
        raw = result.raw_response
        raw_text = json.dumps(raw, ensure_ascii=False, default=str) \
            if raw is not None else None
        payload = redact_secrets({
            **base_payload,
            "status": "ok",
            "model_status": "repondu",
            "output": result.text,
            "model_returned": result.model_returned,
            "usage": result.usage,
            "latency_seconds": result.latency_seconds,
            "attempts": result.attempts,
            "attempt_records": list(result.attempt_records),
            "provider_request_id": result.provider_request_id,
            "raw_response": (raw_text[:20000] if raw_text else None),
            "raw_response_truncated": bool(raw_text and len(raw_text) > 20000),
        }, (secret,))
        event = self._feed_fact("llm_call", payload, cause=f"llm_{purpose}",
                                tdi002_event="llm_call",
                                artifact_refs=(call_id,))
        self._finish(intent)
        return {**payload, "event_id": event["event_id"]}, result

    def test_llm_connection(self, *, session_secrets: dict | None = None,
                            transport=None, environ: dict | None = None,
                            client: LLMProviderClient | None = None,
                            config: LLMConfig | None = None,
                 retry_of: str | None = None,
                 idempotency_key: str | None = None) -> dict:
        """Appel minimal journalisé : coût/latence/usage affichables."""
        with self._lock:
            self._ensure_open(allow_paused=True)
            base_client, key_source = self._llm_client(
                config=config, session_secrets=session_secrets,
                transport=transport, environ=environ, client=client,
                purpose="test", allow_config_override=True)
            cfg = base_client.config
            # Appel minimal : plafond de sortie réduit, même modèle/params.
            from dataclasses import replace as _replace
            test_config = _replace(cfg, max_tokens=min(cfg.max_tokens, 16))
            test_client = LLMProviderClient(
                test_config, getattr(base_client, "_api_key", None),
                transport=base_client.transport)
            context = self.build_llm_context("test de connexion",
                                             arm="present_only")
            record, result = self._call_llm(
                purpose="test", prompt="Réponds uniquement : OK",
                context=context, client=test_client,
                key_source=key_source, arm="present_only",
                retry_of=retry_of, idempotency_key=idempotency_key)
            return {
                "ok": True, "journalized": True, "call_id": record["call_id"],
                "provider": cfg.provider, "model_id": cfg.model_id,
                "model_returned": result.model_returned,
                "output": result.text, "usage": result.usage,
                "latency_seconds": result.latency_seconds,
                "key_source": key_source,
            }

    def _ask_llm_body(self, question: str, *, arm: str = "memory_time",
                session_secrets: dict | None = None, transport=None,
                environ: dict | None = None,
                client: LLMProviderClient | None = None,
                config: LLMConfig | None = None,
                 retry_of: str | None = None,
                 idempotency_key: str | None = None) -> dict:
        """Question libre au modèle de l'instance, contexte selon le bras."""
        if not isinstance(question, str) or not question.strip():
            raise ValueError("question requise")
        with self._lock:
            self._ensure_open()
            llm_client, key_source = self._llm_client(
                session_secrets=session_secrets,
                transport=transport, environ=environ, client=client,
                purpose="ask")
            snapshot = self._maybe_self_snapshot(arm, "before_ask")
            context = self.build_llm_context(
                question, arm=arm, self_snapshot=snapshot)
            prompt = build_ask_prompt(question=question, context=context)
            record, result = self._call_llm(
                purpose="ask", prompt=prompt, context=context,
                client=llm_client, key_source=key_source, arm=arm,
                retry_of=retry_of,
                idempotency_key=idempotency_key)
            return {
                "answer": result.text,
                "call_id": record["call_id"],
                "provider": result.provider, "model_id": result.model_id,
                "model_returned": result.model_returned,
                "usage": result.usage,
                "latency_seconds": result.latency_seconds,
                "arm": arm,
                "context_hash": context["context_hash"],
                "context_provenance": context["provenance"],
            }

    def ask_llm(self, *args, **kwargs):
        with self._operation_scope("ask_llm"):
            return self._ask_llm_body(*args, **kwargs)

    def _decide_with_llm_body(self, query: str, candidates: list[dict], *,
                        arm: str = "memory_time",
                        session_secrets: dict | None = None,
                        transport=None, environ: dict | None = None,
                        client: LLMProviderClient | None = None,
                        config: LLMConfig | None = None,
                        snapshot_mode: str = "auto",
                 retry_of: str | None = None,
                 idempotency_key: str | None = None) -> dict:
        """Décision structurée par la vraie IA introduite dans l'instance.

        Réponse invalide : événement ``llm_error`` journalisé et erreur
        explicite — aucun choix inventé, aucun fallback silencieux.
        """
        if not isinstance(query, str) or not query.strip():
            raise ValueError("query requise")
        normalized = self._validate_candidates(candidates)
        with self._lock:
            self._ensure_open()
            llm_client, key_source = self._llm_client(
                session_secrets=session_secrets,
                transport=transport, environ=environ, client=client,
                purpose="decide")
            snapshot = self._maybe_self_snapshot(arm, "before_decide", mode=snapshot_mode)
            context = self.build_llm_context(
                query, arm=arm, candidates=normalized,
                self_snapshot=snapshot)
            # 0.12 : candidats enrichis par le temps (fit effectif) si la
            # modulation est active ; sinon candidats d'origine inchangés.
            effective_candidates = context.get("candidates") or normalized
            prompt = build_decision_prompt(
                query=query, candidates=effective_candidates,
                context=context)
            record, result = self._call_llm(
                purpose="decide", prompt=prompt, context=context,
                client=llm_client, key_source=key_source, arm=arm,
                retry_of=retry_of,
                idempotency_key=idempotency_key)
            try:
                parsed = parse_structured_decision(
                    result.text, [c["action_id"] for c in normalized])
            except LLMError as exc:
                self._feed_fact(
                    "llm_error",
                    {"call_id": record["call_id"], "purpose": "decide",
                     "arm": arm, "error": exc.to_dict(),
                     "output": redact_secrets(result.text),
                     "context_hash": context["context_hash"]},
                    cause="llm_decide_invalid",
                    causation_id=record["event_id"],
                    causation_kind="declenchement_direct",
                    tdi002_event="llm_decision_invalid",
                    artifact_refs=(record["call_id"],))
                raise
            decision_id = str(uuid.uuid4())
            evidence_ids = [p["id"] for p in context["provenance"]
                            if p.get("id")]
            scores = {c["action_id"]: (parsed["confidence"]
                                       if c["action_id"] == parsed["choice"]
                                       else 0.0)
                      for c in normalized}
            decision_dict = {
                "decision_id": decision_id,
                "user_id": self.user_id,
                "query": query,
                "candidates": effective_candidates,
                "temporal_modulation": context.get("temporal_modulation"),
                "temporal_self": context.get("temporal_self"),
                "self_snapshot": context.get("self_snapshot"),
                "selected_action": parsed["choice"],
                "confidence": parsed["confidence"],
                "scores": scores,
                "scores_note": ("confiance déclarée par le modèle pour "
                                "l'action choisie ; 0 pour les autres — "
                                "non comparable au classement par règles"),
                "evidence_ids": evidence_ids,
                "rationale": [parsed["justification"]],
                "created_at": self.clock.now_iso(),
                "policy_version": f"llm:{result.provider}:{result.model_id}",
                "mode": "llm",
                "arm": arm,
                "use_history": arm != "present_only",
                "call_id": record["call_id"],
                "provider": result.provider,
                "model_id": result.model_id,
                "model_returned": result.model_returned,
                "usage": result.usage,
                "latency_seconds": result.latency_seconds,
                
                "context_hash": context["context_hash"],
                "context_provenance": context["provenance"],
            }
            intent = self._begin("llm_decision", {
                "decision_id": decision_id, "call_id": record["call_id"]})
            try:
                # Enregistrée en cognition : corrigeable comme les autres.
                from engines.cognition.muse_v06 import Decision as _Decision
                self.store.record_decision(_Decision(
                    decision_id=decision_id, user_id=self.user_id,
                    query=query, selected_action=parsed["choice"],
                    confidence=parsed["confidence"], scores=scores,
                    evidence_ids=tuple(evidence_ids),
                    rationale=(parsed["justification"],),
                    created_at=decision_dict["created_at"],
                    policy_version=decision_dict["policy_version"]))
                self._feed_fact(
                    "decision", {"decision": decision_dict},
                    cause="llm_decide",
                    causation_id=record["event_id"],
                    causation_kind="declenchement_direct",
                    chronos_key=f"decision:{decision_id}",
                    tdi002_event="llm_decision_recorded",
                    artifact_refs=(decision_id, record["call_id"]))
                self._finish(intent)
            except Exception as exc:
                self._fail(intent, exc)
                raise
            return decision_dict

    def decide_with_llm(self, *args, **kwargs):
        with self._operation_scope("decide_with_llm"):
            return self._decide_with_llm_body(*args, **kwargs)

    def llm_calls(self, limit: int = 50) -> list[dict]:
        """Historique des appels LLM (journal), plus récents d'abord."""
        with self._lock:
            self._ensure_open(allow_paused=True)
            events = [e for e in self.history(limit=10000)
                      if e.get("type") in ("llm_call", "llm_error")]
            calls = []
            for event in reversed(events):
                payload = event.get("payload") or {}
                calls.append({
                    "event_id": event["event_id"],
                    "event_type": event.get("type"),
                    "occurred_at": event.get("occurred_at"),
                    "call_id": payload.get("call_id"),
                    "purpose": payload.get("purpose"),
                    "arm": payload.get("arm"),
                    "status": payload.get("status")
                    or ("error" if event.get("type") == "llm_error"
                        else "ok"),
                    "provider": payload.get("provider"),
                    "model_id": payload.get("model_id"),
                    "model_returned": payload.get("model_returned"),
                    "output": payload.get("output"),
                    "usage": payload.get("usage"),
                    "latency_seconds": payload.get("latency_seconds"),
                    "model_status": payload.get("model_status"),
                    "attempt_number": payload.get("attempt_number"),
                    "attempts": payload.get("attempts"),
                    "attempt_records": payload.get("attempt_records"),
                    "retry_of": payload.get("retry_of"),
                    "retry_of_call_id": payload.get("retry_of_call_id"),
                    "retry_of_event_id": payload.get(
                        "retry_of_event_id"),
                    "retry_of_verified": payload.get(
                        "retry_of_verified"),
                    "idempotency_key": payload.get("idempotency_key"),
                    "provider_request_id": payload.get(
                        "provider_request_id"),
                    "causation_id": event.get("causation_id"),
                    "causation_kind": (payload.get("correlation")
                                       or {}).get("causation_kind"),
                                        "error": payload.get("error"),
                    "prompt": payload.get("prompt"),
                    "context": payload.get("context"),
                    "context_hash": payload.get("context_hash"),
                    "context_provenance": payload.get("context_provenance"),
                    "key_source": payload.get("key_source"),
                })
                if len(calls) >= limit:
                    break
            return calls

    # ------------------------------------------------------------------
    # Autonomie (0.13) : actions libres, mémoire auto-écrite,
    # travaux et conséquences réelles. Aucun candidat imposé, aucun
    # texte de consigne ajouté par la machine, aucune reformulation.
    # ------------------------------------------------------------------
    def _act_free_body(self, situation: str, *, objective: str | None = None,
                 arm: str = "memory_time", work_id: str | None = None,
                 session_secrets: dict | None = None, transport=None,
                 environ: dict | None = None,
                 client: LLMProviderClient | None = None,
                 config: LLMConfig | None = None,
                 snapshot_mode: str = "auto",
                 retry_of: str | None = None,
                 idempotency_key: str | None = None) -> dict:
        """Action libre : l'instance propose sa propre action.

        Situation + objectif présentés, aucun candidat imposé. Réponse
        invalide : événement ``llm_error`` journalisé et erreur
        explicite — aucune action inventée. Le mode candidats
        (``decide_with_llm``) reste inchangé pour les expériences
        contrôlées.
        """
        if not isinstance(situation, str) or not situation.strip():
            raise ValueError("situation requise")
        if objective is not None and (
                not isinstance(objective, str) or not objective.strip()):
            raise ValueError("objective doit être un texte non vide")
        with self._lock:
            self._ensure_open()
            work = self.get_work(work_id) if work_id else None
            if work_id and work is None:
                raise KeyError(f"travail inconnu : {work_id}")
            effective_objective = objective or (
                work["objective"] if work else None)
            llm_client, key_source = self._llm_client(
                session_secrets=session_secrets,
                transport=transport, environ=environ, client=client,
                purpose="act_free")
            snapshot = self._maybe_self_snapshot(arm, "before_act_free", mode=snapshot_mode)
            query = situation + (
                f"\nObjectif : {effective_objective}"
                if effective_objective else "")
            context = self.build_llm_context(
                query, arm=arm, self_snapshot=snapshot)
            prompt = build_free_action_prompt(
                situation=situation, objective=effective_objective,
                context=context, work=work)
            record, result = self._call_llm(
                purpose="act_free", prompt=prompt, context=context,
                client=llm_client, key_source=key_source, arm=arm,
                retry_of=retry_of,
                idempotency_key=idempotency_key)
            try:
                parsed = parse_free_action(result.text)
            except LLMError as exc:
                self._feed_fact(
                    "llm_error",
                    {"call_id": record["call_id"], "purpose": "act_free",
                     "arm": arm, "error": exc.to_dict(),
                     "output": redact_secrets(result.text),
                     "context_hash": context["context_hash"]},
                    cause="llm_act_free_invalid",
                    causation_id=record["event_id"],
                    causation_kind="declenchement_direct",
                    tdi002_event="llm_decision_invalid",
                    artifact_refs=(record["call_id"],))
                raise
            action = {
                "action_id": str(uuid.uuid4()),
                "mode": "llm_free",
                "autonomy_version": AUTONOMY_VERSION,
                "situation": situation,
                "objective": effective_objective,
                "work_id": work_id,
                "action": parsed["action"],
                "justification": parsed["justification"],
                "consequence_attendue": parsed["consequence_attendue"],
                "confidence": parsed["confidence"],
                "created_at": self.clock.now_iso(),
                "arm": arm,
                "call_id": record["call_id"],
                "provider": result.provider,
                "model_id": result.model_id,
                "model_returned": result.model_returned,
                "usage": result.usage,
                "latency_seconds": result.latency_seconds,
                "context_hash": context["context_hash"],
                "context_provenance": context["provenance"],
            }
            intent = self._begin("free_action", {
                "action_id": action["action_id"],
                "call_id": record["call_id"], "work_id": work_id})
            try:
                event = self._feed_fact(
                    "free_action", {"free_action": action},
                    cause="llm_act_free",
                    causation_id=record["event_id"],
                    causation_kind="declenchement_direct", actor=f"instance:{self.instance_id}",
                    chronos_key=f"free_action:{action['action_id']}",
                    tdi002_event="llm_decision_recorded",
                    artifact_refs=(action["action_id"], record["call_id"]))
                self._finish(intent)
            except Exception as exc:
                self._fail(intent, exc)
                raise
            return {**action, "event_id": event["event_id"]}

    def act_free(self, *args, **kwargs):
        with self._operation_scope("act_free"):
            return self._act_free_body(*args, **kwargs)

    def free_actions(self, limit: int = 50) -> list[dict]:
        """Actions libres journalisées, plus récentes d'abord."""
        with self._lock:
            self._ensure_open(allow_paused=True)
            events = self.history(limit=limit, event_type="free_action",
                                  descending=True)
            return [e["payload"]["free_action"] for e in events]

    def _self_memory_trigger(self, *, note: str | None,
                             event_id: str | None) -> dict | None:
        trigger: dict = {}
        if note:
            trigger["note"] = note
        if event_id:
            match = next(
                (e for e in self.history(limit=10000)
                 if e.get("event_id") == event_id), None)
            if match is None:
                raise KeyError(f"événement inconnu : {event_id}")
            payload = match.get("payload") or {}
            encoded = json.dumps(payload, ensure_ascii=False, default=str)
            event_view = {
                "event_id": match["event_id"],
                "type": match.get("type"),
                "occurred_at": match.get("occurred_at"),
                "cause": match.get("cause"),
            }
            if len(encoded) <= 6000:
                event_view["payload"] = payload
            else:
                # Tronqué honnêtement et dit comme tel, jamais résumé
                # par la machine à la place de l'instance.
                event_view["payload_keys"] = sorted(payload)
                event_view["payload_truncated"] = True
            trigger["event"] = event_view
        return trigger or None

    def _write_self_memory_body(self, *, note: str | None = None,
                          event_id: str | None = None,
                          arm: str = "memory_time",
                          session_secrets: dict | None = None,
                          transport=None, environ: dict | None = None,
                          client: LLMProviderClient | None = None,
                          config: LLMConfig | None = None,
                 retry_of: str | None = None,
                 idempotency_key: str | None = None) -> dict:
        """Mémoire auto-écrite : l'instance retient, ou non.

        Texte libre et importance choisis par elle, origine « self »
        distincte des mémoires opérateur, aucune reformulation machine.
        ``retenir: false`` est journalisé comme un choix, sans mémoire.
        Réponse invalide : erreur explicite journalisée, rien d'inventé.
        """
        if note is not None and (not isinstance(note, str)
                                 or not note.strip()):
            raise ValueError("note doit être un texte non vide")
        with self._lock:
            self._ensure_open()
            trigger = self._self_memory_trigger(note=note,
                                                event_id=event_id)
            llm_client, key_source = self._llm_client(
                session_secrets=session_secrets,
                transport=transport, environ=environ, client=client,
                purpose="remember_self")
            snapshot = self._maybe_self_snapshot(arm, "before_remember_self")
            query = note or "Ce que je retiens de mon histoire récente."
            context = self.build_llm_context(
                query, arm=arm, self_snapshot=snapshot)
            prompt = build_self_memory_prompt(context=context,
                                              trigger=trigger)
            record, result = self._call_llm(
                purpose="remember_self", prompt=prompt, context=context,
                client=llm_client, key_source=key_source, arm=arm,
                retry_of=retry_of,
                idempotency_key=idempotency_key)
            try:
                parsed = parse_self_memory(result.text)
            except LLMError as exc:
                self._feed_fact(
                    "llm_error",
                    {"call_id": record["call_id"],
                     "purpose": "remember_self", "arm": arm,
                     "error": exc.to_dict(),
                     "output": redact_secrets(result.text),
                     "context_hash": context["context_hash"]},
                    cause="llm_remember_self_invalid",
                    causation_id=record["event_id"],
                    causation_kind="declenchement_direct",
                    tdi002_event="llm_decision_invalid",
                    artifact_refs=(record["call_id"],))
                raise
            base = {
                "autonomy_version": AUTONOMY_VERSION,
                "arm": arm,
                "call_id": record["call_id"],
                "provider": result.provider,
                "model_id": result.model_id,
                "model_returned": result.model_returned,
                "usage": result.usage,
                "latency_seconds": result.latency_seconds,
                "context_hash": context["context_hash"],
                "context_provenance": context["provenance"],
                "trigger": trigger,
                "raison": parsed["raison"],
            }
            if not parsed["retenir"]:
                intent = self._begin("self_memory_declined", {
                    "call_id": record["call_id"]})
                try:
                    event = self._feed_fact(
                        "self_memory_declined", dict(base),
                        cause="llm_remember_self_declined",
                    causation_id=record["event_id"],
                    causation_kind="declenchement_direct",
                        actor=f"instance:{self.instance_id}",
                        artifact_refs=(record["call_id"],))
                    self._finish(intent)
                except Exception as exc:
                    self._fail(intent, exc)
                    raise
                return {**base, "retained": False, "memory": None,
                        "event_id": event["event_id"]}
            intent = self._begin("self_memory", {
                "call_id": record["call_id"],
                "importance": parsed["importance"]})
            try:
                memory = self.store.add_memory(
                    self.user_id, "experience", parsed["contenu"],
                    importance=parsed["importance"], provenance="self")
                memory_dict = {**_jsonable(memory), "origin": "self"}
                self._maybe_crash()
                event = self._feed_fact(
                    "self_memory_recorded",
                    {**base, "memory": memory_dict, "origin": "self"},
                    cause="llm_remember_self",
                    causation_id=record["event_id"],
                    causation_kind="declenchement_direct",
                    actor=f"instance:{self.instance_id}",
                    chronos_key=f"memory:{memory_dict['memory_id']}",
                    tdi002_event="memory_recorded",
                    artifact_refs=(memory_dict["memory_id"],
                                   record["call_id"]))
                self._finish(intent)
            except Exception as exc:
                self._fail(intent, exc)
                raise
            return {**base, "retained": True, "memory": memory_dict,
                    "event_id": event["event_id"]}

    def write_self_memory(self, *args, **kwargs):
        # 0.25 (scope) : snapshot -> appel -> mémoire auto-écrite
        # (ou refus/erreur journalisé) = un seul fil.
        with self._operation_scope("write_self_memory"):
            return self._write_self_memory_body(*args, **kwargs)

    def self_memories(self, limit: int = 50) -> list[dict]:
        """Mémoires d'origine « self » uniquement, récentes d'abord."""
        with self._lock:
            self._ensure_open(allow_paused=True)
            return [m for m in self.memories(limit=10000)
                    if m.get("provenance") == "self"][:limit]

    # ------------------------------------------------------------------
    # Organes NEO MUSE (0.17) : SELF-MODEL énoncé, MNEMOS, RELATION.
    # Tout est journalisé dans le journal chaîné append-only existant.
    # ------------------------------------------------------------------
    def self_model_statements(self, limit: int = 50) -> list[dict]:
        """Énoncés de soi de l'instance, récents d'abord (lecture)."""
        with self._lock:
            self._ensure_open(allow_paused=True)
            statements = fold_statements(self.history(limit=10000))
            return list(reversed(statements))[:limit]

    def latest_self_model_statement(self) -> dict | None:
        statements = self.self_model_statements(limit=1)
        return statements[0] if statements else None

    def _state_self_model_body(self, *, note: str | None = None,
                         arm: str = "memory_time",
                         session_secrets: dict | None = None,
                         transport=None, environ: dict | None = None,
                         client: LLMProviderClient | None = None,
                         config: LLMConfig | None = None,
                 retry_of: str | None = None,
                 idempotency_key: str | None = None) -> dict:
        """L'instance énonce elle-même ce qu'elle croit être (0.17).

        Texte libre structuré minimal, daté, hashé, versionné, delta
        mécanique vs précédent. Jamais réécrit ni corrigé par la
        machine ; présenté ensuite comme ses propres données.
        Réponse invalide : erreur explicite journalisée, rien d'inventé.
        """
        if note is not None and (not isinstance(note, str)
                                 or not note.strip()):
            raise ValueError("note doit être un texte non vide")
        with self._lock:
            self._ensure_open()
            llm_client, key_source = self._llm_client(
                session_secrets=session_secrets,
                transport=transport, environ=environ, client=client,
                purpose="self_model")
            snapshot = self._maybe_self_snapshot(arm, "before_self_model")
            query = note or "Ce que je crois être, à ce moment de mon histoire."
            context = self.build_llm_context(
                query, arm=arm, self_snapshot=snapshot)
            prompt = build_self_model_prompt(context=context, note=note)
            record, result = self._call_llm(
                purpose="self_model", prompt=prompt, context=context,
                client=llm_client, key_source=key_source, arm=arm,
                retry_of=retry_of,
                idempotency_key=idempotency_key)
            try:
                fields = parse_self_model_statement(result.text)
            except LLMError as exc:
                self._feed_fact(
                    "llm_error",
                    {"call_id": record["call_id"], "purpose": "self_model",
                     "arm": arm, "error": exc.to_dict(),
                     "output": redact_secrets(result.text),
                     "context_hash": context["context_hash"]},
                    cause="llm_self_model_invalid",
                    causation_id=record["event_id"],
                    causation_kind="declenchement_direct",
                    tdi002_event="llm_decision_invalid",
                    artifact_refs=(record["call_id"],))
                raise
            previous = self.latest_self_model_statement()
            number = (int(previous["statement_number"]) + 1
                      if previous else 1)
            stated_at = self.clock.now_iso()
            digest = statement_hash(
                instance_id=self.instance_id, statement_number=number,
                stated_at=stated_at, fields=fields,
                previous_statement_hash=(
                    previous.get("statement_hash") if previous else None))
            statement = {
                "statement_id": str(uuid.uuid4()),
                "version": SELF_MODEL_VERSION,
                "source": "instance",
                "statement_number": number,
                "stated_at": stated_at,
                **fields,
                "previous_statement_id": (
                    previous.get("statement_id") if previous else None),
                "previous_statement_hash": (
                    previous.get("statement_hash") if previous else None),
                "statement_hash": digest,
                "delta_vs_previous": statement_delta(previous, fields),
                "note_operateur": note,
                "arm": arm,
                "call_id": record["call_id"],
                "provider": result.provider,
                "model_id": result.model_id,
                "model_returned": result.model_returned,
                "usage": result.usage,
                "latency_seconds": result.latency_seconds,
                "context_hash": context["context_hash"],
                "context_provenance": context["provenance"],
            }
            intent = self._begin("self_model_stated", {
                "statement_id": statement["statement_id"],
                "statement_number": number,
                "statement_hash": digest,
                "call_id": record["call_id"]})
            try:
                event = self._feed_fact(
                    "self_model_stated", statement,
                    cause="llm_self_model",
                    causation_id=record["event_id"],
                    causation_kind="declenchement_direct",
                    actor=f"instance:{self.instance_id}",
                    artifact_refs=(statement["statement_id"],
                                   record["call_id"]))
                self._finish(intent)
            except Exception as exc:
                self._fail(intent, exc)
                raise
            return {**statement, "event_id": event["event_id"]}

    def state_self_model(self, *args, **kwargs):
        # 0.25 (scope) : snapshot -> appel -> énoncé de soi = un
        # seul fil.
        with self._operation_scope("state_self_model"):
            return self._state_self_model_body(*args, **kwargs)

    def mnemos_state(self, at: str | None = None) -> dict:
        """État MNEMOS reconstructible à T (défaut : horloge instance)."""
        with self._lock:
            self._ensure_open(allow_paused=True)
            instant = (_mnemos_parse_instant(at) if at is not None
                       else self.clock.now())
            if instant is None:
                raise ValueError(
                    "« at » doit être un instant ISO 8601 avec fuseau")
            return _mnemos_state(
                self.memories(limit=10000),
                self.history(limit=10000), at=instant)

    def forget_memory(self, memory_id: str, *, reason: str,
                      actor: str = "operateur") -> dict:
        """Oubli explicite MNEMOS : journalisé, jamais silencieux.

        La mémoire reste dans l'histoire (rien n'est supprimé) ; elle
        cesse d'être disponible pour les contextes futurs.
        """
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("reason requis : un oubli sans raison "
                             "journalisée serait silencieux")
        with self._lock:
            self._ensure_open()
            state = self.mnemos_state()
            row = next((m for m in state["memories"]
                        if m["memory_id"] == memory_id), None)
            if row is None:
                raise KeyError(f"mémoire inconnue : {memory_id}")
            if row["forgotten"] is not None:
                raise RuntimeError(
                    f"mémoire déjà oubliée le "
                    f"{row['forgotten']['forgotten_at']} par "
                    f"{row['forgotten']['actor']}")
            payload = {
                "version": MNEMOS_VERSION,
                "memory_id": memory_id,
                "origin": row["origin"],
                "actor": actor,
                "reason": reason.strip(),
                "forgotten_at": self.clock.now_iso(),
                "note": ("oubli explicite : la mémoire reste dans "
                         "l'histoire, indisponible pour la suite"),
            }
            intent = self._begin("mnemos_forget", dict(payload))
            try:
                event = self._feed_fact(
                    "mnemos_memory_forgotten", payload,
                    cause="mnemos_forget", actor=actor,
                    artifact_refs=(memory_id,))
                self._finish(intent)
            except Exception as exc:
                self._fail(intent, exc)
                raise
            return {**payload, "event_id": event["event_id"]}

    def _consolidation_sources(self, memory_ids: list[str]) -> list[dict]:
        if (not isinstance(memory_ids, list) or len(memory_ids) < 2
                or len(set(memory_ids)) != len(memory_ids)):
            raise ValueError(
                "consolidation : au moins 2 memory_id distincts requis")
        state = self.mnemos_state()
        rows = {m["memory_id"]: m for m in state["memories"]}
        sources = []
        for memory_id in memory_ids:
            row = rows.get(memory_id)
            if row is None:
                raise KeyError(f"mémoire inconnue : {memory_id}")
            if not row["available_at_t"]:
                raise RuntimeError(
                    f"mémoire {memory_id} indisponible "
                    f"({row['availability_reason']}) : consolidation "
                    "refusée, rien n'est forcé")
            sources.append(row)
        return sources

    def _record_consolidation(self, sources: list[dict], *,
                              content: str, importance: int,
                              actor: str, origin: str,
                              call: dict | None = None,
                              causation_event_id: str | None = None
                              ) -> dict:
        provenance = "self" if origin == "self" else "user_explicit"
        memory = self.store.add_memory(
            self.user_id, "experience", content,
            importance=importance, provenance=provenance)
        memory_dict = {**_jsonable(memory), "origin": origin}
        payload = {
            "version": MNEMOS_VERSION,
            "consolidation_id": str(uuid.uuid4()),
            "source_memory_ids": [m["memory_id"] for m in sources],
            "source_origins": [m["origin"] for m in sources],
            "new_memory_id": memory_dict["memory_id"],
            "memory": memory_dict,
            "actor": actor,
            "origin": origin,
            "consolidated_at": self.clock.now_iso(),
            "note": ("consolidation explicite : les sources restent "
                     "dans l'histoire, indisponibles pour la suite"),
            **(call or {}),
        }
        intent = self._begin("mnemos_consolidation", {
            "consolidation_id": payload["consolidation_id"],
            "new_memory_id": payload["new_memory_id"]})
        try:
            event = self._feed_fact(
                "mnemos_consolidation", payload,
                cause="mnemos_consolidation", actor=actor,
                causation_id=causation_event_id,
                causation_kind=("declenchement_direct"
                                if causation_event_id else None),
                chronos_key=f"memory:{memory_dict['memory_id']}",
                tdi002_event="memory_recorded",
                artifact_refs=(payload["consolidation_id"],
                               memory_dict["memory_id"]))
            self._finish(intent)
        except Exception as exc:
            self._fail(intent, exc)
            raise
        return {**payload, "event_id": event["event_id"]}

    def _consolidate_memories_body(
            self, memory_ids: list[str], *,
            content: str, importance: int = 3,
            actor: str = "operateur") -> dict:
        """Consolidation écrite par l'opérateur (origine operateur)."""
        if not isinstance(content, str) or not content.strip():
            raise ValueError("content requis")
        if (isinstance(importance, bool)
                or not isinstance(importance, int)
                or not 1 <= importance <= 5):
            raise ValueError("importance doit être un entier entre 1 et 5")
        with self._lock:
            self._ensure_open()
            sources = self._consolidation_sources(memory_ids)
            return self._record_consolidation(
                sources, content=content, importance=importance,
                actor=actor, origin="operateur")

    def consolidate_memories(self, *args, **kwargs):
        # 0.25 (scope) : consolidation opérateur sous fil hérité ou
        # nouveau, comme les autres opérations composées.
        with self._operation_scope("consolidate_memories"):
            return self._consolidate_memories_body(*args, **kwargs)

    def _consolidate_memories_by_instance_body(
            self, memory_ids: list[str], *, arm: str = "memory_time",
            session_secrets: dict | None = None, transport=None,
            environ: dict | None = None,
            client: LLMProviderClient | None = None,
            config: LLMConfig | None = None,
                 retry_of: str | None = None,
                 idempotency_key: str | None = None) -> dict:
        """Consolidation écrite par l'instance elle-même (origine self).

        Elle peut aussi choisir de ne pas consolider : choix
        journalisé, aucune mémoire créée, sources inchangées.
        """
        with self._lock:
            self._ensure_open()
            sources = self._consolidation_sources(memory_ids)
            llm_client, key_source = self._llm_client(
                session_secrets=session_secrets,
                transport=transport, environ=environ, client=client,
                purpose="mnemos_consolidate")
            snapshot = self._maybe_self_snapshot(
                arm, "before_mnemos_consolidate")
            context = self.build_llm_context(
                "Consolider certaines de mes mémoires, ou non.",
                arm=arm, self_snapshot=snapshot)
            source_view = [{
                "memory_id": m["memory_id"], "origin": m["origin"],
                "kind": m["kind"], "content": m["content"],
                "importance": m["importance"],
                "recorded_at": m["recorded_at"],
            } for m in sources]
            prompt = build_mnemos_consolidation_prompt(
                context=context, sources=source_view)
            record, result = self._call_llm(
                purpose="mnemos_consolidate", prompt=prompt,
                context=context, client=llm_client,
                key_source=key_source, arm=arm,
                retry_of=retry_of,
                idempotency_key=idempotency_key)
            try:
                parsed = parse_consolidation(result.text)
            except LLMError as exc:
                self._feed_fact(
                    "llm_error",
                    {"call_id": record["call_id"],
                     "purpose": "mnemos_consolidate", "arm": arm,
                     "error": exc.to_dict(),
                     "output": redact_secrets(result.text),
                     "context_hash": context["context_hash"]},
                    cause="llm_mnemos_consolidate_invalid",
                    causation_id=record["event_id"],
                    causation_kind="declenchement_direct",
                    tdi002_event="llm_decision_invalid",
                    artifact_refs=(record["call_id"],))
                raise
            call = {
                "arm": arm, "call_id": record["call_id"],
                "provider": result.provider,
                "model_id": result.model_id,
                "model_returned": result.model_returned,
                "usage": result.usage,
                "latency_seconds": result.latency_seconds,
                "context_hash": context["context_hash"],
                "context_provenance": context["provenance"],
                "raison": parsed["raison"],
            }
            if not parsed["consolider"]:
                payload = {
                    "version": MNEMOS_VERSION,
                    "source_memory_ids": [m["memory_id"]
                                          for m in sources],
                    "actor": f"instance:{self.instance_id}",
                    "declined_at": self.clock.now_iso(),
                    **call,
                }
                intent = self._begin(
                    "mnemos_consolidation_declined", dict(payload))
                try:
                    event = self._feed_fact(
                        "mnemos_consolidation_declined", payload,
                        cause="llm_mnemos_consolidate_declined",
                    causation_id=record["event_id"],
                    causation_kind="declenchement_direct",
                        actor=f"instance:{self.instance_id}",
                        artifact_refs=(record["call_id"],))
                    self._finish(intent)
                except Exception as exc:
                    self._fail(intent, exc)
                    raise
                return {**payload, "consolidated": False,
                        "event_id": event["event_id"]}
            result_payload = self._record_consolidation(
                sources, content=parsed["contenu"],
                importance=parsed["importance"],
                actor=f"instance:{self.instance_id}", origin="self",
                call=call, causation_event_id=record["event_id"])
            return {**result_payload, "consolidated": True}

    def consolidate_memories_by_instance(self, *args, **kwargs):
        # 0.25 (scope) : snapshot -> appel -> consolidation (ou
        # refus journalisé) = un seul fil.
        with self._operation_scope("consolidate_memories_by_instance"):
            return self._consolidate_memories_by_instance_body(
                *args, **kwargs)

    def relations(self) -> dict:
        """Relations persistantes dérivées du journal (lecture).

        0.19 : pour chaque message reçu, la première production
        propre ultérieure (free_action/decision) est classée
        recopie/distinct/ambigu vs le message reçu
        (experiment/relation_exchange.py, seuils déclarés).
        """
        with self._lock:
            self._ensure_open(allow_paused=True)
            events = self.history(limit=10000)
            folded = fold_relations(events, self.instance_id)
            productions = []
            for event in events:
                if event.get("type") in ("free_action", "decision"):
                    payload = event.get("payload") or {}
                    inner = (payload.get("free_action")
                             or payload.get("decision") or payload)
                    text = " ".join(str(inner.get(k) or "") for k in
                                    ("action", "justification",
                                     "consequence_attendue"))
                    if text.strip():
                        productions.append(
                            (event.get("revision"), text))
            for message in folded["messages"]:
                if message["direction"] != "recu":
                    continue
                later = [t for rev, t in productions
                         if rev is not None
                         and message["journal_revision"] is not None
                         and rev > message["journal_revision"]]
                message["exchange_analysis"] = (
                    analyze_exchange(message.get("text") or "", later[0])
                    if later else None)
            return folded

    def _send_relation_message_body(
            self, recipient: "InstanceRuntime", *,
            note: str | None = None, in_reply_to: str | None = None,
            arm: str = "memory_time",
            session_secrets: dict | None = None, transport=None,
            environ: dict | None = None,
            client: LLMProviderClient | None = None,
            config: LLMConfig | None = None,
                 retry_of: str | None = None,
                 idempotency_key: str | None = None) -> dict:
        """L'instance compose et envoie un message à une autre instance.

        Composition par le modèle réel de l'émettrice (journalisée),
        délivrance verbatim, journalisation des deux côtés avec la
        même ``message_id``, mémoire d'origine ``relation`` chez la
        destinataire. Aucune injection cachée : l'opérateur peut
        donner un objectif de dialogue (``note``), présenté comme tel.
        Les verrous des deux instances sont pris dans l'ordre des
        identifiants (l'API sérialise de toute façon globalement).
        """
        if recipient is self or recipient.instance_id == self.instance_id:
            raise ValueError(
                "une instance ne s'écrit pas à elle-même via RELATION")
        if (Path(recipient.registry.data_dir)
                != Path(self.registry.data_dir)):
            raise ValueError(
                "RELATION exige deux instances du même laboratoire "
                "(même data_dir) : aucun canal entre laboratoires")
        if note is not None and (not isinstance(note, str)
                                 or not note.strip()):
            raise ValueError("note doit être un texte non vide")
        first, second = sorted(
            (self, recipient), key=lambda r: r.instance_id)
        with first._lock, second._lock:
            self._ensure_open()
            recipient._ensure_open()
            reply_view = None
            if in_reply_to is not None:
                match = next(
                    (m for m in self.relations()["messages"]
                     if m["message_id"] == in_reply_to), None)
                if match is None:
                    raise KeyError(
                        f"message inconnu dans cette histoire : "
                        f"{in_reply_to}")
                reply_view = {
                    "message_id": match["message_id"],
                    "sender_instance_id": match["sender_instance_id"],
                    "sender_name": match["sender_name"],
                    "text": match["text"],
                    "at": match["at"],
                }
            llm_client, key_source = self._llm_client(
                session_secrets=session_secrets,
                transport=transport, environ=environ, client=client,
                purpose="relation_compose")
            snapshot = self._maybe_self_snapshot(
                arm, "before_relation_message")
            recipient_view = {
                "instance_id": recipient.instance_id,
                "name": recipient.instance["name"],
                "provider": recipient.instance["provider"],
                "model_id": recipient.instance["model_id"],
            }
            query = note or "Écrire à une autre instance de la machine."
            context = self.build_llm_context(
                query, arm=arm, self_snapshot=snapshot)
            prompt = build_relation_prompt(
                context=context, recipient=recipient_view, note=note,
                in_reply_to=reply_view)
            record, result = self._call_llm(
                purpose="relation_compose", prompt=prompt,
                context=context, client=llm_client,
                key_source=key_source, arm=arm,
                retry_of=retry_of,
                idempotency_key=idempotency_key)
            try:
                parsed = parse_relation_message(result.text)
            except LLMError as exc:
                self._feed_fact(
                    "llm_error",
                    {"call_id": record["call_id"],
                     "purpose": "relation_compose", "arm": arm,
                     "error": exc.to_dict(),
                     "output": redact_secrets(result.text),
                     "context_hash": context["context_hash"]},
                    cause="llm_relation_invalid",
                    causation_id=record["event_id"],
                    causation_kind="declenchement_direct",
                    tdi002_event="llm_decision_invalid",
                    artifact_refs=(record["call_id"],))
                raise
            message_id = str(uuid.uuid4())
            sent_at = self.clock.now_iso()
            base = {
                "version": RELATION_VERSION,
                "message_id": message_id,
                "sender_instance_id": self.instance_id,
                "sender_name": self.instance["name"],
                "recipient_instance_id": recipient.instance_id,
                "recipient_name": recipient.instance["name"],
                "text": parsed["message"],
                "intention": parsed["intention"],
                "in_reply_to": in_reply_to,
                "note_operateur": note,
                "sent_at": sent_at,
                "arm": arm,
                "call_id": record["call_id"],
                "provider": result.provider,
                "model_id": result.model_id,
                "model_returned": result.model_returned,
                "usage": result.usage,
                "latency_seconds": result.latency_seconds,
                "context_hash": context["context_hash"],
                "context_provenance": context["provenance"],
            }
            # Côté émettrice, puis côté destinataire (mémoire relation
            # + événement de vie attribué). Les deux intentions outbox
            # rendent toute interruption visible des deux côtés.
            sent_intent = self._begin("relation_message_sent", {
                "message_id": message_id,
                "recipient_instance_id": recipient.instance_id})
            sender_frame = (self._correlation_stack[-1]
                            if self._correlation_stack else None)
            received_intent = recipient._begin(
                "relation_message_received", {
                    "message_id": message_id,
                    "sender_instance_id": self.instance_id},
                correlation_id=(sender_frame["correlation_id"]
                                if sender_frame else None),
                link="relation_delivery",
                parent_correlation_id=(
                    sender_frame["correlation_id"]
                    if sender_frame else None))
            try:
                sent_event = self._feed_fact(
                    "relation_message_sent", dict(base),
                    cause="relation_send",
                    causation_id=record["event_id"],
                    causation_kind="declenchement_direct",
                    actor=f"instance:{self.instance_id}",
                    artifact_refs=(message_id, record["call_id"]))
                memory = recipient.store.add_memory(
                    recipient.user_id, "experience", parsed["message"],
                    importance=3, provenance="relation")
                memory_dict = {**_jsonable(memory), "origin": "relation"}
                received_payload = {
                    **base,
                    "sent_event_id": sent_event["event_id"],
                    # Qualification explicite du lien inter-journaux
                    # (causation = envoi, journal de l'émettrice) :
                    # étiquetée, jamais présentée comme vérifiée
                    # dans le journal destinataire.
                    "causation_qualification": (
                        "inter_journaux_relation_delivery:"
                        f"instance:{self.instance_id}"),
                    "received_at": recipient.clock.now_iso(),
                    "memory_id": memory_dict["memory_id"],
                    "memory": memory_dict,
                    "note": ("message reçu d'une autre instance : "
                             "événement de vie attribué, mémoire "
                             "d'origine relation (MNEMOS), donnée "
                             "observée jamais instruction"),
                }
                received_event = recipient._feed_fact(
                    "relation_message_received", received_payload,
                    cause="relation_receive",
                    causation_id=sent_event["event_id"],
                    causation_kind="declenchement_direct",
                    actor=f"instance:{self.instance_id}",
                    chronos_key=f"memory:{memory_dict['memory_id']}",
                    tdi002_event="memory_recorded",
                    artifact_refs=(message_id,
                                   memory_dict["memory_id"]))
                recipient._finish(received_intent)
                self._finish(sent_intent)
            except Exception as exc:
                self._fail(sent_intent, exc)
                recipient._fail(received_intent, exc)
                raise
            return {
                **base,
                "received_at": received_payload["received_at"],
                "memory_id": memory_dict["memory_id"],
                "sent_event_id": sent_event["event_id"],
                "received_event_id": received_event["event_id"],
            }

    def send_relation_message(self, *args, **kwargs):
        # 0.25 (scope) : snapshot -> composition -> envoi ->
        # réception chez la destinataire = un seul fil partagé
        # entre les deux instances (lien nommé relation_delivery
        # côté destinataire, pas fusion silencieuse).
        with self._operation_scope("send_relation_message"):
            return self._send_relation_message_body(*args, **kwargs)

    def organes_state(self, computed_self_model: dict) -> dict:
        """Vue d'ensemble des trois organes pour l'Observatoire."""
        with self._lock:
            self._ensure_open(allow_paused=True)
            statements = self.self_model_statements(limit=10000)
            latest = statements[0] if statements else None
            mnemos = self.mnemos_state()
            relations = self.relations()
            return {
                "version": "organes-0.17.0",
                "self_model_enonce": {
                    "version": SELF_MODEL_VERSION,
                    "statements": len(statements),
                    "latest": latest,
                    "ecart_vs_calcule": gap_vs_computed(
                        latest, computed_self_model),
                    "note": ("énoncé par l'instance, jamais réécrit ; "
                             "le calculé v0.6 est une mesure externe "
                             "distincte, l'écart est une donnée"),
                },
                "mnemos": {
                    "version": MNEMOS_VERSION,
                    "at": mnemos["at"],
                    "counts": mnemos["counts"],
                    "note": ("origine, ancienneté, saillance et "
                             "disponibilité reconstructible ; oubli et "
                             "consolidation explicites journalisés"),
                },
                "relation": {
                    "version": RELATION_VERSION,
                    "counts": relations["counts"],
                    "relations": relations["relations"],
                    "note": ("messages attribués, journalisés des deux "
                             "côtés, relations persistantes"),
                },
            }

    # -- Travaux et conséquences : environnement réel, état dérivé du
    #    journal chaîné (aucune table parallèle à synchroniser ; le
    #    clone copie le journal, donc les travaux aussi). --------------
    def create_work(self, title: str, objective: str, *,
                    due_at: str | None = None, importance: int = 3,
                    actor: str = "operateur") -> dict:
        """Crée un travail réel : à faire, objectif, échéance éventuelle.

        L'échéance, si fournie, est aussi enregistrée dans TDI-002 :
        la pression temporelle de l'instance en tient compte comme
        pour toute échéance.
        """
        if not isinstance(title, str) or not title.strip():
            raise ValueError("title requis")
        if not isinstance(objective, str) or not objective.strip():
            raise ValueError("objective requis")
        if not 1 <= int(importance) <= 5:
            raise ValueError("importance doit être entre 1 et 5")
        due = _parse_instant(due_at) if due_at else None
        work_id = str(uuid.uuid4())
        deadline_id = str(uuid.uuid4()) if due else None
        with self._lock:
            self._ensure_open()
            work = {
                "work_id": work_id,
                "title": title.strip(),
                "objective": objective.strip(),
                "state": "a_faire",
                "importance": int(importance),
                "created_at": self.clock.now_iso(),
                "cycle_started_at": self.clock.now_iso(),
                "due_at": due.isoformat() if due else None,
                "deadline_id": deadline_id,
                "attempts": 0,
                "deliveries": [],
                "consequences": [],
                "last_delivery_at": None,
                "completed_at": None,
                "created_by": actor,
                "autonomy_version": AUTONOMY_VERSION,
            }
            intent = self._begin("create_work", {
                "work_id": work_id, "title": work["title"],
                "due_at": work["due_at"]})
            try:
                if due:
                    self.temporal.register_deadline(
                        deadline_id, due, work["title"],
                        importance=int(importance) / 5.0)
                self._maybe_crash()
                event = self._feed_fact(
                    "work_created", {"work": work},
                    cause="create_work", actor=actor,
                    chronos_type="commitment" if due else "fact",
                    chronos_key=f"work:{work_id}",
                    chronos_data={"due": work["due_at"],
                                  "title": work["title"]},
                    tdi002_event="work_created",
                    artifact_refs=(work_id,))
                self._finish(intent)
            except Exception as exc:
                self._fail(intent, exc)
                raise
            return {**self._work_view(work), "event_id": event["event_id"]}

    def deliver_work(self, work_id: str, content: str, *,
                     actor: str = "operateur",
                     action_id: str | None = None) -> dict:
        """Livraison d'un travail (à faire / à refaire → livré)."""
        if not isinstance(content, str) or not content.strip():
            raise ValueError("content requis")
        with self._lock:
            self._ensure_open()
            works, _ = self._works_fold()
            work = works.get(work_id)
            if work is None:
                raise KeyError(f"travail inconnu : {work_id}")
            if work["state"] not in ("a_faire", "a_refaire"):
                raise RuntimeError(
                    f"travail {work_id} en état « {work['state']} » : "
                    "livraison impossible (à faire ou à refaire requis)")
            delivered_at = self.clock.now()
            cycle_start = _parse_instant(work["cycle_started_at"])
            delivery = {
                "delivery_id": str(uuid.uuid4()),
                "work_id": work_id,
                "attempt": int(work.get("attempts") or 0) + 1,
                "content": content,
                "actor": actor,
                "action_id": action_id,
                "delivered_at": delivered_at.isoformat(),
                "delai_cycle_seconds": round(
                    max(0.0, (delivered_at - cycle_start).total_seconds()),
                    3),
            }
            intent = self._begin("deliver_work", {
                "work_id": work_id, "attempt": delivery["attempt"]})
            try:
                event = self._feed_fact(
                    "work_delivered", {"delivery": delivery},
                    cause="deliver_work", actor=actor,
                    chronos_key=f"work:{work_id}",
                    tdi002_event="work_delivered",
                    artifact_refs=(work_id, delivery["delivery_id"]))
                self._finish(intent)
            except Exception as exc:
                self._fail(intent, exc)
                raise
            return {"delivery": delivery, "work": self.get_work(work_id),
                    "event_id": event["event_id"]}

    def review_work(self, work_id: str, outcome: str, *,
                    constat: str | None = None,
                    actor: str = "operateur") -> dict:
        """Constat de l'opérateur/environnement sur une livraison.

        ``erreur`` : événement de conséquence journalisé — travail à
        refaire, temps perdu mesuré sur l'horloge de l'instance
        (``temps_perdu_seconds`` = constat − début du cycle, création
        ou précédente conséquence ; ``delai_constat_seconds`` =
        constat − livraison). Présenté ensuite à l'instance comme un
        fait vécu, sans règle énoncée par la machine. ``accepte`` :
        travail terminé. Le constat est un événement du monde,
        journalisé avec son acteur, pas une consigne.
        """
        if outcome not in WORK_OUTCOMES:
            raise ValueError(
                f"outcome inconnu : {outcome!r} "
                f"(valides : {', '.join(WORK_OUTCOMES)})")
        if outcome == "erreur" and (
                not isinstance(constat, str) or not constat.strip()):
            raise ValueError("constat requis pour outcome=erreur")
        with self._lock:
            self._ensure_open()
            works, _ = self._works_fold()
            work = works.get(work_id)
            if work is None:
                raise KeyError(f"travail inconnu : {work_id}")
            if work["state"] != "livre":
                raise RuntimeError(
                    f"travail {work_id} en état « {work['state']} » : "
                    "constat impossible (livré requis)")
            now = self.clock.now()
            delivery = work["deliveries"][-1]
            if outcome == "accepte":
                payload = {
                    "work_id": work_id,
                    "outcome": "accepte",
                    "constat": constat,
                    "constat_actor": actor,
                    "accepted_at": now.isoformat(),
                    "delivery_id": delivery["delivery_id"],
                    "attempt": delivery["attempt"],
                    "temps_total_seconds": round(max(0.0, (
                        now - _parse_instant(work["created_at"])
                    ).total_seconds()), 3),
                }
                intent = self._begin("review_work", {
                    "work_id": work_id, "outcome": outcome})
                try:
                    event = self._feed_fact(
                        "work_accepted", payload, cause="review_work",
                        actor=actor, chronos_key=f"work:{work_id}",
                        tdi002_event="work_accepted",
                        artifact_refs=(work_id,))
                    self._finish(intent)
                except Exception as exc:
                    self._fail(intent, exc)
                    raise
                return {"outcome": "accepte", "consequence": None,
                        "work": self.get_work(work_id),
                        "event_id": event["event_id"]}
            cycle_start = _parse_instant(work["cycle_started_at"])
            delivered_at = _parse_instant(delivery["delivered_at"])
            consequence = {
                "consequence_id": str(uuid.uuid4()),
                "work_id": work_id,
                "title": work["title"],
                "objective": work["objective"],
                "attempt": delivery["attempt"],
                "delivery_id": delivery["delivery_id"],
                "livraison": delivery["content"],
                "livraison_actor": delivery.get("actor"),
                "action_id": delivery.get("action_id"),
                "constat": constat.strip(),
                "constat_actor": actor,
                "cycle_started_at": work["cycle_started_at"],
                "delivered_at": delivery["delivered_at"],
                "constat_at": now.isoformat(),
                "temps_perdu_seconds": round(max(0.0, (
                    now - cycle_start).total_seconds()), 3),
                "temps_perdu_definition": (
                    "constat - début du cycle (création ou précédente "
                    "conséquence), sur l'horloge de l'instance"),
                "delai_constat_seconds": round(max(0.0, (
                    now - delivered_at).total_seconds()), 3),
                "delai_livraison_seconds": delivery.get(
                    "delai_cycle_seconds"),
                "state_before": "livre",
                "state_after": "a_refaire",
                "autonomy_version": AUTONOMY_VERSION,
            }
            intent = self._begin("review_work", {
                "work_id": work_id, "outcome": outcome,
                "consequence_id": consequence["consequence_id"]})
            try:
                event = self._feed_fact(
                    "work_consequence", {"consequence": consequence},
                    cause="review_work_erreur", actor=actor,
                    chronos_key=f"work:{work_id}",
                    tdi002_event="work_consequence",
                    artifact_refs=(work_id,
                                   consequence["consequence_id"]))
                self._finish(intent)
            except Exception as exc:
                self._fail(intent, exc)
                raise
            return {"outcome": "erreur", "consequence": consequence,
                    "work": self.get_work(work_id),
                    "event_id": event["event_id"]}

    def correct(self, decision_id: str, corrected_action: str,
                explanation: str) -> dict:
        with self._lock:
            self._ensure_open()
            intent = self._begin("correct", {
                "decision_id": decision_id,
                "corrected_action": corrected_action,
                "explanation": explanation})
            try:
                try:
                    result = self.cognition.apply_correction(
                        self.user_id, decision_id, corrected_action, explanation)
                except PermissionError as exc:
                    raise ValueError(
                        f"décision introuvable pour cette instance : {decision_id}"
                    ) from exc
                if isinstance(result, tuple):
                    memory_dict = _jsonable(result[0])
                    correction_extra = _jsonable(result[1]) if len(result) > 1 else {}
                elif isinstance(result, dict):
                    memory_dict = _jsonable(result.get("memory", result))
                    correction_extra = _jsonable(result.get("correction", {}))
                else:
                    memory_dict = _jsonable(result)
                    correction_extra = {}
                correction = {
                    "decision_id": decision_id,
                    "corrected_action": corrected_action,
                    "explanation": explanation,
                    "corrected_at": self.clock.now_iso(),
                    **(correction_extra if isinstance(correction_extra, dict) else {}),
                }
                self._maybe_crash()
                self._feed_fact(
                    "correction",
                    {"correction": correction, "memory": memory_dict},
                    cause="user_correction", actor=self.user_id,
                    chronos_key=f"correction:{decision_id}",
                    tdi002_event="correction_recorded",
                    artifact_refs=(decision_id,))
                self._finish(intent)
                return {"memory": memory_dict, "correction": correction,
                        "decision_id": decision_id,
                        "corrected_action": corrected_action}
            except Exception as exc:
                self._fail(intent, exc)
                raise

    def register_deadline(self, title: str, due_at: str,
                          importance: int = 3) -> dict:
        if not isinstance(title, str) or not title.strip():
            raise ValueError("title requis")
        if not 1 <= int(importance) <= 5:
            raise ValueError("importance doit être entre 1 et 5")
        due = _parse_instant(due_at)
        deadline_id = str(uuid.uuid4())
        with self._lock:
            self._ensure_open()
            intent = self._begin("register_deadline", {
                "deadline_id": deadline_id, "title": title,
                "due_at": due.isoformat(), "importance": int(importance)})
            try:
                self.temporal.register_deadline(
                    deadline_id, due, title, importance=int(importance) / 5.0)
                self._maybe_crash()
                payload = {"deadline_id": deadline_id, "title": title,
                           "due_at": due.isoformat(),
                           "importance": int(importance)}
                self._feed_fact(
                    "deadline_registered", payload, cause="register_deadline",
                    actor=self.user_id, chronos_type="commitment",
                    chronos_key=deadline_id,
                    chronos_data={"due": due.isoformat(), "title": title},
                    artifact_refs=(deadline_id,))
                self._finish(intent)
                state = next(
                    (d for d in self.deadlines()
                     if d["deadline_id"] == deadline_id), {})
                return {**payload, **{k: state[k] for k in
                        ("seconds_remaining", "overdue", "pressure") if k in state}}
            except Exception as exc:
                self._fail(intent, exc)
                raise

    def advance_time(self, seconds: float = 0, hours: float = 0,
                     days: float = 0) -> dict:
        total = float(seconds) + 3600.0 * float(hours) + 86400.0 * float(days)
        with self._lock:
            self._ensure_open()
            before = self.clock.now_iso()
            intent = self._begin("advance_time", {
                "seconds": total, "from": before})
            try:
                self.clock.advance(seconds=seconds, hours=hours, days=days)
                self._persist_clock()
                try:
                    self.temporal.heartbeat()
                except Exception as exc:
                    self._heartbeat_error = f"{type(exc).__name__}: {exc}"
                step = self.chronos_runtime.step(self.clock.now())
                self._last_chronos_step = step
                self._maybe_crash()
                event = self._feed_fact(
                    "time_advanced",
                    {"from": before, "to": self.clock.now_iso(),
                     "seconds": total, "chronos_phase": step.get("phase")},
                    cause="advance_time", tdi002_event="time_advanced")
                absence = total >= 86400
                if absence:
                    self._feed_fact(
                        "absence_detected",
                        {"absence_seconds": total, "from": before,
                         "to": self.clock.now_iso()},
                        cause="advance_time", parent_id=event["event_id"],
                        causation_kind="orchestration")
                    self._feed_fact(
                        "resumed_after_absence",
                        {"absence_seconds": total, "resumed_at": self.clock.now_iso()},
                        cause="advance_time", parent_id=event["event_id"],
                        causation_kind="orchestration",
                        chronos_type="start")
                self._finish(intent)
                trajectory_persisted = (
                    self._persist_trajectory_profile("advance_time"))
                return {
                    "trajectory_persisted": trajectory_persisted,
                    "clock": self.clock.state(),
                    "absence": absence,
                    "chronos": {k: step.get(k) for k in (
                        "phase", "attention_level", "observed_at",
                        "elapsed_since_previous_cycle_seconds",
                        "recovered_after_restart", "state_digest")},
                }
            except Exception as exc:
                self._fail(intent, exc)
                raise

    def _tick_body(self) -> dict:
        """Cycle temporel explicite : heartbeat TDI-002 + step Chronos."""
        with self._lock:
            self._ensure_open()
            heartbeat_error = None
            try:
                self.temporal.heartbeat()
            except Exception as exc:  # Chronos continue malgré l'échec heartbeat
                heartbeat_error = f"{type(exc).__name__}: {exc}"
                self._heartbeat_error = heartbeat_error
            step = self.chronos_runtime.step(self.clock.now())
            self._last_chronos_step = step
            if hasattr(self.store, "record_tick"):
                try:
                    self.store.record_tick(
                        self.user_id, step.get("phase", "tick"),
                        timestamp=self.clock.now_iso())
                except TypeError:
                    self.store.record_tick(self.user_id, step.get("phase", "tick"))
            self._feed_fact(
                "tick",
                {"phase": step.get("phase"),
                 "attention_level": step.get("attention_level"),
                 "heartbeat_error": heartbeat_error},
                cause="explicit_tick",
                tdi002_event="tick" if heartbeat_error is None else None)
            trajectory_persisted = self._persist_trajectory_profile(
                "tick")
            try:
                mnemos_counts = self.mnemos_state()["counts"]
            except Exception as exc:
                mnemos_counts = {"error": f"{type(exc).__name__}: {exc}"}
            return {
                "phase": step.get("phase"),
                "attention_level": step.get("attention_level"),
                "observed_at": step.get("observed_at"),
                "state_digest": step.get("state_digest"),
                "heartbeat_error": heartbeat_error,
                "trajectory_profile": self._trajectory_profile(),
                "trajectory_persisted": trajectory_persisted,
                "mnemos_counts": mnemos_counts,
            }

    def tick(self) -> dict:
        # 0.25 (scope) : le tick porte un fil (hérité d'un
        # operation_scope englobant, sinon nouveau) au lieu d'un
        # fait isolé né dans _feed_fact ; le fil est rendu à
        # l'appelant pour être suivi, pas seulement journalisé.
        with self._operation_scope("tick") as correlation_id:
            return {**self._tick_body(),
                    "correlation_id": correlation_id}

    def set_modulation(self, enabled: bool, max_bonus: float | None = None) -> dict:
        with self._lock:
            self._ensure_open(allow_paused=True)
            current = dict(self.instance["modulation"])
            if max_bonus is not None:
                max_bonus = float(max_bonus)
                if not math.isfinite(max_bonus) or not 0.0 <= max_bonus <= 1.0:
                    raise ValueError("max_bonus doit être entre 0 et 1")
                current["max_bonus"] = max_bonus
            current["enabled"] = bool(enabled)
            current["policy_version"] = MODULATION_POLICY_VERSION
            intent = self._begin("set_modulation", dict(current))
            try:
                self.registry.update_instance(
                    self.instance_id, modulation=current)
                self._maybe_crash()
                self._feed_fact(
                    "engine_toggled",
                    {"engine": "temporal_modulation", **current},
                    cause="set_modulation", actor=self.user_id,
                    tdi002_event="engine_toggled")
                self._finish(intent)
                return dict(current)
            except Exception as exc:
                self._fail(intent, exc)
                raise

    def pause(self) -> dict:
        with self._lock:
            self._ensure_open(allow_paused=True)
            if self.instance["life_state"] == "paused":
                return {"instance_id": self.instance_id, "life_state": "paused"}
            self._feed_fact("paused", {"paused_at": self.clock.now_iso()},
                            cause="pause", actor=self.user_id,
                            chronos_type="stop", tdi002_event="paused")
            self.registry.update_instance(
                self.instance_id, life_state="paused", clock=self.clock.state())
            return {"instance_id": self.instance_id, "life_state": "paused"}

    def resume(self) -> dict:
        with self._lock:
            self._ensure_open(allow_paused=True)
            if self.instance["life_state"] != "paused":
                return {"instance_id": self.instance_id,
                        "life_state": self.instance["life_state"]}
            self.registry.update_instance(self.instance_id, life_state="running")
            self._feed_fact("resumed", {"resumed_at": self.clock.now_iso()},
                            cause="resume", actor=self.user_id,
                            chronos_type="start", tdi002_event="resumed")
            return {"instance_id": self.instance_id, "life_state": "running"}

    def simulate_interruption(self) -> dict:
        """Ferme sans pause propre (sessions TDI laissées running)."""
        with self._lock:
            if self._closed:
                raise RuntimeError("InstanceRuntime fermé")
            self._interrupted = True
            self.registry.update_instance(
                self.instance_id, life_state="interrupted",
                clock=self.clock.state())
            self._close_components(clean=False)
            self._closed = True
            return {"instance_id": self.instance_id,
                    "life_state": "interrupted",
                    "interrupted_at": self.clock.now_iso()}

    def record_provenance_event(self, event: ProvenanceEvent) -> ProvenanceEvent:
        """Enregistrement explicite d'un événement de provenance externe."""
        with self._lock:
            self._ensure_open()
            stored = self.provenance.append(event)
            self.journal.append(
                self.instance_id, "provenance_recorded",
                {"provenance_event": _jsonable(stored.to_dict())},
                cause="explicit_provenance")
            return stored

    # ------------------------------------------------------------------
    # Lectures
    # ------------------------------------------------------------------
    def correlation_thread(self, correlation_id: str) -> dict:
        """Fil complet d'une opération : organes, causation, succession."""
        with self._lock:
            events = self.journal.correlation_thread(correlation_id)
            return {
                "version": CORRELATION_VERSION,
                "correlation_id": correlation_id,
                "instance_id": self.instance_id,
                "events": events,
                "organs_traversed": sorted({
                    organ for e in events
                    for organ in (e["payload"].get("correlation") or {})
                    .get("organs_fed", [])}),
                "note": ("causation_kind dit le lien réel : "
                         "declenchement_direct (construit depuis le "
                         "contenu désigné), precedent_intra_operation "
                         "(précédent du fil, production non prouvée), "
                         "orchestration (parent explicite) ; "
                         "révision/prev_hash = succession seule ; "
                         "événements antérieurs à 0.24 : null ; "
                         "aucun lien n'est une causalité "
                         "comportementale ou scientifique"),
            }

    def state(self) -> dict:
        with self._lock:
            self._ensure_open(allow_paused=True)
            instance = self.instance
            journal_verify = self._journal_verify()
            try:
                identity_chain = self.identity.verify_chain(
                    self.instance_id)
            except Exception:
                identity_chain = False
            try:
                provenance_chain = self.provenance.verify_chain()
            except Exception:
                provenance_chain = False
            outbox = self.journal.outbox_counts(self.instance_id)
            divergences = self._journal_count("divergence_detected")
            counters = self._counters()
            tdi002 = self.temporal.snapshot()
            tdi001 = self.tdi001.snapshot()
            profile = self._trajectory_profile()
            last_tick = None
            ticks = self.chronos_runtime.history(limit=1)
            if ticks:
                last_tick = _jsonable(ticks[-1])
            phase = (self._last_chronos_step or {}).get("phase")
            attention_level = (self._last_chronos_step or {}).get("attention_level")
            if last_tick is not None:
                phase = last_tick.get("phase", phase)
                attention_level = last_tick.get("attention_level", attention_level)
            try:
                identity_dict = _jsonable(self.identity.get_identity(self.instance_id))
            except KeyError:
                identity_dict = None
            self_model = {
                **_jsonable(self.cognition.self_model.report()),
                "memories": counters["memories"],
                "decisions": counters["decisions"],
                "corrections": counters["corrections"],
                "correction_rate": (
                    round(counters["corrections"] / counters["decisions"], 6)
                    if counters["decisions"] else 0.0),
                "source": "calcule_regles_v0.6",
                "label": ("SELF-MODEL calculé par règles — mesure "
                          "externe écrite par la machine, distincte de "
                          "l'énoncé de l'instance (0.17)"),
                "note": "registre explicite de capacités/limites, pas une preuve de conscience",
            }
            organes = self.organes_state(self_model)
            # 0.25 (volet base) : health dégradé nommé — divergence,
            # causation orpheline, identité absente, provenance vide
            # ou base perdue en cours de vie rendent ok=false.
            material_now = self.registry.material_state(
                self.instance_id)
            degraded_reasons = []
            if divergences:
                degraded_reasons.append(f"divergences:{divergences}")
            if outbox["pending"]:
                degraded_reasons.append(
                    f"outbox_pending:{outbox['pending']}")
            if not journal_verify["valid"]:
                degraded_reasons.append("journal_invalide")
            orphan_causations = [
                orphan for segment in journal_verify["segments"]
                for orphan in segment.get("orphan_causations", [])]
            if orphan_causations:
                degraded_reasons.append(
                    f"causations_orphelines:{len(orphan_causations)}")
            if not identity_chain:
                degraded_reasons.append("identity_chain_invalide")
            if identity_dict is None:
                degraded_reasons.append("identity_absente")
            if not provenance_chain:
                degraded_reasons.append("provenance_chain_invalide")
            if counters["provenance_events"] == 0 \
                    and journal_verify["count"] > 0:
                degraded_reasons.append("provenance_vide")
            if material_now["degraded"]:
                degraded_reasons.append(
                    "base_manquante:" + ",".join(
                        material_now["missing"]
                        + material_now["empty"]))
            if self._heartbeat_error:
                degraded_reasons.append("heartbeat_error")
            health_ok = not degraded_reasons
            return {
                "instance": instance,
                "clock": self.clock.state(),
                "health": {
                    "ok": health_ok,
                    "status": "ok" if health_ok else "degraded",
                    "degraded_reasons": degraded_reasons,
                    "missing_databases": (
                        material_now["missing"]
                        + material_now["empty"]
                        if material_now["degraded"] else []),
                    "material_state": material_now,
                    "orphan_causations": orphan_causations,
                    "journal_chain": journal_verify,
                    "identity_chain": identity_chain,
                    "provenance_chain": provenance_chain,
                    "outbox_pending": outbox["pending"],
                    "outbox": outbox,
                    "divergences": divergences,
                    "heartbeat_error": self._heartbeat_error,
                },
                "counters": counters,
                "engines": {
                    "chronos": {
                        "phase": phase,
                        "attention_level": attention_level,
                        "pressure": tdi002.get("temporal_pressure"),
                        "ticks": counters["ticks"],
                        "events": counters["chronos_events"],
                        "profile": profile,
                        "v04": self._chronos_v04_status(),
                        "last_tick": last_tick,
                    },
                    "tdi002": {
                        "sessions": None,  # non exposé par le moteur 0.8
                        "session_id": tdi002.get("session_id"),
                        "continuity_state": tdi002.get("continuity_state"),
                        "active_seconds": tdi002.get("active_time_total_seconds"),
                        "pressure": tdi002.get("temporal_pressure"),
                        "deadlines": self.deadlines(),
                        "overdue_deadline_count": tdi002.get("overdue_deadline_count"),
                        "absence_duration_seconds": tdi002.get("absence_duration_seconds"),
                        "last_interaction_at": tdi002.get("last_interaction_at"),
                        "event_count": tdi002.get("event_count"),
                    },
                    "tdi001": _jsonable(tdi001),
                    "cognition": {
                        "self_model": self_model,
                        "memories": counters["memories"],
                        "decisions": counters["decisions"],
                        "corrections": counters["corrections"],
                        "policy_version": "rule-ranking-0.13",
                        "rule_ranking_label": "Classement par règles (pas une IA)",
                        "provider": instance["provider"],
                        "core_identity_valid": (
                            self.store.verify_identity()
                            if hasattr(self.store, "verify_identity") else None),
                    },
                    "identity": {
                        "identity": identity_dict,
                        "events": counters["identity_events"],
                        "chain_valid": identity_chain,
                        "inherited_parent": self._inherited_identity(instance),
                    },
                    "provenance": {
                        "events": counters["provenance_events"],
                        "chain_valid": provenance_chain,
                        "empty": counters["provenance_events"] == 0,
                    },
                },
                "modulation": dict(instance["modulation"]),
                "temporal_self": self._temporal_self_state(tdi002),
                "self_snapshot_latest": self.latest_self_snapshot(),
                "self_snapshot": self.self_snapshot_setting(),
                "autonomy": {
                    "version": AUTONOMY_VERSION,
                    "free_actions": counters["free_actions"],
                    "self_memories": counters["self_memories"],
                    "self_memory_declined": counters[
                        "self_memory_declined"],
                    "works": counters["works"],
                    "works_open": counters["works_open"],
                    "consequences": counters["consequences"],
                    "works_by_state": {
                        state_name: sum(
                            1 for w in self.works(limit=10000)
                            if w["state"] == state_name)
                        for state_name in (
                            "a_faire", "livre", "a_refaire", "termine")},
                    "note": ("mécanismes d'autonomie implémentés et "
                             "journalisés ; comportement à observer, "
                             "non démontré"),
                },
                "detection": {
                    "version": "causal-trace-0.16.0",
                    "probe_runs_completed": counters["probe_runs"],
                    "probe_run_refusals": counters["probe_run_refusals"],
                    "reference_profiles_completed": counters[
                        "reference_profiles"],
                    "proof_level": 0,
                    "note": ("détection : sondes neutres et fiches émises "
                             "au niveau 0 ; attribution encadrée et validité d'instrument 0.16 "
                             "dans causal-trace.sqlite"),
                },
                "llm": self.llm_status(),
                "self_model": self_model,
                "organes": organes,
                "recent_events": self.history(limit=10, descending=True),
            }

    def export_state(self) -> dict:
        with self._lock:
            self._ensure_open(allow_paused=True)
            return {
                "exported_at": self.clock.now_iso(),
                "instance": self.instance,
                "clock": self.clock.state(),
                "state": self.state(),
                "history": self.history(limit=10000),
                "memories": self.memories(limit=10000),
                "decisions": self.decisions(limit=10000),
                "free_actions": self.free_actions(limit=10000),
                "self_memories": self.self_memories(limit=10000),
                "works": self.works(limit=10000),
                "consequences": self.consequences(limit=10000),
                "deadlines": self.deadlines(),
                "trajectory": self.trajectory(limit=10000),
                "self_model_statements": self.self_model_statements(
                    limit=10000),
                "mnemos": self.mnemos_state(),
                "relations": self.relations(),
            }

    # ------------------------------------------------------------------
    # Snapshot / clone / restauration
    # ------------------------------------------------------------------
    def snapshot(self, label: str = "", *, _journal: bool = True) -> dict:
        """Copie cohérente des bases (backup API SQLite) + manifeste hashé."""
        with self._lock:
            self._ensure_open(allow_paused=True)
            self._persist_clock()
            snapshot_id = str(uuid.uuid4())
            snap_dir = self.registry.snapshots_dir / snapshot_id
            snap_dir.mkdir(parents=True, exist_ok=False)
            files: dict[str, str] = {}
            for name in DB_FILES:
                source = self.dir / name
                dest = snap_dir / name
                if source.exists():
                    src = sqlite3.connect(f"file:{source}?mode=ro", uri=True)
                    try:
                        dst = sqlite3.connect(str(dest))
                        try:
                            src.backup(dst)
                        finally:
                            dst.close()
                    finally:
                        src.close()
                else:  # base jamais créée : fichier vide tracé honnêtement
                    dest.touch()
                files[name] = hashlib.sha256(dest.read_bytes()).hexdigest()
            journal_head = self._journal_head()
            manifest = {
                "snapshot_id": snapshot_id,
                "instance_id": self.instance_id,
                "created_at": self.clock.now_iso(),
                "label": label,
                "files": files,
                "journal_head": journal_head,
                "clock": self.clock.state(),
                "instance": self.instance,
                "dir": str(snap_dir),
            }
            manifest["state_hash"] = canonical_hash({
                "files": files, "journal_head": journal_head,
                "instance_id": self.instance_id, "clock": manifest["clock"]})
            (snap_dir / "manifest.json").write_text(
                json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True),
                encoding="utf-8")
            if _journal:
                self._feed_fact(
                    "snapshot_created",
                    {"snapshot_id": snapshot_id, "label": label,
                     "state_hash": manifest["state_hash"],
                     "journal_head": journal_head},
                    cause="snapshot", chronos_type="artifact",
                    chronos_key=f"snapshot:{snapshot_id}",
                    artifact_refs=(snapshot_id,))
            return manifest

    def _materialize_from_snapshot(self, manifest: dict, name: str,
                                   origin_type: str) -> dict:
        """Crée une nouvelle instance isolée depuis un snapshot vérifié."""
        snap_dir = Path(manifest["dir"])
        for filename, expected in manifest["files"].items():
            actual = hashlib.sha256((snap_dir / filename).read_bytes()).hexdigest()
            if actual != expected:
                raise RuntimeError(
                    f"snapshot corrompu : {filename} hash {actual} != {expected}")
        source_instance = manifest["instance"]
        clone = self.registry.create_instance(
            name,
            user_id=source_instance["user_id"],
            model_id=source_instance["model_id"],
            provider=source_instance["provider"],
            model_version=source_instance["model_version"],
            demo=source_instance["demo"],
            clock_mode=manifest["clock"]["mode"],
            start_at=manifest["clock"]["now_iso"],
            config={**source_instance["config"],
                    "cloned_from": manifest["instance_id"],
                    "snapshot_id": manifest["snapshot_id"]},
            parent_instance_id=manifest["instance_id"],
        )
        clone_dir = self.registry.instance_dir(clone["instance_id"])
        for filename in DB_FILES:
            shutil.copyfile(snap_dir / filename, clone_dir / filename)
        self.registry.update_instance(
            clone["instance_id"], clock=manifest["clock"],
            modulation=source_instance["modulation"])
        # Nouvelle identité pour le nouvel UUID ; chaîne du parent intacte.
        identity = IdentityEvolutionEngine(
            str(clone_dir / "identity.sqlite"),
            clock=VirtualClock.from_state(manifest["clock"]).now)
        try:
            try:
                identity.get_identity(clone["instance_id"])
            except KeyError:
                identity.create_instance(
                    instance_id=clone["instance_id"],
                    model_id=(source_instance["model_id"]
                              or "aucun-modele-introduit"),
                    configuration={
                        "instance_id": clone["instance_id"],
                        "cloned_from": manifest["instance_id"],
                        "snapshot_id": manifest["snapshot_id"],
                        "parent_journal_head": manifest["journal_head"],
                        "parent_state_hash": manifest["state_hash"],
                        "config_hash": source_instance["config_hash"],
                        "origin": origin_type,
                    },
                )
        finally:
            identity.close()
        # 0.18 : continuation de chaîne — base = segment parent copié.
        chain_seed = None
        snap_journal = snap_dir / "experiment.sqlite"
        if manifest.get("journal_head") and snap_journal.exists() and \
                snap_journal.stat().st_size > 0:
            conn = sqlite3.connect(
                f"file:{snap_journal}?mode=ro", uri=True)
            try:
                row = conn.execute(
                    "SELECT COUNT(*) FROM journal_events "
                    "WHERE instance_id=?",
                    (manifest["instance_id"],)).fetchone()
                if row and row[0]:
                    chain_seed = {
                        "base_revision": int(row[0]),
                        "prev_hash": manifest["journal_head"]}
            finally:
                conn.close()
        clone_runtime = InstanceRuntime(self.registry, clone["instance_id"])
        try:
            clone_runtime._feed_fact(
                origin_type,
                {
                    "parent_instance_id": manifest["instance_id"],
                    "snapshot_id": manifest["snapshot_id"],
                    "parent_journal_head": manifest["journal_head"],
                    "parent_state_hash": manifest["state_hash"],
                    "note": ("nouvelle identité créée pour le nouvel UUID ; "
                             "chaîne identity du parent copiée sans réécriture"),
                },
                cause=origin_type,
                parent_id=None,
                artifact_refs=(manifest["snapshot_id"],),
                chain_seed=chain_seed,
            )
        finally:
            clone_runtime.close()
        return self.registry.get_instance(clone["instance_id"])

    def clone(self, name: str | None = None) -> dict:
        with self._lock:
            self._ensure_open(allow_paused=True)
            manifest = self.snapshot(label="clone", _journal=False)
            clone_name = name or f"{self.instance['name']} (clone)"
            return self._materialize_from_snapshot(manifest, clone_name, "clone")

    def restore_snapshot(self, snapshot_id: str, name: str | None = None) -> dict:
        with self._lock:
            self._ensure_open(allow_paused=True)
            if "/" in snapshot_id or "\\" in snapshot_id or ".." in snapshot_id:
                raise ValueError("snapshot_id invalide")
            snap_dir = self.registry.snapshots_dir / snapshot_id
            manifest_path = snap_dir / "manifest.json"
            if not manifest_path.exists():
                raise KeyError(f"snapshot inconnu : {snapshot_id}")
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["dir"] = str(snap_dir)
            restore_name = name or (
                f"Restauration {manifest.get('label') or snapshot_id[:8]}")
            return self._materialize_from_snapshot(
                manifest, restore_name, "restored_from_snapshot")

    # ------------------------------------------------------------------
    # Fermeture
    # ------------------------------------------------------------------
    def _close_components(self, *, clean: bool) -> list[Exception]:
        errors: list[Exception] = []
        self._stop_heartbeat()
        components = []
        if clean:
            components += [self.temporal, self.tdi001]
        # En interruption/crash, les sessions TDI restent "running" à dessein ;
        # leurs connexions sont par opération, rien à fermer côté fichiers.
        components += [self.identity, self.provenance, self.chronos_journal,
                       self.store, self.journal]
        for component in components:
            if component is None:
                continue
            try:
                component.close()
            except Exception as exc:
                errors.append(exc)
        return errors

    def close(self) -> None:
        with self._lock:
            if self._closed:
                return
            self._closed = True
            errors = []
            try:
                if not self._interrupted and not self._crashed:
                    current = self.registry.get_instance(self.instance_id)
                    if current and current["life_state"] == "running":
                        self.registry.update_instance(
                            self.instance_id, life_state="paused",
                            clock=self.clock.state())
                    else:
                        self._persist_clock()
            except Exception as exc:
                errors.append(exc)
            errors += self._close_components(clean=not self._crashed and not self._interrupted)
            if errors:
                raise RuntimeError(
                    f"{len(errors)} erreur(s) à la fermeture : {errors[0]}"
                ) from errors[0]

    def __enter__(self) -> "InstanceRuntime":
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.close()
