"""Couche expérimentale MUSE 0.9 : horloge, journal, registre, modulation,
protocole A/B, adaptateur LLM journalisé."""
from .clock import VirtualClock
from .journal import EventJournal
from .llm_adapter import FakeLLMProvider, JournalizedLLMAdapter, LLMCallRecord
from .modulation import POLICY_VERSION, compute_adjustments, modulation_provenance
from .registry import InstanceRegistry

__all__ = [
    "VirtualClock", "EventJournal", "InstanceRegistry",
    "POLICY_VERSION", "compute_adjustments", "modulation_provenance",
    "JournalizedLLMAdapter", "FakeLLMProvider", "LLMCallRecord",
]
