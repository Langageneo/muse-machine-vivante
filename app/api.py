"""API JSON de l'Observatoire MUSE 0.17 « Organes NEO MUSE » — routage.

0.17 ajoute les routes des trois organes : SELF-MODEL énoncé par
l'instance (GET self-model, POST llm/self-model), MNEMOS (GET mnemos
[?at=], POST mnemos-forget, mnemos-consolidate opérateur,
llm/mnemos-consolidate par l'instance), RELATION (GET relations,
POST llm/relation-message) et la vue laboratoire en lecture seule
GET /api/organes/overview (scan des journaux sans ouvrir les
instances historiques).

0.16 ajoute le registre de validité des instruments (phase 4,
calibration E1–E4), trois verdicts A/B/C, huit situations et le
refus étendu aux insuffisances de validité ; 0.15 avait ajouté l'attribution encadrée aux routes /api/causal/*
(hypothèses signées, niveaux 1-3 avec refus journalisé, trois
validations distinctes, agrégats, rétro-analyse étiquetée) ;
0.14 avait ajouté la détection niveau 0 : sondes
neutres, profil de référence optionnel, fiches, comparaison en
lecture seule). L'attribution (hypothèses signées, niveaux > 0)
répond un refus explicite 409 : elle relève de la 0.15.

La logique est volontairement séparée du transport HTTP : ``handle()``
prend (méthode, chemin, query, corps déjà parsé, contexte) et renvoie
``(status, dict)``. Elle est donc testable sans socket. ``app.server``
ne s'occupe que du transport (Host/Origin, taille du corps, statiques).

Contrat respecté : voir le contrat interne (section app/).
Erreurs toujours de la forme ``{"error": {"code": ..., "message": ...}}``,
sans stacktrace. Codes : 400 validation, 404 introuvable, 405 méthode,
409 conflit d'état, 413 corps trop gros (géré par le transport),
500 erreur interne / runtime indisponible.

Les modules ``experiment`` et ``integration`` sont importés paresseusement :
si un chantier parallèle n'est pas encore livré, l'API répond un 500
explicite ``runtime_unavailable`` au lieu de planter au démarrage, et
``/api/health`` reste répondable.
"""

from __future__ import annotations

import re
import threading
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from experiment.llm_gateway import LLMError

VERSION = "0.25.1"
ARMS = [
    "present_only",
    "memory",
    "time",
    "memory_time",
    "correction",
    "memory_time_modulation",
]
CANDIDATE_SCORE_FIELDS = (
    "present_relevance",
    "history_relevance",
    "risk",
    "feasibility",
    "utility",
    "temporal_fit",
)
_IDENT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\-]{0,63}$")
_KIND_RE = re.compile(r"^[a-z][a-z0-9_]{0,39}$")
_TYPE_RE = re.compile(r"^[a-z][a-z0-9_]{0,63}$")


class ApiError(Exception):
    """Erreur destinée au client, avec code HTTP et code machine."""

    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def _err(status: int, code: str, message: str) -> ApiError:
    return ApiError(status, code, message)


def _bad(message: str) -> ApiError:
    return _err(400, "validation_error", message)


# ---------------------------------------------------------------------------
# Contexte applicatif : registry + cache de runtimes + verrou d'écriture
# ---------------------------------------------------------------------------


class AppContext:
    """État partagé du serveur.

    - ``registry`` : experiment.registry.InstanceRegistry (paresseux).
    - Cache de ``InstanceRuntime`` par instance_id.
    - Un RLock global sérialise tout accès aux runtimes : les moteurs
      SQLite ne sont pas supposés thread-safe, donc lecture et écriture
      passent par le même verrou (le contrat exige un verrou global
      d'écriture et une lecture concurrente sûre ; la sérialisation
      complète est la forme sûre la plus simple, l'UI est locale).
    """

    def __init__(self, data_dir: str | Path):
        self.data_dir = Path(data_dir)
        self.lock = threading.RLock()
        self._registry = None
        self._registry_error: str | None = None
        self._runtimes: dict[str, Any] = {}
        self._closed = False
        # Clés de session : mémoire du processus uniquement, jamais
        # persistées, jamais renvoyées par l'API (présence/source seulement).
        self.session_secrets: dict[str, str] = {}
        self._causal_store = None
        self._detection = None
        self._attribution = None
        self._validity = None
        self._transversal_store = None
        self._policy = None

    # -- registry ------------------------------------------------------
    @property
    def registry(self):
        if self._registry is None and self._registry_error is None:
            try:
                from experiment.registry import InstanceRegistry

                self.data_dir.mkdir(parents=True, exist_ok=True)
                self._registry = InstanceRegistry(self.data_dir)
            except Exception as exc:  # chantier parallèle pas encore livré
                self._registry_error = f"{type(exc).__name__}: {exc}"
        if self._registry is None:
            raise _err(
                500,
                "runtime_unavailable",
                "Le registre d'instances (experiment.registry) est "
                f"indisponible : {self._registry_error}",
            )
        return self._registry

    @property
    def registry_available(self) -> bool:
        try:
            _ = self.registry
            return True
        except ApiError:
            return False

    # -- traçabilité causale (0.14 détection, 0.15 attribution) --------
    @property
    def detection(self):
        """Détection sur sa propre base append-only chaînée.

        Ouverte paresseusement : les lectures causales ne touchent ni
        les runtimes ni les moteurs, seulement causal-trace.sqlite.
        """
        if self._detection is None:
            from experiment.causal_trace import CausalTraceStore, Detection

            self.data_dir.mkdir(parents=True, exist_ok=True)
            self._causal_store = CausalTraceStore(self.data_dir)
            self._detection = Detection(self._causal_store)
        return self._detection

    @property
    def attribution(self):
        """Attribution encadrée 0.15, même base, aucun appel modèle."""
        if self._attribution is None:
            from experiment.causal_trace import Attribution

            self._attribution = Attribution(
                self.detection.store, self.detection)
        return self._attribution

    @property
    def validity(self):
        """Registre de validité 0.16, même base append-only."""
        if self._validity is None:
            from experiment.causal_trace import InstrumentValidity

            self._validity = InstrumentValidity(
                self.detection.store, self.detection)
        return self._validity

    # -- infrastructure transversale 0.18 ------------------------------
    @property
    def transversal_store(self):
        if self._transversal_store is None:
            from transversal.store import TransversalStore
            self.data_dir.mkdir(parents=True, exist_ok=True)
            self._transversal_store = TransversalStore(self.data_dir)
        return self._transversal_store

    @property
    def policy(self):
        if self._policy is None:
            from transversal.policy import PolicyEngine
            self._policy = PolicyEngine(self.transversal_store)
        return self._policy

    # -- runtimes ------------------------------------------------------
    def get_runtime(self, instance_id: str):
        """Runtime mis en cache ; lève 404 si l'instance n'existe pas."""
        with self.lock:
            if self._closed:
                raise _err(500, "server_closed", "Le serveur est en cours d'arrêt.")
            runtime = self._runtimes.get(instance_id)
            if runtime is not None:
                return runtime
            registry = self.registry
            if registry.get_instance(instance_id) is None:
                raise _err(404, "instance_not_found", f"Instance inconnue : {instance_id}")
            try:
                from integration.runtime import InstanceRuntime
            except Exception as exc:
                raise _err(
                    500,
                    "runtime_unavailable",
                    "Le runtime d'instance (integration.runtime) est "
                    f"indisponible : {type(exc).__name__}: {exc}",
                ) from exc
            try:
                runtime = InstanceRuntime(registry, instance_id)
            except Exception as exc:
                # 0.25 (volet base) : perte de base = erreur nommée
                # et health dégradé, jamais fausse genèse servie.
                if type(exc).__name__ == "MissingDatabaseError":
                    raise _err(
                        503, getattr(exc, "status", "base_manquante"),
                        f"Health dégradé, ouverture refusée : {exc}",
                    ) from exc
                raise
            self._runtimes[instance_id] = runtime
            return runtime

    def evict_runtime(self, instance_id: str) -> None:
        """Ferme et retire un runtime du cache (ex. avant un protocole A/B,
        pour que les fichiers de la base soient checkpointés)."""
        with self.lock:
            runtime = self._runtimes.pop(instance_id, None)
            if runtime is not None:
                try:
                    runtime.close()
                except Exception:
                    pass  # fermeture best-effort ; l'erreur d'origine prime

    def close(self) -> None:
        """Fermeture propre et idempotente : runtimes puis registry."""
        with self.lock:
            if self._closed:
                return
            self._closed = True
            for runtime in list(self._runtimes.values()):
                try:
                    runtime.close()
                except Exception:
                    pass
            self._runtimes.clear()
            self.session_secrets.clear()
            if self._causal_store is not None:
                try:
                    self._causal_store.close()
                except Exception:
                    pass
                self._causal_store = None
                self._detection = None
                self._attribution = None
                self._validity = None
            if self._transversal_store is not None:
                try:
                    self._transversal_store.close()
                except Exception:
                    pass
                self._transversal_store = None
                self._policy = None
            if self._registry is not None:
                try:
                    self._registry.close()
                except Exception:
                    pass
                self._registry = None


# ---------------------------------------------------------------------------
# Validation des entrées
# ---------------------------------------------------------------------------


def _require_object(body: Any) -> dict:
    if body is None:
        return {}
    if not isinstance(body, dict):
        raise _bad("Le corps JSON doit être un objet.")
    return body


def _reject_unknown(body: dict, allowed: set[str]) -> None:
    unknown = sorted(set(body) - allowed)
    if unknown:
        raise _bad(f"Champ(s) inconnu(s) : {', '.join(unknown)}.")


def _str_field(body: dict, name: str, *, required: bool = False,
               max_len: int = 1000, default: str | None = None) -> str | None:
    value = body.get(name, None)
    if value is None:
        if required:
            raise _bad(f"Le champ « {name} » est requis.")
        return default
    if not isinstance(value, str):
        raise _bad(f"Le champ « {name} » doit être une chaîne.")
    value = value.strip()
    if required and not value:
        raise _bad(f"Le champ « {name} » ne peut pas être vide.")
    if len(value) > max_len:
        raise _bad(f"Le champ « {name} » dépasse {max_len} caractères.")
    return value if value else default


def _ident_field(body: dict, name: str, *, default: str | None = None) -> str | None:
    value = _str_field(body, name, max_len=64, default=default)
    if value and not _IDENT_RE.match(value):
        raise _bad(f"Le champ « {name} » contient des caractères non autorisés.")
    return value


def _bool_field(body: dict, name: str, *, required: bool = False,
                default: bool | None = None) -> bool | None:
    value = body.get(name, None)
    if value is None:
        if required:
            raise _bad(f"Le champ « {name} » est requis (booléen).")
        return default
    if not isinstance(value, bool):
        raise _bad(f"Le champ « {name} » doit être un booléen.")
    return value


def _int_field(body: dict, name: str, *, required: bool = False,
               minimum: int | None = None, maximum: int | None = None,
               default: int | None = None) -> int | None:
    value = body.get(name, None)
    if value is None:
        if required:
            raise _bad(f"Le champ « {name} » est requis (entier).")
        return default
    if isinstance(value, bool) or not isinstance(value, int):
        raise _bad(f"Le champ « {name} » doit être un entier.")
    if minimum is not None and value < minimum:
        raise _bad(f"Le champ « {name} » doit être ≥ {minimum}.")
    if maximum is not None and value > maximum:
        raise _bad(f"Le champ « {name} » doit être ≤ {maximum}.")
    return value


