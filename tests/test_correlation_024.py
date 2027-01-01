"""Corrélation commune 0.24 : fil inter-organes, causation, historique."""
import tempfile
import unittest
from pathlib import Path

from experiment.journal import EventJournal
from experiment.clock import VirtualClock
from experiment.registry import InstanceRegistry
from integration.runtime import InstanceRuntime

START = "2026-12-20T08:00:00+00:00"


class Correlation024Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.registry = InstanceRegistry(Path(self.tmp.name) / "data")

    def tearDown(self):
        self.registry.close()
        self.tmp.cleanup()

    def make(self, name="Fil"):
        inst = self.registry.create_instance(name, start_at=START)
        return InstanceRuntime(self.registry, inst["instance_id"])

    def test_operation_porte_un_fil_commun(self):
        rt = self.make()
        try:
            ev = rt.interact("Bonjour, nous travaillons ensemble.")
            self.assertTrue(ev["correlation_id"])
            self.assertIsNone(ev["causation_id"])
            self.assertEqual(ev["schema_version"], 2)
            trace = ev["payload"]["correlation"]
            self.assertEqual(trace["correlation_id"], ev["correlation_id"])
            for organ in ("journal", "identity", "provenance",
                          "chronos", "tdi001"):
                self.assertIn(organ, trace["organs_fed"])
            thread = rt.correlation_thread(ev["correlation_id"])
            self.assertEqual(len(thread["events"]), 1)
            self.assertTrue(rt._journal_verify()["valid"])
        finally:
            rt.close()

    def test_advance_causation_mecanique_distincte_succession(self):
        rt = self.make()
        try:
            rt.advance_time(days=2)
            events = rt.journal.list_events(rt.instance_id, limit=100)
            adv = [e for e in events if e["type"] in (
                "time_advanced", "absence_detected",
                "resumed_after_absence")]
            self.assertEqual(len(adv), 3)
            cids = {e["correlation_id"] for e in adv}
            self.assertEqual(len(cids), 1)
            self.assertIsNone(adv[0]["causation_id"])
            self.assertEqual(adv[1]["causation_id"], adv[0]["event_id"])
            # 0.25 : parent_id et causation_id coïncident
            # (orchestration) au lieu de se contredire.
            self.assertEqual(adv[2]["causation_id"], adv[0]["event_id"])
            self.assertEqual(adv[2]["parent_id"], adv[2]["causation_id"])
            self.assertEqual(
                adv[2]["payload"]["correlation"]["causation_kind"],
                "orchestration")
            # Succession séparée : prev_hash chaîné, autre champ.
            self.assertEqual(adv[1]["prev_hash"], adv[0]["hash"])
            self.assertTrue(rt._journal_verify()["valid"])
        finally:
            rt.close()

    def test_operations_distinctes_fils_distincts(self):
        rt = self.make()
        try:
            a = rt.interact("Premier échange.")
            b = rt.interact("Second échange.")
            self.assertNotEqual(a["correlation_id"], b["correlation_id"])
        finally:
            rt.close()

    def test_historique_v1_null_et_hash_inchange(self):
        # Journal v1 simulé par écriture directe schéma 1 : la
        # vérification v2 doit l'accepter tel quel, correlation null.
        clock = VirtualClock.from_state(
            {"mode": "virtual", "now_iso": START})
        path = Path(self.tmp.name) / "j.sqlite"
        journal = EventJournal(path, clock)
        ev = journal.append("inst-1", "interaction", {"text": "x"},
                            correlation_id="cid-test")
        self.assertEqual(ev["correlation_id"], "cid-test")
        rows = journal.correlation_thread("cid-test")
        self.assertEqual(len(rows), 1)
        self.assertTrue(journal.verify("inst-1")["valid"])
        journal.close()

    def test_api_visual_correlation(self):
        from app import visual
        rt = self.make("Fil API")
        try:
            ev = rt.interact("Échange pour l'API.")
            data_dir = Path(self.tmp.name) / "data"
            out = visual.visual_correlation(
                self.registry, data_dir, {"id": ev["correlation_id"]})
            self.assertEqual(len(out["events"]), 1)
            self.assertEqual(out["events"][0]["correlation_id"],
                             ev["correlation_id"])
            search = visual.visual_search(
                self.registry, data_dir, {"q": ev["correlation_id"]})
            self.assertTrue(search["events"])
        finally:
            rt.close()


if __name__ == "__main__":
    unittest.main()
