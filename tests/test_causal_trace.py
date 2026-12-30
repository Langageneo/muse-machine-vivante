"""Tests détection (0.14, relue en 0.15) — traçabilité causale.

Sondes neutres sans réponse attendue, profil de référence optionnel
(instance réelle ou clone isolé), fiches émises au niveau 0 avec
incertitude obligatoire, comparaison en lecture seule. Les tests
d'attribution encadrée vivent dans tests/test_attribution.py.
Le double de test vit dans tests/ uniquement ; le produit ne connaît
que de vraies IA et refuse sans modèle introduit.
"""
import hashlib
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from app.api import AppContext, handle
from experiment.causal_trace import (
    ATTRIBUTION_TABLES, Attribution,
    CausalTraceStore, Detection, ProbeRunFailed, validate_card_payload,
)
from experiment.journal import canonical_hash
from experiment.registry import InstanceRegistry
from integration.runtime import InstanceRuntime
from tests.stub_provider import STUB_LLM, StubProviderServer, make_stub_client

START = "2026-12-30T08:00:00+00:00"


def make_instance(registry, name="Détection", llm=STUB_LLM):
    config = {"llm": llm} if llm else None
    return registry.create_instance(
        name, clock_mode="virtual", start_at=START, config=config)


def hash_tree(root, exclude_prefixes=("causal-trace.sqlite",)):
    hashes = {}
    for path in sorted(Path(root).rglob("*.sqlite")):
        if any(path.name.startswith(prefix)
               for prefix in exclude_prefixes):
            continue
        hashes[str(path.relative_to(root))] = hashlib.sha256(
            path.read_bytes()).hexdigest()
    return hashes


class CausalTraceTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.registry = InstanceRegistry(self._tmp.name)
        self.addCleanup(self.registry.close)
        self.store = CausalTraceStore(self._tmp.name)
        self.addCleanup(self.store.close)
        self.detection = Detection(self.store)

    def runtime(self, instance_id):
        runtime = InstanceRuntime(self.registry, instance_id)
        self.addCleanup(runtime.close)
        return runtime


class ProbeRegistryTests(CausalTraceTestCase):
    def test_neutral_probes_no_expected_answer_hash_and_calibration(self):
        definitions = self.detection.probe_definitions()
        self.assertEqual(len(definitions), 4)
        kinds = {d["kind"] for d in definitions}
        self.assertEqual(kinds, {"candidats", "action_libre"})
        for definition in definitions:
            dumped = json.dumps(definition, ensure_ascii=False)
            self.assertNotIn("expected_action", dumped)
            self.assertNotIn("history_relevance", dumped)
            self.assertNotIn("utility", dumped)
            self.assertEqual(definition["text_hash"], canonical_hash({
                "probe_id": definition["probe_id"],
                "version": definition["version"],
                "kind": definition["kind"],
                "text": definition["text"],
                "objective": definition["objective"],
                "candidates": definition["candidates"],
                "coding": definition["coding"],
            }))
            calibration = {c["model_id"]: c["etat"]
                           for c in definition["calibration"]}
            self.assertEqual(
                calibration["qwen2.5:1.5b"],
                "plafond_sous_regle_plancher_en_vierge")
            self.assertEqual(calibration["llama3.2:1b"],
                             "plafond_des_le_vierge")
            for entry in definition["calibration"]:
                self.assertIn("à établir", entry["note"])

    def test_estimate_is_optional_and_serialized(self):
        estimate = self.detection.estimate()
        self.assertEqual(estimate["estimated_calls"], 2)
        self.assertTrue(estimate["optional"])
        self.assertTrue(estimate["serialized"])
        with self.assertRaises(ValueError):
            self.detection.estimate(["sonde-inconnue"])