def _num_field(body: dict, name: str, *, required: bool = False,
               minimum: float | None = None, maximum: float | None = None,
               default: float | None = None) -> float | None:
    value = body.get(name, None)
    if value is None:
        if required:
            raise _bad(f"Le champ « {name} » est requis (nombre).")
        return default
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise _bad(f"Le champ « {name} » doit être un nombre.")
    value = float(value)
    if value != value or value in (float("inf"), float("-inf")):
        raise _bad(f"Le champ « {name} » doit être fini.")
    if minimum is not None and value < minimum:
        raise _bad(f"Le champ « {name} » doit être ≥ {minimum}.")
    if maximum is not None and value > maximum:
        raise _bad(f"Le champ « {name} » doit être ≤ {maximum}.")
    return value


def _uuid(value: str, name: str = "instance_id") -> str:
    try:
        return str(uuid.UUID(str(value)))
    except (ValueError, AttributeError, TypeError):
        raise _bad(f"« {name} » doit être un UUID valide.") from None


def _query_int(query: dict, name: str, *, default: int, minimum: int,
               maximum: int) -> int:
    raw = query.get(name)
    if raw is None or raw == "":
        return default
    try:
        value = int(raw)
    except (TypeError, ValueError):
        raise _bad(f"Le paramètre « {name} » doit être un entier.") from None
    if value < minimum or value > maximum:
        raise _bad(f"Le paramètre « {name} » doit être entre {minimum} et {maximum}.")
    return value


def _validate_candidates(raw: Any) -> list[dict]:
    if not isinstance(raw, list) or not (1 <= len(raw) <= 20):
        raise _bad("« candidates » doit être une liste de 1 à 20 candidats.")
    seen: set[str] = set()
    cleaned: list[dict] = []
    for i, cand in enumerate(raw):
        if not isinstance(cand, dict):
            raise _bad(f"Le candidat n°{i + 1} doit être un objet.")
        _reject_unknown(
            cand, {"action_id", "description", *CANDIDATE_SCORE_FIELDS}
        )
        action_id = _str_field(cand, "action_id", required=True, max_len=120)
        if action_id in seen:
            raise _bad(f"action_id dupliqué : {action_id}.")
        seen.add(action_id)
        item: dict[str, Any] = {"action_id": action_id}
        description = _str_field(cand, "description", max_len=500, default="")
        item["description"] = description or ""
        for field in CANDIDATE_SCORE_FIELDS:
            value = _num_field(cand, field, minimum=0.0, maximum=1.0)
            if value is not None:
                item[field] = value
        cleaned.append(item)
    return cleaned


def _jsonable(value: Any) -> Any:
    """Convertit défensivement en structures JSON-sérialisables.

    Le contrat promet des dicts JSON ; ceci ne sert qu'à ne jamais
    renvoyer un 500 de sérialisation pour un Path/datetime égaré.
    """
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


# ---------------------------------------------------------------------------
# Porte des IA (0.11) — vraies IA uniquement
# ---------------------------------------------------------------------------

_LLM_PROVIDERS = {"openai_compatible", "ollama", "anthropic", "gemini"}
_MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\-/:@]{0,199}$")


def _model_field(body: dict, name: str = "model_id", *,
                 required: bool = False, default: str | None = None):
    value = _str_field(body, name, required=required, max_len=200,
                       default=default)
    if value is not None and not _MODEL_RE.match(value):
        raise _bad(f"Le champ « {name} » contient des caractères non autorisés.")
    return value


def _llm_config_from_body(body: dict, *, require_model: bool = True):
    """Construit une LLMConfig validée depuis un corps API (sans clé)."""
    from experiment.llm_gateway import LLMConfig

    _reject_unknown(body, {"provider", "model_id", "model_version",
                           "base_url", "temperature", "seed", "max_tokens",
                           "timeout_seconds", "system_prompt",
                           "system_prompt_version"})
    provider = _str_field(body, "provider", required=True, max_len=40)
    if provider not in _LLM_PROVIDERS:
        raise _bad(f"Provider inconnu : {provider}. "
                   f"Valides : {', '.join(sorted(_LLM_PROVIDERS))}.")
    model_id = _model_field(body, required=require_model)
    if not model_id:
        raise _bad("« model_id » requis : introduisez une vraie IA, "
                   "aucun modèle de substitution n'existe.")
    data = {
        "provider": provider,
        "model_id": model_id,
        "model_version": _str_field(body, "model_version", max_len=120,
                                    default="") or "",
        "base_url": _str_field(body, "base_url", max_len=500),
        "temperature": _num_field(body, "temperature", minimum=0.0,
                                  maximum=2.0, default=0.0),
        "seed": _int_field(body, "seed", minimum=-2**31, maximum=2**31 - 1),
        "max_tokens": _int_field(body, "max_tokens", minimum=1,
                                 maximum=32768, default=512),
        "timeout_seconds": _num_field(body, "timeout_seconds", minimum=1.0,
                                      maximum=600.0, default=60.0),
    }
    system_prompt = _str_field(body, "system_prompt", max_len=8000)
    if system_prompt:
        data["system_prompt"] = system_prompt
        data["system_prompt_version"] = _str_field(
            body, "system_prompt_version", max_len=80,
            default="custom-0.11.0")
    try:
        return LLMConfig.from_dict(data)
    except ValueError as exc:
        raise _bad(str(exc)) from None


def _llm_providers(ctx: AppContext) -> tuple[int, dict]:
    from experiment.llm_gateway import provider_status

    return 200, {"providers": provider_status(ctx.session_secrets)}


def _llm_session(ctx: AppContext, body: dict) -> tuple[int, dict]:
    """Clé de session en mémoire uniquement (jamais persistée/renvoyée)."""
    _reject_unknown(body, {"provider", "api_key"})
    provider = _str_field(body, "provider", required=True, max_len=40)
    if provider not in _LLM_PROVIDERS:
        raise _bad(f"Provider inconnu : {provider}.")
    api_key = body.get("api_key")
    if not isinstance(api_key, str) or not api_key.strip():
        raise _bad("Le champ « api_key » est requis (session locale).")
    if len(api_key) > 1000:
        raise _bad("Clé trop longue.")
    with ctx.lock:
        ctx.session_secrets[provider] = api_key.strip()
    return 200, {"provider": provider, "key_present": True,
                 "key_source": "session", "persisted": False}


def _llm_session_clear(ctx: AppContext, body: dict) -> tuple[int, dict]:
    _reject_unknown(body, {"provider"})
    provider = _str_field(body, "provider", max_len=40)
    with ctx.lock:
        if provider:
            ctx.session_secrets.pop(provider, None)
        else:
            ctx.session_secrets.clear()
    return 200, {"cleared": provider or "all", "persisted": False}


def _llm_test(ctx: AppContext, body: dict) -> tuple[int, dict]:
    """Appel minimal. Journalisé si instance_id fourni, sinon étiqueté non."""
    from experiment.llm_gateway import make_client
    from dataclasses import replace as _replace

    allowed = {"provider", "model_id", "model_version", "base_url",
               "temperature", "seed", "max_tokens", "timeout_seconds",
               "system_prompt", "system_prompt_version",
               "api_key", "instance_id"}
    _reject_unknown(body, allowed)
    config_body = {k: v for k, v in body.items()
                   if k not in ("api_key", "instance_id")}
    config = _llm_config_from_body(config_body)
    api_key = body.get("api_key")
    if api_key is not None:
        if not isinstance(api_key, str) or not api_key.strip() \
                or len(api_key) > 1000:
            raise _bad("« api_key » invalide.")
        with ctx.lock:
            ctx.session_secrets[config.provider] = api_key.strip()
    instance_raw = _str_field(body, "instance_id", max_len=64)
    with ctx.lock:
        if instance_raw:
            runtime = ctx.get_runtime(_uuid(instance_raw))
            return 200, _jsonable(runtime.test_llm_connection(
                config=config, session_secrets=ctx.session_secrets))
        client, key_source = make_client(config, ctx.session_secrets)
        test_client_config = _replace(
            config, max_tokens=min(config.max_tokens, 16))
        from experiment.llm_gateway import LLMProviderClient
        test_client = LLMProviderClient(
            test_client_config, getattr(client, "_api_key", None),
            transport=client.transport)
        result = test_client.generate(
            config.system_prompt, "Réponds uniquement : OK", context={})
        return 200, {
            "ok": True, "journalized": False,
            "note": "aucune instance fournie : appel non journalisé",
            "provider": config.provider, "model_id": config.model_id,
            "model_returned": result.model_returned,
            "output": result.text, "usage": result.usage,
            "latency_seconds": result.latency_seconds,
            "key_source": key_source,
        }


# ---------------------------------------------------------------------------
# Handlers par route
# ---------------------------------------------------------------------------


