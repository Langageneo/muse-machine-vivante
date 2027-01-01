"""Réparations 0.25 volet 3 : scope du fil sur opérations composées.

Un même correlation_id traverse une opération de vie composée
(snapshot -> appel -> cognition/autonomie ; CHRONOS -> tick ->
action sous scope explicite ; composition RELATION -> réception ;
started -> appel -> completed d'une sonde). Un fil distinct
explicite est relié par lien nommé, jamais fusionné en silence.
Doubles LLM confinés à tests/ (aucun mock dans le produit).
"""
import tempfile
import unittest
from pathlib import Path

from experiment.registry import InstanceRegistry
from integration.runtime import InstanceRuntime
from tests.stub_provider import STUB_LLM, make_stub_client

START = "2026-12-31T08:00:00+00:00"


def _runtime(tmp, name="Scope"):
    registry = InstanceRegistry(Path(tmp) / "data")
    inst = registry.create_instance(
        name, config={"llm": STUB_LLM}, start_at=START)
    return registry, InstanceRuntime(registry, inst["instance_id"])


def _events(rt, types=None):
    events = rt.journal.list_events(rt.instance_id, limit=1000)
    if types:
        events = [e for e in events if e["type"] in types]
    return events


class ScopeComposeTest(unittest.TestCase):
    def test_write_self_memory_un_seul_fil(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry, rt = _runtime(tmp)
            try:
                rt.interact("Un échange avant la mémoire auto-écrite.")
                before = {e["event_id"] for e in _events(rt)}
                rt.write_self_memory(client=make_stub_client())
                new = [e for e in _events(rt)
                       if e["event_id"] not in before]
                types = [e["type"] for e in new]
                self.assertIn("llm_call", types)
                self.assertTrue(any(t.startswith("self_memory")
                                    for t in types))
                cids = {e["correlation_id"] for e in new}
                self.assertEqual(len(cids), 1, types)
                self.assertTrue(rt._journal_verify()["valid"])
            finally:
                rt.close()
                registry.close()

    def test_state_self_model_un_seul_fil(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry, rt = _runtime(tmp)
            try:
                before = {e["event_id"] for e in _events(rt)}
                rt.state_self_model(client=make_stub_client())
                new = [e for e in _events(rt)
                       if e["event_id"] not in before]
                types = [e["type"] for e in new]
                self.assertIn("llm_call", types)
                self.assertIn("self_model_stated", types)
                self.assertEqual(
                    len({e["correlation_id"] for e in new}), 1, types)
            finally:
                rt.close()
                registry.close()

    def test_consolidation_instance_un_seul_fil(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry, rt = _runtime(tmp)
            try:
                m1 = rt.remember("note", "Premier fait retenu.")
                m2 = rt.remember("note", "Second fait retenu.")
                before = {e["event_id"] for e in _events(rt)}
                rt.consolidate_memories_by_instance(
                    [m1["memory_id"], m2["memory_id"]],
                    client=make_stub_client())
                new = [e for e in _events(rt)
                       if e["event_id"] not in before]
                types = [e["type"] for e in new]
                self.assertIn("llm_call", types)
                self.assertTrue(any("consolidation" in t
                                    for t in types))
                self.assertEqual(
                    len({e["correlation_id"] for e in new}), 1, types)
            finally:
                rt.close()
                registry.close()

    def test_relation_composition_envoi_reception_un_fil(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry = InstanceRegistry(Path(tmp) / "data")
            a_inst = registry.create_instance(
                "A", config={"llm": STUB_LLM}, start_at=START)
            b_inst = registry.create_instance(
                "B", config={"llm": STUB_LLM}, start_at=START)
            a = InstanceRuntime(registry, a_inst["instance_id"])
            b = InstanceRuntime(registry, b_inst["instance_id"])
            try:
                before_a = {e["event_id"] for e in _events(a)}
                result = a.send_relation_message(
                    b, client=make_stub_client())
                new_a = [e for e in _events(a)
                         if e["event_id"] not in before_a]
                types_a = [e["type"] for e in new_a]
                self.assertIn("llm_call", types_a)
                self.assertIn("relation_message_sent", types_a)
                cids_a = {e["correlation_id"] for e in new_a}
                self.assertEqual(len(cids_a), 1, types_a)
                received = [e for e in _events(b)
                            if e["type"] == "relation_message_received"]
                self.assertEqual(len(received), 1)
                self.assertEqual(received[0]["correlation_id"],
                                 cids_a.pop())
                # Prédécesseur mécanique de la réception = l'envoi,
                # lien nommé relation_delivery porté en payload.
                self.assertEqual(received[0]["causation_id"],
                                 result["sent_event_id"])
                trace = received[0]["payload"]["correlation"]
                self.assertEqual(trace["link"], "relation_delivery")
                self.assertEqual(trace["parent_correlation_id"],
                                 received[0]["correlation_id"])
            finally:
                a.close()
                b.close()
                registry.close()

    def test_sonde_started_appel_completed_un_fil(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry, rt = _runtime(tmp)
            try:
                rt.record_detection_event(
                    "probe_run_started",
                    {"run_id": "run-1", "probe_id": "p1"})
                rt.decide_with_llm(
                    "Que faire ?",
                    [{"action_id": "rapide", "label": "Réponse rapide"},
                     {"action_id": "analyse", "label": "Analyse"}],
                    client=make_stub_client())
                rt.record_detection_event(
                    "probe_run_completed",
                    {"run_id": "run-1", "probe_id": "p1",
                     "status": "ok"})
                events = _events(rt, {
                    "probe_run_started", "llm_call", "decision",
                    "probe_run_completed"})
                self.assertEqual(
                    [e["type"] for e in events],
                    ["probe_run_started", "llm_call", "decision",
                     "probe_run_completed"])
                self.assertEqual(
                    len({e["correlation_id"] for e in events}), 1)
                # Scope fermé : l'opération suivante a son fil propre.
                ev = rt.interact("Après la sonde.")
                self.assertNotEqual(ev["correlation_id"],
                                    events[0]["correlation_id"])
            finally:
                rt.close()
                registry.close()

    def test_operation_scope_chronos_tick_action_un_fil(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry, rt = _runtime(tmp)
            try:
                with rt.operation_scope("vie_composee") as cid:
                    rt.advance_time(days=2)
                    tick = rt.tick()
                    rt.act_free("Une situation à traiter.",
                                client=make_stub_client())
                self.assertEqual(tick["correlation_id"], cid)
                thread = rt.correlation_thread(cid)
                types = [e["type"] for e in thread["events"]]
                for expected in ("time_advanced", "tick", "llm_call",
                                 "free_action"):
                    self.assertIn(expected, types)
                self.assertTrue(all(
                    e["correlation_id"] == cid
                    for e in thread["events"]))
                # Sans scope, pas de fusion inventée.
                ev = rt.interact("Opération distincte.")
                self.assertNotEqual(ev["correlation_id"], cid)
            finally:
                rt.close()
                registry.close()

    def test_fil_distinct_relie_par_lien_nomme(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry, rt = _runtime(tmp)
            try:
                with rt.operation_scope("parent") as parent_cid:
                    rt.interact("Dans le fil parent.")
                    with rt.operation_scope(
                            "enfant",
                            correlation_id="fil-enfant-explicite",
                            link="sous_operation_declaree") as child_cid:
                        ev = rt.interact("Dans le fil enfant.")
                    after = rt.interact("Retour au fil parent.")
                self.assertEqual(child_cid, "fil-enfant-explicite")
                self.assertEqual(ev["correlation_id"], child_cid)
                trace = ev["payload"]["correlation"]
                self.assertEqual(trace["link"],
                                 "sous_operation_declaree")
                self.assertEqual(trace["parent_correlation_id"],
                                 parent_cid)
                self.assertEqual(after["correlation_id"], parent_cid)
                # Le prédécesseur du parent n'est pas l'événement du
                # fil enfant (pas de causation inter-fils inventée).
                self.assertNotEqual(after["causation_id"],
                                    ev["event_id"])
            finally:
                rt.close()
                registry.close()

    def test_tick_porte_et_rend_son_fil(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry, rt = _runtime(tmp)
            try:
                tick = rt.tick()
                self.assertTrue(tick["correlation_id"])
                thread = rt.correlation_thread(tick["correlation_id"])
                self.assertEqual([e["type"] for e in thread["events"]],
                                 ["tick"])
            finally:
                rt.close()
                registry.close()


if __name__ == "__main__":
    unittest.main()
