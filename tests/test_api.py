"""Tests de l'API et du serveur de l'Observatoire (chantier C).

Serveur éphémère sur port 0, requêtes HTTP réelles en local (http.client).
Les tests de flux complet exigent experiment/ + integration/ (chantiers
parallèles) : s'ils sont absents, ils sont sautés avec la raison exacte,
tandis que les tests de transport (statiques, Host, taille, validation
sans runtime) tournent toujours.
"""

from __future__ import annotations

import http.client
import importlib.util
import json
import tempfile
import threading
import unittest
import uuid
from pathlib import Path

from app.server import MAX_BODY_BYTES, make_server
from tests.stub_provider import STUB_MODEL, StubProviderServer

RUNTIME_AVAILABLE = (
    importlib.util.find_spec("experiment.registry") is not None
    and importlib.util.find_spec("integration.runtime") is not None
)
PROTOCOL_AVAILABLE = importlib.util.find_spec("experiment.protocol") is not None

CANDIDATES = [
    {"action_id": "travailler", "description": "Travail profond",
     "present_relevance": 0.7, "history_relevance": 0.6, "risk": 0.2,
     "feasibility": 0.8, "utility": 0.85, "temporal_fit": 0.7},
    {"action_id": "messages", "description": "Répondre aux messages",
     "present_relevance": 0.85, "history_relevance": 0.3, "risk": 0.1,
     "feasibility": 0.95, "utility": 0.5, "temporal_fit": 0.4},
]