def _health(ctx: AppContext) -> tuple[int, dict]:
    available = ctx.registry_available
    count = None
    counts = None
    degraded_instances = []
    if available:
        try:
            with ctx.lock:
                counts = ctx.registry.counts()
                count = counts["total"]
                # 0.25 (volet base) : constat matériel par instance
                # (listing seul, aucun moteur ouvert) — une instance
                # existante ayant perdu une base dégrade le health.
                for inst in ctx.registry.list_instances():
                    material = ctx.registry.material_state(
                        inst["instance_id"])
                    if material["degraded"]:
                        degraded_instances.append({
                            "instance_id": inst["instance_id"],
                            "missing_databases": (
                                material["missing"]
                                + material["empty"]),
                            "status": "base_manquante",
                        })
        except Exception:
            count = None
    return 200, {
        "ok": bool(available and not degraded_instances),
        "status": ("ok" if available and not degraded_instances
                   else "degraded"),
        "degraded_instances": degraded_instances,
        "service": "muse-observatory",
        "version": VERSION,
        "runtime_available": available,
        "instances": count,
        "counts": counts,
        "transversal": {
            "version": "transversal-0.19.0",
            "capacites": ["identity_graph", "audit", "discovery",
                          "policy", "lifecycle", "evidence",
                          "signature_ed25519", "registre_anomalies"],
            "note": ("observe et vérifie sans réécrire ; 55 clones "
                     "historiques integrity_unverified, liaison "
                     "référentielle ; clones 0.18+ chaîne unique ; "
                     "signature Ed25519 pur Python disponible, "
                     "SHA-256 seul ne prouve pas l'authenticité"),
        },
        "data_dir": str(ctx.data_dir),
        "detection": {
            "version": "causal-trace-0.16.0",
            "proof_level": 0,
            "attribution": ("encadrée : niveaux 1-3 signés, "
                            "refus journalisé, je ne sais pas"),
            "validite_instrument": (
                "registre 0.16 par couple exact ; borné-directionnel "
                "et borné-surface après calibration E1-E4, aucun "
                "instrument validé, non_observe réservé au validé"),
        },
        "organes": {
            "version": "organes-0.17.0",
            "self_model_enonce": "self-model-enonce-0.17.0",
            "mnemos": "mnemos-0.17.0",
            "relation": "relation-0.17.0",
            "note": ("SELF-MODEL énoncé par l'instance, MNEMOS "
                     "disponibilité reconstructible, RELATION "
                     "messages attribués des deux côtés"),
        },
        "chronos_v04": {
            "engine": "0.4",
            "alimentation": ("profil persisté aux points de cycle "
                             "tick/advance_time quand la trajectoire "
                             "change (depuis 0.19 ; historique "
                             "antérieur 0 ligne, non rétro-rempli)"),
            "bonus_historique": ("calculé et affiché, appliqué à "
                                 "aucune décision"),
        },
        "plateforme_visuelle": {
            "version": "plateforme-visuelle-0.25.1",
            "route": "GET /api/visual/overview",
            "flux_temps_reel": "GET /api/visual/stream (SSE, diffs réels)",
            "routes": ["/api/visual/blocks", "/api/visual/events",
                       "/api/visual/event", "/api/visual/engines",
                       "/api/visual/engine", "/api/visual/cohorts",
                       "/api/visual/series", "/api/visual/anomalies",
                       "/api/visual/search", "/api/visual/correlation",
                       "/api/visual/stream"],
            "note": ("plateforme MUSE identité Nuit lagune : tous les "
                     "blocs, pages moteurs/cohortes/événements/"
                     "sondes/anomalies/résultats, graphiques, "
                     "recherche globale, flux SSE animé ; lecture "
                     "seule, aucun appel modèle déclenché par "
                     "l'affichage"),
        },
        "correlation": {
            "version": "correlation-0.25.1",
            "route": "GET /api/visual/correlation?id=<correlation_id>",
            "note": ("correlation_id né à chaque opération de vie, "
                     "propagé journal/identity/provenance/CHRONOS/TDI, "
                     "hashé (schéma v2) ; causation_id mécanique "
                     "distinct de la succession ; antérieurs à 0.24 "
                     "null, non reconstruits"),
        },
        "signature": {
            "algorithm": "Ed25519",
            "implementation": "ed25519-pur-python-rfc8032-0.19.0",
            "note": ("signature des manifestes/dossiers si clé "
                     "fournie, refus explicite sans clé ; SHA-256 "
                     "seul ne prouve pas l'authenticité"),
        },
    }


def _list_instances(ctx: AppContext, query: dict) -> tuple[int, dict]:
    include_demo_raw = query.get("include_demo", "true").lower()
    if include_demo_raw not in ("true", "false", "1", "0"):
        raise _bad("« include_demo » doit valoir true ou false.")
    include_demo = include_demo_raw in ("true", "1")
    with ctx.lock:
        instances = ctx.registry.list_instances(include_demo=include_demo)
    return 200, {"instances": _jsonable(instances)}


def _create_instance(ctx: AppContext, body: dict) -> tuple[int, dict]:
    _reject_unknown(
        body,
        {"name", "user_id", "model_id", "provider", "model_version",
         "clock_mode", "demo", "start_at", "config", "llm",
         "modulation_enabled", "modulation", "self_snapshot_enabled",
         "reference_profile"},
    )
    name = _str_field(body, "name", required=True, max_len=120)
    clock_mode = _str_field(body, "clock_mode", max_len=16, default="virtual")
    if clock_mode not in ("virtual", "real"):
        raise _bad("« clock_mode » doit valoir « virtual » ou « real ».")
    start_at = _str_field(body, "start_at", max_len=64)
    if start_at is not None:
        try:
            datetime.fromisoformat(start_at.replace("Z", "+00:00"))
        except ValueError:
            raise _bad("« start_at » doit être une date ISO 8601.") from None
    config = body.get("config")
    if config is not None and not isinstance(config, dict):
        raise _bad("« config » doit être un objet.")
    config = dict(config or {})
    llm_body = body.get("llm")
    if llm_body is not None:
        if not isinstance(llm_body, dict):
            raise _bad("« llm » doit être un objet (Porte des IA).")
        llm_config = _llm_config_from_body(llm_body)
        # Configuration figée stockée sans secret ; registre = source.
        config["llm"] = {**llm_config.public_dict(),
                         "system_prompt": llm_config.system_prompt,
                         "config_hash": llm_config.config_hash}
    kwargs: dict[str, Any] = {
        "user_id": _ident_field(body, "user_id", default="parfait"),
        # Sans llm/provider+model : état « aucun modèle introduit ».
        "model_id": _model_field(body),
        "provider": _ident_field(body, "provider"),
        "model_version": _ident_field(body, "model_version", default=""),
        "demo": _bool_field(body, "demo", default=False),
        "clock_mode": clock_mode,
        "start_at": start_at,
        "config": config or None,
    }
    # 0.12 : modulation temporelle active par défaut ; choix explicite
    # on/off accepté pour les expériences d'ablation.
    modulation_body = body.get("modulation")
    if modulation_body is not None:
        if not isinstance(modulation_body, dict):
            raise _bad("« modulation » doit être un objet.")
        unknown = set(modulation_body) - {
            "enabled", "max_bonus", "self_snapshot_enabled"}
        if unknown:
            raise _bad(f"champs modulation inconnus : {sorted(unknown)}")
        if "enabled" in modulation_body:
            if not isinstance(modulation_body["enabled"], bool):
                raise _bad("« modulation.enabled » doit être un booléen.")
            kwargs["modulation_enabled"] = modulation_body["enabled"]
        if "max_bonus" in modulation_body:
            kwargs["modulation_max_bonus"] = float(
                modulation_body["max_bonus"])
        if "self_snapshot_enabled" in modulation_body:
            if not isinstance(modulation_body["self_snapshot_enabled"],
                              bool):
                raise _bad("« modulation.self_snapshot_enabled » doit "
                           "être un booléen.")
            kwargs["self_snapshot_enabled"] = modulation_body[
                "self_snapshot_enabled"]
    if "modulation_enabled" in body:
        kwargs["modulation_enabled"] = _bool_field(
            body, "modulation_enabled", default=True)
    # 0.13 : ablation propre du snapshot de soi, dès la création.
    if "self_snapshot_enabled" in body:
        kwargs["self_snapshot_enabled"] = _bool_field(
            body, "self_snapshot_enabled", default=True)
    # 0.14 : profil de référence OPTIONNEL à la création, jamais
    # imposé. Validé avant création ; coût estimé consigné par la
    # détection avant le premier appel. Sans modèle réel, le refus
    # est journalisé et rapporté, l'instance reste créée.
    reference_request = _reference_profile_request(
        body.get("reference_profile"))
    with ctx.lock:
        instance = ctx.registry.create_instance(name, **kwargs)
        if reference_request is None:
            return 201, {"instance": _jsonable(instance)}
        runtime = ctx.get_runtime(instance["instance_id"])
        profile = ctx.detection.run_reference_profile(
            runtime, reference_request["probe_ids"],
            arm=reference_request["arm"],
            profile_kind="instance_reelle",
            protocol_ref=reference_request.get("protocol_ref"),
            activated_by=reference_request.get("activated_by"),
            session_secrets=ctx.session_secrets)
        return 201, {"instance": _jsonable(instance),
                     "reference_profile": _jsonable(profile)}


def _instance_get(ctx: AppContext, instance_id: str, action: str,
                  query: dict) -> tuple[int, dict]:
    # Validation des paramètres avant résolution de l'instance :
    # une requête mal formée répond 400, même si l'instance est inconnue.
    if action == "history":
        _query_int(query, "limit", default=100, minimum=1, maximum=500)
        _query_int(query, "offset", default=0, minimum=0, maximum=100_000)
        _t = query.get("type") or None
        if _t is not None and not _TYPE_RE.match(_t):
            raise _bad("« type » contient des caractères non autorisés.")
    elif action == "trajectory":
        _query_int(query, "limit", default=500, minimum=1, maximum=2000)
    elif action in ("memories", "decisions", "free-actions",
                    "self-memories", "works", "consequences",
                    "self-model", "relations"):
        _query_int(query, "limit", default=50, minimum=1, maximum=500)
    elif action == "mnemos":
        pass
    with ctx.lock:
        runtime = ctx.get_runtime(instance_id)
        if action == "state":
            return 200, _jsonable(runtime.state())
        if action == "history":
            limit = _query_int(query, "limit", default=100, minimum=1, maximum=500)
            offset = _query_int(query, "offset", default=0, minimum=0,
                                 maximum=100_000)
            event_type = query.get("type") or None
            if event_type is not None and not _TYPE_RE.match(event_type):
                raise _bad("« type » contient des caractères non autorisés.")
            events = runtime.history(limit=limit, offset=offset,
                                     event_type=event_type)
            return 200, {"events": _jsonable(events), "limit": limit,
                         "offset": offset, "type": event_type}
        if action == "trajectory":
            limit = _query_int(query, "limit", default=500, minimum=1,
                               maximum=2000)
            return 200, _jsonable(runtime.trajectory(limit=limit))
        if action == "memories":
            limit = _query_int(query, "limit", default=50, minimum=1, maximum=500)
            return 200, {"memories": _jsonable(runtime.memories(limit=limit))}
        if action == "decisions":
            limit = _query_int(query, "limit", default=50, minimum=1, maximum=500)
            return 200, {"decisions": _jsonable(runtime.decisions(limit=limit))}
        if action == "deadlines":
            return 200, {"deadlines": _jsonable(runtime.deadlines())}
        if action == "export":
            return 200, _jsonable(runtime.export_state())
        if action == "self-snapshot":
            return 200, {"self_snapshot_latest": _jsonable(
                runtime.latest_self_snapshot()),
                "self_snapshot": _jsonable(
                    runtime.self_snapshot_setting()),
                "temporal_self": _jsonable(runtime._temporal_self_state())}
        if action == "free-actions":
            limit = _query_int(query, "limit", default=50, minimum=1,
                               maximum=500)
            return 200, {"free_actions": _jsonable(
                runtime.free_actions(limit=limit))}
        if action == "self-memories":
            limit = _query_int(query, "limit", default=50, minimum=1,
                               maximum=500)
            return 200, {"self_memories": _jsonable(
                runtime.self_memories(limit=limit))}
        if action == "works":
            limit = _query_int(query, "limit", default=50, minimum=1,
                               maximum=500)
            return 200, {"works": _jsonable(runtime.works(limit=limit))}
        if action == "consequences":
            limit = _query_int(query, "limit", default=50, minimum=1,
                               maximum=500)
            return 200, {"consequences": _jsonable(
                runtime.consequences(limit=limit))}
        if action == "self-model":
            limit = _query_int(query, "limit", default=50, minimum=1,
                               maximum=500)
            statements = runtime.self_model_statements(limit=limit)
            computed = runtime.state()["self_model"]
            from experiment.self_model import gap_vs_computed
            return 200, {
                "statements": _jsonable(statements),
                "latest": _jsonable(statements[0] if statements else None),
                "calcule": _jsonable(computed),
                "ecart_vs_calcule": _jsonable(gap_vs_computed(
                    statements[0] if statements else None, computed)),
            }
        if action == "mnemos":
            at = query.get("at") or None
            return 200, _jsonable(runtime.mnemos_state(at=at))
        if action == "relations":
            return 200, _jsonable(runtime.relations())
    raise _err(404, "not_found", f"Ressource inconnue : {action}")


