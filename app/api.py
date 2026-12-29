"""API JSON de l'Observatoire MUSE 0.11 — routage et validation.

La logique est volontairement séparée du transport HTTP : ``handle()``
prend (méthode, chemin, query, corps déjà parsé, contexte) et renvoie
``(status, dict)``. Elle est donc testable sans socket. ``app.server``
ne s'occupe que du transport (Host/Origin, taille du corps, statiques).

Contrat respecté : voir /tmp/muse09-contract.md (section app/).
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

VERSION = "0.12.0"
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
            runtime = InstanceRuntime(registry, instance_id)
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
    if available:
        try:
            with ctx.lock:
                count = len(ctx.registry.list_instances(include_demo=True))
        except Exception:
            count = None
    return 200, {
        "ok": available,
        "service": "muse-observatory",
        "version": VERSION,
        "runtime_available": available,
        "instances": count,
        "data_dir": str(ctx.data_dir),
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
         "modulation_enabled", "modulation"},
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
        unknown = set(modulation_body) - {"enabled", "max_bonus"}
        if unknown:
            raise _bad(f"champs modulation inconnus : {sorted(unknown)}")
        if "enabled" in modulation_body:
            if not isinstance(modulation_body["enabled"], bool):
                raise _bad("« modulation.enabled » doit être un booléen.")
            kwargs["modulation_enabled"] = modulation_body["enabled"]
        if "max_bonus" in modulation_body:
            kwargs["modulation_max_bonus"] = float(
                modulation_body["max_bonus"])
    if "modulation_enabled" in body:
        kwargs["modulation_enabled"] = _bool_field(
            body, "modulation_enabled", default=True)
    with ctx.lock:
        instance = ctx.registry.create_instance(name, **kwargs)
    return 201, {"instance": _jsonable(instance)}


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
    elif action in ("memories", "decisions"):
        _query_int(query, "limit", default=50, minimum=1, maximum=500)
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
                "temporal_self": _jsonable(runtime._temporal_self_state())}
    raise _err(404, "not_found", f"Ressource inconnue : {action}")


def _instance_post(ctx: AppContext, instance_id: str, action: str,
                   body: dict) -> tuple[int, dict]:
    with ctx.lock:
        runtime = ctx.get_runtime(instance_id)

        if action == "interact":
            _reject_unknown(body, {"text", "actor"})
            text = _str_field(body, "text", required=True, max_len=4000)
            actor = _ident_field(body, "actor", default="parfait")
            return 200, _jsonable(runtime.interact(text, actor=actor))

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

_GET_ACTIONS = {"state", "history", "trajectory", "memories", "decisions",
                "deadlines", "export", "self-snapshot"}
_POST_ACTIONS = {"interact", "remember", "rule-ranking", "correct", "deadline",
                 "advance", "tick", "modulation", "snapshot", "clone",
                 "pause", "resume", "self-snapshot"}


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
                and segments[3] == "llm"):
            return _instance_llm(ctx, _uuid(segments[2]), segments[4],
                                 method, query, _require_object(body))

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
