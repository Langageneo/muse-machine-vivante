"""Couche expérimentale MUSE 0.15 « Attribution encadrée » : horloge, journal,
registre, modulation, protocole A/B, Porte des IA, autonomie,
traçabilité causale (détection niveau 0, attribution encadrée)."""
from .autonomy import AUTONOMY_VERSION, parse_free_action, parse_self_memory
from .causal_trace import (
    CAUSAL_TRACE_VERSION, Attribution, CausalTraceStore, Detection,
)
from .clock import VirtualClock
from .journal import EventJournal
from .llm_adapter import JournalizedLLMAdapter, LLMCallRecord
from .llm_context import build_context, build_decision_prompt
from .llm_gateway import LLMConfig, LLMError, LLMProviderClient, provider_status
from .modulation import POLICY_VERSION, compute_adjustments, modulation_provenance
from .registry import InstanceRegistry

__all__ = [
    "AUTONOMY_VERSION", "parse_free_action", "parse_self_memory",
    "CAUSAL_TRACE_VERSION", "Attribution", "CausalTraceStore",
    "Detection",
    "VirtualClock", "EventJournal", "InstanceRegistry",
    "POLICY_VERSION", "compute_adjustments", "modulation_provenance",
    "JournalizedLLMAdapter", "LLMCallRecord",
    "LLMConfig", "LLMError", "LLMProviderClient", "provider_status",
    "build_context", "build_decision_prompt",
]
