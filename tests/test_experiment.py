"""Tests de la couche expérimentale : horloge, journal, registre,
modulation, adaptateur LLM journalisé."""
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from experiment.clock import VirtualClock
from experiment.journal import GENESIS_HASH, EventJournal
from experiment.llm_adapter import JournalizedLLMAdapter
from experiment.modulation import (
    POLICY_VERSION, compute_adjustments, explain, modulation_provenance,
)
from experiment.registry import InstanceRegistry

START = "2026-12-20T08:00:00+00:00"


class ClockTests(unittest.TestCase):
    def test_virtual_clock_frozen_then_advances(self):
        clock = VirtualClock(start=START)
        self.assertEqual(clock.now_iso(), START)
        self.assertEqual(clock.now_iso(), START)  # figée sans advance
        clock.advance(days=2, hours=3)
        self.assertEqual(clock.now_iso(), "2026-12-22T11:00:00+00:00")
        self.assertEqual(clock.monotonic(), 2 * 86400 + 3 * 3600)

    def test_advance_negative_and_real_mode_forbidden(self):
        clock = VirtualClock(start=START)
        with self.assertRaises(ValueError):
            clock.advance(seconds=-1)
        real = VirtualClock(mode="real")
        with self.assertRaises(ValueError):
            real.advance(days=1)
        self.assertLess(
            abs((real.now() - datetime.now(timezone.utc)).total_seconds()), 5)

    def test_state_roundtrip(self):
        clock = VirtualClock(start=START)
        clock.advance(days=1)
        restored = VirtualClock.from_state(clock.state())
        self.assertEqual(restored.state(), clock.state())

    def test_naive_datetime_rejected(self):
        with self.assertRaises(ValueError):
            VirtualClock(start=datetime(2026, 12, 20, 8, 0))


class JournalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.clock = VirtualClock(start=START)
        self.journal = EventJournal(
            Path(self.tmp.name) / "experiment.sqlite", self.clock)

    def tearDown(self):
        self.journal.close()
        self.tmp.cleanup()

    def test_chain_revision_and_genesis(self):
        first = self.journal.append("inst-1", "genesis", {"a": 1})
        self.clock.advance(hours=1)
        second = self.journal.append(
            "inst-1", "interaction", {"text": "bonjour"},
            parent_id=first["event_id"], cause="test")
        self.assertEqual(first["revision"], 1)
        self.assertEqual(first["prev_hash"], GENESIS_HASH)
        self.assertEqual(second["revision"], 2)
        self.assertEqual(second["prev_hash"], first["hash"])
        self.assertEqual(second["parent_id"], first["event_id"])
        verify = self.journal.verify("inst-1")
        self.assertTrue(verify["valid"])
        self.assertEqual(verify["count"], 2)
        self.assertEqual(verify["head_hash"], second["hash"])
        self.assertFalse(verify["empty"])

    def test_instances_isolated_and_pagination(self):
        for i in range(5):
            self.journal.append("inst-1", "tick", {"i": i})
        self.journal.append("inst-2", "genesis", {})
        self.assertEqual(self.journal.count("inst-1"), 5)
        self.assertEqual(self.journal.count("inst-1", "tick"), 5)
        page = self.journal.list_events("inst-1", limit=2, offset=2)
        self.assertEqual([e["payload"]["i"] for e in page], [2, 3])
        desc = self.journal.list_events("inst-1", limit=1, descending=True)
        self.assertEqual(desc[0]["payload"]["i"], 4)
        self.assertTrue(self.journal.verify("inst-2")["valid"])
        self.assertTrue(self.journal.verify("inconnue")["empty"])

    def test_outbox_lifecycle(self):
        intent = self.journal.outbox_begin("inst-1", "decide", {"q": "x"})
        pending = self.journal.outbox_pending("inst-1")
        self.assertEqual([p["intent_id"] for p in pending], [intent])
        self.journal.outbox_complete(intent)
        self.assertEqual(self.journal.outbox_pending("inst-1"), [])
        intent2 = self.journal.outbox_begin("inst-1", "decide", {})
        self.journal.outbox_mark(intent2, "diverged", detail="crash")
        counts = self.journal.outbox_counts("inst-1")
        self.assertEqual(counts["completed"], 1)
        self.assertEqual(counts["diverged"], 1)
        with self.assertRaises(ValueError):
            self.journal.outbox_mark(intent2, "nimporte_quoi")

    def test_close_idempotent(self):
        self.journal.close()
        self.journal.close()
        with self.assertRaises(RuntimeError):
            self.journal.append("inst-1", "tick", {})