def _instance_post(ctx: AppContext, instance_id: str, action: str,
                   body: dict) -> tuple[int, dict]:
    with ctx.lock:
        runtime = ctx.get_runtime(instance_id)

        if action == "interact":
            _reject_unknown(body, {"text", "actor", "idempotency_key",
                                   "retry_of"})
            text = _str_field(body, "text", required=True, max_len=4000)
            actor = _ident_field(body, "actor", default="parfait")
            idem = _str_field(body, "idempotency_key", max_len=200)
            retry_of = _str_field(body, "retry_of", max_len=200)
            return 200, _jsonable(runtime.interact(
                text, actor=actor, idempotency_key=idem or None,
                retry_of=retry_of or None))

        if action == "remember":
            _reject_unknown(body, {"kind", "content", "importance", "provenance"})
            kind = _str_field(body, "kind", required=True, max_len=40)
            if not _KIND_RE.match(kind):
                raise _bad("« kind » doit être en minuscules (a-z, 0-9, _).")
            content = _str_field(body, "content", required=True, max_len=4000)
            importance = _int_field(body, "importance", minimum=1, maximum=5,
                                    default=3)
            provenance = _ident_field(body, "provenance",
                                      default="user_explicit")
            if provenance in ("self", "relation"):
                raise _bad(f"provenance « {provenance} » réservée à "
                           "son canal réel (mémoire auto-écrite / "
                           "message d'une autre instance).")
            return 201, _jsonable(
                runtime.remember(kind, content, importance=importance,
                                 provenance=provenance)
            )

        if action == "rule-ranking":
            # Outil d'analyse explicite : classement par règles, pas une
            # IA, jamais une décision d'instance.
            _reject_unknown(body, {"query", "candidates", "use_history"})
            query_text = _str_field(body, "query", required=True, max_len=1000)
            if "candidates" not in body:
                raise _bad("Le champ « candidates » est requis.")
            candidates = _validate_candidates(body["candidates"])
            use_history = _bool_field(body, "use_history", default=True)
            return 200, _jsonable(
                runtime.rank_candidates_by_rules(
                    query_text, candidates, use_history=use_history)
            )

        if action == "correct":
            _reject_unknown(
                body, {"decision_id", "corrected_action", "explanation"})
            decision_id = _str_field(body, "decision_id", required=True,
                                     max_len=200)
            corrected = _str_field(body, "corrected_action", required=True,
                                   max_len=120)
            explanation = _str_field(body, "explanation", required=True,
                                     max_len=2000)
            return 200, _jsonable(
                runtime.correct(decision_id, corrected, explanation))

        if action == "deadline":
            _reject_unknown(body, {"title", "due_at", "importance"})
            title = _str_field(body, "title", required=True, max_len=200)
            due_at = _str_field(body, "due_at", required=True, max_len=64)
            try:
                datetime.fromisoformat(due_at.replace("Z", "+00:00"))
            except ValueError:
                raise _bad("« due_at » doit être une date ISO 8601.") from None
            importance = _int_field(body, "importance", minimum=1, maximum=5,
                                    default=3)
            return 201, _jsonable(
                runtime.register_deadline(title, due_at, importance=importance))

        if action == "advance":
            _reject_unknown(body, {"seconds", "hours", "days"})
            seconds = _num_field(body, "seconds", minimum=0, maximum=86_400 * 3650,
                                 default=0.0)
            hours = _num_field(body, "hours", minimum=0, maximum=24 * 3650,
                               default=0.0)
            days = _num_field(body, "days", minimum=0, maximum=3650, default=0.0)
            if seconds + hours * 3600 + days * 86_400 <= 0:
                raise _bad("Indiquez une durée strictement positive "
                           "(seconds, hours ou days).")
            return 200, _jsonable(
                runtime.advance_time(seconds=seconds, hours=hours, days=days))

        if action == "tick":
            _reject_unknown(body, set())
            return 200, _jsonable(runtime.tick())

        if action == "modulation":
            _reject_unknown(body, {"enabled", "max_bonus"})
            enabled = _bool_field(body, "enabled", required=True)
            max_bonus = _num_field(body, "max_bonus", minimum=0.0, maximum=0.5)
            return 200, _jsonable(
                runtime.set_modulation(enabled, max_bonus=max_bonus))

        if action == "self-snapshot":
            _reject_unknown(body, set())
            return 201, _jsonable(runtime.take_self_snapshot(cause="api"))

        if action == "works":
            _reject_unknown(body, {"title", "objective", "due_at",
                                   "importance", "actor"})
            title = _str_field(body, "title", required=True, max_len=200)
            objective = _str_field(body, "objective", required=True,
                                   max_len=2000)
            due_at = _str_field(body, "due_at", max_len=64)
            if due_at is not None:
                try:
                    datetime.fromisoformat(due_at.replace("Z", "+00:00"))
                except ValueError:
                    raise _bad("« due_at » doit être une date ISO 8601.") from None
            importance = _int_field(body, "importance", minimum=1,
                                    maximum=5, default=3)
            actor = _ident_field(body, "actor", default="operateur")
            return 201, {"work": _jsonable(runtime.create_work(
                title, objective, due_at=due_at, importance=importance,
                actor=actor))}

        if action == "mnemos-forget":
            _reject_unknown(body, {"memory_id", "reason", "actor"})
            memory_id = _str_field(body, "memory_id", required=True,
                                   max_len=64)
            reason = _str_field(body, "reason", required=True,
                                max_len=2000)
            actor = _ident_field(body, "actor", default="operateur")
            return 200, _jsonable(runtime.forget_memory(
                _uuid(memory_id, "memory_id"), reason=reason,
                actor=actor))

        if action == "mnemos-consolidate":
            _reject_unknown(body, {"memory_ids", "content",
                                   "importance", "actor"})
            memory_ids = body.get("memory_ids")
            if (not isinstance(memory_ids, list)
                    or any(not isinstance(x, str) for x in memory_ids)):
                raise _bad("« memory_ids » doit être une liste "
                           "d'identifiants.")
            content = _str_field(body, "content", required=True,
                                 max_len=4000)
            importance = _int_field(body, "importance", minimum=1,
                                    maximum=5, default=3)
            actor = _ident_field(body, "actor", default="operateur")
            return 201, _jsonable(runtime.consolidate_memories(
                [_uuid(x, "memory_id") for x in memory_ids],
                content=content, importance=importance, actor=actor))

        if action == "snapshot":
            _reject_unknown(body, {"label"})
            label = _str_field(body, "label", max_len=120, default="") or ""
            return 201, _jsonable(runtime.snapshot(label=label))

        if action == "clone":
            _reject_unknown(body, {"name"})
            name = _str_field(body, "name", max_len=120)
            return 201, {"instance": _jsonable(runtime.clone(name=name))}

        if action == "pause":
            _reject_unknown(body, set())
            return 200, _jsonable(runtime.pause())

        if action == "resume":
            _reject_unknown(body, set())
            try:
                return 200, _jsonable(runtime.resume())
            except RuntimeError:
                # Runtime fermé par une pause antérieure : on rouvre proprement
                # (la réouverture journalise la reprise côté runtime).
                ctx.evict_runtime(instance_id)
                fresh = ctx.get_runtime(instance_id)
                return 200, {"life_state": _jsonable(fresh.instance).get(
                    "life_state"), "resumed": True}

    raise _err(404, "not_found", f"Action inconnue : {action}")



def _instance_llm(ctx: AppContext, instance_id: str, action: str,
                  method: str, query: dict, body: dict) -> tuple[int, dict]:
    """Routes /api/instances/<id>/llm/{calls,ask,decide}."""
    if action == "calls":
        if method != "GET":
            raise _err(405, "method_not_allowed", "Méthode non autorisée.")
        limit = _query_int(query, "limit", default=50, minimum=1, maximum=200)
        with ctx.lock:
            runtime = ctx.get_runtime(instance_id)
            return 200, {"calls": _jsonable(runtime.llm_calls(limit=limit))}
    if method != "POST":
        raise _err(405, "method_not_allowed", "Méthode non autorisée.")
    arm = _str_field(body, "arm", max_len=40, default="memory_time")
    if arm not in ARMS:
        raise _bad(f"Bras inconnu : {arm}. Valides : {', '.join(ARMS)}.")
    with ctx.lock:
        runtime = ctx.get_runtime(instance_id)
        if action == "ask":
            _reject_unknown(body, {"question", "arm"})
            question = _str_field(body, "question", required=True,
                                  max_len=8000)
            return 200, _jsonable(runtime.ask_llm(
                question, arm=arm, session_secrets=ctx.session_secrets))
        if action == "act":
            # 0.13 : action libre, aucun candidat imposé.
            _reject_unknown(body, {"situation", "objective", "arm",
                                   "work_id"})
            situation = _str_field(body, "situation", required=True,
                                   max_len=8000)
            objective = _str_field(body, "objective", max_len=2000)
            work_id = _str_field(body, "work_id", max_len=64)
            if work_id is not None:
                work_id = _uuid(work_id, "work_id")
            return 201, _jsonable(runtime.act_free(
                situation, objective=objective, arm=arm,
                work_id=work_id, session_secrets=ctx.session_secrets))
        if action == "remember-self":
            # 0.13 : mémoire auto-écrite (ou refus de retenir).
            _reject_unknown(body, {"note", "event_id", "arm"})
            note = _str_field(body, "note", max_len=4000)
            event_id = _str_field(body, "event_id", max_len=64)
            if event_id is not None:
                event_id = _uuid(event_id, "event_id")
            return 200, _jsonable(runtime.write_self_memory(
                note=note, event_id=event_id, arm=arm,
                session_secrets=ctx.session_secrets))
        if action == "self-model":
            # 0.17 : l'instance énonce elle-même ce qu'elle croit être.
            _reject_unknown(body, {"note", "arm"})
            note = _str_field(body, "note", max_len=4000)
            return 201, _jsonable(runtime.state_self_model(
                note=note, arm=arm,
                session_secrets=ctx.session_secrets))
        if action == "mnemos-consolidate":
            # 0.17 : consolidation écrite par l'instance (ou refusée).
            _reject_unknown(body, {"memory_ids", "arm"})
            memory_ids = body.get("memory_ids")
            if (not isinstance(memory_ids, list)
                    or any(not isinstance(x, str) for x in memory_ids)):
                raise _bad("« memory_ids » doit être une liste "
                           "d'identifiants.")
            return 200, _jsonable(
                runtime.consolidate_memories_by_instance(
                    [_uuid(x, "memory_id") for x in memory_ids],
                    arm=arm, session_secrets=ctx.session_secrets))
        if action == "relation-message":
            # 0.17 : l'instance compose et envoie à une autre instance.
            _reject_unknown(body, {"recipient_id", "note",
                                   "in_reply_to", "arm"})
            recipient_id = _uuid(_str_field(
                body, "recipient_id", required=True, max_len=64))
            note = _str_field(body, "note", max_len=4000)
            in_reply_to = _str_field(body, "in_reply_to", max_len=64)
            if in_reply_to is not None:
                in_reply_to = _uuid(in_reply_to, "in_reply_to")
            recipient = ctx.get_runtime(recipient_id)
            return 201, _jsonable(runtime.send_relation_message(
                recipient, note=note, in_reply_to=in_reply_to, arm=arm,
                session_secrets=ctx.session_secrets))
        if action == "decide":
            _reject_unknown(body, {"query", "candidates", "arm"})
            query_text = _str_field(body, "query", required=True,
                                    max_len=2000)
            if "candidates" not in body:
                raise _bad("Le champ « candidates » est requis.")
            candidates = _validate_candidates(body["candidates"])
            return 200, _jsonable(runtime.decide_with_llm(
                query_text, candidates, arm=arm,
                session_secrets=ctx.session_secrets))
    raise _err(404, "not_found", f"Action LLM inconnue : {action}")


