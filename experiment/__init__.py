"""Couche expérimentale MUSE 0.17 « Organes NEO MUSE » : horloge, journal,
registre, modulation, protocole A/B, Porte des IA, autonomie,
traçabilité causale (détection, attribution, validité bornée),
organes (SELF-MODEL énoncé, MNEMOS, RELATION)."""
from .autonomy import AUTONOMY_VERSION, parse_free_action, parse_self_memory
from .causal_trace import (
    CAUSAL_TRACE_VERSION, Attribution, CausalTraceStore, Detection,
)
from .clock import VirtualClock
from .journal import EventJournal
from .llm_adapter import JournalizedLLMAdapter, LLMCallRecord
from .llm_context import build_context, build_decision_prompt
from .llm_gateway import LLMConfig, LLMError, LLMProviderClient, provider_status
from .mnemos import MNEMOS_VERSION, mnemos_state, parse_consolidation
from .modulation import POLICY_VERSION, compute_adjustments, modulation_provenance
from .registry import InstanceRegistry
from .relation import RELATION_VERSION, fold_relations, parse_relation_message
from .self_model import (
    SELF_MODEL_VERSION, fold_statements, gap_vs_computed,
    parse_self_model_statement,
)

__all__ = [
    "AUTONOMY_VERSION", "parse_free_action", "parse_self_memory",
    "CAUSAL_TRACE_VERSION", "Attribution", "CausalTraceStore",
    "Detection",
    "VirtualClock", "EventJournal", "InstanceRegistry",
    "POLICY_VERSION", "compute_adjustments", "modulation_provenance",
    "JournalizedLLMAdapter", "LLMCallRecord",
    "LLMConfig", "LLMError", "LLMProviderClient", "provider_status",
    "build_context", "build_decision_prompt",
    "SELF_MODEL_VERSION", "parse_self_model_statement",
    "fold_statements", "gap_vs_computed",
    "MNEMOS_VERSION", "mnemos_state", "parse_consolidation",
    "RELATION_VERSION", "parse_relation_message", "fold_relations",
]
