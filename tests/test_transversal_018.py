"""Tests 0.18 infrastructure transversale (données temporaires isolées)."""
import tempfile
import unittest
from pathlib import Path

from experiment.clock import VirtualClock
from experiment.journal import EventJournal
from experiment.registry import InstanceRegistry
from integration.runtime import InstanceRuntime
from transversal import (
    AuditEngine, DiscoveryEngine, EvidenceEngine, IdentityGraph,
    LifecycleManager, PolicyEngine, TransversalStore, verify_dossier,
)
from transversal.evidence_model import make_evidence


class Transversal018Test(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = Path(self.tmp.name)
        self.registry = InstanceRegistry(self.data)
        self.store = TransversalStore(self.data)

    def tearDown(self):
        self.store.close()
        self.registry.close()
        self.tmp.cleanup()

    def test_registry_typage_et_bitemporel(self):
        inst = self.registry.create_instance(
            "Matérielle", clock_mode="virtual",
            start_at="2027-01-01T00:00:00+00:00")
        self.assertEqual(inst["instance_kind"], "material")
        self.assertEqual(inst["virtual_created_at"],
                         "2027-01-01T00:00:00+00:00")
        self.assertIsNotNone(inst["registered_at_real"])
        self.assertNotEqual(inst["registered_at_real"],
                            inst["virtual_created_at"])
        source = self.registry.create_instance(
            "Source", instance_kind="source_reference")
        self.assertEqual(source["instance_kind"], "source_reference")
        counts = self.registry.counts()
        self.assertEqual(counts, {"material": 1, "source_reference": 1,
                                  "total": 2})

    def test_clone_018_chaine_unique_globale(self):
        parent = self.registry.create_instance("Parent")
        runtime = InstanceRuntime(self.registry, parent["instance_id"])
        try:
            runtime.interact("Bonjour, nous travaillons ensemble.")
            clone = runtime.clone(name="Clone 0.18")
        finally:
            runtime.close()
        audit = AuditEngine(self.data).audit_instance(clone["instance_id"])
        self.assertEqual(audit["verification_status"], "verified")
        self.assertTrue(audit["journal"]["global_single_chain_valid"])
        self.assertTrue(audit["journal"]["segments_valid"])
        self.assertEqual(audit["inter_segment_link"]["kind"], "prev_hash")
        self.assertFalse(audit["integrity_unverified"])

    def test_clone_historique_referentiel_non_reecrit(self):
        # Reproduit le schéma historique : segment parent + genèse propre.
        inst = self.registry.create_instance("Clone historique simulé")
        iid = inst["instance_id"]
        clock = VirtualClock()
        journal = EventJournal(
            self.data / "instances" / iid / "experiment.sqlite", clock)
        parent_event = journal.append("parent-uuid", "genesis", {})
        journal.append(iid, "clone", {
            "parent_instance_id": "parent-uuid",
            "parent_journal_head": parent_event["hash"]})
        journal.close()
        audit = AuditEngine(self.data).audit_instance(iid)
        self.assertEqual(audit["verification_status"],
                         "referentially_consistent")
        self.assertTrue(audit["integrity_unverified"])
        self.assertFalse(audit["journal"]["global_single_chain_valid"])
        self.assertTrue(audit["journal"]["segments_valid"])

    def test_policy_refus_par_defaut_et_suspension(self):
        policy = PolicyEngine(self.store)
        denied = policy.decide(subject="x", role=None,
                               permission="consulter")
        self.assertFalse(denied["allowed"])
        blocked = policy.decide(
            subject="op", role="operateur", permission="experimenter",
            instance_id="abc", integrity_unverified=True)
        self.assertFalse(blocked["allowed"])
        policy.grant_temporary(subject="op", permission="experimenter",
                               granted_by_role="directeur", minutes=5,
                               instance_id="abc", reason="test")
        allowed = policy.decide(
            subject="op", role="operateur", permission="experimenter",
            instance_id="abc", integrity_unverified=True)
        self.assertTrue(allowed["allowed"])
        with self.assertRaises(PermissionError):
            policy.grant_temporary(subject="y", permission="cloner",
                                   granted_by_role="operateur", minutes=5)
        self.assertTrue(self.store.verify()["policy_decisions"]["valid"])

    def test_lifecycle_etats_separes(self):
        inst = self.registry.create_instance("Cycle")
        manager = LifecycleManager(self.registry, self.store)
        states = manager.states(inst["instance_id"])
        self.assertEqual(states["operational_state"], "created")
        self.assertEqual(states["experimental_state"], "libre")
        manager.transition(inst["instance_id"], domain="experimental",
                           to_state="suspendu", actor="directeur",
                           reason="test")
        self.assertEqual(
            manager.states(inst["instance_id"])["experimental_state"],
            "suspendu")
        manager.transition(inst["instance_id"], domain="conservation",
                           to_state="archive", actor="directeur")
        with self.assertRaises(ValueError):
            manager.transition(inst["instance_id"], domain="conservation",
                               to_state="vivant", actor="directeur")
        self.assertEqual(len(manager.history(inst["instance_id"])), 2)

    def test_graph_discovery_evidence(self):
        parent = self.registry.create_instance("Parent graphe")
        runtime = InstanceRuntime(self.registry, parent["instance_id"])
        try:
            runtime.interact("Premier échange.")
            clone = runtime.clone(name="Clone graphe")
        finally:
            runtime.close()
        graph = IdentityGraph(self.registry, self.data).build()
        self.assertEqual(graph["counts"]["total"], 2)
        self.assertEqual(len(graph["relations"]), 1)
        self.assertEqual(graph["relations"][0]["verification_status"],
                         "verified")
        discovery = DiscoveryEngine(self.data).collect_instance(
            clone["instance_id"], limit_per_engine=20)
        self.assertIn("runtime_journal", discovery["per_engine"])
        self.assertTrue(all(r["nature"] == "observed"
                            for r in discovery["records"]))
        dossier = EvidenceEngine(self.registry, self.data,
                                 store=self.store).build_dossier()
        self.assertTrue(verify_dossier(dossier)["valid"])
        tampered = dict(dossier)
        tampered["title"] = "falsifié"
        self.assertFalse(verify_dossier(tampered)["valid"])
        self.assertIn("negative_results_and_limits", dossier)

    def test_evidence_model_bitemporel(self):
        record = make_evidence(
            subject_id="s", source_engine="chronos",
            event_type="tick", observed_at="2026-12-30T10:00:00+00:00",
            recorded_at="2026-12-30T12:00:00+00:00",
            source_reference="chronos.sqlite:events:1",
            verification_status="not_measured", nature="observed")
        self.assertNotEqual(record["observed_at"], record["recorded_at"])
        self.assertEqual(record["integrity"]["algorithm"], "SHA-256")
        with self.assertRaises(ValueError):
            make_evidence(subject_id="s", source_engine="x",
                          event_type="y",
                          observed_at="2026-12-30T10:00:00+00:00",
                          source_reference="r", nature="brut_invente")

    def test_audit_signature_refus_explicite(self):
        with self.assertRaises(RuntimeError):
            AuditEngine(self.data).sign_manifest({"a": 1})


if __name__ == "__main__":
    unittest.main()