class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.registry = InstanceRegistry(Path(self.tmp.name) / "data")

    def tearDown(self):
        self.registry.close()
        self.tmp.cleanup()

    def test_create_get_list_update(self):
        instance = self.registry.create_instance(
            "Instance A", start_at=START, config={"seed": 1})
        self.assertEqual(instance["life_state"], "created")
        self.assertTrue(instance["modulation"]["enabled"])  # 0.12 : ON par défaut (nouvelles instances)
        self.assertEqual(instance["modulation"]["policy_version"], POLICY_VERSION)
        self.assertEqual(instance["clock"]["now_iso"], START)
        self.assertTrue(Path(instance["dir"]).is_dir())
        self.assertEqual(len(instance["config_hash"]), 64)
        fetched = self.registry.get_instance(instance["instance_id"])
        self.assertEqual(fetched["config"], {"seed": 1})
        self.assertIsNone(self.registry.get_instance("inconnue"))
        demo = self.registry.create_instance("Démo", demo=True, start_at=START)
        self.assertEqual(len(self.registry.list_instances()), 2)
        self.assertEqual(len(self.registry.list_instances(include_demo=False)), 1)
        updated = self.registry.update_instance(
            instance["instance_id"], life_state="running", name="Instance A2")
        self.assertEqual(updated["name"], "Instance A2")
        with self.assertRaises(ValueError):
            self.registry.update_instance(instance["instance_id"], config={})
        self.assertEqual(
            self.registry.instance_dir(demo["instance_id"]).name,
            demo["instance_id"])


    def test_create_without_model_explicit_state(self):
        instance = self.registry.create_instance("En attente", start_at=START)
        self.assertIsNone(instance["model_id"])
        self.assertIsNone(instance["provider"])
        fetched = self.registry.get_instance(instance["instance_id"])
        self.assertIsNone(fetched["model_id"])
        self.assertIsNone(fetched["provider"])

    def test_simulated_provider_refused(self):
        for provider in ("mock", "fake", "deterministic-mock"):
            with self.assertRaises(ValueError):
                self.registry.create_instance(
                    "Refusée", start_at=START, provider=provider,
                    model_id="modele-test")
        with self.assertRaises(ValueError):
            self.registry.create_instance(
                "Incomplète", start_at=START, provider="ollama")


class ModulationTests(unittest.TestCase):
    CANDIDATES = [
        {"action_id": "a", "temporal_fit": 1.0},
        {"action_id": "b", "temporal_fit": 0.5},
        {"action_id": "c"},  # défaut neutre 0.5
        {"action_id": "d", "temporal_fit": 0.0},
    ]

    def test_bounded_and_monotone_in_pressure(self):
        low = compute_adjustments(pressure=0.2, attention=0.0,
                                  candidates=self.CANDIDATES, max_bonus=0.15)
        high = compute_adjustments(pressure=0.9, attention=0.0,
                                   candidates=self.CANDIDATES, max_bonus=0.15)
        for action in low:
            self.assertGreaterEqual(high[action], low[action])
            self.assertGreaterEqual(low[action], 0.0)
            self.assertLessEqual(high[action], 0.15)  # plafond dur
        self.assertEqual(high["d"], 0.0)
        self.assertEqual(high["b"], high["c"])  # défaut neutre
        full = compute_adjustments(pressure=1.0, attention=1.0,
                                   candidates=self.CANDIDATES, max_bonus=0.15)
        self.assertEqual(full["a"], 0.15)  # plafond atteint, jamais dépassé

    def test_provenance_and_explain(self):
        adjustments = compute_adjustments(
            pressure=0.5, attention=0.5, candidates=self.CANDIDATES)
        provenance = modulation_provenance(
            enabled=True, pressure=0.5, attention=0.5,
            adjustments=adjustments, max_bonus=0.15)
        self.assertEqual(provenance["policy_version"], POLICY_VERSION)
        self.assertTrue(provenance["applied"])
        off = modulation_provenance(
            enabled=False, pressure=0.5, attention=0.5,
            adjustments=adjustments, max_bonus=0.15)
        self.assertFalse(off["applied"])
        self.assertEqual(off["adjustments"], {})
        explained = explain(pressure=0.5, attention=0.5,
                            candidates=self.CANDIDATES)
        self.assertEqual(len(explained["candidates"]), 4)
        with self.assertRaises(ValueError):
            compute_adjustments(pressure=float("nan"), attention=0,
                                candidates=self.CANDIDATES)


class LLMAdapterTests(unittest.TestCase):
    def test_no_provider_raises_explicitly(self):
        adapter = JournalizedLLMAdapter()
        with self.assertRaisesRegex(RuntimeError, "aucun provider LLM configuré"):
            adapter.call(instance_id="i", prompt="p", context={},
                         context_provenance=[], model_id="m")

    def test_stub_provider_journalized(self):
        # Double local de test uniquement (tests/) : le produit ne
        # fournit aucun provider simulé.
        def stub_provider(request):
            return {"output": "réponse du double de test",
                    "provider_label": "stub-local-test"}
        journalized = []
        adapter = JournalizedLLMAdapter(
            provider=stub_provider,
            journal_append=lambda event_type, payload: journalized.append(
                (event_type, payload)))
        record = adapter.call(
            instance_id="inst-1", prompt="Bonjour ?",
            context={"memories": ["m1"]},
            context_provenance=["memory:m1"], model_id="modele-test-local",
            temperature=0.0, seed=42, params={"max_tokens": 10})
        self.assertNotIn("fake", record)
        self.assertEqual(record["provider_label"], "stub-local-test")
        self.assertEqual(record["seed"], 42)
        self.assertEqual(len(journalized), 1)
        event_type, payload = journalized[0]
        self.assertEqual(event_type, "llm_call")
        self.assertEqual(payload["prompt"], "Bonjour ?")
        self.assertEqual(payload["context_provenance"], ["memory:m1"])
        self.assertIn("output", payload)
        self.assertIn("latency_seconds", payload)


if __name__ == "__main__":
    unittest.main()
