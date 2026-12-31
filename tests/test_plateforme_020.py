"""Plateforme visuelle 0.20 : agrégation lecture seule, résultats déclarés.

Données isolées temporaires uniquement. L'affichage ne doit ni écrire,
ni ouvrir un runtime, ni déclencher d'appel modèle.
"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from app.api import AppContext, handle
from app.visual import RESULTS, visual_overview


class PlateformeVisuelleTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="muse020-")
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

    def test_overview_compte_blocs_flux_moteurs(self):
        self._create("SEPARATION-test-r1")
        self._create("CAL-E2-test")
        status, body = handle(
            "GET", "/api/visual/overview", {}, None, self.ctx)
        self.assertEqual(status, 200, body)
        self.assertTrue(body["lecture_seule"])
        self.assertEqual(body["nature"], "computed")
        self.assertEqual(body["totals"]["instances"], 2)
        self.assertGreaterEqual(body["totals"]["events"], 2)
        cohorts = {c["label"] for c in body["cohorts"]}
        self.assertIn("Séparation H1/H2/H3", cohorts)
        self.assertIn("Calibration E1–E4", cohorts)
        self.assertEqual(len(body["blocks"]), 2)
        for block in body["blocks"]:
            self.assertGreaterEqual(block["height"], 1)
            self.assertTrue(block["head_hash"])
        self.assertTrue(body["flux"])
        self.assertTrue(body["engines"])

    def test_resultats_declares_sans_survente(self):
        r = RESULTS
        self.assertEqual(r["nature"], "declared")
        self.assertEqual(len(r["trois_niveaux"]), 3)
        self.assertIn("non atteinte", r["trois_niveaux"][2]["statut"])
        sep = r["separation_h1h2h3"]
        for key in ("observation", "interpretation", "incertitude",
                    "etat_cloture"):
            self.assertTrue(sep[key])
        # Le contraire conservé reste visible.
        labels = [b["label"] for b in sep["barres"]]
        self.assertTrue(any("contraire" in x for x in labels))

    def test_lecture_seule_aucune_ecriture(self):
        iid = self._create("Temps réel A — test")
        journal = (self.data_dir / "instances" / iid
                   / "experiment.sqlite")
        before = journal.read_bytes()
        visual_overview(self.ctx.registry, self.data_dir)
        self.assertEqual(journal.read_bytes(), before)

    def test_methode_refusee(self):
        status, _ = handle(
            "POST", "/api/visual/overview", {}, {}, self.ctx)
        self.assertEqual(status, 405)

    def test_health_annonce_plateforme(self):
        status, body = handle("GET", "/api/health", {}, None, self.ctx)
        self.assertEqual(status, 200)
        self.assertEqual(body["version"], "0.21.0")
        self.assertEqual(
            body["plateforme_visuelle"]["route"],
            "GET /api/visual/overview")


if __name__ == "__main__":
    unittest.main()
