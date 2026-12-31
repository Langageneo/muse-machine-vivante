"""Plateforme complète 0.21 type mempool : pages, filtres, SSE, lecture seule.

Données isolées temporaires uniquement. L'affichage ne doit ni écrire,
ni ouvrir un runtime, ni déclencher d'appel modèle. Le flux SSE ne doit
émettre que des diffs réels.
"""
from __future__ import annotations

import tempfile
import threading
import time
import unittest
from pathlib import Path

from app.api import AppContext, handle
from app.visual import snapshot, stream_events


class PlateformeComplete021Test(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="muse021-")
        self.data_dir = Path(self._tmp.name) / "data"
        self.ctx = AppContext(self.data_dir)

    def tearDown(self):
        self.ctx.close()
        self._tmp.cleanup()

    def _create(self, name):
        status, body = handle("POST", "/api/instances", {}, {
            "name": name, "clock_mode": "virtual",
            "user_id": "parfait"}, self.ctx)
        self.assertEqual(status, 201, body)
        iid = body["instance"]["instance_id"]
        status, body = handle(
            "POST", f"/api/instances/{iid}/interact", {},
            {"text": "Bonjour, nous travaillons ensemble dans le temps."},
            self.ctx)
        self.assertEqual(status, 200, body)
        return iid

    def test_tous_les_blocs_et_filtres(self):
        a = self._create("SEPARATION-test-r1")
        self._create("CAL-E2-test")
        status, body = handle("GET", "/api/visual/blocks", {}, None,
                              self.ctx)
        self.assertEqual(status, 200, body)
        self.assertEqual(body["total"], 2)
        for block in body["items"]:
            self.assertIn(block["integrity"],
                          ("verified", "referentially_consistent",
                           "incomplete", "invalid", "ambiguous"))
            self.assertIn("age_seconds_instance_clock", block)
        status, body = handle(
            "GET", "/api/visual/blocks",
            {"cohort": "Séparation H1/H2/H3"}, None, self.ctx)
        self.assertEqual(body["total"], 1)
        self.assertEqual(body["items"][0]["instance_id"], a)
        status, body = handle("GET", "/api/visual/blocks",
                              {"q": "cal-e2"}, None, self.ctx)
        self.assertEqual(body["total"], 1)
        status, body = handle("GET", "/api/visual/blocks",
                              {"integrity": "verified"}, None, self.ctx)
        self.assertEqual(body["total"], 2)

    def test_evenements_detail_moteurs_cohortes_series(self):
        iid = self._create("Temps réel A — test")
        status, body = handle("GET", "/api/visual/events",
                              {"type": "interaction"}, None, self.ctx)
        self.assertEqual(status, 200, body)
        self.assertEqual(body["total"], 1)
        event = body["items"][0]
        self.assertEqual(event["engine"], "Runtime")
        status, detail = handle(
            "GET", "/api/visual/event",
            {"instance_id": iid, "revision": str(event["revision"])},
            None, self.ctx)
        self.assertEqual(status, 200, detail)
        self.assertTrue(detail["hash"])
        self.assertTrue(detail["prev_hash"])
        self.assertIn("payload_resume", detail)
        status, _ = handle("GET", "/api/visual/event",
                           {"instance_id": iid, "revision": "999"},
                           None, self.ctx)
        self.assertEqual(status, 404)

        status, engines = handle("GET", "/api/visual/engines", {}, None,
                                 self.ctx)
        self.assertEqual(status, 200, engines)
        names = {e["name"] for e in engines["engines"]}
        for expected in ("CHRONOS / horloge", "MNEMOS", "RELATION",
                         "SELF-MODEL énoncé", "Porte des IA (LLM)"):
            self.assertIn(expected, names)
        status, engine = handle("GET", "/api/visual/engine",
                                {"name": "Runtime"}, None, self.ctx)
        self.assertEqual(status, 200, engine)
        self.assertGreaterEqual(engine["events"], 1)
        self.assertTrue(engine["usage"])

        status, cohorts = handle("GET", "/api/visual/cohorts", {}, None,
                                 self.ctx)
        self.assertEqual(status, 200, cohorts)
        self.assertTrue(cohorts["cohorts"])
        status, cohort = handle("GET", "/api/visual/cohorts",
                                {"name": "Temps réel A/B"}, None, self.ctx)
        self.assertEqual(cohort["instances"], 1)
        self.assertEqual(len(cohort["blocks"]), 1)

        status, series = handle("GET", "/api/visual/series", {}, None,
                                self.ctx)
        self.assertEqual(status, 200, series)
        self.assertTrue(series["points"])
        self.assertIn("virtuelle", series["note"])

    def test_anomalies_recherche_sondes_overview(self):
        self._create("Compagne test")
        status, anomalies = handle("GET", "/api/visual/anomalies", {},
                                   None, self.ctx)
        self.assertEqual(status, 200, anomalies)
        ids = {a["id"] for a in anomalies["declarees"]["anomalies"]}
        self.assertIn("ANOM-2026-12-30-A1-55-clones", ids)
        self.assertIn("integrity_unverified", anomalies["comptees"])

        status, found = handle("GET", "/api/visual/search",
                               {"q": "compagne"}, None, self.ctx)
        self.assertEqual(status, 200, found)
        self.assertEqual(len(found["blocks"]), 1)

        status, overview = handle("GET", "/api/visual/overview", {}, None,
                                  self.ctx)
        self.assertEqual(status, 200, overview)
        self.assertEqual(overview["version"],
                         "plateforme-visuelle-0.21.0")
        self.assertEqual(len(overview["blocks"]), 1)
        self.assertIn("causal", overview)
        self.assertIn("latency_llm", overview)

        status, health = handle("GET", "/api/health", {}, None, self.ctx)
        self.assertEqual(health["version"], "0.21.0")
        self.assertEqual(
            health["plateforme_visuelle"]["flux_temps_reel"],
            "GET /api/visual/stream (SSE, diffs réels)")

    def test_lecture_seule_et_methodes(self):
        iid = self._create("SEPARATION-lecture-seule")
        journal = (self.data_dir / "instances" / iid
                   / "experiment.sqlite")
        before = journal.read_bytes()
        snapshot(self.ctx.registry, self.data_dir, force=True)
        self.assertEqual(journal.read_bytes(), before)
        for route in ("blocks", "events", "engines", "cohorts",
                      "series", "anomalies", "search"):
            status, _ = handle("POST", f"/api/visual/{route}", {}, {},
                               self.ctx)
            self.assertEqual(status, 405, route)

    def test_sse_diff_reel_uniquement(self):
        iid = self._create("SEPARATION-sse")
        received = []

        def consume():
            for item in stream_events(self.ctx.registry, self.data_dir,
                                      max_seconds=8):
                received.append(item)
                if item["event"] == "update":
                    return

        thread = threading.Thread(target=consume, daemon=True)
        thread.start()
        deadline = time.time() + 5
        while not received and time.time() < deadline:
            time.sleep(0.05)
        self.assertTrue(received, "hello SSE absent")
        self.assertEqual(received[0]["event"], "hello")
        status, _ = handle(
            "POST", f"/api/instances/{iid}/interact", {},
            {"text": "Un événement réel pour le flux."}, self.ctx)
        self.assertEqual(status, 200)
        thread.join(timeout=8)
        updates = [i for i in received if i["event"] == "update"]
        self.assertTrue(updates, f"aucun update SSE : {received}")
        new_events = updates[0]["data"]["nouveaux_evenements"]
        self.assertTrue(any(e["type"] == "interaction"
                            for e in new_events), new_events)


if __name__ == "__main__":
    unittest.main()