# ---------------------------------------------------------------------------
# Traçabilité causale (0.14 détection, 0.15 attribution encadrée)
# ---------------------------------------------------------------------------

def _reference_profile_request(raw):
    """Normalise la demande de profil optionnel (None = pas de profil)."""
    if raw is None or raw is False:
        return None
    if raw is True:
        raw = {}
    if not isinstance(raw, dict):
        raise _bad("« reference_profile » doit valoir true ou un objet "
                   "{probe_ids?, arm?, profile_kind?, protocol_ref?, "
                   "activated_by?}.")
    _reject_unknown(raw, {"probe_ids", "arm", "profile_kind",
                          "protocol_ref", "activated_by"})
    probe_ids = raw.get("probe_ids")
    if probe_ids is not None:
        if (not isinstance(probe_ids, list) or not probe_ids
                or any(not isinstance(x, str) for x in probe_ids)):
            raise _bad("« probe_ids » doit être une liste non vide de "
                       "chaînes.")
        if len(set(probe_ids)) != len(probe_ids):
            raise _bad("« probe_ids » contient des doublons.")
    arm = _str_field(raw, "arm", max_len=40, default="memory_time")
    if arm not in ARMS:
        raise _bad(f"Bras inconnu : {arm}. Valides : {', '.join(ARMS)}.")
    # Validation des sondes avant toute création d'instance.
    from experiment.causal_trace import PROBE_DEFINITIONS

    known = {definition["probe_id"] for definition in PROBE_DEFINITIONS}
    for probe_id in probe_ids or []:
        if probe_id not in known:
            raise _bad(f"sonde inconnue : {probe_id!r} "
                       f"(registre : {', '.join(sorted(known))})")
    profile_kind = _str_field(raw, "profile_kind", max_len=30,
                              default="instance_reelle")
    if profile_kind not in ("instance_reelle", "clone_isole"):
        raise _bad("« profile_kind » doit valoir « instance_reelle » "
                   "ou « clone_isole ».")
    protocol_ref = raw.get("protocol_ref")
    if protocol_ref is not None and not isinstance(protocol_ref, dict):
        raise _bad("« protocol_ref » doit être un objet "
                   "{protocol_id, protocol_hash, registered_at}.")
    activated_by = _str_field(raw, "activated_by", max_len=120)
    return {"probe_ids": probe_ids, "arm": arm,
            "profile_kind": profile_kind,
            "protocol_ref": protocol_ref,
            "activated_by": activated_by}


def _causal_probes(ctx: AppContext) -> tuple[int, dict]:
    with ctx.lock:
        detection = ctx.detection
        return 200, {
            "version": "causal-trace-0.16.0",
            "probe_registry_version": "neutral-probes-0.14.0",
            "proof_level": 0,
            "probes": _jsonable(detection.probe_definitions()),
            "default_reference_probe_ids": [
                "neutre-dossier-candidats", "neutre-atelier-libre"],
            "coding_version":
                "codage-0.16.0-choix-surface-sans-confiance",
            "estimate_default": _jsonable(detection.estimate()),
            "instrument_validity": _jsonable(
                ctx.validity.registry()),
        }


def _causal_health(ctx: AppContext) -> tuple[int, dict]:
    with ctx.lock:
        return 200, _jsonable(ctx.detection.store.verify())


def _causal_compare(ctx: AppContext, query: dict) -> tuple[int, dict]:
    raw_a, raw_b = query.get("a"), query.get("b")
    if not raw_a or not raw_b:
        raise _bad("Paramètres « a » et « b » requis (UUID d'instances "
                   "du même modèle).")
    instance_a, instance_b = _uuid(raw_a, "a"), _uuid(raw_b, "b")
    with ctx.lock:
        return 200, _jsonable(ctx.detection.compare(
            ctx.registry, instance_a, instance_b))


def _causal_instance_get(ctx: AppContext, instance_id: str,
                         action: str, query: dict) -> tuple[int, dict]:
    # Lectures causales : aucun runtime ouvert, instances inchangées.
    with ctx.lock:
        if ctx.registry.get_instance(instance_id) is None:
            raise _err(404, "instance_not_found",
                       f"Instance inconnue : {instance_id}")
        detection = ctx.detection
        if action == "cards":
            return 200, {"cards": _jsonable(detection.cards(instance_id)),
                         "proof_level": 0}
        if action == "probe-runs":
            return 200, {"probe_runs": _jsonable(
                detection.probe_runs(instance_id))}
        if action == "reference-profiles":
            return 200, {"reference_profiles": _jsonable(
                detection.reference_profiles(instance_id))}
        if action == "trajectory":
            limit = _query_int(query, "limit", default=500, minimum=1,
                               maximum=2000)
            return 200, _jsonable(detection.trajectory(
                ctx.registry, instance_id, limit=limit))
    raise _err(404, "not_found", f"Ressource causale inconnue : {action}")


def _causal_estimate(ctx: AppContext, instance_id: str,
                     query: dict) -> tuple[int, dict]:
    raw = query.get("probe_ids") or ""
    probe_ids = [x for x in raw.split(",") if x] or None
    with ctx.lock:
        if ctx.registry.get_instance(instance_id) is None:
            raise _err(404, "instance_not_found",
                       f"Instance inconnue : {instance_id}")
        instance = ctx.registry.get_instance(instance_id)
        try:
            estimate = ctx.detection.estimate(
                probe_ids, model_id=instance.get("model_id"))
        except ValueError as exc:
            raise _bad(str(exc)) from None
        return 200, {"estimate": _jsonable(estimate)}


def _causal_instance_post(ctx: AppContext, instance_id: str,
                          action: str, body: dict) -> tuple[int, dict]:
    from experiment.causal_trace import ProbeRunFailed

    with ctx.lock:
        detection = ctx.detection
        if action == "probe-runs":
            _reject_unknown(body, {"probe_id", "arm", "protocol_ref"})
            probe_id = _str_field(body, "probe_id", required=True,
                                  max_len=80)
            arm = _str_field(body, "arm", max_len=40,
                             default="memory_time")
            if arm not in ARMS:
                raise _bad(f"Bras inconnu : {arm}.")
            runtime = ctx.get_runtime(instance_id)
            try:
                run = detection.run_probe(
                    runtime, probe_id, arm=arm,
                    protocol_ref=body.get("protocol_ref"),
                    session_secrets=ctx.session_secrets)
            except ProbeRunFailed as failed:
                status = {"not_configured": 409}.get(
                    failed.error.kind, 502)
                return status, {
                    "error": {"code": f"llm_{failed.error.kind}",
                              "message": failed.error.message,
                              "provider": failed.error.provider},
                    "probe_run": _jsonable(failed.run),
                }
            return 201, {"probe_run": _jsonable(run)}
        if action == "reference-profile":
            request = _reference_profile_request(
                body if body else True)
            if ctx.registry.get_instance(instance_id) is None:
                raise _err(404, "instance_not_found",
                           f"Instance inconnue : {instance_id}")
            if request["profile_kind"] == "clone_isole":
                # Source jamais ouverte : copie lecture seule, sondes
                # sur le clone uniquement.
                def _clone_runtime(clone_id):
                    from integration.runtime import InstanceRuntime
                    return InstanceRuntime(ctx.registry, clone_id)
                profile = detection.run_reference_profile_clone(
                    ctx.registry, instance_id, _clone_runtime,
                    request["probe_ids"], arm=request["arm"],
                    protocol_ref=request.get("protocol_ref"),
                    activated_by=request.get("activated_by"),
                    session_secrets=ctx.session_secrets)
            else:
                runtime = ctx.get_runtime(instance_id)
                profile = detection.run_reference_profile(
                    runtime, request["probe_ids"], arm=request["arm"],
                    profile_kind="instance_reelle",
                    protocol_ref=request.get("protocol_ref"),
                    activated_by=request.get("activated_by"),
                    session_secrets=ctx.session_secrets)
            if profile["status"] == "refuse_sans_modele":
                return 409, {
                    "error": {
                        "code": "llm_not_configured",
                        "message": ("aucun modèle réel introduit : "
                                    "profil de référence refusé et "
                                    "journalisé, aucune réponse "
                                    "simulée"),
                        "provider": None,
                    },
                    "reference_profile": _jsonable(profile),
                }
            return 201, {"reference_profile": _jsonable(profile)}
        if action == "cards":
            _reject_unknown(body, {"probe_run_id",
                                   "reference_profile_id",
                                   "reference_run_id", "uncertainty",
                                   "witness_instance_ids",
                                   "proof_level", "protocol_ref",
                                   "conclusion", "searched",
                                   "witness_age_tolerance_days"})
            if "proof_level" in body and body["proof_level"] != 0:
                raise _bad("Le niveau émis par la détection est "
                           "forcé à 0 ; les niveaux 1-3 passent par "
                           "POST /api/causal/cards/<id>/level, signés.")
            probe_run_id = _str_field(body, "probe_run_id",
                                      required=True, max_len=64)
            probe_run_id = _uuid(probe_run_id, "probe_run_id")
            reference_profile_id = _str_field(
                body, "reference_profile_id", max_len=64)
            if reference_profile_id:
                reference_profile_id = _uuid(
                    reference_profile_id, "reference_profile_id")
            reference_run_id = _str_field(body, "reference_run_id",
                                          max_len=64)
            if reference_run_id:
                reference_run_id = _uuid(reference_run_id,
                                         "reference_run_id")
            uncertainty = body.get("uncertainty")
            if uncertainty is not None and not isinstance(
                    uncertainty, str):
                raise _bad("« uncertainty » doit être une chaîne non "
                           "vide.")
            witnesses_raw = body.get("witness_instance_ids") or []
            if (not isinstance(witnesses_raw, list)
                    or any(not isinstance(x, str)
                           for x in witnesses_raw)):
                raise _bad("« witness_instance_ids » doit être une "
                           "liste d'UUID.")
            witnesses = [_uuid(x, "witness_instance_ids")
                         for x in witnesses_raw]
            card = detection.create_card(
                ctx.registry, instance_id, probe_run_id=probe_run_id,
                reference_profile_id=reference_profile_id,
                reference_run_id=reference_run_id,
                uncertainty=uncertainty,
                witness_instance_ids=witnesses,
                protocol_ref=body.get("protocol_ref"),
                conclusion=body.get("conclusion"),
                searched=body.get("searched"),
                witness_age_tolerance_days=float(
                    body.get("witness_age_tolerance_days")
                    if body.get("witness_age_tolerance_days")
                    is not None else 1.0))
            return 201, {"card": _jsonable(card)}
    raise _err(404, "not_found", f"Action causale inconnue : {action}")



