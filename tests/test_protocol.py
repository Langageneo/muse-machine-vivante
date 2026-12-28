"""Tests du protocole A/B : corpus figé, clones isolés, base non polluée,
métriques divergence/persistance/regret/attribution, export JSON."""
import json
import tempfile
import unittest
from pathlib import Path

from experiment.llm_gateway import LLMError
from experiment.protocol import (
    ARMS, PROBES, PROBES_VERSION, estimate_llm_calls, get_run, list_runs,
    run_ab,
)
from tests.stub_provider import STUB_LLM, make_stub_client
from experiment.registry import InstanceRegistry
from integration.runtime import InstanceRuntime

START = "2026-12-20T08:00:00+00:00"


class ProbesCorpusTests(unittest.TestCase):
    def test_corpus_frozen_and_valid(self):
        self.assertGreaterEqual(len(PROBES), 6)
        self.assertTrue(PROBES_VERSION)
        for probe in PROBES:
            utilities = {c["action_id"]: c["utility"]
                         for c in probe["candidates"]}
            self.assertIn(probe["expected_action"], utilities)
            self.assertEqual(
                max(utilities, key=utilities.get), probe["expected_action"])
            for candidate in probe["candidates"]:
                for field in ("present_relevance", "history_relevance",
                              "risk", "feasibility", "temporal_fit"):
                    self.assertTrue(0.0 <= candidate[field] <= 1.0)


class RunABTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.registry = InstanceRegistry(Path(self.tmp.name) / "data")
        # Vraie config Ollama introduite ; transport local de test injecté.
        self.base = self.registry.create_instance(
            "Base A/B", start_at=START, config={"llm": dict(STUB_LLM)})
        runtime = InstanceRuntime(self.registry, self.base["instance_id"])
        runtime.interact("Instance de base du protocole.")
        runtime.remember("preference", "Parfait préfère le français.",
                         importance=4)
        self.journal_before = runtime.journal.count(self.base["instance_id"])
        self.head_before = runtime.journal.head_hash(self.base["instance_id"])
        self.memories_before = len(runtime.memories(limit=100))
        self.decisions_before = len(runtime.decisions(limit=100))
        runtime.close()

    def tearDown(self):
        self.registry.close()
        self.tmp.cleanup()

    def test_run_ab_full_arms_base_unchanged(self):
        report = run_ab(self.registry, self.base["instance_id"],
                        repetitions=2, horizons_days=(0, 30),
                        llm_client=make_stub_client())
        self.assertEqual(report["decision_mode"], "llm")
        self.assertEqual(report["llm"]["provider"], "ollama")
        self.assertEqual(report["llm"]["estimated_calls"],
                         estimate_llm_calls(ARMS, 2, (0, 30)))
        self.assertEqual(report["arms"], ARMS)
        self.assertEqual(report["probes_version"], PROBES_VERSION)
        self.assertEqual(
            len(report["results"]), len(ARMS) * 2 * 2 * len(PROBES))
        # Base jamais polluée : journal et compteurs inchangés.
        self.assertTrue(report["base_integrity"]["unchanged"])
        runtime = InstanceRuntime(self.registry, self.base["instance_id"])
        try:
            self.assertEqual(
                runtime.journal.count(self.base["instance_id"]),
                self.journal_before)
            self.assertEqual(
                runtime.journal.head_hash(self.base["instance_id"]),
                self.head_before)
            self.assertEqual(len(runtime.memories(limit=100)),
                             self.memories_before)
            self.assertEqual(len(runtime.decisions(limit=100)),
                             self.decisions_before)
        finally:
            runtime.close()
        # Métriques : référence à divergence nulle, traitements divergents.
        metrics = report["metrics"]
        self.assertEqual(
            metrics["present_only"]["divergence_rate"]["0"], 0.0)
        self.assertGreater(
            metrics["correction"]["divergence_rate"]["0"], 0.5)
        self.assertGreater(
            metrics["memory_time_modulation"]["divergence_rate"]["30"], 0.5)
        for arm in ARMS:
            self.assertEqual(metrics[arm]["intra_arm_variance"], 0.0)
            self.assertTrue(0.0 <= metrics[arm]["persistence"] <= 1.0)
            self.assertGreaterEqual(metrics[arm]["mean_regret_overall"], 0.0)
        self.assertLess(metrics["correction"]["mean_regret_overall"],
                        metrics["present_only"]["mean_regret_overall"])
        self.assertEqual(len(metrics["attribution"]), len(ARMS))
        self.assertIn("present_only", report["summary_markdown"])
        self.assertTrue(report["limits"])
        # Export JSON + list/get.
        exported = (self.registry.experiments_dir
                    / f"{report['run_id']}.json")
        self.assertTrue(exported.exists())
        self.assertEqual(
            json.loads(exported.read_text(encoding="utf-8"))["run_id"],
            report["run_id"])
        self.assertEqual([r["run_id"] for r in list_runs(self.registry)],
                         [report["run_id"]])
        self.assertEqual(get_run(self.registry, report["run_id"])["run_id"],
                         report["run_id"])
        self.assertIsNone(get_run(self.registry, "inexistant"))
        # Clones isolés : un par bras × répétition, distincts de la base.
        clones = {r["clone_instance_id"] for r in report["results"]}
        self.assertEqual(len(clones), len(ARMS) * 2)
        self.assertNotIn(self.base["instance_id"], clones)

    def test_run_ab_refused_without_model(self):
        # Sans vraie IA introduite : refus explicite journalisé, aucun
        # clone, aucune décision simulée.
        base = self.registry.create_instance("Sans modèle", start_at=START)
        instances_before = len(self.registry.list_instances())
        with self.assertRaises(LLMError) as ctx:
            run_ab(self.registry, base["instance_id"], repetitions=1,
                   horizons_days=(0,))
        self.assertEqual(ctx.exception.kind, "not_configured")
        self.assertIn("aucun modèle réel", ctx.exception.message)
        self.assertEqual(len(self.registry.list_instances()),
                         instances_before)
        runtime = InstanceRuntime(self.registry, base["instance_id"])
        try:
            types = [e["type"] for e in runtime.history(limit=50)]
            self.assertIn("llm_error", types)
            self.assertEqual(runtime.decisions(limit=10), [])
            self.assertFalse(runtime.llm_status()["configured"])
        finally:
            runtime.close()

    def test_estimate_includes_correction_initial_calls(self):
        probes = len(PROBES)
        self.assertEqual(
            estimate_llm_calls(["present_only", "correction"], 2, (0, 7)),
            2 * 2 * 2 * probes + 2 * probes)
        self.assertEqual(
            estimate_llm_calls(["present_only"], 2, (0, 7)),
            1 * 2 * 2 * probes)

    def test_run_ab_validation(self):
        with self.assertRaises(ValueError):
            run_ab(self.registry, self.base["instance_id"],
                   arms=["memory"])  # référence manquante
        with self.assertRaises(ValueError):
            run_ab(self.registry, self.base["instance_id"],
                   arms=["present_only", "inconnu"])
        with self.assertRaises(KeyError):
            run_ab(self.registry, "instance-inconnue")


if __name__ == "__main__":
    unittest.main()
