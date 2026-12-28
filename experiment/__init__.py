"""Couche expérimentale MUSE 0.10 : horloge, journal, registre, modulation,
protocole A/B, Porte des IA (passerelle LLM journalisée)."""
from .clock import VirtualClock
from .journal import EventJournal
from .llm_adapter import FakeLLMProvider, JournalizedLLMAdapter, LLMCallRecord
from .llm_context import build_context, build_decision_prompt
from .llm_gateway import LLMConfig, LLMError, LLMProviderClient, provider_status
from .modulation import POLICY_VERSION, compute_adjustments, modulation_provenance
from .registry import InstanceRegistry

__all__ = [
    "VirtualClock", "EventJournal", "InstanceRegistry",
    "POLICY_VERSION", "compute_adjustments", "modulation_provenance",
    "JournalizedLLMAdapter", "FakeLLMProvider", "LLMCallRecord",
    "LLMConfig", "LLMError", "LLMProviderClient", "provider_status",
    "build_context", "build_decision_prompt",
]
