"""InstanceRuntime — le runtime vivant de MUSE 0.12 « Le temps causal ».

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
from experiment.llm_context import (
    ARMS as LLM_ARMS,
    build_ask_prompt,
    build_context,
    build_decision_prompt,
)
from experiment.llm_gateway import (
    LLMConfig,
    LLMError,
    LLMProviderClient,
    make_client,
    new_call_id,
    parse_structured_decision,
    redact_secrets,
)
from experiment.journal import EventJournal, canonical_hash, canonical_json
from experiment.modulation import (
    POLICY_VERSION as MODULATION_POLICY_VERSION,
    compute_adjustments,
    modulation_provenance,
)
from experiment.registry import InstanceRegistry
from experiment.self_snapshot import build_self_snapshot, snapshot_delta
from provenance.ledger import ProvenanceLedger
from provenance.schemas import EventSource, EventType, ProvenanceEvent

DB_FILES = (
    "cognition.sqlite", "chronos.sqlite", "tdi001.sqlite",
    "identity.sqlite", "provenance.sqlite", "experiment.sqlite",
)
# En temps virtuel, un saut d'horloge contrôlé ne doit pas faire expirer le
# lease TDI-002 : l'interruption y est tracée par life_state + journal.
_VIRTUAL_LEASE_SECONDS = 10 * 365.25 * 86400
_REAL_LEASE_SECONDS = 90.0

# Mapping honnête vers l'enum provenance 0.8 ; le type fin vit dans le payload.
_PROVENANCE_MAP = {
    "genesis": (EventType.ORIGIN, EventSource.DECLARED),
    "clone": (EventType.REPRODUCTION, EventSource.IMPORTED),
    "restored_from_snapshot": (EventType.REPRODUCTION, EventSource.IMPORTED),
    "restored": (EventType.EVOLUTION, EventSource.OBSERVED),
    "interaction": (EventType.EVIDENCE, EventSource.DECLARED),
    "memory_recorded": (EventType.EVIDENCE, EventSource.DECLARED),
    "decision": (EventType.EXPERIMENT, EventSource.OBSERVED),
    "correction": (EventType.EXPERIMENT, EventSource.DECLARED),
    "deadline_registered": (EventType.EVIDENCE, EventSource.DECLARED),
    "time_advanced": (EventType.EVIDENCE, EventSource.OBSERVED),
    "absence_detected": (EventType.EVIDENCE, EventSource.OBSERVED),
    "resumed_after_absence": (EventType.EVOLUTION, EventSource.OBSERVED),
    "engine_toggled": (EventType.EVOLUTION, EventSource.DECLARED),
    "paused": (EventType.EVOLUTION, EventSource.DECLARED),
    "resumed": (EventType.EVOLUTION, EventSource.DECLARED),
    "snapshot_created": (EventType.EVIDENCE, EventSource.OBSERVED),
    "divergence_detected": (EventType.EVIDENCE, EventSource.OBSERVED),
    "tick": (EventType.EVIDENCE, EventSource.OBSERVED),
    "llm_call": (EventType.EXPERIMENT, EventSource.OBSERVED),
    "llm_error": (EventType.EXPERIMENT, EventSource.OBSERVED),
    "rule_ranking": (EventType.EVIDENCE, EventSource.OBSERVED),
    "self_snapshot": (EventType.EVIDENCE, EventSource.OBSERVED),
}


def _jsonable(value):
    if is_dataclass(value) and not isinstance(value, type):
        return _jsonable(asdict(value))
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def _accepts(callable_obj, name: str) -> bool:
    try:
        params = inspect.signature(callable_obj).parameters
    except (TypeError, ValueError):
        return False
    return name in params or any(
        p.kind is inspect.Parameter.VAR_KEYWORD for p in params.values()
    )


def _parse_instant(value: str | datetime) -> datetime:
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if not isinstance(value, datetime) or value.tzinfo is None:
        raise ValueError("instant ISO 8601 avec fuseau horaire requis")
    return value.astimezone(timezone.utc)


class InstanceRuntime:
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

        self.clock = VirtualClock.from_state(instance["clock"])
        self.user_id = instance["user_id"]
        self.dir = registry.instance_dir(instance_id)
        self.dir.mkdir(parents=True, exist_ok=True)
        previous_life_state = instance["life_state"]

        self.journal = None
        self.store = None
        self.cognition = None
        self.temporal = None      # TDI-002 (dans cognition.sqlite, comme 0.8)
        self.tdi001 = None
        self.chronos_journal = None
        self.chronos_runtime = None
        self.trajectory_engine = None
        self.identity = None
        self.provenance = None
        try:
            self.journal = EventJournal(self.dir / "experiment.sqlite", self.clock)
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
        return {"valid": valid, "count": total,
                "head_hash": self._journal_head(),
                "empty": total == 0, "segments": segments}

    def _reconcile_outbox(self) -> None:
        pending = []
        for instance_id in self._lineage_ids():
            pending += self.journal.outbox_pending(instance_id)
        for intent in pending:
            self._feed_fact(
                "divergence_detected",
                {
                    "intent_id": intent["intent_id"],
                    "action": intent["action"],
                    "intent_payload": intent["payload"],
                    "detail": ("écriture inter-moteurs interrompue avant "
                               "journalisation complète ; état à inspecter"),
                },
                cause="outbox_reconciliation",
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
            payload = {"fine_type": fine_type}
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
                   artifact_refs: tuple = ()) -> dict:
        """Alimente identity + provenance + Chronos + TDI-001 (+TDI-002) puis journal."""
        payload = _jsonable(payload)
        if identity_event:
            self.identity.record_event(
                self.instance_id, event_type.upper(), payload)
        self._provenance_append(event_type, payload, actor or "muse-runtime",
                                artifact_refs)
        self._chronos_append(event_type, chronos_key or f"{event_type}:{uuid.uuid4()}",
                             chronos_data, chronos_type)
        self.tdi001.record_event(event_type, payload)
        if tdi002_event:
            self.temporal.record_event(tdi002_event, payload)
        return self.journal.append(
            self.instance_id, event_type, payload,
            parent_id=parent_id, cause=cause)

    def _begin(self, action: str, payload: dict) -> str:
        return self.journal.outbox_begin(self.instance_id, action, _jsonable(payload))

    def _maybe_crash(self) -> None:
        if self._crash_after == "engine_write":
            self._crash_after = None
            self._crashed = True
            raise RuntimeError("simulated crash")

    def _finish(self, intent_id: str) -> None:
        self.journal.outbox_complete(intent_id)

    def _fail(self, intent_id: str, exc: Exception) -> None:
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
                    with self._lock:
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
    def interact(self, text: str, actor: str = "parfait") -> dict:
        if not isinstance(text, str) or not text.strip():
            raise ValueError("text requis")
        with self._lock:
            self._ensure_open()
            intent = self._begin("interact", {"actor": actor, "text": text})
            try:
                self.temporal.record_interaction(
                    self.user_id, {"actor": actor, "text": text})
                self._maybe_crash()
                event = self._feed_fact(
                    "interaction", {"actor": actor, "text": text},
                    cause="user_interaction", actor=actor)
                self._finish(intent)
                return event
            except Exception as exc:
                self._fail(intent, exc)
                raise

    def remember(self, kind: str, content: str, importance: int = 3,
                 provenance: str = "user_explicit") -> dict:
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
                                    else "rule-ranking-0.12"))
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
        base = {
            "calls": self._journal_count("llm_call"),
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
            "La machine ne simule aucune réponse ni décision.")
        self._feed_fact(
            "llm_error",
            {"call_id": new_call_id(), "purpose": purpose,
             "status": "error", "error": error.to_dict(),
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

    def _maybe_self_snapshot(self, arm: str, cause: str) -> dict | None:
        """Avant ask/decide : snapshot joint au contexte si modulation
        active et bras avec histoire (present_only reste pur)."""
        if arm == "present_only":
            return None
        if not self.instance["modulation"].get("enabled"):
            return None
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
        }
        return build_context(
            arm=arm, instance=self.instance, clock=self.clock.state(),
            query=query, memories=self.memories(limit=200),
            decisions=self.decisions(limit=50),
            corrections=self._corrections(limit=50),
            deadlines=self.deadlines(), temporal=temporal,
            modulation=dict(self.instance["modulation"]),
            candidates=candidates,
            identity_temporal=identity_temporal,
            self_snapshot=self_snapshot)

    def _call_llm(self, *, purpose: str, prompt: str, context: dict,
                  client: LLMProviderClient, key_source: str | None,
                  arm: str) -> tuple[dict, object]:
        """Appel journalisé intégralement (succès comme erreur), clé redactée."""
        config = client.config
        call_id = new_call_id()
        secret = getattr(client, "_api_key", None) or ""
        base_payload = {
            "call_id": call_id,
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
            "provider": config.provider, "model_id": config.model_id,
            "context_hash": context.get("context_hash")})
        try:
            result = client.generate(config.system_prompt, prompt,
                                     context=context)
        except LLMError as exc:
            payload = redact_secrets(
                {**base_payload, "status": "error", "error": exc.to_dict()},
                (secret,))
            self._feed_fact("llm_call", payload, cause=f"llm_{purpose}",
                            tdi002_event="llm_call_error",
                            artifact_refs=(call_id,))
            self._finish(intent)
            raise
        except Exception as exc:  # jamais de secret dans le journal
            error = LLMError("network", redact_secrets(
                f"{type(exc).__name__}: {exc}", (secret,)),
                provider=config.provider)
            payload = redact_secrets(
                {**base_payload, "status": "error", "error": error.to_dict()},
                (secret,))
            self._feed_fact("llm_call", payload, cause=f"llm_{purpose}",
                            tdi002_event="llm_call_error",
                            artifact_refs=(call_id,))
            self._finish(intent)
            raise error from None
        raw = result.raw_response
        raw_text = json.dumps(raw, ensure_ascii=False, default=str) \
            if raw is not None else None
        payload = redact_secrets({
            **base_payload,
            "status": "ok",
            "output": result.text,
            "model_returned": result.model_returned,
            "usage": result.usage,
            "latency_seconds": result.latency_seconds,
            "attempts": result.attempts,
            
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
                            config: LLMConfig | None = None) -> dict:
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
                key_source=key_source, arm="present_only")
            return {
                "ok": True, "journalized": True, "call_id": record["call_id"],
                "provider": cfg.provider, "model_id": cfg.model_id,
                "model_returned": result.model_returned,
                "output": result.text, "usage": result.usage,
                "latency_seconds": result.latency_seconds,
                "key_source": key_source,
            }

    def ask_llm(self, question: str, *, arm: str = "memory_time",
                session_secrets: dict | None = None, transport=None,
                environ: dict | None = None,
                client: LLMProviderClient | None = None,
                config: LLMConfig | None = None) -> dict:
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
                client=llm_client, key_source=key_source, arm=arm)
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

    def decide_with_llm(self, query: str, candidates: list[dict], *,
                        arm: str = "memory_time",
                        session_secrets: dict | None = None,
                        transport=None, environ: dict | None = None,
                        client: LLMProviderClient | None = None,
                        config: LLMConfig | None = None) -> dict:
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
            snapshot = self._maybe_self_snapshot(arm, "before_decide")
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
                client=llm_client, key_source=key_source, arm=arm)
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
                    chronos_key=f"decision:{decision_id}",
                    tdi002_event="llm_decision_recorded",
                    artifact_refs=(decision_id, record["call_id"]))
                self._finish(intent)
            except Exception as exc:
                self._fail(intent, exc)
                raise
            return decision_dict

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
                        cause="advance_time", parent_id=event["event_id"])
                    self._feed_fact(
                        "resumed_after_absence",
                        {"absence_seconds": total, "resumed_at": self.clock.now_iso()},
                        cause="advance_time", parent_id=event["event_id"],
                        chronos_type="start")
                self._finish(intent)
                return {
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

    def tick(self) -> dict:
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
            return {
                "phase": step.get("phase"),
                "attention_level": step.get("attention_level"),
                "observed_at": step.get("observed_at"),
                "state_digest": step.get("state_digest"),
                "heartbeat_error": heartbeat_error,
                "trajectory_profile": self._trajectory_profile(),
            }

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
    def history(self, limit: int = 100, offset: int = 0,
                event_type: str | None = None,
                descending: bool = False) -> list[dict]:
        """Historique fusionné de la lignée (ancêtres puis instance)."""
        with self._lock:
            self._ensure_open(allow_paused=True)
            events: list[dict] = []
            for instance_id in self._lineage_ids():
                events += self.journal.list_events(
                    instance_id, limit=10000, event_type=event_type)
            if descending:
                events.reverse()
            return events[offset:offset + limit]

    def memories(self, limit: int = 50) -> list[dict]:
        with self._lock:
            self._ensure_open(allow_paused=True)
            if hasattr(self.store, "list_memories"):
                try:
                    rows = self.store.list_memories(self.user_id, limit=limit)
                except TypeError:
                    rows = self.store.list_memories(self.user_id)
                memories = [_jsonable(r) for r in rows][:limit]
            else:
                memories = [_jsonable(m) for m in
                            self.store.memories_for(self.user_id, "",
                                                    limit=limit)]
            # 0.12 : âge et saillance calculés à la lecture (représentation
            # traçable, rien n'est réécrit en base). Appliqués au contexte
            # du modèle uniquement si la modulation est activée.
            from experiment.modulation import memory_salience as _sal
            now = self.clock.now()
            for memory in memories:
                recorded = memory.get("recorded_at") or memory.get(
                    "created_at")
                age = None
                if recorded:
                    try:
                        recorded_dt = datetime.fromisoformat(
                            str(recorded).replace("Z", "+00:00"))
                        age = max(0.0, (now - recorded_dt).total_seconds())
                    except ValueError:
                        age = None
                memory["age_seconds"] = age
                memory["age_days"] = (round(age / 86400.0, 6)
                                      if age is not None else None)
                memory["temporal_salience"] = _sal(
                    importance=memory.get("importance"),
                    kind=memory.get("kind"), age_seconds=age)
            return memories

    def decisions(self, limit: int = 50) -> list[dict]:
        with self._lock:
            self._ensure_open(allow_paused=True)
            events = self.history(limit=limit, event_type="decision",
                                  descending=True)
            return [e["payload"]["decision"] for e in events]

    def deadlines(self) -> list[dict]:
        with self._lock:
            self._ensure_open(allow_paused=True)
            snapshot = self.temporal.snapshot()
            return [{
                "deadline_id": d["deadline_id"],
                "title": d.get("label"),
                "label": d.get("label"),
                "due_at": d["due_at"],
                "seconds_remaining": d["seconds_remaining"],
                "overdue": d["overdue"],
                "pressure": d["pressure"],
            } for d in snapshot.get("anticipated_events", [])]

    def _trajectory_profile(self) -> dict | None:
        if self.trajectory_engine is None:
            return None
        try:
            return _jsonable(self.trajectory_engine.profile(self.clock.now()))
        except Exception:
            return None

    def trajectory(self, limit: int = 500) -> dict:
        """Ticks paginés (plafond 10000), sessions, profil de trajectoire."""
        limit = max(1, min(10000, int(limit)))
        with self._lock:
            self._ensure_open(allow_paused=True)
            ticks = _jsonable(self.chronos_runtime.history(limit=limit))
            tdi = self.temporal.snapshot()
            return {
                "ticks": ticks,
                "sessions": [{
                    "session_id": tdi.get("session_id"),
                    "continuity_state": tdi.get("continuity_state"),
                    "session_gap_seconds": tdi.get("session_gap_seconds"),
                    "active_seconds": tdi.get("active_time_total_seconds"),
                }],
                "profile": self._trajectory_profile(),
                "retention": (
                    "ticks append-only, lecture paginée par limit (max 10000) ; "
                    "aucun tick automatique en mode virtuel"),
            }

    def _counters(self) -> dict:
        return {
            "journal_events": self._journal_count(),
            "memories": len(self.memories(limit=10000)),
            "decisions": self._journal_count("decision"),
            "corrections": self._journal_count("correction"),
            "chronos_events": len(self.chronos_journal.all_events()),
            "ticks": (self.chronos_runtime.count()
                      if hasattr(self.chronos_runtime, "count")
                      else len(self.chronos_runtime.history(limit=10000))),
            "deadlines": len(self.deadlines()),
            "identity_events": len(self.identity.get_history(self.instance_id)),
            "provenance_events": self.provenance.count(),
            "llm_calls": self._journal_count("llm_call"),
            "llm_errors": self._journal_count("llm_error"),
        }

    def _inherited_identity(self, instance: dict) -> dict | None:
        parent_id = instance.get("parent_instance_id")
        if not parent_id or parent_id == self.instance_id:
            return None
        try:
            parent = self.identity.get_identity(parent_id)
            history = self.identity.get_history(parent_id)
        except KeyError:
            return None
        return {
            "instance_id": parent_id,
            "model_id": parent.model_id,
            "created_at": parent.created_at,
            "events": len(history),
            "chain_valid": self.identity.verify_chain(parent_id),
            "note": ("chaîne du parent copiée telle quelle, jamais réécrite ; "
                     "l'identité propre du clone est distincte"),
        }

    def _temporal_self_state(self, tdi002: dict | None = None) -> dict:
        """Portrait temporel calculé (lecture seule, rien n'est journalisé)."""
        from experiment.modulation import deadline_pressure as _dp
        tdi002 = tdi002 if tdi002 is not None else self.temporal.snapshot()
        born = self.instance.get("created_at")
        age = None
        if born:
            try:
                born_dt = datetime.fromisoformat(
                    str(born).replace("Z", "+00:00"))
                age = max(0.0, (self.clock.now() - born_dt).total_seconds())
            except ValueError:
                age = None
        deadlines = []
        for d in self.deadlines():
            computed = _dp(seconds_remaining=d.get("seconds_remaining"),
                           overdue=bool(d.get("overdue")))
            deadlines.append({**d, "pressure_computed": computed,
                              "pressure_effective": max(
                                  float(d.get("pressure") or 0.0), computed)})
        pressures = [d["pressure_effective"] for d in deadlines]
        return {
            "born_at": born,
            "age_seconds": age,
            "age_days": round(age / 86400.0, 6) if age is not None else None,
            "clock_mode": self.clock.mode,
            "phase": (self._last_chronos_step or {}).get("phase"),
            "continuity_state": tdi002.get("continuity_state"),
            "absence_duration_seconds": tdi002.get(
                "absence_duration_seconds"),
            "last_interaction_at": tdi002.get("last_interaction_at"),
            "deadline_pressure_effective": (
                max(pressures) if pressures else
                float(tdi002.get("temporal_pressure") or 0.0)),
            "deadlines": deadlines,
            "identity_temporal": self._identity_temporal_counts(),
            "modulation_enabled": bool(
                self.instance["modulation"].get("enabled")),
        }

    def state(self) -> dict:
        with self._lock:
            self._ensure_open(allow_paused=True)
            instance = self.instance
            journal_verify = self._journal_verify()
            identity_chain = self.identity.verify_chain(self.instance_id)
            provenance_chain = self.provenance.verify_chain()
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
                "note": "registre explicite de capacités/limites, pas une preuve de conscience",
            }
            return {
                "instance": instance,
                "clock": self.clock.state(),
                "health": {
                    "ok": bool(journal_verify["valid"] and identity_chain
                               and provenance_chain and outbox["pending"] == 0),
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
                        "policy_version": "rule-ranking-0.12",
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
                "llm": self.llm_status(),
                "self_model": self_model,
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
                "deadlines": self.deadlines(),
                "trajectory": self.trajectory(limit=10000),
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