class ObservatoryServerTestCase(unittest.TestCase):
    """Base : un serveur éphémère et un data_dir temporaire par classe."""

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory(prefix="muse09-api-")
        cls.data_dir = Path(cls._tmp.name) / "data"
        cls.server, cls.context = make_server("127.0.0.1", 0, cls.data_dir)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(
            target=cls.server.serve_forever, kwargs={"poll_interval": 0.05},
            daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.context.close()
        cls.server.server_close()
        cls.thread.join(timeout=5)
        cls._tmp.cleanup()

    def request(self, method, path, body=None, headers=None, raw_body=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        hdrs = dict(headers or {})
        payload = raw_body
        if body is not None:
            payload = json.dumps(body).encode("utf-8")
            hdrs.setdefault("Content-Type", "application/json")
        conn.request(method, path, body=payload, headers=hdrs)
        response = conn.getresponse()
        raw = response.read()
        conn.close()
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            data = None
        return response.status, data, raw, dict(response.getheaders())

    def create_instance(self, name="Instance de test", llm=None):
        body = {"name": name, "user_id": "parfait", "clock_mode": "virtual"}
        if llm is not None:
            body["llm"] = llm
        status, data, _, _ = self.request("POST", "/api/instances", body)
        self.assertEqual(status, 201, data)
        instance = data["instance"]
        uuid.UUID(instance["instance_id"])  # UUID valide
        return instance


class TestTransport(ObservatoryServerTestCase):
    """Transport et sécurité : tournent même sans les autres chantiers."""

    def test_health(self):
        status, data, _, headers = self.request("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(data["service"], "muse-observatory")
        self.assertIn("runtime_available", data)
        self.assertIn("Content-Security-Policy", headers)

    def test_static_whitelist(self):
        for path, needle in [("/", b"Observatoire"),
                             ("/index.html", b"Observatoire"),
                             ("/app.js", b"use strict"),
                             ("/styles.css", b"--accent")]:
            status, _, raw, _ = self.request("GET", path)
            self.assertEqual(status, 200, path)
            self.assertIn(needle, raw, path)

    def test_static_bak_and_traversal_refused(self):
        for path in ["/app.js.bak", "/index.html.bak", "/../app/server.py",
                     "/static/app.js", "/server.py", "/data/registry.sqlite"]:
            status, data, _, _ = self.request("GET", path)
            self.assertEqual(status, 404, path)
            self.assertIn("error", data)

    def test_invalid_host_refused(self):
        status, data, _, _ = self.request(
            "GET", "/api/health", headers={"Host": "evil.example.com"})
        self.assertEqual(status, 403)
        self.assertEqual(data["error"]["code"], "forbidden_host")

    def test_invalid_origin_refused(self):
        status, data, _, _ = self.request(
            "GET", "/api/health",
            headers={"Origin": "https://evil.example.com"})
        self.assertEqual(status, 403)
        self.assertEqual(data["error"]["code"], "forbidden_origin")

    def test_body_too_large(self):
        raw = json.dumps({"name": "x" * (MAX_BODY_BYTES + 10)}).encode()
        status, data, _, _ = self.request(
            "POST", "/api/instances", raw_body=raw,
            headers={"Content-Type": "application/json"})
        self.assertEqual(status, 413)
        self.assertEqual(data["error"]["code"], "payload_too_large")

    def test_invalid_json_and_non_object(self):
        status, data, _, _ = self.request(
            "POST", "/api/instances", raw_body=b"{pas du json",
            headers={"Content-Type": "application/json"})
        self.assertEqual(status, 400)
        status, data, _, _ = self.request(
            "POST", "/api/instances", raw_body=b"[1, 2]",
            headers={"Content-Type": "application/json"})
        self.assertEqual(status, 400)

    def test_method_not_allowed_and_unknown_path(self):
        status, data, _, _ = self.request("DELETE", "/api/instances")
        self.assertEqual(status, 405)
        status, data, _, _ = self.request("GET", "/api/inconnu")
        self.assertEqual(status, 404)
        self.assertEqual(set(data["error"]), {"code", "message"})

    def test_validation_errors(self):
        # Nom manquant.
        status, data, _, _ = self.request("POST", "/api/instances", {})
        self.assertEqual(status, 400, data)
        # Horloge invalide.
        status, _, _, _ = self.request(
            "POST", "/api/instances",
            {"name": "X", "clock_mode": "sidereal"})
        self.assertEqual(status, 400)
        # Champ inconnu.
        status, _, _, _ = self.request(
            "POST", "/api/instances", {"name": "X", "surprise": True})
        self.assertEqual(status, 400)
        # instance_id non UUID.
        status, data, _, _ = self.request(
            "GET", "/api/instances/pas-un-uuid/state")
        self.assertEqual(status, 400)
        # limit hors bornes.
        unknown_id = str(uuid.uuid4())
        status, _, _, _ = self.request(
            "GET", f"/api/instances/{unknown_id}/history?limit=99999")
        self.assertEqual(status, 400)


@unittest.skipUnless(
    RUNTIME_AVAILABLE,
    "experiment.registry / integration.runtime absents (chantiers parallèles)")
class TestInstanceFlow(ObservatoryServerTestCase):
    """Flux complet selon le contrat, une fois le runtime livré."""

    def test_unknown_instance_404(self):
        unknown_id = str(uuid.uuid4())
        status, data, _, _ = self.request(
            "GET", f"/api/instances/{unknown_id}/state")
        self.assertEqual(status, 404)
        self.assertEqual(data["error"]["code"], "instance_not_found")

    def test_full_flow(self):
        self._stub = StubProviderServer()
        self._stub.__enter__()
        self.addCleanup(self._stub.__exit__)
        instance = self.create_instance(llm={
            "provider": "ollama", "model_id": STUB_MODEL,
            "base_url": self._stub.base_url, "temperature": 0.0, "seed": 42})
        iid = instance["instance_id"]
        base = f"/api/instances/{iid}"

        status, data, _, _ = self.request("GET", "/api/instances")
        self.assertEqual(status, 200)
        self.assertTrue(any(i["instance_id"] == iid
                            for i in data["instances"]))

        status, state, _, _ = self.request("GET", base + "/state")
        self.assertEqual(status, 200, state)
        for key in ("instance", "clock", "health", "counters", "engines",
                    "modulation", "recent_events"):
            self.assertIn(key, state)

        status, data, _, _ = self.request(
            "POST", base + "/interact",
            {"text": "Bonjour, première interaction.", "actor": "parfait"})
        self.assertEqual(status, 200, data)

        status, data, _, _ = self.request(
            "POST", base + "/remember",
            {"kind": "preference",
             "content": "Préfère travailler le matin.",
             "importance": 4})
        self.assertEqual(status, 201, data)

        # Classement par règles : analyse explicite, pas une décision.
        status, ranking, _, _ = self.request(
            "POST", base + "/rule-ranking",
            {"query": "Que faire ce matin ?", "candidates": CANDIDATES,
             "use_history": True})
        self.assertEqual(status, 200, ranking)
        self.assertFalse(ranking["is_ai_decision"])
        self.assertIn("pas une IA", ranking["label"])
        # Décision : uniquement la vraie IA introduite (double local ici).
        status, decision, _, _ = self.request(
            "POST", base + "/llm/decide",
            {"query": "Que faire ce matin ?", "candidates": CANDIDATES,
             "arm": "present_only"})
        self.assertEqual(status, 200, decision)
        self.assertIn(decision["selected_action"],
                      {"travailler", "messages"})
        decision_id = decision["decision_id"]

        other = ("messages" if decision["selected_action"] == "travailler"
                 else "travailler")
        status, data, _, _ = self.request(
            "POST", base + "/correct",
            {"decision_id": decision_id, "corrected_action": other,
             "explanation": "En fait, l'autre action comptait plus."})
        self.assertEqual(status, 200, data)

        status, data, _, _ = self.request(
            "POST", base + "/deadline",
            {"title": "Rendre le rapport",
             "due_at": "2027-01-10T09:00:00+00:00", "importance": 5})
        self.assertEqual(status, 201, data)
        status, data, _, _ = self.request("GET", base + "/deadlines")
        self.assertEqual(status, 200)
        self.assertGreaterEqual(len(data["deadlines"]), 1)

        status, data, _, _ = self.request(
            "POST", base + "/advance", {"days": 2})
        self.assertEqual(status, 200, data)
        self.assertIn("clock", data)

        status, data, _, _ = self.request("POST", base + "/tick", {})
        self.assertEqual(status, 200, data)

        status, data, _, _ = self.request(
            "POST", base + "/modulation",
            {"enabled": True, "max_bonus": 0.1})
        self.assertEqual(status, 200, data)
        status, state, _, _ = self.request("GET", base + "/state")
        self.assertTrue(state["modulation"]["enabled"])
        status, data, _, _ = self.request(
            "POST", base + "/modulation", {"enabled": False})
        self.assertEqual(status, 200, data)

        status, snap, _, _ = self.request(
            "POST", base + "/snapshot", {"label": "test"})
        self.assertEqual(status, 201, snap)
        self.assertIn("snapshot_id", snap)

        status, data, _, _ = self.request(
            "POST", base + "/clone", {"name": "Clone de test"})
        self.assertEqual(status, 201, data)
        clone = data["instance"]
        self.assertNotEqual(clone["instance_id"], iid)
        self.assertEqual(clone.get("parent_instance_id"), iid)

        for suffix in ("/history?limit=10", "/trajectory?limit=100",
                       "/memories", "/decisions", "/export"):
            status, data, _, _ = self.request("GET", base + suffix)
            self.assertEqual(status, 200, (suffix, data))

        status, data, _, _ = self.request("POST", base + "/pause", {})
        self.assertEqual(status, 200, data)
        status, data, _, _ = self.request("POST", base + "/resume", {})
        self.assertEqual(status, 200, data)

    def test_rule_ranking_validation(self):
        instance = self.create_instance("Validation classement")
        base = f"/api/instances/{instance['instance_id']}"
        for body in (
            {"query": "?", "candidates": []},
            {"query": "?", "candidates": [{"description": "sans id"}]},
            {"query": "?", "candidates": [
                {"action_id": "a", "utility": 2.5}]},
            {"candidates": CANDIDATES},
        ):
            status, data, _, _ = self.request(
                "POST", base + "/rule-ranking", body)
            self.assertEqual(status, 400, body)

    @unittest.skipUnless(
        PROTOCOL_AVAILABLE,
        "experiment.protocol absent (chantier parallèle)")
    def test_ab_small(self):
        with StubProviderServer() as stub:
            instance = self.create_instance("Base A/B", llm={
                "provider": "ollama", "model_id": STUB_MODEL,
                "base_url": stub.base_url, "temperature": 0.0, "seed": 42})
            self._ab_small_body(instance)

    def _ab_small_body(self, instance):
            status, report, _, _ = self.request(
                "POST", "/api/ab",
                {"base_instance_id": instance["instance_id"],
                 "arms": ["present_only", "memory"], "repetitions": 1})
            self.assertEqual(status, 201, report)
            self.assertIn("run_id", report)
            self.assertIn("metrics", report)
            self.assertIn("limits", report)

            status, data, _, _ = self.request("GET", "/api/ab")
            self.assertEqual(status, 200)
            self.assertTrue(any(r.get("run_id") == report["run_id"]
                                for r in data["runs"]))
            status, data, _, _ = self.request(
                "GET", f"/api/ab/{report['run_id']}")
            self.assertEqual(status, 200)
            self.assertEqual(data["run_id"], report["run_id"])


    def test_no_model_refusals_and_no_simulated_provider(self):
        instance = self.create_instance("En attente d'une vraie IA")
        self.assertIsNone(instance["model_id"])
        self.assertIsNone(instance["provider"])
        base = f"/api/instances/{instance['instance_id']}"
        status, state, _, _ = self.request("GET", base + "/state")
        self.assertEqual(status, 200, state)
        self.assertFalse(state["llm"]["configured"])
        self.assertEqual(state["llm"]["state"], "aucun_modele_introduit")
        for suffix, body in (
                ("/llm/ask", {"question": "Bonjour ?"}),
                ("/llm/decide", {"query": "?", "candidates": CANDIDATES})):
            status, data, _, _ = self.request("POST", base + suffix, body)
            self.assertEqual(status, 409, (suffix, data))
            self.assertIn("aucun modèle réel", data["error"]["message"])
        status, data, _, _ = self.request(
            "POST", "/api/ab",
            {"base_instance_id": instance["instance_id"],
             "arms": ["present_only"], "repetitions": 1})
        self.assertEqual(status, 409, data)
        self.assertIn("aucun modèle réel", data["error"]["message"])
        # Aucun provider simulé dans le catalogue ni à la création.
        status, data, _, _ = self.request("GET", "/api/llm/providers")
        self.assertEqual(status, 200, data)
        providers = {p["provider"] for p in data["providers"]}
        self.assertEqual(providers, {"ollama", "openai_compatible",
                                     "anthropic", "gemini"})
        status, data, _, _ = self.request(
            "POST", "/api/instances",
            {"name": "Refusée", "clock_mode": "virtual",
             "llm": {"provider": "mock", "model_id": "deterministic-mock"}})
        self.assertEqual(status, 400, data)
        status, data, _, _ = self.request(
            "POST", "/api/ab",
            {"base_instance_id": instance["instance_id"],
             "arms": ["present_only"], "repetitions": 1,
             "decision_mode": "mock"})
        self.assertEqual(status, 400, data)

    def test_ab_validation(self):
        status, _, _, _ = self.request(
            "POST", "/api/ab",
            {"base_instance_id": str(uuid.uuid4()),
             "arms": ["bras_inconnu"], "repetitions": 1})
        self.assertEqual(status, 400)
        status, _, _, _ = self.request(
            "POST", "/api/ab",
            {"base_instance_id": str(uuid.uuid4()), "repetitions": 99})
        self.assertEqual(status, 400)


if __name__ == "__main__":
    unittest.main()