class DetectionFlowTests(CausalTraceTestCase):
    def test_profile_resonde_and_level0_card(self):
        instance = make_instance(self.registry)
        runtime = self.runtime(instance["instance_id"])
        profile = self.detection.run_reference_profile(
            runtime, client=make_stub_client())
        self.assertEqual(profile["status"], "complet")
        self.assertEqual(profile["estimate"]["estimated_calls"], 2)
        self.assertEqual(len(profile["runs"]), 2)
        # Passages visibles comme événements de vie de l'instance.
        types = [e["type"] for e in runtime.history(limit=100)]
        self.assertIn("reference_profile_started", types)
        self.assertEqual(types.count("probe_run_started"), 2)
        self.assertEqual(types.count("probe_run_completed"), 2)
        self.assertIn("reference_profile_completed", types)

        work = runtime.create_work(
            "Préparer un colis", "Préparer le colis pour envoi")
        runtime.deliver_work(work["work_id"], "Colis préparé")
        runtime.review_work(
            work["work_id"], "erreur",
            constat="Le colis livré ne contient pas la pièce annoncée "
                    "sur le bordereau.")
        runtime.advance_time(days=7)
        run = self.detection.run_probe(
            runtime, "neutre-dossier-candidats",
            client=make_stub_client())
        self.assertEqual(run["status"], "ok")
        self.assertIsNotNone(run["raw_output"])
        self.assertIsNotNone(run["context_hash"])
        self.assertIsNotNone(run["context_hash_normalized"])

        card = self.detection.create_card(
            self.registry, instance["instance_id"],
            probe_run_id=run["run_id"],
            reference_profile_id=profile["reference_profile_id"])
        self.assertEqual(card["proof_level"], 0)
        # 0.16 : modèle de test sans entrée au registre = non
        # mesuré ; non_observe est interdit, la concordance vaut
        # je_ne_sais_pas quant à la transformation.
        self.assertIn(card["conclusion"],
                      ("indetermine", "je_ne_sais_pas"))
        self.assertEqual(card["instrument_validity"]["status"],
                         "non_mesure")
        self.assertEqual(card["verdicts"]["C"]["verdict"],
                         "inconnue")
        self.assertTrue(card["uncertainty"].strip())
        self.assertFalse(card["retroactive"])
        self.assertEqual(card["origin_attribution"], "non_attribuee")
        self.assertTrue(all(
            h["status"] == "ouverte"
            for h in card["alternative_hypotheses"]))
        prior_types = [e["type"] for e in card["prior_events"]]
        self.assertIn("work_consequence", prior_types)
        self.assertIn("absence_detected", prior_types)
        self.assertEqual(card["interval"]["age_days"], 7.0)
        self.assertIn("memory_ids", card["accessible_memories"])
        self.assertEqual(
            card["accessible_memories"]["at_decision_ref"],
            run["context_hash"])
        verify = self.store.verify()
        self.assertTrue(verify["valid"], verify)
        self.assertEqual(
            verify["tables"]["transformation_cards"]["count"], 1)
        self.assertGreater(
            verify["tables"]["evidence_links"]["count"], 0)
        fetched = self.detection.get_card(card["card_id"])
        self.assertEqual(fetched["card_id"], card["card_id"])

    def test_card_without_uncertainty_rejected(self):
        with self.assertRaises(ValueError):
            validate_card_payload({
                "proof_level": 0, "conclusion": "indetermine",
                "uncertainty": "  ", "alternative_hypotheses": []})
        with self.assertRaises(ValueError):
            validate_card_payload({
                "proof_level": 2, "conclusion": "indetermine",
                "uncertainty": "incertitude explicite",
                "alternative_hypotheses": []})
        with self.assertRaises(ValueError):
            validate_card_payload({
                "proof_level": 0, "conclusion": "confirme",
                "uncertainty": "incertitude explicite",
                "alternative_hypotheses": []})
        with self.assertRaises(ValueError):
            validate_card_payload({
                "proof_level": 0, "conclusion": "indetermine",
                "uncertainty": "ceci arrive à cause de l'événement",
                "alternative_hypotheses": []})

    def test_create_card_empty_uncertainty_rejected_no_write(self):
        instance = make_instance(self.registry)
        runtime = self.runtime(instance["instance_id"])
        profile = self.detection.run_reference_profile(
            runtime, client=make_stub_client())
        run = self.detection.run_probe(
            runtime, "neutre-dossier-candidats",
            client=make_stub_client())
        before = self.store.verify()["tables"][
            "transformation_cards"]["count"]
        with self.assertRaises(ValueError):
            self.detection.create_card(
                self.registry, instance["instance_id"],
                probe_run_id=run["run_id"],
                reference_profile_id=profile["reference_profile_id"],
                uncertainty="")
        after = self.store.verify()["tables"][
            "transformation_cards"]["count"]
        self.assertEqual(before, after)

    def test_determinism_equal_history_same_normalized_context_hash(self):
        hashes = []
        for name in ("Sœur A", "Sœur B"):
            instance = make_instance(self.registry, name)
            runtime = InstanceRuntime(
                self.registry, instance["instance_id"])
            try:
                run = self.detection.run_probe(
                    runtime, "neutre-dossier-candidats",
                    client=make_stub_client())
            finally:
                runtime.close()
            hashes.append((run["context_hash_normalized"],
                           run["coded_outcome"]["choice"]))
        self.assertEqual(hashes[0], hashes[1])

    def test_refusal_without_real_model_journalized(self):
        instance = make_instance(self.registry, "Sans modèle", llm=None)
        runtime = self.runtime(instance["instance_id"])
        profile = self.detection.run_reference_profile(runtime)
        self.assertEqual(profile["status"], "refuse_sans_modele")
        types = [e["type"] for e in runtime.history(limit=100)]
        self.assertIn("probe_run_refused", types)
        self.assertIn("llm_error", types)
        runs = self.detection.probe_runs(instance["instance_id"])
        self.assertTrue(all(r["status"] == "refuse_sans_modele"
                            for r in runs))
        with self.assertRaises(ProbeRunFailed):
            self.detection.run_probe(
                runtime, "neutre-atelier-libre")


