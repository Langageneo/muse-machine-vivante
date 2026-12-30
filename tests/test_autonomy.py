"""Tests MUSE 0.13 « L'autonomie ».

Actions libres sans candidats imposés, mémoire auto-écrite d'origine
« self » (y compris le refus de retenir), travaux et conséquences
réelles présentées comme faits vécus, ablation propre du snapshot de
soi, compatibilité des anciennes instances (aucune réécriture).
Doubles confinés à tests/ (stub_provider) ; le produit ne connaît que
de vraies IA.
"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from app.api import AppContext, handle
from experiment.autonomy import parse_free_action, parse_self_memory
from experiment.llm_gateway import LLMError
from experiment.registry import InstanceRegistry
from experiment.self_snapshot import self_snapshot_enabled
from integration.runtime import InstanceRuntime
from tests.stub_provider import STUB_LLM, make_stub_client


def _runtime(tmp, name="Autonome", **kwargs):
    registry = InstanceRegistry(Path(tmp) / "data")
    instance = registry.create_instance(
        name, config={"llm": STUB_LLM},
        start_at="2026-12-29T08:00:00+00:00", **kwargs)
    return registry, InstanceRuntime(registry, instance["instance_id"])


class ParsersTest(unittest.TestCase):
    def test_free_action_valid_and_invalid(self):
        parsed = parse_free_action(
            '{"action": "Vérifier puis livrer", "justification": "parce '
            'que", "consequence_attendue": "pas de refonte"}')
        self.assertEqual(parsed["action"], "Vérifier puis livrer")
        self.assertIsNone(parsed["confidence"])
        for bad in ("pas du json", '{"action": "x"}',
                    '{"action": "x", "justification": "y", '
                    '"consequence_attendue": "z", "choice": "rapide"}',
                    '{"action": "", "justification": "y", '
                    '"consequence_attendue": "z"}'):
            with self.assertRaises(LLMError):
                parse_free_action(bad)

    def test_self_memory_valid_decline_invalid(self):
        kept = parse_self_memory(
            '{"retenir": true, "contenu": "  Mon texte exact.  ", '
            '"importance": 5}')
        # Aucune reformulation : texte conservé tel quel.
        self.assertEqual(kept["contenu"], "  Mon texte exact.  ")
        self.assertEqual(kept["importance"], 5)
        declined = parse_self_memory('{"retenir": false}')
        self.assertFalse(declined["retenir"])
        for bad in ('{"retenir": "oui"}',
                    '{"retenir": true, "contenu": "x"}',
                    '{"retenir": true, "contenu": "x", "importance": 9}',
                    '{"retenir": false, "contenu": "x"}'):
            with self.assertRaises(LLMError):
                parse_self_memory(bad)


class FreeActionTest(unittest.TestCase):
    def test_free_action_journalized_and_in_context(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry, runtime = _runtime(tmp)
            runtime.interact("Bonjour, je suis Parfait.")
            action = runtime.act_free(
                "Un client attend une réponse dans dix minutes.",
                objective="Répondre sans créer de travail à refaire.",
                arm="memory_time", client=make_stub_client())
            self.assertEqual(action["mode"], "llm_free")
            self.assertTrue(action["action"])
            self.assertTrue(action["consequence_attendue"])
            self.assertEqual(action["confidence"], 0.7)
            self.assertTrue(action["context_hash"])
            self.assertEqual(len(runtime.free_actions()), 1)
            calls = runtime.llm_calls(limit=5)
            self.assertEqual(calls[0]["purpose"], "act_free")
            self.assertIn("Aucune liste d'actions candidates",
                          calls[0]["prompt"])
            self.assertNotIn("Actions candidates (informations",
                             calls[0]["prompt"])
            # L'action libre entre dans l'histoire comportementale.
            ctx = runtime.build_llm_context("Suite ?", arm="memory_time")
            modes = [d["mode"] for d in ctx["past_decisions"]]
            self.assertIn("llm_free", modes)
            self.assertTrue(runtime.state()["health"]["ok"])
            self.assertEqual(
                runtime.state()["autonomy"]["free_actions"], 1)
            runtime.close()
            registry.close()

    def test_free_action_invalid_is_explicit_error_no_invention(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry, runtime = _runtime(tmp)
            with self.assertRaises(LLMError):
                runtime.act_free("Situation [[invalide]]",
                                 arm="memory_time",
                                 client=make_stub_client())
            self.assertEqual(runtime.free_actions(), [])
            errors = [c for c in runtime.llm_calls(limit=10)
                      if c["event_type"] == "llm_error"]
            self.assertTrue(errors)
            self.assertEqual(errors[0]["purpose"], "act_free")
            runtime.close()
            registry.close()


class SelfMemoryTest(unittest.TestCase):
    def test_self_memory_written_origin_visible_in_context(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry, runtime = _runtime(tmp)
            runtime.interact("Un événement vient d'arriver.")
            result = runtime.write_self_memory(
                note="Livraison refusée ce matin, travail à refaire.",
                arm="memory_time", client=make_stub_client())
            self.assertTrue(result["retained"])
            memory = result["memory"]
            self.assertEqual(memory["provenance"], "self")
            self.assertEqual(memory["origin"], "self")
            self.assertEqual(memory["importance"], 4)
            self.assertIn("avec mes mots", memory["content"])
            self.assertEqual(len(runtime.self_memories()), 1)
            ctx = runtime.build_llm_context(
                "Que retiens-tu ?", arm="memory_time")
            self_entries = [m for m in ctx["memories"]
                            if m["origin"] == "self"]
            self.assertEqual(len(self_entries), 1)
            self.assertTrue(any(
                p.get("kind") == "memory" and p.get("origin") == "self"
                for p in ctx["provenance"]))
            # L'opérateur ne peut pas forger l'origine self.
            with self.assertRaises(ValueError):
                runtime.remember("experience", "Forgé.",
                                 provenance="self")
            runtime.close()
            registry.close()

    def test_self_memory_decline_and_invalid(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry, runtime = _runtime(tmp)
            result = runtime.write_self_memory(
                note="[[ne-rien-retenir]] banalité du jour",
                arm="memory_time", client=make_stub_client())
            self.assertFalse(result["retained"])
            self.assertIsNone(result["memory"])
            self.assertEqual(runtime.self_memories(), [])
            self.assertEqual(runtime.state()["counters"]
                             ["self_memory_declined"], 1)
            with self.assertRaises(LLMError):
                runtime.write_self_memory(
                    note="[[invalide]]", arm="memory_time",
                    client=make_stub_client())
            self.assertEqual(runtime.self_memories(), [])
            runtime.close()
            registry.close()


class WorksConsequencesTest(unittest.TestCase):
    def test_work_lifecycle_consequence_fact_in_context(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry, runtime = _runtime(tmp)
            work = runtime.create_work(
                "Réponse au client",
                "Répondre au dossier du client sans erreur.",
                due_at="2026-12-30T08:00:00+00:00", importance=5)
            self.assertEqual(work["state"], "a_faire")
            self.assertIsNotNone(work["deadline_id"])
            self.assertTrue(any(
                d["deadline_id"] == work["deadline_id"]
                for d in runtime.deadlines()))
            runtime.advance_time(hours=2)
            delivered = runtime.deliver_work(
                work["work_id"], "Réponse envoyée sans relire le dossier.")
            self.assertEqual(delivered["work"]["state"], "livre")
            self.assertEqual(
                delivered["delivery"]["delai_cycle_seconds"], 7200.0)
            runtime.advance_time(hours=3)
            review = runtime.review_work(
                work["work_id"], "erreur",
                constat="Le client signale une erreur dans la réponse ; "
                        "le travail est à refaire.")
            consequence = review["consequence"]
            self.assertEqual(review["work"]["state"], "a_refaire")
            # Temps perdu mesuré sur l'horloge de l'instance :
            # création 08:00 -> constat 13:00 = 5 h.
            self.assertEqual(consequence["temps_perdu_seconds"], 18000.0)
            self.assertEqual(consequence["delai_constat_seconds"], 10800.0)
            # Fait vécu dans le contexte, sans règle énoncée.
            ctx = runtime.build_llm_context(
                "Un autre client attend.", arm="memory_time")
            self.assertEqual(len(ctx["consequences"]), 1)
            entry = ctx["consequences"][0]
            self.assertEqual(entry["temps_perdu_seconds"], 18000.0)
            self.assertEqual(entry["state_after"], "a_refaire")
            self.assertTrue(any(p.get("kind") == "consequence"
                                for p in ctx["provenance"]))
            self.assertEqual(ctx["works"][0]["state"], "a_refaire")
            # present_only reste pur.
            pure = runtime.build_llm_context("Q ?", arm="present_only")
            self.assertEqual(pure["consequences"], [])
            self.assertEqual(pure["works"], [])
            # Re-livraison puis acceptation.
            runtime.deliver_work(work["work_id"],
                                 "Réponse corrigée après relecture.")
            accepted = runtime.review_work(work["work_id"], "accepte")
            self.assertEqual(accepted["work"]["state"], "termine")
            self.assertIsNone(accepted["consequence"])
            self.assertTrue(runtime.state()["health"]["ok"])
            runtime.close()
            registry.close()

    def test_work_state_conflicts(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry, runtime = _runtime(tmp)
            work = runtime.create_work("T", "Objectif.")
            with self.assertRaises(RuntimeError):
                runtime.review_work(work["work_id"], "erreur",
                                    constat="trop tôt")
            runtime.deliver_work(work["work_id"], "livraison")
            with self.assertRaises(RuntimeError):
                runtime.deliver_work(work["work_id"], "encore")
            with self.assertRaises(KeyError):
                runtime.deliver_work(
                    "00000000-0000-4000-8000-000000000000", "x")
            runtime.close()
            registry.close()


class SnapshotAblationTest(unittest.TestCase):
    def test_snapshot_setting_independent_of_modulation(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry, runtime = _runtime(tmp, modulation_enabled=False)
            # Nouvelle instance, modulation coupée : snapshot coupé par
            # défaut (ablation modulation pure), réglable séparément.
            self.assertFalse(runtime.self_snapshot_setting()["enabled"])
            runtime.ask_llm("Question ?", arm="memory_time",
                            client=make_stub_client())
            ctx = runtime.llm_calls(limit=1)[0]["context"]
            self.assertIsNone(ctx["self_snapshot"])
            setting = runtime.set_self_snapshot_enabled(True)
            self.assertTrue(setting["enabled"])
            self.assertFalse(setting["modulation_enabled"])
            runtime.ask_llm("Question ?", arm="memory_time",
                            client=make_stub_client())
            ctx = runtime.llm_calls(limit=1)[0]["context"]
            self.assertIsNotNone(ctx["self_snapshot"])
            self.assertFalse(ctx["temporal_modulation"]["enabled"])
            self.assertIn("snapshot_de_soi",
                          ctx["temporal_modulation"]["effects"])
            runtime.set_self_snapshot_enabled(False)
            runtime.ask_llm("Question ?", arm="memory_time",
                            client=make_stub_client())
            ctx = runtime.llm_calls(limit=1)[0]["context"]
            self.assertIsNone(ctx["self_snapshot"])
            runtime.close()
            registry.close()

    def test_old_instance_default_unchanged(self):
        # Ancienne instance : pas de clé self_snapshot_enabled.
        self.assertTrue(self_snapshot_enabled({"enabled": True}))
        self.assertFalse(self_snapshot_enabled({"enabled": False}))
        self.assertTrue(self_snapshot_enabled(
            {"enabled": False, "self_snapshot_enabled": True}))
        with tempfile.TemporaryDirectory() as tmp:
            registry, runtime = _runtime(tmp, modulation_enabled=False)
            # Simule une fiche ancienne en retirant la clé du registre.
            modulation = dict(runtime.instance["modulation"])
            modulation.pop("self_snapshot_enabled", None)
            registry.update_instance(runtime.instance_id,
                                     modulation=modulation)
            setting = runtime.self_snapshot_setting()
            self.assertFalse(setting["explicit"])
            self.assertFalse(setting["enabled"])  # suit la modulation
            self.assertTrue(runtime.state()["health"]["ok"])
            runtime.close()
            registry.close()


class AutonomyApiTest(unittest.TestCase):
    def test_api_routes_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            ctx = AppContext(Path(tmp) / "data")
            status, payload = handle(
                "POST", "/api/instances", {},
                {"name": "API autonomie", "llm": STUB_LLM,
                 "self_snapshot_enabled": False}, ctx)
            self.assertEqual(status, 201)
            iid = payload["instance"]["instance_id"]
            self.assertFalse(payload["instance"]["modulation"]
                             ["self_snapshot_enabled"])
            base = f"/api/instances/{iid}"
            # Travail : créer, livrer, constater l'erreur.
            status, payload = handle(
                "POST", base + "/works", {},
                {"title": "Dossier", "objective": "Le traiter.",
                 "due_at": "2027-01-05T08:00:00+00:00"}, ctx)
            self.assertEqual(status, 201)
            work_id = payload["work"]["work_id"]
            status, payload = handle(
                "POST", f"{base}/works/{work_id}/deliver", {},
                {"content": "livraison rapide"}, ctx)
            self.assertEqual(status, 201)
            status, payload = handle(
                "POST", f"{base}/works/{work_id}/review", {},
                {"outcome": "erreur", "constat": "Erreur constatée."},
                ctx)
            self.assertEqual(status, 200)
            self.assertEqual(payload["work"]["state"], "a_refaire")
            self.assertIsNotNone(payload["consequence"]
                                 ["temps_perdu_seconds"])
            status, payload = handle("GET", base + "/works", {}, None, ctx)
            self.assertEqual(status, 200)
            self.assertEqual(len(payload["works"]), 1)
            status, payload = handle(
                "GET", base + "/consequences", {}, None, ctx)
            self.assertEqual(len(payload["consequences"]), 1)
            # Réglage snapshot via API.
            status, payload = handle(
                "POST", base + "/self-snapshot/settings", {},
                {"enabled": True}, ctx)
            self.assertEqual(status, 200)
            self.assertTrue(payload["self_snapshot"]["enabled"])
            status, payload = handle(
                "GET", base + "/self-snapshot", {}, None, ctx)
            self.assertTrue(payload["self_snapshot"]["enabled"])
            # Listes autonomie (vides : aucun appel modèle via API ici,
            # le double n'est pas branché sur l'API de production).
            for route, key in (("/free-actions", "free_actions"),
                               ("/self-memories", "self_memories")):
                status, payload = handle("GET", base + route, {}, None, ctx)
                self.assertEqual(status, 200)
                self.assertEqual(payload[key], [])
            # Forge d'origine self refusée.
            status, _ = handle(
                "POST", base + "/remember", {},
                {"kind": "experience", "content": "forgé",
                 "provenance": "self"}, ctx)
            self.assertEqual(status, 400)
            ctx.close()


if __name__ == "__main__":
    unittest.main()