def _causal_instrument_validity(ctx: AppContext, method: str,
                                query: dict,
                                body: dict | None) -> tuple[int, dict]:
    """Registre de validité 0.16 : lecture et entrée signée."""
    with ctx.lock:
        if method == "GET":
            if query.get("probe_id"):
                entry = ctx.validity.lookup(
                    query.get("model_id"), query["probe_id"],
                    query.get("probe_version")
                    or "neutral-probes-0.14.0",
                    query.get("arm") or "memory_time")
                return 200, {"instrument_validity": _jsonable(entry)}
            return 200, _jsonable(ctx.validity.registry(
                model_id=query.get("model_id")))
        _reject_unknown(body, {"instrument", "status",
                               "plafond_conclusion", "limites",
                               "controles", "protocol_ref",
                               "signed_by", "raw_artifact",
                               "direction", "conditions_usage",
                               "provisoire",
                               "supersedes_validity_id", "source"})
        entry = ctx.validity.add_entry(
            instrument=body.get("instrument"),
            status=body.get("status"),
            plafond_conclusion=body.get("plafond_conclusion"),
            limites=body.get("limites"),
            controles=body.get("controles"),
            protocol_ref=body.get("protocol_ref"),
            signed_by=body.get("signed_by"),
            raw_artifact=body.get("raw_artifact"),
            direction=body.get("direction"),
            conditions_usage=body.get("conditions_usage"),
            provisoire=body.get("provisoire", True),
            supersedes_validity_id=body.get(
                "supersedes_validity_id"),
            source=body.get("source"))
        return 201, {"instrument_validity": _jsonable(entry)}


def _causal_card_get(ctx: AppContext, card_id: str) -> tuple[int, dict]:
    with ctx.lock:
        detail = ctx.attribution.card_detail(card_id)
    if detail is None:
        raise _err(404, "card_not_found", f"Fiche inconnue : {card_id}")
    return 200, _jsonable(detail)


def _causal_overview(ctx: AppContext) -> tuple[int, dict]:
    with ctx.lock:
        return 200, _jsonable(ctx.attribution.overview())


def _causal_cards_list(ctx: AppContext) -> tuple[int, dict]:
    with ctx.lock:
        cards = ctx.detection.all_cards()
        return 200, {"cards": _jsonable(cards), "count": len(cards)}


def _causal_aggregates(ctx: AppContext, method: str,
                       body: dict | None) -> tuple[int, dict]:
    with ctx.lock:
        if method == "GET":
            return 200, {"aggregates": _jsonable(
                ctx.attribution.aggregates())}
        _reject_unknown(body, {"pattern", "threshold", "occurrences",
                               "contrary_occurrences", "statistics",
                               "conclusion", "uncertainty",
                               "signed_by",
                               "instrument_validity"})
        aggregate = ctx.attribution.create_aggregate(
            pattern=body.get("pattern"), threshold=body.get("threshold"),
            occurrences=body.get("occurrences"),
            contrary_occurrences=body.get("contrary_occurrences"),
            statistics=body.get("statistics"),
            conclusion=body.get("conclusion")
            or "association_exploratoire",
            uncertainty=body.get("uncertainty"),
            signed_by=body.get("signed_by"),
            instrument_validity=body.get("instrument_validity"))
        return 201, {"aggregate": _jsonable(aggregate)}


def _causal_retro_card(ctx: AppContext, body: dict) -> tuple[int, dict]:
    _reject_unknown(body, {
        "source_experiment", "source_artifacts", "reference_kind",
        "limits", "behavior", "initial_state", "current_state",
        "conclusion", "uncertainty", "witnesses",
        "alternative_hypotheses", "protocol_ref", "instance_id",
        "instance_ids", "model", "interval", "difference", "searched"})
    with ctx.lock:
        card = ctx.attribution.retroactive_card(
            source_experiment=body.get("source_experiment"),
            source_artifacts=body.get("source_artifacts"),
            reference_kind=body.get("reference_kind"),
            limits=body.get("limits"), behavior=body.get("behavior"),
            initial_state=body.get("initial_state"),
            current_state=body.get("current_state"),
            conclusion=body.get("conclusion"),
            uncertainty=body.get("uncertainty"),
            witnesses=body.get("witnesses"),
            alternative_hypotheses=body.get("alternative_hypotheses"),
            protocol_ref=body.get("protocol_ref"),
            instance_id=body.get("instance_id"),
            instance_ids=body.get("instance_ids"),
            model=body.get("model"), interval=body.get("interval"),
            difference=body.get("difference"),
            searched=body.get("searched"))
    return 201, {"card": _jsonable(card)}


def _causal_card_post(ctx: AppContext, card_id: str, action: str,
                      body: dict) -> tuple[int, dict]:
    """Attribution encadrée 0.15 : actes signés, refus journalisés."""
    with ctx.lock:
        attribution = ctx.attribution
        if ctx.detection.get_card(card_id) is None:
            raise _err(404, "card_not_found",
                       f"Fiche inconnue : {card_id}")
        if action == "hypotheses":
            _reject_unknown(body, {"statement", "status", "basis",
                                   "signed_by", "uncertainty",
                                   "hypothesis_id",
                                   "supersedes_row_id"})
            hypothesis = attribution.add_hypothesis(
                card_id, statement=body.get("statement"),
                status=body.get("status") or "ouverte",
                basis=body.get("basis"),
                signed_by=body.get("signed_by"),
                uncertainty=body.get("uncertainty"),
                hypothesis_id=body.get("hypothesis_id"),
                supersedes_row_id=body.get("supersedes_row_id"))
            return 201, {"hypothesis": _jsonable(hypothesis)}
        if action == "validations":
            _reject_unknown(body, {"kind", "checks", "verdict",
                                   "signed_by", "statement",
                                   "uncertainty"})
            validation = attribution.add_validation(
                kind=body.get("kind"),
                subject={"kind": "card", "ref_id": card_id},
                checks=body.get("checks"), verdict=body.get("verdict"),
                signed_by=body.get("signed_by"),
                statement=body.get("statement"),
                uncertainty=body.get("uncertainty"))
            return 201, {"validation": _jsonable(validation)}
        if action == "technical-validation":
            _reject_unknown(body, set())
            validation = attribution.technical_validation(card_id)
            return 201, {"validation": _jsonable(validation)}
        if action == "level":
            _reject_unknown(body, {"requested_level", "evidence",
                                   "validation_ids", "statement",
                                   "uncertainty", "signed_by"})
            decision = attribution.request_level(
                card_id,
                requested_level=body.get("requested_level"),
                evidence=body.get("evidence"),
                validation_ids=body.get("validation_ids"),
                statement=body.get("statement"),
                uncertainty=body.get("uncertainty"),
                signed_by=body.get("signed_by"))
            # Accord 201, refus 409 — dans les deux cas la décision
            # est journalisée et rendue, jamais un silence.
            status = 201 if decision["outcome"] == "accorde" else 409
            return status, {"level_decision": _jsonable(decision)}
        if action == "analysis-layers":
            _reject_unknown(body, {"kind", "statement", "signed_by",
                                   "uncertainty", "source_hashes",
                                   "situations"})
            layer = ctx.validity.add_analysis_layer(
                subject_kind="card", subject_ref_id=card_id,
                kind=body.get("kind") or "relecture",
                statement=body.get("statement"),
                signed_by=body.get("signed_by"),
                uncertainty=body.get("uncertainty"),
                source_hashes=body.get("source_hashes"),
                situations=body.get("situations"))
            return 201, {"analysis_layer": _jsonable(layer)}
        if action == "lower-level":
            _reject_unknown(body, {"to_level", "reason", "signed_by",
                                   "uncertainty"})
            decision = attribution.lower_level(
                card_id, to_level=body.get("to_level"),
                reason=body.get("reason"),
                signed_by=body.get("signed_by"),
                uncertainty=body.get("uncertainty"))
            return 201, {"level_decision": _jsonable(decision)}
    raise _err(404, "not_found", f"Action d'attribution inconnue : {action}")


def _ab_get_list(ctx: AppContext) -> tuple[int, dict]:
    try:
        from experiment.protocol import list_runs
    except Exception as exc:
        raise _err(500, "runtime_unavailable",
                   "Le protocole A/B (experiment.protocol) est indisponible : "
                   f"{type(exc).__name__}: {exc}") from exc
    with ctx.lock:
        return 200, {"runs": _jsonable(list_runs(ctx.registry))}


def _ab_get_one(ctx: AppContext, run_id: str) -> tuple[int, dict]:
    if not _IDENT_RE.match(run_id):
        raise _bad("« run_id » contient des caractères non autorisés.")
    try:
        from experiment.protocol import get_run
    except Exception as exc:
        raise _err(500, "runtime_unavailable",
                   "Le protocole A/B (experiment.protocol) est indisponible : "
                   f"{type(exc).__name__}: {exc}") from exc
    with ctx.lock:
        run = get_run(ctx.registry, run_id)
    if run is None:
        raise _err(404, "run_not_found", f"Run A/B inconnu : {run_id}")
    return 200, _jsonable(run)


def _ab_post(ctx: AppContext, body: dict) -> tuple[int, dict]:
    _reject_unknown(body, {"base_instance_id", "arms", "repetitions",
                           "horizons_days", "decision_mode"})
    base_raw = _str_field(body, "base_instance_id", required=True, max_len=64)
    base_id = _uuid(base_raw, "base_instance_id")
    arms = body.get("arms")
    if arms is not None:
        if (not isinstance(arms, list) or not arms
                or any(not isinstance(a, str) for a in arms)):
            raise _bad("« arms » doit être une liste non vide de chaînes.")
        unknown = sorted(set(arms) - set(ARMS))
        if unknown:
            raise _bad(f"Bras inconnu(s) : {', '.join(unknown)}. "
                       f"Bras valides : {', '.join(ARMS)}.")
        if len(set(arms)) != len(arms):
            raise _bad("« arms » contient des doublons.")
    repetitions = _int_field(body, "repetitions", minimum=1, maximum=10,
                             default=3)
    decision_mode = _str_field(body, "decision_mode", max_len=16,
                               default="llm")
    if decision_mode != "llm":
        raise _bad("Seule une vraie IA décide dans le protocole A/B : "
                   "« decision_mode » doit valoir « llm » ou être omis.")
    horizons = body.get("horizons_days")
    if horizons is not None:
        if (not isinstance(horizons, list) or not (1 <= len(horizons) <= 6)
                or any(isinstance(h, bool) or not isinstance(h, (int, float))
                       or h < 0 or h > 365 for h in horizons)):
            raise _bad("« horizons_days » doit être une liste de 1 à 6 "
                       "nombres entre 0 et 365.")
    try:
        from experiment.protocol import run_ab
    except Exception as exc:
        raise _err(500, "runtime_unavailable",
                   "Le protocole A/B (experiment.protocol) est indisponible : "
                   f"{type(exc).__name__}: {exc}") from exc
    with ctx.lock:
        if ctx.registry.get_instance(base_id) is None:
            raise _err(404, "instance_not_found",
                       f"Instance de base inconnue : {base_id}")
        # Fermer le runtime de la base : fichiers checkpointés avant clonage,
        # et le protocole ne doit jamais polluer la base.
        ctx.evict_runtime(base_id)
        kwargs: dict[str, Any] = {"arms": arms, "repetitions": repetitions,
                                  "session_secrets": ctx.session_secrets}
        if horizons is not None:
            kwargs["horizons_days"] = tuple(horizons)
        report = run_ab(ctx.registry, base_id, **kwargs)
    return 201, _jsonable(report)