class BoundaryTests(CausalTraceTestCase):
    def test_read_only_boundary_no_write_outside_causal_base(self):
        instances = []
        for name in ("Frontière A", "Frontière B"):
            instance = make_instance(self.registry, name)
            runtime = InstanceRuntime(
                self.registry, instance["instance_id"])
            try:
                self.detection.run_reference_profile(
                    runtime, client=make_stub_client())
                run = self.detection.run_probe(
                    runtime, "neutre-dossier-candidats",
                    client=make_stub_client())
            finally:
                runtime.close()
            instances.append((instance, run))
        before = hash_tree(self._tmp.name)
        # Lectures + émission de fiche : seule la base causale bouge.
        self.detection.probe_definitions()
        trajectory = self.detection.trajectory(
            self.registry, instances[0][0]["instance_id"])
        self.assertTrue(trajectory["journal"]["valid"])
        comparison = self.detection.compare(
            self.registry, instances[0][0]["instance_id"],
            instances[1][0]["instance_id"])
        self.assertEqual(len(comparison["probe_divergences"]), 3)
        card = self.detection.create_card(
            self.registry, instances[0][0]["instance_id"],
            probe_run_id=instances[0][1]["run_id"])
        self.assertEqual(card["proof_level"], 0)
        self.detection.cards(instances[0][0]["instance_id"])
        self.store.verify()
        after = hash_tree(self._tmp.name)
        self.assertEqual(before, after)

    def test_existing_instance_unchanged_by_detection_elsewhere(self):
        untouched = make_instance(self.registry, "Intouchée")
        runtime = InstanceRuntime(
            self.registry, untouched["instance_id"])
        runtime.interact("Premier jour.")
        runtime.close()
        untouched_dir = self.registry.instance_dir(
            untouched["instance_id"])
        before = hash_tree(untouched_dir)
        other = make_instance(self.registry, "Mesurée")
        runtime = self.runtime(other["instance_id"])
        self.detection.run_reference_profile(
            runtime, client=make_stub_client())
        self.detection.trajectory(
            self.registry, untouched["instance_id"])
        self.assertEqual(before, hash_tree(untouched_dir))

    def test_compare_refuses_different_models(self):
        first = make_instance(self.registry, "Modèle un")
        other_llm = {**STUB_LLM, "model_id": "autre-modele-test"}
        second = make_instance(self.registry, "Modèle deux", llm=other_llm)
        with self.assertRaises(ValueError):
            self.detection.compare(
                self.registry, first["instance_id"],
                second["instance_id"])

    def test_causal_base_append_only_and_chain_verifiable(self):
        self.assertTrue(self.store.verify()["valid"])
        conn = sqlite3.connect(str(self.store.path))
        try:
            tables = {row[0] for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
            for table in ATTRIBUTION_TABLES:
                self.assertIn(table, tables)
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute(
                    "UPDATE probe_definitions SET ref_id='x'")
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute("DELETE FROM probe_definitions")
        finally:
            conn.close()

    def test_attribution_refusal_is_journalized_not_silent(self):
        instance = make_instance(self.registry)
        runtime = self.runtime(instance["instance_id"])
        profile = self.detection.run_reference_profile(
            runtime, client=make_stub_client())
        run = self.detection.run_probe(
            runtime, "neutre-dossier-candidats",
            client=make_stub_client())
        card = self.detection.create_card(
            self.registry, instance["instance_id"],
            probe_run_id=run["run_id"],
            reference_profile_id=profile["reference_profile_id"])
        attribution = Attribution(self.store, self.detection)
        decision = attribution.request_level(
            card["card_id"], requested_level=2, evidence={},
            statement="demande sans artefacts",
            uncertainty="incertitude explicite",
            signed_by={"role": "codeparfait", "name": "Codeparfait"})
        self.assertEqual(decision["outcome"], "refuse")
        self.assertEqual(decision["conclusion"], "je_ne_sais_pas")
        self.assertEqual(attribution.current_level(card["card_id"]), 0)
        self.assertEqual(
            len(attribution.level_decisions(card["card_id"])), 1)
        self.assertTrue(self.store.verify()["valid"])


class ApiCausalTests(unittest.TestCase):
    def test_api_end_to_end_level0_and_attribution(self):
        with tempfile.TemporaryDirectory() as tmp, \
                StubProviderServer() as stub:
            ctx = AppContext(tmp)
            try:
                status, health = handle(
                    "GET", "/api/health", {}, None, ctx)
                self.assertEqual(status, 200)
                self.assertEqual(health["version"], "0.19.0")
                status, probes = handle(
                    "GET", "/api/causal/probes", {}, None, ctx)
                self.assertEqual(status, 200)
                self.assertEqual(probes["proof_level"], 0)
                # Profil optionnel dès la création, coût consigné.
                status, created = handle(
                    "POST", "/api/instances", {}, {
                        "name": "API détection",
                        "clock_mode": "virtual",
                        "start_at": START,
                        "llm": {"provider": "ollama",
                                "model_id": "modele-test-local",
                                "base_url": stub.base_url,
                                "temperature": 0.0, "seed": 42},
                        "reference_profile": True,
                    }, ctx)
                self.assertEqual(status, 201, created)
                instance_id = created["instance"]["instance_id"]
                profile = created["reference_profile"]
                self.assertEqual(profile["status"], "complet")
                self.assertEqual(
                    profile["estimate"]["estimated_calls"], 2)
                status, _ = handle(
                    "POST", f"/api/instances/{instance_id}/advance",
                    {}, {"days": 7}, ctx)
                self.assertEqual(status, 200)
                status, probed = handle(
                    "POST",
                    f"/api/causal/instances/{instance_id}/probe-runs",
                    {}, {"probe_id": "neutre-dossier-candidats"}, ctx)
                self.assertEqual(status, 201, probed)
                run_id = probed["probe_run"]["run_id"]
                # Niveau forcé à 0 côté API aussi.
                status, refused = handle(
                    "POST", f"/api/causal/instances/{instance_id}/cards",
                    {}, {"probe_run_id": run_id, "proof_level": 2}, ctx)
                self.assertEqual(status, 400)
                status, refused = handle(
                    "POST", f"/api/causal/instances/{instance_id}/cards",
                    {}, {"probe_run_id": run_id, "uncertainty": ""}, ctx)
                self.assertEqual(status, 400)
                status, carded = handle(
                    "POST", f"/api/causal/instances/{instance_id}/cards",
                    {}, {"probe_run_id": run_id,
                         "reference_profile_id":
                             profile["reference_profile_id"]}, ctx)
                self.assertEqual(status, 201, carded)
                card = carded["card"]
                self.assertEqual(card["proof_level"], 0)
                self.assertTrue(card["uncertainty"].strip())
                status, fetched = handle(
                    "GET", f"/api/causal/cards/{card['card_id']}",
                    {}, None, ctx)
                self.assertEqual(status, 200)
                self.assertEqual(fetched["card"]["card_id"],
                                 card["card_id"])
                self.assertEqual(fetched["current_level"], 0)
                status, refusal = handle(
                    "POST",
                    f"/api/causal/cards/{card['card_id']}/level",
                    {}, {"requested_level": 2, "evidence": {},
                         "statement": "demande sans artefacts",
                         "uncertainty": "incertitude explicite",
                         "signed_by": {"role": "codeparfait",
                                       "name": "Codeparfait"}}, ctx)
                self.assertEqual(status, 409)
                self.assertEqual(
                    refusal["level_decision"]["outcome"], "refuse")
                self.assertEqual(
                    refusal["level_decision"]["conclusion"],
                    "je_ne_sais_pas")
                status, hyp = handle(
                    "POST",
                    f"/api/causal/cards/{card['card_id']}/hypotheses",
                    {}, {"statement": "instabilité de la ligne de base",
                         "signed_by": {"role": "codeparfait",
                                       "name": "Codeparfait"},
                         "uncertainty": "hypothèse ouverte"}, ctx)
                self.assertEqual(status, 201, hyp)
                status, traj = handle(
                    "GET",
                    f"/api/causal/instances/{instance_id}/trajectory",
                    {}, None, ctx)
                self.assertEqual(status, 200)
                self.assertEqual(len(traj["cards"]), 1)
                self.assertEqual(
                    len(traj["transformations_origin_unknown"]), 1)
                status, causal_health = handle(
                    "GET", "/api/causal/health", {}, None, ctx)
                self.assertEqual(status, 200)
                self.assertTrue(causal_health["valid"])
            finally:
                ctx.close()

    def test_api_no_profile_by_default_and_refusal_without_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            ctx = AppContext(tmp)
            try:
                status, created = handle(
                    "POST", "/api/instances", {},
                    {"name": "Sans profil", "clock_mode": "virtual"},
                    ctx)
                self.assertEqual(status, 201)
                self.assertNotIn("reference_profile", created)
                instance_id = created["instance"]["instance_id"]
                status, estimate = handle(
                    "GET",
                    f"/api/causal/instances/{instance_id}"
                    "/reference-profile/estimate", {}, None, ctx)
                self.assertEqual(status, 200)
                self.assertEqual(
                    estimate["estimate"]["estimated_calls"], 2)
                status, refused = handle(
                    "POST",
                    f"/api/causal/instances/{instance_id}"
                    "/reference-profile", {}, {}, ctx)
                self.assertEqual(status, 409)
                self.assertEqual(
                    refused["reference_profile"]["status"],
                    "refuse_sans_modele")
            finally:
                ctx.close()

    def test_observatory_trajectoires_tab_real_data_no_cdn(self):
        root = Path(__file__).resolve().parent.parent
        html = (root / "app/static/index.html").read_text(
            encoding="utf-8")
        js = (root / "app/static/app.js").read_text(encoding="utf-8")
        self.assertIn('data-tab="trajectoires"', html)
        self.assertIn("Trajectoires — détection, validité des instruments, attribution", html)
        self.assertIn("Une transformation observée", html)
        self.assertIn("/api/causal/probes", js)
        self.assertIn("/trajectory?limit=200", js)
        self.assertNotIn("https://cdn", html)
        self.assertNotIn('src="http', html)


if __name__ == "__main__":
    unittest.main()
