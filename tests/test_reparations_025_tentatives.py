"""Réparations 0.25 volet 2 : tentatives identifiables, statut
inconnu, idempotence/retry_of, sémantique causation honnête.

Doubles de test unitaires confinés à ce fichier et à
tests/stub_provider.py, sur instances /tmp uniquement : aucun mock
dans la machine vivante, aucune donnée vivante touchée. Le timeout
est simulé au niveau transport (double qui lève TimeoutError),
ce qui prouve la journalisation, pas le comportement d'un vrai
provider en timeout.
"""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from experiment.correlation import CAUSATION_KINDS, trace_block
from experiment.llm_gateway import LLMConfig, LLMError, LLMProviderClient
from experiment.registry import InstanceRegistry
from integration.runtime import InstanceRuntime
from tests.stub_provider import STUB_LLM, StubTransport, make_stub_client

START = "2026-12-31T08:00:00+00:00"


class TimeoutTransport:
    """Double de test : timeout transport, aucune réponse reçue."""

    def __init__(self):
        self.calls = 0

    def __call__(self, method, url, headers, body, timeout):
        self.calls += 1
        raise TimeoutError("timed out (double de test)")


class FlakyTransport:
    """Double de test : 500 puis réponse du stub, en-tête provider."""

    def __init__(self):
        self.calls = 0
        self.stub = StubTransport()

    def __call__(self, method, url, headers, body, timeout):
        self.calls += 1
        if self.calls == 1:
            return 500, {"x-request-id": "req-test-1"}, b'{"error": "boom"}'
        status, hdrs, data = self.stub(method, url, headers, body, timeout)
        return status, {**hdrs, "x-request-id": "req-test-2"}, data


def client_with(transport):
    config = LLMConfig(provider="ollama", model_id="modele-test-local",
                       base_url="http://127.0.0.1:11434",
                       temperature=0.0, seed=42)
    return LLMProviderClient(config, transport=transport, retry_sleep=0)


