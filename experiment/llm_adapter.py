"""Adaptateur LLM journalisé — aucun appel externe implicite.

Sans provider configuré, ``call()`` lève une ``RuntimeError`` explicite :
MUSE ne contacte jamais un modèle « en douce ». Avec un provider
(callable ``request -> dict`` ou objet ``generate(prompt, context=...)``),
chaque appel est journalisé intégralement via le callback fourni :
prompt, contexte, provenance du contexte, paramètres, seed, température,
sortie brute et latence. ``FakeLLMProvider`` est un double local
déterministe, étiqueté fake, pour tests et démo.
"""
from __future__ import annotations

import hashlib
import json
import time
import uuid
from dataclasses import asdict, dataclass, field
from typing import Any, Callable

from .llm_gateway import redact_secrets


@dataclass(frozen=True)
class LLMCallRecord:
    call_id: str
    instance_id: str
    prompt: str
    context: dict
    context_provenance: tuple
    model_id: str
    temperature: float
    seed: int | None
    params: dict
    output: Any
    latency_seconds: float
    provider_label: str
    fake: bool

    def to_dict(self) -> dict:
        data = asdict(self)
        data["context_provenance"] = list(self.context_provenance)
        return data


class FakeLLMProvider:
    """Provider local déterministe, étiqueté fake. Aucun réseau."""

    label = "fake-local"
    fake = True

    def generate(self, prompt: str, *, context: dict) -> str:
        digest = hashlib.sha256(
            json.dumps({"prompt": prompt, "context": context},
                       sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
        ).hexdigest()
        return json.dumps(
            {"mode": "fake", "label": self.label, "digest": digest},
            ensure_ascii=False, sort_keys=True,
        )

    def __call__(self, request: dict) -> dict:
        return {
            "output": self.generate(request["prompt"], context=request.get("context", {})),
            "provider_label": self.label,
            "fake": True,
        }


class JournalizedLLMAdapter:
    def __init__(self, provider=None, journal_append: Callable | None = None):
        self.provider = provider
        self.journal_append = journal_append

    def call(self, *, instance_id: str, prompt: str, context: dict,
             context_provenance: list, model_id: str,
             temperature: float = 0.0, seed: int | None = None,
             params: dict | None = None) -> dict:
        if self.provider is None:
            raise RuntimeError(
                "aucun provider LLM configuré : aucun appel externe implicite"
            )
        params = dict(params or {})
        request = {
            "instance_id": instance_id,
            "prompt": prompt,
            "context": context,
            "context_provenance": list(context_provenance),
            "model_id": model_id,
            "temperature": temperature,
            "seed": seed,
            "params": params,
        }
        started = time.monotonic()
        if callable(self.provider):
            response = self.provider(request)
        elif hasattr(self.provider, "generate"):
            response = self.provider.generate(prompt, context=context)
        else:
            raise TypeError("provider LLM : callable ou objet generate() attendu")
        latency = time.monotonic() - started
        if isinstance(response, dict):
            output = response.get("output", response)
            label = response.get("provider_label",
                                 getattr(self.provider, "label", type(self.provider).__name__))
            fake = bool(response.get("fake", getattr(self.provider, "fake", False)))
        else:
            output = response
            label = getattr(self.provider, "label", type(self.provider).__name__)
            fake = bool(getattr(self.provider, "fake", False))
        record = LLMCallRecord(
            call_id=str(uuid.uuid4()),
            instance_id=instance_id,
            prompt=prompt,
            context=context,
            context_provenance=tuple(context_provenance),
            model_id=model_id,
            temperature=float(temperature),
            seed=seed,
            params=params,
            output=output,
            latency_seconds=round(latency, 6),
            provider_label=str(label),
            fake=fake,
        )
        payload = redact_secrets(record.to_dict())
        if self.journal_append is not None:
            self.journal_append(event_type="llm_call", payload=payload)
        return payload