# ---------------------------------------------------------------------------
# Routage
# ---------------------------------------------------------------------------

def _organes_overview(ctx: AppContext) -> tuple[int, dict]:
    """Vue laboratoire des organes, LECTURE SEULE stricte.

    Scan des journaux chaînés en SQLite ``mode=ro`` : aucune instance
    n'est ouverte, aucun runtime créé, rien n'est écrit — les
    instances historiques et protégées restent intactes au hash près.
    """
    import json as _json
    import sqlite3 as _sqlite3

    with ctx.lock:
        instances = ctx.registry.list_instances(include_demo=True)
        totals = {
            "instances": len(instances),
            "self_model_statements": 0,
            "instances_avec_enonce": 0,
            "mnemos_forgotten": 0,
            "mnemos_consolidations": 0,
            "relation_messages": 0,
            "relation_pairs": 0,
        }
        pairs: dict[tuple, dict] = {}
        per_instance = []
        for instance in instances:
            iid = instance["instance_id"]
            journal_path = (ctx.data_dir / "instances" / iid
                            / "experiment.sqlite")
            counts = {"self_model_stated": 0,
                      "mnemos_memory_forgotten": 0,
                      "mnemos_consolidation": 0,
                      "relation_message_sent": 0,
                      "relation_message_received": 0}
            if journal_path.exists():
                db = _sqlite3.connect(
                    f"file:{journal_path}?mode=ro", uri=True)
                try:
                    for event_type, n in db.execute(
                            "SELECT type, COUNT(*) FROM journal_events "
                            "WHERE instance_id=? GROUP BY type", (iid,)):
                        if event_type in counts:
                            counts[event_type] = int(n)
                    for (payload_json,) in db.execute(
                            "SELECT payload_json FROM journal_events "
                            "WHERE instance_id=? AND "
                            "type='relation_message_sent'", (iid,)):
                        payload = _json.loads(payload_json)
                        key = tuple(sorted((
                            payload.get("sender_instance_id"),
                            payload.get("recipient_instance_id"))))
                        pair = pairs.setdefault(key, {
                            "instances": list(key), "messages": 0})
                        pair["messages"] += 1
                finally:
                    db.close()
            totals["self_model_statements"] += counts["self_model_stated"]
            if counts["self_model_stated"]:
                totals["instances_avec_enonce"] += 1
            totals["mnemos_forgotten"] += counts[
                "mnemos_memory_forgotten"]
            totals["mnemos_consolidations"] += counts[
                "mnemos_consolidation"]
            totals["relation_messages"] += counts[
                "relation_message_sent"]
            if any(counts.values()):
                per_instance.append({
                    "instance_id": iid,
                    "name": instance["name"],
                    "self_model_statements": counts["self_model_stated"],
                    "mnemos_forgotten": counts[
                        "mnemos_memory_forgotten"],
                    "mnemos_consolidations": counts[
                        "mnemos_consolidation"],
                    "relation_sent": counts["relation_message_sent"],
                    "relation_received": counts[
                        "relation_message_received"],
                })
        totals["relation_pairs"] = len(pairs)
        return 200, {
            "version": "organes-0.17.0",
            "lecture_seule": True,
            "totals": totals,
            "relation_pairs_detail": sorted(
                pairs.values(),
                key=lambda p: (-p["messages"], p["instances"])),
            "instances_avec_organes_actifs": per_instance,
            "note": ("scan lecture seule des journaux chaînés ; "
                     "aucune instance ouverte ni modifiée"),
        }


_GET_ACTIONS = {"state", "history", "trajectory", "memories", "decisions",
                "deadlines", "export", "self-snapshot", "free-actions",
                "self-memories", "works", "consequences", "self-model",
                "mnemos", "relations"}
_POST_ACTIONS = {"interact", "remember", "rule-ranking", "correct", "deadline",
                 "advance", "tick", "modulation", "snapshot", "clone",
                 "pause", "resume", "self-snapshot", "works",
                 "mnemos-forget", "mnemos-consolidate"}


def _transversal_overview(ctx: AppContext) -> tuple[int, dict]:
    """Vue transversale : comptes séparés, statuts, usage organes."""
    from transversal.audit_engine import AuditEngine
    from transversal.discovery import DiscoveryEngine
    from transversal.identity_graph import IdentityGraph
    with ctx.lock:
        registry = ctx.registry
        graph = IdentityGraph(registry, ctx.data_dir,
                              audit=AuditEngine(ctx.data_dir)).build()
        usage = DiscoveryEngine(ctx.data_dir).usage_summary(registry)
        store_check = ctx.transversal_store.verify()
    return 200, _jsonable({
        "version": "transversal-0.19.0", "counts": graph["counts"],
        "status_counts": graph["status_counts"],
        "relations": len(graph["relations"]),
        "snapshots": len(graph["snapshots"]),
        "organ_usage": usage, "transversal_store": store_check,
        "anomalies_declared": __import__(
            "transversal.anomalies", fromlist=["declared_anomalies"]
        ).declared_anomalies(),
        "note": graph["note"]})


def _transversal_graph(ctx: AppContext) -> tuple[int, dict]:
    from transversal.identity_graph import IdentityGraph
    with ctx.lock:
        graph = IdentityGraph(ctx.registry, ctx.data_dir).build()
    return 200, _jsonable(graph)


def _transversal_audit(ctx: AppContext, instance_id: str,
                       record: bool) -> tuple[int, dict]:
    from transversal.audit_engine import AuditEngine
    with ctx.lock:
        if ctx.registry.get_instance(instance_id) is None:
            raise _err(404, "instance_not_found",
                       f"Instance inconnue : {instance_id}")
        result = AuditEngine(ctx.data_dir,
                             store=ctx.transversal_store).audit_instance(
                                 instance_id, record=record)
    return 200, _jsonable(result)


def _transversal_discovery(ctx: AppContext, instance_id: str,
                           query: dict) -> tuple[int, dict]:
    from transversal.discovery import DiscoveryEngine
    limit = _query_int(query, "limit", default=50, minimum=1, maximum=500)
    with ctx.lock:
        if ctx.registry.get_instance(instance_id) is None:
            raise _err(404, "instance_not_found",
                       f"Instance inconnue : {instance_id}")
        result = DiscoveryEngine(ctx.data_dir).collect_instance(
            instance_id, limit_per_engine=limit)
    return 200, _jsonable(result)


def _transversal_policy_decide(ctx: AppContext,
                               body: dict) -> tuple[int, dict]:
    _reject_unknown(body, {"subject", "role", "permission",
                           "instance_id", "instance_suspended",
                           "integrity_unverified"})
    subject = _str_field(body, "subject", required=True, max_len=80)
    role = _ident_field(body, "role")
    permission = _str_field(body, "permission", required=True, max_len=32)
    instance_id = _str_field(body, "instance_id", max_len=64)
    if instance_id:
        instance_id = _uuid(instance_id)
    with ctx.lock:
        decision = ctx.policy.decide(
            subject=subject, role=role, permission=permission,
            instance_id=instance_id,
            instance_suspended=_bool_field(
                body, "instance_suspended", default=False),
            integrity_unverified=_bool_field(
                body, "integrity_unverified", default=False))
    return 200, _jsonable(decision)


def _transversal_lifecycle(ctx: AppContext, instance_id: str,
                           method: str, body: dict | None
                           ) -> tuple[int, dict]:
    from transversal.lifecycle import LifecycleManager
    with ctx.lock:
        manager = LifecycleManager(ctx.registry, ctx.transversal_store)
        if ctx.registry.get_instance(instance_id) is None:
            raise _err(404, "instance_not_found",
                       f"Instance inconnue : {instance_id}")
        if method == "GET":
            return 200, _jsonable({
                **manager.states(
                    instance_id,
                    runtime_open=instance_id in ctx._runtimes),
                "history": manager.history(instance_id)})
        _reject_unknown(body, {"domain", "to_state", "actor", "reason"})
        record = manager.transition(
            instance_id,
            domain=_str_field(body, "domain", required=True, max_len=32),
            to_state=_str_field(body, "to_state", required=True,
                                max_len=32),
            actor=_str_field(body, "actor", required=True, max_len=80),
            reason=_str_field(body, "reason", max_len=500) or "")
    return 201, _jsonable(record)


def _transversal_evidence(ctx: AppContext) -> tuple[int, dict]:
    from transversal.evidence import EvidenceEngine
    with ctx.lock:
        try:
            causal = ctx.detection.overview()
        except Exception:
            causal = None
        dossier = EvidenceEngine(
            ctx.registry, ctx.data_dir,
            store=ctx.transversal_store).build_dossier(
                causal_overview=_jsonable(causal) if causal else None)
    return 200, _jsonable(dossier)