class Tentatives025Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.registry = InstanceRegistry(Path(self.tmp.name) / "data")

    def tearDown(self):
        self.registry.close()
        self.tmp.cleanup()

    def make(self, name="Tentative"):
        inst = self.registry.create_instance(
            name, config={"llm": STUB_LLM}, start_at=START)
        return InstanceRuntime(self.registry, inst["instance_id"])

    def llm_events(self, rt):
        return [e for e in rt.history(limit=10000)
                if e["type"] == "llm_call"]

    def tdi_count(self, rt, event_type):
        return sum(1 for e in rt.temporal._events()
                   if e["event_type"] == event_type)

    # -- 1. timeout = statut inconnu, tentative journalisée ----------
    def test_timeout_statut_inconnu_journalise(self):
        rt = self.make()
        try:
            transport = TimeoutTransport()
            with self.assertRaises(LLMError) as ctx:
                rt.ask_llm("Question ?", arm="present_only",
                           client=client_with(transport))
            exc = ctx.exception
            self.assertEqual(exc.kind, "timeout")
            self.assertEqual(exc.model_status, "inconnu")
            self.assertEqual(exc.attempts, 1)
            self.assertIsNotNone(exc.latency_seconds)
            # Aucune réémission automatique après timeout.
            self.assertEqual(transport.calls, 1)
            events = self.llm_events(rt)
            self.assertEqual(len(events), 1)
            payload = events[0]["payload"]
            self.assertEqual(payload["status"], "timeout_unknown")
            self.assertNotEqual(payload["status"], "error")
            self.assertEqual(payload["model_status"], "inconnu")
            self.assertEqual(payload["attempt_number"], 1)
            self.assertEqual(payload["attempts"], 1)
            self.assertEqual(len(payload["attempt_records"]), 1)
            self.assertEqual(payload["attempt_records"][0]["outcome"],
                             "timeout_unknown")
            self.assertIsNotNone(payload["latency_seconds"])
            self.assertTrue(payload["call_id"])
            self.assertEqual(exc.call_id, payload["call_id"])
            self.assertEqual(exc.event_id, events[0]["event_id"])
            # Compteurs par statut : inconnu distinct de l'erreur.
            by_status = rt.llm_status()["calls_by_status"]
            self.assertEqual(by_status["timeout_unknown"], 1)
            self.assertEqual(by_status["ok"], 0)
            # Projection llm_calls identifiable aussi en échec.
            calls = rt.llm_calls()
            self.assertEqual(calls[0]["status"], "timeout_unknown")
            self.assertEqual(calls[0]["model_status"], "inconnu")
            self.assertEqual(calls[0]["attempt_number"], 1)
            self.assertTrue(rt._journal_verify()["valid"])
        finally:
            rt.close()

    def test_retry_transport_5xx_tentatives_detaillees(self):
        rt = self.make()
        try:
            transport = FlakyTransport()
            out = rt.ask_llm("Question ?", arm="present_only",
                             client=client_with(transport))
            self.assertTrue(out["answer"])
            payload = self.llm_events(rt)[0]["payload"]
            self.assertEqual(payload["status"], "ok")
            self.assertEqual(payload["attempts"], 2)
            outcomes = [r["outcome"] for r in payload["attempt_records"]]
            self.assertEqual(outcomes, ["http_5xx_retry", "ok"])
            self.assertEqual(payload["provider_request_id"], "req-test-2")
            self.assertEqual(
                payload["attempt_records"][0]["provider_request_id"],
                "req-test-1")
        finally:
            rt.close()

    def test_erreur_http_attempts_latence_journalises(self):
        rt = self.make()
        try:
            def refuse(method, url, headers, body, timeout):
                return 404, {}, b'{"error": "model not found"}'
            with self.assertRaises(LLMError):
                rt.ask_llm("Question ?", arm="present_only",
                           client=client_with(refuse))
            payload = self.llm_events(rt)[0]["payload"]
            self.assertEqual(payload["status"], "error")
            self.assertEqual(payload["model_status"], "repondu")
            self.assertEqual(payload["attempts"], 1)
            self.assertIsNotNone(payload["latency_seconds"])
            self.assertEqual(payload["attempt_records"][0]["http_status"],
                             404)
        finally:
            rt.close()

    # -- 2. retry_of + idempotence ------------------------------------
    def test_retry_of_relie_tentatives(self):
        rt = self.make()
        try:
            with self.assertRaises(LLMError) as ctx:
                rt.ask_llm("Question ?", arm="present_only",
                           client=client_with(TimeoutTransport()))
            first_call = ctx.exception.call_id
            out = rt.ask_llm("Question ?", arm="present_only",
                             client=make_stub_client(),
                             retry_of=first_call)
            self.assertTrue(out["answer"])
            events = self.llm_events(rt)
            self.assertEqual(len(events), 2)
            second = events[1]["payload"]
            self.assertEqual(second["attempt_number"], 2)
            self.assertEqual(second["retry_of_call_id"], first_call)
            self.assertEqual(second["retry_of_event_id"],
                             events[0]["event_id"])
            self.assertTrue(second["retry_of_verified"])
            # Troisième tentative par event_id : chaîne comptée.
            rt.ask_llm("Encore ?", arm="present_only",
                       client=make_stub_client(),
                       retry_of=events[1]["event_id"])
            third = self.llm_events(rt)[2]["payload"]
            self.assertEqual(third["attempt_number"], 3)
            # Origine inconnue : lien déclaré, jamais fabriqué.
            rt.ask_llm("Orpheline ?", arm="present_only",
                       client=make_stub_client(),
                       retry_of="call-inexistant")
            fourth = self.llm_events(rt)[3]["payload"]
            self.assertIsNone(fourth["attempt_number"])
            self.assertFalse(fourth["retry_of_verified"])
        finally:
            rt.close()

    def test_idempotence_appel_pas_double_comptage(self):
        rt = self.make()
        try:
            client = make_stub_client()
            first = rt.ask_llm("Question ?", arm="present_only",
                               client=client, idempotency_key="msg-1")
            second = rt.ask_llm("Question ?", arm="present_only",
                                client=client, idempotency_key="msg-1")
            self.assertEqual(first["answer"], second["answer"])
            self.assertEqual(first["call_id"], second["call_id"])
            # Modèle rappelé une seule fois, journal/TDI non doublés.
            self.assertEqual(len(client.transport.requests), 1)
            self.assertEqual(len(self.llm_events(rt)), 1)
            self.assertEqual(self.tdi_count(rt, "llm_call"), 1)
            notices = [e for e in rt.history(limit=10000)
                       if e["type"] == "llm_call_deduplicated"]
            self.assertEqual(len(notices), 1)
            # Clé réutilisée pour un autre purpose : conflit.
            with self.assertRaises(ValueError):
                rt.act_free("Situation", arm="present_only",
                            client=make_stub_client(),
                            idempotency_key="msg-1")
        finally:
            rt.close()

    def test_idempotence_timeout_pas_de_reemission_silencieuse(self):
        rt = self.make()
        try:
            with self.assertRaises(LLMError):
                rt.ask_llm("Question ?", arm="present_only",
                           client=client_with(TimeoutTransport()),
                           idempotency_key="msg-timeout")
            # Même clé : issue inconnue signalée, modèle non rappelé.
            client = make_stub_client()
            with self.assertRaises(LLMError) as ctx:
                rt.ask_llm("Question ?", arm="present_only",
                           client=client, idempotency_key="msg-timeout")
            self.assertEqual(ctx.exception.kind, "idempotent_replay")
            self.assertEqual(ctx.exception.model_status, "inconnu")
            self.assertEqual(len(client.transport.requests), 0)
            self.assertEqual(len(self.llm_events(rt)), 1)
        finally:
            rt.close()

    def test_idempotence_interact_et_retry_of(self):
        rt = self.make()
        try:
            a = rt.interact("Bonjour", idempotency_key="i-1")
            b = rt.interact("Bonjour", idempotency_key="i-1")
            self.assertEqual(a["event_id"], b["event_id"])
            self.assertTrue(b["deduplicated"])
            interactions = [e for e in rt.history(limit=10000)
                            if e["type"] == "interaction"]
            self.assertEqual(len(interactions), 1)
            self.assertEqual(self.tdi_count(rt, "user_interaction"), 1)
            with self.assertRaises(ValueError):
                rt.interact("Autre texte", idempotency_key="i-1")
            # retry_of : événement relié, TDI-002 non recompté.
            c = rt.interact("Bonjour", retry_of=a["event_id"])
            self.assertNotEqual(c["event_id"], a["event_id"])
            self.assertEqual(c["payload"]["retry_of_event_id"],
                             a["event_id"])
            self.assertEqual(self.tdi_count(rt, "user_interaction"), 1)
            with self.assertRaises(ValueError):
                rt.interact("Bonjour", retry_of="event-inexistant")
        finally:
            rt.close()

    # -- 3. causation honnête ------------------------------------------
    def test_causation_kinds_decision_et_snapshot(self):
        rt = self.make()
        try:
            candidates = [
                {"action_id": "rapide", "present_relevance": 0.9,
                 "risk": 0.1},
                {"action_id": "analyse", "present_relevance": 0.5,
                 "risk": 0.1},
            ]
            rt.decide_with_llm("Choisir ?", candidates,
                               client=make_stub_client())
            events = rt.history(limit=10000)
            call = next(e for e in events if e["type"] == "llm_call")
            decision = next(e for e in events if e["type"] == "decision")
            # Décision construite depuis la sortie parsée : direct.
            self.assertEqual(decision["causation_id"], call["event_id"])
            self.assertEqual(
                decision["payload"]["correlation"]["causation_kind"],
                "declenchement_direct")
            # Appel après snapshot : précédent du fil, pas production.
            if call["causation_id"] is not None:
                self.assertEqual(
                    call["payload"]["correlation"]["causation_kind"],
                    "precedent_intra_operation")
            for e in events:
                kind = (e["payload"].get("correlation") or {}).get(
                    "causation_kind")
                self.assertIn(kind, (*CAUSATION_KINDS, None))
                if e["causation_id"] is None:
                    self.assertIsNone(kind)
            self.assertTrue(rt._journal_verify()["valid"])
        finally:
            rt.close()

    def test_advance_time_parent_causation_coincidents(self):
        rt = self.make()
        try:
            rt.advance_time(days=2)
            events = rt.journal.list_events(rt.instance_id, limit=100)
            adv = [e for e in events if e["type"] in (
                "time_advanced", "absence_detected",
                "resumed_after_absence")]
            self.assertEqual(len(adv), 3)
            for e in adv[1:]:
                self.assertEqual(e["parent_id"], adv[0]["event_id"])
                self.assertEqual(e["causation_id"], e["parent_id"])
                self.assertEqual(
                    e["payload"]["correlation"]["causation_kind"],
                    "orchestration")
        finally:
            rt.close()

    def test_relation_sent_received_causation(self):
        a = self.make("Émettrice")
        inst_b = self.registry.create_instance(
            "Destinataire", config={"llm": STUB_LLM}, start_at=START)
        b = InstanceRuntime(self.registry, inst_b["instance_id"])
        try:
            out = a.send_relation_message(
                b, client=make_stub_client())
            sent = next(e for e in a.history(limit=10000)
                        if e["type"] == "relation_message_sent")
            call = next(e for e in a.history(limit=10000)
                        if e["type"] == "llm_call")
            received = next(e for e in b.history(limit=10000)
                            if e["type"] == "relation_message_received")
            self.assertEqual(sent["causation_id"], call["event_id"])
            self.assertEqual(
                sent["payload"]["correlation"]["causation_kind"],
                "declenchement_direct")
            self.assertEqual(received["causation_id"], sent["event_id"])
            self.assertEqual(received["payload"]["sent_event_id"],
                             sent["event_id"])
            self.assertEqual(
                received["payload"]["correlation"]["causation_kind"],
                "declenchement_direct")
            self.assertEqual(out["sent_event_id"], sent["event_id"])
            folded = b.relations()["messages"]
            self.assertEqual(folded[0]["causation_id"], sent["event_id"])
            self.assertEqual(folded[0]["causation_kind"],
                             "declenchement_direct")
        finally:
            a.close()
            b.close()

    def test_trace_block_refuse_kind_inconnu(self):
        with self.assertRaises(ValueError):
            trace_block("cid", "evt", "op", causation_kind="magique")
        block = trace_block("cid", None, "op",
                            causation_kind="orchestration")
        self.assertIsNone(block["causation_kind"])


if __name__ == "__main__":
    unittest.main()
