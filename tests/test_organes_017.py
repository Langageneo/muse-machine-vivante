"""Tests MUSE 0.17 « Organes NEO MUSE ».

SELF-MODEL énoncé par l'instance (daté, hashé, versionné, delta,
écart vs calculé v0.6 étiqueté, jamais réécrit), MNEMOS (origine
operateur/self/relation, disponibilité à T reconstructible, oubli et
consolidation explicites journalisés jamais silencieux), RELATION
(messages attribués journalisés des deux côtés, relations
persistantes, mémoire relation chez la destinataire). Compatibilité :
instance ancienne sans organes inchangée, present_only pur, aucun
mock dans le produit (doubles confinés à tests/).
"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from app.api import AppContext, handle
from experiment.llm_gateway import LLMError
from experiment.mnemos import parse_consolidation
from experiment.registry import InstanceRegistry
from experiment.relation import parse_relation_message
from experiment.self_model import (
    gap_vs_computed, parse_self_model_statement, statement_delta,
)
from integration.runtime import InstanceRuntime
from tests.stub_provider import STUB_LLM, make_stub_client


def _runtime(tmp, name="Organe", **kwargs):
    registry = InstanceRegistry(Path(tmp) / "data")
    instance = registry.create_instance(
        name, config={"llm": STUB_LLM},
        start_at="2026-12-30T08:00:00+00:00", **kwargs)
    return registry, InstanceRuntime(registry, instance["instance_id"])


def _pair(tmp):
    registry = InstanceRegistry(Path(tmp) / "data")
    a = registry.create_instance(
        "Instance A", config={"llm": STUB_LLM},
        start_at="2026-12-30T08:00:00+00:00")
    b = registry.create_instance(
        "Instance B", config={"llm": STUB_LLM},
        start_at="2026-12-30T08:00:00+00:00")
    return (registry, InstanceRuntime(registry, a["instance_id"]),
            InstanceRuntime(registry, b["instance_id"]))


class ParsersTest(unittest.TestCase):
    def test_self_model_statement_valid_and_invalid(self):
        parsed = parse_self_model_statement(
            '{"je_suis": "Une instance.", '
            '"capacites_percues": ["répondre"], '
            '"limites_percues": "je ne sais pas", '
            '"changements_percus": "Rien, à ma connaissance."}')
        self.assertEqual(parsed["limites_percues"], ["je ne sais pas"])
        self.assertEqual(parsed["incertitudes"], [])
        for bad in ('{"je_suis": 42}',
                    '{"je_suis": "x", "capacites_percues": [], '
                    '"limites_percues": []}',
                    '{"je_suis": "x", "capacites_percues": [], '
                    '"limites_percues": [], "changements_percus": "y", '
                    '"conscience": true}'):
            with self.assertRaises(LLMError):
                parse_self_model_statement(bad)

    def test_relation_and_consolidation_parsers(self):
        self.assertEqual(
            parse_relation_message('{"message": "Bonjour."}')["message"],
            "Bonjour.")
        with self.assertRaises(LLMError):
            parse_relation_message('{"message": ""}')
        declined = parse_consolidation('{"consolider": false}')
        self.assertFalse(declined["consolider"])
        with self.assertRaises(LLMError):
            parse_consolidation(
                '{"consolider": true, "contenu": "x", "importance": 9}')

    def test_delta_and_gap_are_mechanical(self):
        before = {"je_suis": "A", "capacites_percues": ["x"],
                  "limites_percues": [], "changements_percus": "rien",
                  "incertitudes": []}
        after = {"je_suis": "B", "capacites_percues": ["x", "y"],
                 "limites_percues": [], "changements_percus": "rien",
                 "incertitudes": []}
        delta = statement_delta(before, after)
        self.assertIn("je_suis", delta["champs_modifies"])
        self.assertEqual(delta["listes"]["capacites_percues"]["ajoutes"],
                         ["y"])
        gap = gap_vs_computed(
            {**after, "statement_id": "s1", "statement_number": 2},
            {"capabilities": ["temporal event logging"],
             "limitations": ["no subjective-experience evidence"]})
        self.assertEqual(gap["calcule"]["source"], "calcule_regles_v0.6")
        self.assertEqual(gap["enonce"]["source"], "instance")
        self.assertEqual(
            gap_vs_computed(None, {"capabilities": [],
                                   "limitations": []})["etat"],
            "aucun_enonce")


class SelfModelTest(unittest.TestCase):
    def test_statement_journalized_versioned_and_presented(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry, runtime = _runtime(tmp)
            try:
                first = runtime.state_self_model(
                    client=make_stub_client())
                self.assertEqual(first["statement_number"], 1)
                self.assertTrue(first["statement_hash"])
                self.assertIsNone(first["previous_statement_hash"])
                self.assertTrue(
                    first["delta_vs_previous"]["premier_enonce"])
                second = runtime.state_self_model(
                    note="Une semaine virtuelle a passé.",
                    client=make_stub_client())
                self.assertEqual(second["statement_number"], 2)
                self.assertEqual(second["previous_statement_hash"],
                                 first["statement_hash"])
                # Présenté ensuite comme ses propres données.
                context = runtime.build_llm_context(
                    "question", arm="memory_time")
                self.assertEqual(
                    context["self_model_enonce"]["statement_number"], 2)
                self.assertEqual(
                    context["self_model_enonce"]["je_suis"],
                    second["je_suis"])
                self.assertTrue(any(
                    p["kind"] == "self_model_enonce"
                    for p in context["provenance"]))
                # present_only reste pur.
                pure = runtime.build_llm_context(
                    "question", arm="present_only")
                self.assertIsNone(pure["self_model_enonce"])
                self.assertIsNone(pure["mnemos"])
                self.assertIsNone(pure["relations"])
                # Écart affiché, calculé étiqueté distinct.
                organes = runtime.state()["organes"]
                self.assertEqual(
                    organes["self_model_enonce"]["statements"], 2)
                self.assertEqual(
                    organes["self_model_enonce"]
                    ["ecart_vs_calcule"]["calcule"]["source"],
                    "calcule_regles_v0.6")
                self.assertEqual(
                    runtime.state()["self_model"]["source"],
                    "calcule_regles_v0.6")
                self.assertTrue(
                    runtime.state()["health"]["journal_chain"]["valid"])
            finally:
                runtime.close()
                registry.close()

    def test_invalid_statement_journalized_nothing_invented(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry, runtime = _runtime(tmp)
            try:
                with self.assertRaises(LLMError):
                    runtime.state_self_model(
                        note="[[invalide]]", client=make_stub_client())
                self.assertEqual(runtime.self_model_statements(), [])
                self.assertEqual(
                    runtime._journal_count("llm_error"), 1)
            finally:
                runtime.close()
                registry.close()

    def test_no_model_refusal(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry = InstanceRegistry(Path(tmp) / "data")
            instance = registry.create_instance(
                "Sans modèle", start_at="2026-12-30T08:00:00+00:00")
            runtime = InstanceRuntime(registry, instance["instance_id"])
            try:
                with self.assertRaises(LLMError):
                    runtime.state_self_model()
                self.assertEqual(runtime.self_model_statements(), [])
            finally:
                runtime.close()
                registry.close()


class MnemosTest(unittest.TestCase):
    def test_origins_availability_at_t_and_forget(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry, runtime = _runtime(tmp)
            try:
                m1 = runtime.remember("note", "Fait opérateur un.",
                                      importance=3)
                runtime.advance_time(days=2)
                m2 = runtime.remember("note", "Fait opérateur deux.",
                                      importance=4)
                self_mem = runtime.write_self_memory(
                    note="Un événement.", client=make_stub_client())
                self.assertTrue(self_mem["retained"])
                state = runtime.mnemos_state()
                self.assertEqual(state["counts"]["by_origin"],
                                 {"operateur": 2, "self": 1,
                                  "relation": 0})
                self.assertEqual(state["counts"]["available_at_t"], 3)
                # Reconstructible à T passé : avant m2, seule m1.
                past = runtime.mnemos_state(
                    at="2026-12-31T08:00:00+00:00")
                available = [m["memory_id"] for m in past["memories"]
                             if m["available_at_t"]]
                self.assertEqual(available, [m1["memory_id"]])
                reasons = {m["memory_id"]: m["availability_reason"]
                           for m in past["memories"]}
                self.assertEqual(reasons[m2["memory_id"]],
                                 "pas_encore_enregistree")
                # Oubli explicite : journalisé, hors contexte, histoire
                # intacte, exclusion visible dans le contexte.
                runtime.forget_memory(
                    m1["memory_id"], reason="test d'oubli explicite")
                state = runtime.mnemos_state()
                row = next(m for m in state["memories"]
                           if m["memory_id"] == m1["memory_id"])
                self.assertFalse(row["available_at_t"])
                self.assertEqual(row["availability_reason"], "oubliee")
                self.assertEqual(row["forgotten"]["actor"], "operateur")
                context = runtime.build_llm_context(
                    "Fait opérateur", arm="memory_time")
                self.assertNotIn(
                    m1["memory_id"],
                    [m["memory_id"] for m in context["memories"]])
                self.assertEqual(context["mnemos"]["excluded_total"], 1)
                # Double oubli refusé, raison obligatoire.
                with self.assertRaises(RuntimeError):
                    runtime.forget_memory(m1["memory_id"], reason="encore")
                with self.assertRaises(ValueError):
                    runtime.forget_memory(m2["memory_id"], reason="  ")
                # L'histoire garde la mémoire oubliée.
                self.assertIn(m1["memory_id"],
                              [m["memory_id"]
                               for m in runtime.memories(limit=100)])
            finally:
                runtime.close()
                registry.close()

    def test_consolidation_operator_and_instance(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry, runtime = _runtime(tmp)
            try:
                m1 = runtime.remember("note", "Premier fait.",
                                      importance=3)
                m2 = runtime.remember("note", "Second fait.",
                                      importance=3)
                m3 = runtime.remember("note", "Troisième fait.",
                                      importance=3)
                m4 = runtime.remember("note", "Quatrième fait.",
                                      importance=3)
                # Par l'instance (origine self).
                result = runtime.consolidate_memories_by_instance(
                    [m1["memory_id"], m2["memory_id"]],
                    client=make_stub_client())
                self.assertTrue(result["consolidated"])
                self.assertEqual(result["origin"], "self")
                state = runtime.mnemos_state()
                rows = {m["memory_id"]: m for m in state["memories"]}
                self.assertEqual(
                    rows[m1["memory_id"]]["availability_reason"],
                    "consolidee")
                self.assertEqual(
                    rows[result["new_memory_id"]]["origin"], "self")
                self.assertEqual(
                    rows[result["new_memory_id"]]["consolidation_of"],
                    [m1["memory_id"], m2["memory_id"]])
                # Refus de consolider : journalisé, sources intactes.
                # Le marqueur voyage dans le contenu d'une source,
                # présenté comme donnée dans le prompt.
                m5 = runtime.remember(
                    "note", "Fait [[ne-pas-consolider]] marqué.",
                    importance=2)
                declined = runtime.consolidate_memories_by_instance(
                    [m3["memory_id"], m5["memory_id"]],
                    client=make_stub_client())
                self.assertFalse(declined["consolidated"])
                state = runtime.mnemos_state()
                rows = {m["memory_id"]: m for m in state["memories"]}
                self.assertTrue(rows[m3["memory_id"]]["available_at_t"])
                # Par l'opérateur (origine operateur).
                op = runtime.consolidate_memories(
                    [m3["memory_id"], m4["memory_id"]],
                    content="Consolidation opérateur explicite.",
                    importance=2)
                self.assertEqual(op["origin"], "operateur")
                # Source indisponible : refus, rien de forcé.
                with self.assertRaises(RuntimeError):
                    runtime.consolidate_memories(
                        [m1["memory_id"], m5["memory_id"]],
                        content="x")
            finally:
                runtime.close()
                registry.close()

    def test_operator_cannot_forge_self_or_relation(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry, runtime = _runtime(tmp)
            try:
                for provenance in ("self", "relation"):
                    with self.assertRaises(ValueError):
                        runtime.remember("note", "forgé",
                                         provenance=provenance)
            finally:
                runtime.close()
                registry.close()


class RelationTest(unittest.TestCase):
    def test_message_both_sides_memory_and_persistent_relation(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry, a, b = _pair(tmp)
            try:
                message = a.send_relation_message(
                    b, note="Présente-toi.", client=make_stub_client())
                self.assertTrue(message["message_id"])
                # Journalisé des deux côtés, même message_id.
                rel_a, rel_b = a.relations(), b.relations()
                self.assertEqual(rel_a["counts"],
                                 {"relations": 1, "sent": 1,
                                  "received": 0, "total": 1})
                self.assertEqual(rel_b["counts"],
                                 {"relations": 1, "sent": 0,
                                  "received": 1, "total": 1})
                self.assertEqual(rel_a["messages"][0]["message_id"],
                                 rel_b["messages"][0]["message_id"])
                self.assertEqual(
                    rel_b["messages"][0]["sender_instance_id"],
                    a.instance_id)
                self.assertEqual(
                    rel_b["relations"][0]["counterpart_name"],
                    "Instance A")
                # Mémoire d'origine relation chez la destinataire,
                # émettrice attribuée dans MNEMOS et le contexte.
                state_b = b.mnemos_state()
                self.assertEqual(
                    state_b["counts"]["by_origin"]["relation"], 1)
                row = next(m for m in state_b["memories"]
                           if m["origin"] == "relation")
                self.assertEqual(row["content"], message["text"])
                self.assertEqual(row["relation"]["sender_instance_id"],
                                 a.instance_id)
                context_b = b.build_llm_context(
                    "message reçu", arm="memory_time")
                self.assertEqual(
                    context_b["relations"]["counts"]["received"], 1)
                self.assertTrue(any(
                    m.get("origin") == "relation"
                    for m in context_b["memories"]))
                # Réponse attribuée, relation persistante des deux côtés.
                reply = b.send_relation_message(
                    a, in_reply_to=message["message_id"],
                    client=make_stub_client())
                self.assertEqual(reply["in_reply_to"],
                                 message["message_id"])
                self.assertEqual(a.relations()["counts"]["total"], 2)
                self.assertEqual(b.relations()["counts"]["total"], 2)
                self.assertTrue(
                    a.state()["health"]["journal_chain"]["valid"])
                self.assertTrue(
                    b.state()["health"]["journal_chain"]["valid"])
                # Auto-message refusé.
                with self.assertRaises(ValueError):
                    a.send_relation_message(
                        a, client=make_stub_client())
            finally:
                a.close(); b.close(); registry.close()

    def test_invalid_message_nothing_delivered(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry, a, b = _pair(tmp)
            try:
                with self.assertRaises(LLMError):
                    a.send_relation_message(
                        b, note="[[invalide]]",
                        client=make_stub_client())
                self.assertEqual(a.relations()["counts"]["total"], 0)
                self.assertEqual(b.relations()["counts"]["total"], 0)
                self.assertEqual(b.memories(limit=10), [])
            finally:
                a.close(); b.close(); registry.close()


class CompatibilityAndApiTest(unittest.TestCase):
    def test_old_instance_without_organs_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry, runtime = _runtime(tmp, name="Ancienne")
            try:
                runtime.remember("note", "Mémoire historique.",
                                 importance=3)
                head_before = runtime._journal_head()
                organes = runtime.state()["organes"]
                self.assertEqual(
                    organes["self_model_enonce"]["statements"], 0)
                self.assertEqual(
                    organes["self_model_enonce"]["ecart_vs_calcule"]
                    ["etat"], "aucun_enonce")
                self.assertEqual(
                    organes["mnemos"]["counts"]["available_at_t"], 1)
                self.assertEqual(organes["relation"]["counts"]["total"],
                                 0)
                # Lectures seules : la tête du journal n'a pas bougé.
                runtime.mnemos_state()
                runtime.relations()
                runtime.self_model_statements()
                self.assertEqual(runtime._journal_head(), head_before)
            finally:
                runtime.close()
                registry.close()

    def test_clone_carries_organs(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry, a, b = _pair(tmp)
            try:
                a.state_self_model(client=make_stub_client())
                a.send_relation_message(b, client=make_stub_client())
                clone = a.clone(name="Clone organes")
                clone_runtime = InstanceRuntime(
                    registry, clone["instance_id"])
                try:
                    self.assertEqual(
                        len(clone_runtime.self_model_statements()), 1)
                    self.assertEqual(
                        clone_runtime.relations()["counts"]["sent"], 1)
                finally:
                    clone_runtime.close()
            finally:
                a.close(); b.close(); registry.close()

    def test_api_organes_routes_and_overview_read_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            ctx = AppContext(Path(tmp) / "data")
            try:
                status, created = handle(
                    "POST", "/api/instances", {},
                    {"name": "API A", "llm": STUB_LLM}, ctx)
                self.assertEqual(status, 201)
                a_id = created["instance"]["instance_id"]
                status, created_b = handle(
                    "POST", "/api/instances", {},
                    {"name": "API B", "llm": STUB_LLM}, ctx)
                b_id = created_b["instance"]["instance_id"]
                # Sans modèle réel joignable, l'énoncé échoue proprement
                # (transport réel vers Ollama absent du test) ou réussit
                # si un Ollama local répond : on ne teste ici que les
                # lectures et les validations, pas l'appel.
                for action in ("self-model", "mnemos", "relations"):
                    status, payload = handle(
                        "GET", f"/api/instances/{a_id}/{action}", {},
                        None, ctx)
                    self.assertEqual(status, 200, action)
                status, payload = handle(
                    "GET", "/api/organes/overview", {}, None, ctx)
                self.assertEqual(status, 200)
                self.assertTrue(payload["lecture_seule"])
                self.assertEqual(payload["totals"]["instances"], 2)
                status, health = handle("GET", "/api/health", {}, None, ctx)
                self.assertEqual(health["version"], "0.20.0")
                self.assertIn("organes", health)
                # Validations.
                status, _ = handle(
                    "POST", f"/api/instances/{a_id}/mnemos-forget", {},
                    {"memory_id": b_id}, ctx)
                self.assertEqual(status, 400)
                status, _ = handle(
                    "POST",
                    f"/api/instances/{a_id}/llm/relation-message", {},
                    {"recipient_id": "pas-un-uuid"}, ctx)
                self.assertEqual(status, 400)
            finally:
                ctx.close()


if __name__ == "__main__":
    unittest.main()
