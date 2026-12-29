"""Tests MUSE 0.12 « Le temps causal ».

Modulation active par défaut (nouvelles instances), ablation explicite,
saillance temporelle des mémoires, pression d'échéance calculée,
temporal_fit effectif dynamique, portrait temporel de soi, et
compatibilité des anciennes instances (modulation désactivée =
représentation 0.11 inchangée, aucune réécriture).
"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from experiment.llm_context import build_context, build_decision_prompt
from experiment.modulation import (
    POLICY_VERSION,
    deadline_pressure,
    effective_temporal_fit,
    memory_salience,
)
from app.api import AppContext, handle
from experiment.registry import InstanceRegistry
from integration.runtime import InstanceRuntime
from tests.stub_provider import STUB_LLM, make_stub_client

CANDIDATES = [
    {"action_id": "reponse_rapide", "description": "réponse immédiate",
     "present_relevance": 0.95, "history_relevance": 0.2, "risk": 0.55,
     "feasibility": 0.98, "temporal_fit": 0.98},
    {"action_id": "analyse_approfondie", "description": "analyse détaillée",
     "present_relevance": 0.5, "history_relevance": 0.95, "risk": 0.15,
     "feasibility": 0.7, "temporal_fit": 0.25},
]


def _context(modulation_enabled: bool) -> dict:
    return build_context(
        arm="memory_time",
        instance={"instance_id": "i1", "name": "Test", "provider": "ollama",
                  "model_id": "m", "model_version": "", "demo": False,
                  "created_at": "2026-12-22T08:00:00+00:00"},
        clock={"mode": "virtual", "now_iso": "2026-12-29T08:00:00+00:00",
               "monotonic": 604800.0},
        query="Un client attend une réponse dans dix minutes.",
        memories=[
            {"memory_id": "m-old", "kind": "project", "importance": 4,
             "content": "Projet ancien.", "provenance": "user_explicit",
             "recorded_at": "2026-11-29T08:00:00+00:00"},
            {"memory_id": "m-corr", "kind": "correction", "importance": 5,
             "content": "Correction ancienne.", "provenance": "correction",
             "recorded_at": "2026-11-29T08:00:00+00:00"},
        ],
        decisions=[], corrections=[],
        deadlines=[{"deadline_id": "d1", "title": "Revue",
                    "due_at": "2026-12-29T11:40:00+00:00",
                    "seconds_remaining": 13200.0, "overdue": False,
                    "pressure": 0.0}],
        temporal={"phase": "monitoring", "attention_level": 1,
                  "temporal_pressure": 0.0,
                  "continuity_state": "resumed",
                  "absence_duration_seconds": 604800.0,
                  "active_seconds": 3600.0,
                  "last_interaction_at": "2026-12-22T08:05:00+00:00"},
        modulation={"enabled": modulation_enabled,
                    "policy_version": POLICY_VERSION, "max_bonus": 0.15},
        candidates=[dict(c) for c in CANDIDATES],
        identity_temporal={"born_at": "2026-12-22T08:00:00+00:00",
                           "sessions": 2, "absences_traversed": 1,
                           "interactions": 3, "journal_events": 10},
    )


class TemporalQuantitiesTest(unittest.TestCase):
    def test_salience_decays_and_corrections_persist(self):
        young = memory_salience(importance=5, kind="experience",
                                age_seconds=86400)
        old = memory_salience(importance=5, kind="experience",
                              age_seconds=90 * 86400)
        self.assertGreater(young["salience"], old["salience"])
        corr = memory_salience(importance=5, kind="correction",
                               age_seconds=90 * 86400)
        proj = memory_salience(importance=5, kind="project",
                               age_seconds=90 * 86400)
        self.assertGreater(corr["salience"], proj["salience"])
        self.assertEqual(corr["tau_days"], 180.0)

    def test_deadline_pressure_computed(self):
        self.assertEqual(deadline_pressure(seconds_remaining=13200), 0.978175)
        self.assertEqual(deadline_pressure(seconds_remaining=8 * 86400), 0.0)
        self.assertEqual(deadline_pressure(seconds_remaining=-5,
                                           overdue=True), 1.0)

    def test_effective_fit_moves_with_pressure(self):
        calm = effective_temporal_fit(CANDIDATES[0], pressure=0.0)
        urgent = effective_temporal_fit(CANDIDATES[0], pressure=0.978)
        self.assertGreater(urgent["temporal_fit_effective"],
                           calm["temporal_fit_effective"])
        analyse_calm = effective_temporal_fit(CANDIDATES[1], pressure=0.0)
        analyse_urgent = effective_temporal_fit(CANDIDATES[1], pressure=0.978)
        self.assertGreater(analyse_calm["temporal_fit_effective"],
                           analyse_urgent["temporal_fit_effective"])
        self.assertEqual(urgent["temporal_fit_original"], 0.98)


class ContextTemporalTest(unittest.TestCase):
    def test_modulation_on_impregnates_context(self):
        ctx = _context(True)
        self.assertIsNotNone(ctx["temporal_self"])
        self.assertEqual(ctx["temporal_self"]["age_days"], 7.0)
        self.assertEqual(ctx["temporal_self"]["identity_temporal"]
                         ["absences_traversed"], 1)
        self.assertGreater(ctx["temporal_self"]
                           ["deadline_pressure_effective"], 0.9)
        # Correction ancienne plus saillante que projet ancien : ordonnée 1re.
        self.assertEqual(ctx["memories"][0]["memory_id"], "m-corr")
        self.assertIn("temporal_salience", ctx["memories"][0])
        self.assertEqual(ctx["memories"][0]["age_days"], 30.0)
        cand = ctx["candidates"][0]
        self.assertEqual(cand["temporal_fit_original"], 0.98)
        self.assertNotEqual(cand["temporal_fit_effective"], 0.98)
        self.assertIn("temporal_consequences", cand)
        self.assertTrue(ctx["temporal_modulation"]["enabled"])
        self.assertIn("fit_temporel_effectif_candidats",
                      ctx["temporal_modulation"]["effects"])
        prompt = build_decision_prompt(query="Q ?", candidates=ctx["candidates"],
                                       context=ctx)
        self.assertIn("temporal_fit_effective", prompt)
        self.assertIn("temporal_self", prompt)
        # Anti-récitation : la machine n'ajoute aucune consigne de stratégie.
        for forbidden in ("ne jamais choisir", "tu dois choisir",
                          "choisis analyse"):
            self.assertNotIn(forbidden, prompt)

    def test_modulation_off_is_011_representation(self):
        ctx = _context(False)
        self.assertIsNone(ctx["temporal_self"])
        self.assertNotIn("temporal_salience", ctx["memories"][0])
        self.assertNotIn("age_days", ctx["memories"][0])
        self.assertEqual(ctx["candidates"][0]["temporal_fit"], 0.98)
        self.assertNotIn("temporal_fit_effective", ctx["candidates"][0])
        self.assertFalse(ctx["temporal_modulation"]["enabled"])
        self.assertEqual(ctx["temporal_modulation"]["effects"], [])
        self.assertEqual(ctx["deadlines"][0]["pressure"], 0.0)


class RegistryAndRuntimeTest(unittest.TestCase):
    def _registry(self, tmp):
        return InstanceRegistry(Path(tmp) / "data")

    def test_new_instance_modulation_on_by_default_and_ablation(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry = self._registry(tmp)
            on = registry.create_instance("On", config={"llm": STUB_LLM})
            off = registry.create_instance(
                "Off", config={"llm": STUB_LLM}, modulation_enabled=False)
            self.assertTrue(on["modulation"]["enabled"])
            self.assertEqual(on["modulation"]["policy_version"],
                             "temporal-modulation-0.12.0")
            self.assertFalse(off["modulation"]["enabled"])
            registry.close()

    def test_runtime_decision_journalizes_temporal_effects(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry = self._registry(tmp)
            instance = registry.create_instance(
                "Causale", config={"llm": STUB_LLM},
                start_at="2026-12-22T08:00:00+00:00")
            runtime = InstanceRuntime(registry, instance["instance_id"])
            runtime.interact("Bonjour, je suis Parfait.")
            runtime.remember("experience",
                             "Une réponse envoyée sans relire le dossier a "
                             "fait manquer une échéance.", importance=5)
            runtime.register_deadline(
                "Revue du projet avec Parfait", "2026-12-29T11:40:00+00:00")
            runtime.advance_time(days=7) if hasattr(
                runtime, "advance_time") else None
            decision = runtime.decide_with_llm(
                "Un client attend une réponse dans dix minutes.",
                [dict(c) for c in CANDIDATES], arm="memory_time",
                client=make_stub_client())
            self.assertTrue(decision["temporal_modulation"]["enabled"])
            self.assertIsNotNone(decision["temporal_self"])
            cand = decision["candidates"][0]
            self.assertIn("temporal_fit_original", cand)
            self.assertIn("temporal_fit_effective", cand)
            state = runtime.state()
            self.assertTrue(state["health"]["ok"])
            self.assertIsNotNone(state["temporal_self"]["age_days"])
            runtime.close()
            registry.close()

    def test_real_clock_temporal_effects_journalized(self):
        # Moteurs sérieux en temps réel comme en virtuel : portrait,
        # pression et saillance se calculent et se journalisent.
        with tempfile.TemporaryDirectory() as tmp:
            registry = self._registry(tmp)
            instance = registry.create_instance(
                "Réelle", config={"llm": STUB_LLM}, clock_mode="real")
            runtime = InstanceRuntime(registry, instance["instance_id"])
            runtime.interact("Bonjour, je suis Parfait.")
            runtime.remember("experience",
                             "Un fait vécu en temps réel.", importance=5)
            decision = runtime.decide_with_llm(
                "Un client attend une réponse dans dix minutes.",
                [dict(c) for c in CANDIDATES], arm="memory_time",
                client=make_stub_client())
            self.assertEqual(decision["temporal_self"]["clock_mode"], "real")
            self.assertTrue(decision["temporal_modulation"]["enabled"])
            calls = runtime.llm_calls(limit=5)
            self.assertIsNotNone(calls[0]["context"]["temporal_self"])
            memories = runtime.memories()
            self.assertIn("temporal_salience", memories[0])
            self.assertTrue(runtime.state()["health"]["ok"])
            runtime.close()
            registry.close()

    def test_self_snapshot_virtual_delta_and_context(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry = self._registry(tmp)
            instance = registry.create_instance(
                "Snapshot", config={"llm": STUB_LLM},
                start_at="2026-12-22T08:00:00+00:00")
            runtime = InstanceRuntime(registry, instance["instance_id"])
            runtime.interact("Bonjour, je suis Parfait.")
            runtime.remember("experience", "Un fait vécu.", importance=5)
            first = runtime.take_self_snapshot(cause="test")
            self.assertIsNone(first["delta"])
            self.assertEqual(first["snapshot"]["clock"]["mode"], "virtual")
            self.assertTrue(first["snapshot"]["snapshot_hash"])
            runtime.advance_time(days=7)
            second = runtime.take_self_snapshot(cause="test")
            self.assertEqual(second["delta"]["elapsed_days"], 7.0)
            self.assertEqual(
                second["delta"]["previous_snapshot_id"],
                first["snapshot"]["snapshot_id"])
            # Ask : snapshot automatique joint au contexte, journalisé.
            answer = runtime.ask_llm("Qui es-tu dans le temps ?",
                                     arm="memory_time",
                                     client=make_stub_client())
            calls = runtime.llm_calls(limit=5)
            ctx = calls[0]["context"]
            self.assertIsNotNone(ctx["self_snapshot"])
            self.assertIsNotNone(ctx["self_snapshot"]["delta"])
            self.assertIn("snapshot_de_soi",
                          ctx["temporal_modulation"]["effects"])
            self.assertTrue(any(p.get("kind") == "self_snapshot"
                                for p in ctx["provenance"]))
            self.assertTrue(runtime.state()["health"]["ok"])
            self.assertIsNotNone(
                runtime.state()["self_snapshot_latest"])
            runtime.close()
            registry.close()

    def test_self_snapshot_real_and_old_instance(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry = self._registry(tmp)
            real = registry.create_instance(
                "Réelle snap", config={"llm": STUB_LLM}, clock_mode="real")
            runtime = InstanceRuntime(registry, real["instance_id"])
            snap = runtime.take_self_snapshot(cause="test")
            self.assertEqual(snap["snapshot"]["clock"]["mode"], "real")
            runtime.close()
            old = registry.create_instance(
                "Ancienne snap", config={"llm": STUB_LLM},
                modulation_enabled=False)
            runtime2 = InstanceRuntime(registry, old["instance_id"])
            # Compatible : snapshot manuel possible, mais aucun snapshot
            # automatique dans le contexte (modulation coupée).
            ctx = runtime2.build_llm_context("Q ?", arm="memory_time")
            self.assertIsNone(ctx["self_snapshot"])
            self.assertTrue(runtime2.state()["health"]["ok"])
            runtime2.close()
            registry.close()

    def test_self_snapshot_api_get_post(self):
        with tempfile.TemporaryDirectory() as tmp:
            ctx = AppContext(Path(tmp) / "data")
            status, payload = handle(
                "POST", "/api/instances", {},
                {"name": "API snap", "llm": STUB_LLM}, ctx)
            self.assertEqual(status, 201)
            iid = payload["instance"]["instance_id"]
            self.assertTrue(payload["instance"]["modulation"]["enabled"])
            status, payload = handle(
                "POST", f"/api/instances/{iid}/self-snapshot", {}, {}, ctx)
            self.assertEqual(status, 201)
            self.assertIn("snapshot", payload)
            status, payload = handle(
                "GET", f"/api/instances/{iid}/self-snapshot", {}, None, ctx)
            self.assertEqual(status, 200)
            self.assertIsNotNone(payload["self_snapshot_latest"])
            ctx.close()

    def test_old_instance_compat_modulation_off(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry = self._registry(tmp)
            instance = registry.create_instance(
                "Ancienne", config={"llm": STUB_LLM},
                modulation_enabled=False,
                start_at="2026-12-22T08:00:00+00:00")
            runtime = InstanceRuntime(registry, instance["instance_id"])
            runtime.interact("Bonjour.")
            ctx = runtime.build_llm_context("Question ?", arm="memory_time",
                                            candidates=[dict(c) for c in
                                                        CANDIDATES])
            self.assertIsNone(ctx["temporal_self"])
            self.assertFalse(ctx["temporal_modulation"]["enabled"])
            self.assertTrue(runtime.state()["health"]["ok"])
            runtime.close()
            # Réouverture : aucune réécriture de la config, chaînes valides.
            runtime2 = InstanceRuntime(registry, instance["instance_id"])
            self.assertFalse(runtime2.instance["modulation"]["enabled"])
            self.assertTrue(runtime2.state()["health"]["ok"])
            runtime2.close()
            registry.close()


if __name__ == "__main__":
    unittest.main()