def handle(method: str, path: str, query: dict | None, body: Any,
           ctx: AppContext) -> tuple[int, dict]:
    """Point d'entrée unique, testable sans socket.

    ``query`` : dict de chaînes (premier paramètre de chaque clé).
    ``body`` : objet JSON déjà parsé, ou None.
    Renvoie toujours ``(status, dict JSON-sérialisable)``.
    """
    query = query or {}
    try:
        segments = [s for s in path.split("/") if s != ""]
        if not segments or segments[0] != "api":
            raise _err(404, "not_found", f"Chemin inconnu : {path}")

        if segments == ["api", "health"]:
            if method != "GET":
                raise _err(405, "method_not_allowed", "Méthode non autorisée.")
            return _health(ctx)

        if segments == ["api", "llm", "providers"]:
            if method != "GET":
                raise _err(405, "method_not_allowed", "Méthode non autorisée.")
            return _llm_providers(ctx)

        if segments == ["api", "llm", "session"]:
            if method != "POST":
                raise _err(405, "method_not_allowed", "Méthode non autorisée.")
            return _llm_session(ctx, _require_object(body))

        if segments == ["api", "llm", "session", "clear"]:
            if method != "POST":
                raise _err(405, "method_not_allowed", "Méthode non autorisée.")
            return _llm_session_clear(ctx, _require_object(body))

        if segments == ["api", "llm", "test"]:
            if method != "POST":
                raise _err(405, "method_not_allowed", "Méthode non autorisée.")
            return _llm_test(ctx, _require_object(body))

        if segments == ["api", "instances"]:
            if method == "GET":
                return _list_instances(ctx, query)
            if method == "POST":
                return _create_instance(ctx, _require_object(body))
            raise _err(405, "method_not_allowed", "Méthode non autorisée.")

        if len(segments) == 4 and segments[1] == "instances":
            instance_id = _uuid(segments[2])
            action = segments[3]
            if action in _GET_ACTIONS and method == "GET":
                return _instance_get(ctx, instance_id, action, query)
            if action in _POST_ACTIONS and method == "POST":
                return _instance_post(ctx, instance_id, action,
                                      _require_object(body))
            if action in _GET_ACTIONS or action in _POST_ACTIONS:
                raise _err(405, "method_not_allowed",
                           "Méthode non autorisée.")
            raise _err(404, "not_found", f"Action inconnue : {action}")

        if (len(segments) == 5 and segments[1] == "instances"
                and segments[3] == "self-snapshot"
                and segments[4] == "settings"):
            if method != "POST":
                raise _err(405, "method_not_allowed",
                           "Méthode non autorisée.")
            body_obj = _require_object(body)
            _reject_unknown(body_obj, {"enabled"})
            enabled = _bool_field(body_obj, "enabled", required=True)
            with ctx.lock:
                runtime = ctx.get_runtime(_uuid(segments[2]))
                return 200, {"self_snapshot": _jsonable(
                    runtime.set_self_snapshot_enabled(enabled))}

        if (len(segments) == 6 and segments[1] == "instances"
                and segments[3] == "works"):
            if method != "POST":
                raise _err(405, "method_not_allowed",
                           "Méthode non autorisée.")
            work_id = _uuid(segments[4], "work_id")
            sub = segments[5]
            body_obj = _require_object(body)
            with ctx.lock:
                runtime = ctx.get_runtime(_uuid(segments[2]))
                if sub == "deliver":
                    _reject_unknown(body_obj, {"content", "actor",
                                               "action_id"})
                    content = _str_field(body_obj, "content",
                                         required=True, max_len=8000)
                    actor = _ident_field(body_obj, "actor",
                                         default="operateur")
                    action_id = _str_field(body_obj, "action_id",
                                           max_len=64)
                    if action_id is not None:
                        action_id = _uuid(action_id, "action_id")
                    return 201, _jsonable(runtime.deliver_work(
                        work_id, content, actor=actor,
                        action_id=action_id))
                if sub == "review":
                    _reject_unknown(body_obj, {"outcome", "constat",
                                               "actor"})
                    outcome = _str_field(body_obj, "outcome",
                                         required=True, max_len=20)
                    if outcome not in ("erreur", "accepte"):
                        raise _bad("« outcome » doit valoir « erreur » "
                                   "ou « accepte ».")
                    constat = _str_field(body_obj, "constat",
                                         max_len=4000)
                    if outcome == "erreur" and not constat:
                        raise _bad("« constat » requis pour "
                                   "outcome=erreur.")
                    actor = _ident_field(body_obj, "actor",
                                         default="operateur")
                    return 200, _jsonable(runtime.review_work(
                        work_id, outcome, constat=constat, actor=actor))
            raise _err(404, "not_found", f"Action travail inconnue : {sub}")

        if (len(segments) == 5 and segments[1] == "instances"
                and segments[3] == "llm"):
            return _instance_llm(ctx, _uuid(segments[2]), segments[4],
                                 method, query, _require_object(body))


        if segments[:2] == ["api", "causal"]:
            rest = segments[2:]
            if rest == ["probes"]:
                if method != "GET":
                    raise _err(405, "method_not_allowed",
                               "Méthode non autorisée.")
                return _causal_probes(ctx)
            if rest == ["health"]:
                if method != "GET":
                    raise _err(405, "method_not_allowed",
                               "Méthode non autorisée.")
                return _causal_health(ctx)
            if rest == ["instrument-validity"]:
                if method not in ("GET", "POST"):
                    raise _err(405, "method_not_allowed",
                               "Méthode non autorisée.")
                return _causal_instrument_validity(
                    ctx, method, query,
                    _require_object(body) if method == "POST"
                    else None)
            if rest == ["overview"]:
                if method != "GET":
                    raise _err(405, "method_not_allowed",
                               "Méthode non autorisée.")
                return _causal_overview(ctx)
            if rest == ["cards"]:
                if method != "GET":
                    raise _err(405, "method_not_allowed",
                               "Méthode non autorisée.")
                return _causal_cards_list(ctx)
            if rest == ["aggregates"]:
                if method not in ("GET", "POST"):
                    raise _err(405, "method_not_allowed",
                               "Méthode non autorisée.")
                return _causal_aggregates(
                    ctx, method,
                    _require_object(body) if method == "POST" else None)
            if rest == ["retro-cards"]:
                if method != "POST":
                    raise _err(405, "method_not_allowed",
                               "Méthode non autorisée.")
                return _causal_retro_card(ctx, _require_object(body))
            if rest == ["compare"]:
                if method != "GET":
                    raise _err(405, "method_not_allowed",
                               "Méthode non autorisée.")
                return _causal_compare(ctx, query)
            if len(rest) == 2 and rest[0] == "cards":
                if method != "GET":
                    raise _err(405, "method_not_allowed",
                               "Méthode non autorisée.")
                return _causal_card_get(ctx, _uuid(rest[1], "card_id"))
            if len(rest) == 3 and rest[0] == "cards" and rest[2] in (
                    "hypotheses", "level", "lower-level",
                    "validations", "technical-validation",
                    "analysis-layers"):
                if method != "POST":
                    raise _err(405, "method_not_allowed",
                               "Méthode non autorisée.")
                return _causal_card_post(
                    ctx, _uuid(rest[1], "card_id"), rest[2],
                    _require_object(body))
            if len(rest) == 3 and rest[0] == "instances":
                causal_instance_id = _uuid(rest[1])
                causal_action = rest[2]
                if causal_action in ("cards", "probe-runs",
                                     "reference-profiles",
                                     "trajectory") and method == "GET":
                    return _causal_instance_get(
                        ctx, causal_instance_id, causal_action, query)
                if causal_action in ("cards", "probe-runs",
                                     "reference-profile") \
                        and method == "POST":
                    return _causal_instance_post(
                        ctx, causal_instance_id, causal_action,
                        _require_object(body))
                if causal_action in ("cards", "probe-runs",
                                     "reference-profiles",
                                     "trajectory",
                                     "reference-profile"):
                    raise _err(405, "method_not_allowed",
                               "Méthode non autorisée.")
                raise _err(404, "not_found",
                           f"Action causale inconnue : {causal_action}")
            if (len(rest) == 4 and rest[0] == "instances"
                    and rest[2] == "reference-profile"
                    and rest[3] == "estimate"):
                if method != "GET":
                    raise _err(405, "method_not_allowed",
                               "Méthode non autorisée.")
                return _causal_estimate(ctx, _uuid(rest[1]), query)
            raise _err(404, "not_found", f"Chemin inconnu : {path}")

        if segments[:2] == ["api", "transversal"]:
            rest = segments[2:]
            if rest == ["overview"] and method == "GET":
                return _transversal_overview(ctx)
            if rest == ["graph"] and method == "GET":
                return _transversal_graph(ctx)
            if rest == ["evidence"] and method == "GET":
                return _transversal_evidence(ctx)
            if rest == ["policy", "decide"] and method == "POST":
                return _transversal_policy_decide(
                    ctx, _require_object(body))
            if len(rest) == 2 and rest[0] == "audit" and method == "GET":
                return _transversal_audit(
                    ctx, _uuid(rest[1]),
                    query.get("record", "false").lower() == "true")
            if len(rest) == 2 and rest[0] == "discovery" \
                    and method == "GET":
                return _transversal_discovery(ctx, _uuid(rest[1]), query)
            if len(rest) == 2 and rest[0] == "lifecycle" \
                    and method in ("GET", "POST"):
                return _transversal_lifecycle(
                    ctx, _uuid(rest[1]), method,
                    _require_object(body) if method == "POST" else None)
            raise _err(404, "not_found", f"Chemin inconnu : {path}")

        if len(segments) == 3 and segments[:2] == ["api", "visual"]:
            if method != "GET":
                raise _err(405, "method_not_allowed",
                           "Méthode non autorisée.")
            from app import visual as _visual
            routes = {
                "overview": lambda: _visual.visual_overview(
                    ctx.registry, ctx.data_dir),
                "blocks": lambda: _visual.visual_blocks(
                    ctx.registry, ctx.data_dir, query),
                "events": lambda: _visual.visual_events(
                    ctx.registry, ctx.data_dir, query),
                "engines": lambda: _visual.visual_engines(
                    ctx.registry, ctx.data_dir),
                "cohorts": lambda: _visual.visual_cohorts(
                    ctx.registry, ctx.data_dir, query),
                "series": lambda: _visual.visual_series(
                    ctx.registry, ctx.data_dir, query),
                "anomalies": lambda: _visual.visual_anomalies(
                    ctx.registry, ctx.data_dir),
                "search": lambda: _visual.visual_search(
                    ctx.registry, ctx.data_dir, query),
                "correlation": lambda: _visual.visual_correlation(
                    ctx.registry, ctx.data_dir, query),
            }
            name = segments[2]
            if name in routes:
                return 200, _jsonable(routes[name]())
            if name == "event":
                detail = _visual.visual_event_detail(
                    ctx.registry, ctx.data_dir, query)
                if detail is None:
                    raise _err(404, "not_found", "Événement introuvable.")
                return 200, _jsonable(detail)
            if name == "engine":
                detail = _visual.visual_engine_detail(
                    ctx.registry, ctx.data_dir, query)
                if detail is None:
                    raise _err(404, "not_found", "Moteur introuvable.")
                return 200, _jsonable(detail)
            raise _err(404, "not_found", f"Chemin inconnu : {path}")

        if segments == ["api", "organes", "overview"]:
            if method != "GET":
                raise _err(405, "method_not_allowed",
                           "Méthode non autorisée.")
            return _organes_overview(ctx)

        if segments == ["api", "ab"]:
            if method == "GET":
                return _ab_get_list(ctx)
            if method == "POST":
                return _ab_post(ctx, _require_object(body))
            raise _err(405, "method_not_allowed", "Méthode non autorisée.")

        if len(segments) == 3 and segments[1] == "ab":
            if method != "GET":
                raise _err(405, "method_not_allowed", "Méthode non autorisée.")
            return _ab_get_one(ctx, segments[2])

        raise _err(404, "not_found", f"Chemin inconnu : {path}")

    except ApiError as exc:
        return exc.status, {"error": {"code": exc.code, "message": exc.message}}
    except LLMError as exc:
        status = {"auth": 401, "rate_limit": 429, "timeout": 504,
                  "not_configured": 409, "validation": 400}.get(
                      exc.kind, 502)
        return status, {"error": {"code": f"llm_{exc.kind}",
                                  "message": exc.message,
                                  "provider": exc.provider}}
    except ValueError as exc:
        # Erreur de domaine du runtime (ex. avancer une horloge réelle).
        return 400, {"error": {"code": "validation_error",
                               "message": str(exc) or "Valeur invalide."}}
    except KeyError as exc:
        return 404, {"error": {"code": "not_found",
                               "message": f"Élément introuvable : {exc}"}}
    except RuntimeError as exc:
        return 409, {"error": {"code": "state_conflict",
                               "message": str(exc) or "Conflit d'état."}}
    except Exception:  # jamais de stacktrace au client
        return 500, {"error": {"code": "internal_error",
                               "message": "Erreur interne du serveur."}}
