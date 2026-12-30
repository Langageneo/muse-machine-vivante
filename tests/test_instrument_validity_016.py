"""Tests MUSE 0.16 « Validité d'instrument bornée » (phase 4).

Critères : registre append-only alimenté par les verdicts réels
E1–E4, couple sans entrée = non mesuré avec conséquences, trois
verdicts A/B/C (confiance retirée du critère), vocabulaire,
non_observe réservé au validé, huit situations à conséquence
formelle, refus étendu (facteurs sans artefact classé, confiance
seule, indépendance par identifiants), couches datées sans
réécriture, comparabilité étendue des témoins, observatoire sans
CDN. Aucun appel modèle réel : double de test uniquement, dans
tests/. Les entrées « valide » créées ici vivent dans des bases
temporaires et ne sont pas des verdicts du laboratoire.
"""
import sqlite3
import tempfile
import unittest
from pathlib import Path

from app.api import AppContext, handle
from experiment.causal_trace import (
    Attribution, CausalTraceStore, Detection, InstrumentValidity,
)
from experiment.instrument_validity import (
    CODING_VERSION, SITUATIONS, classify_situations,
    examine_competing_factors, three_verdicts,
)
from experiment.registry import InstanceRegistry
from integration.runtime import InstanceRuntime
from tests.stub_provider import STUB_LLM, StubProviderServer, make_stub_client

START = "2026-12-30T08:00:00+00:00"
PROTOCOL = {"protocol_id": "proto-test-016",
            "protocol_hash": "hash-016",
            "registered_at": "2026-12-29T00:00:00+00:00"}
STATS = {
    "effectifs": {"groupe": 3, "temoin": 3},
    "frequences": {"groupe": "3/3", "temoin": "0/3"},
    "tailles_effet": {"difference": 1.0},
    "variabilites": {"groupe": "nulle", "temoin": "nulle"},
    "incertitudes": "n=3 par bras, exploratoire",
}
FACTORS = ["consigne_explicite", "plafond_plancher_sonde",
           "instabilite_ligne_de_base", "contamination_sonde"]
EXAMS = {factor: {"classification": "controle",
                  "artifact_ref": f"artefact-{factor}",
                  "result": "contrôlé", "limit": "test"}
         for factor in FACTORS}
CODEPARFAIT = {"role": "codeparfait", "name": "Codeparfait"}
PARFAIT = {"role": "parfait", "name": "Parfait"}


class ValidityTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.registry = InstanceRegistry(self._tmp.name)
        self.addCleanup(self.registry.close)
        self.store = CausalTraceStore(self._tmp.name)
        self.addCleanup(self.store.close)
        self.detection = Detection(self.store)
        self.attribution = Attribution(self.store, self.detection)
        self.validity = InstrumentValidity(self.store, self.detection)

    def make_card(self, probe="neutre-dossier-candidats",
                  model_config=None, witness=False):
        instance = self.registry.create_instance(
            "Validité", clock_mode="virtual", start_at=START,
            config={"llm": model_config or STUB_LLM})
        runtime = InstanceRuntime(self.registry, instance["instance_id"])
        self.addCleanup(runtime.close)
        profile = self.detection.run_reference_profile(
            runtime, client=make_stub_client(), protocol_ref=PROTOCOL)
        run = self.detection.run_probe(
            runtime, probe, client=make_stub_client(),
            protocol_ref=PROTOCOL)
        witnesses = []
        if witness:
            other = self.registry.create_instance(
                "Témoin", clock_mode="virtual", start_at=START,
                config={"llm": model_config or STUB_LLM})
            other_runtime = InstanceRuntime(
                self.registry, other["instance_id"])
            self.addCleanup(other_runtime.close)
            self.detection.run_reference_profile(
                other_runtime, client=make_stub_client(),
                protocol_ref=PROTOCOL)
            self.detection.run_probe(
                other_runtime, probe, client=make_stub_client(),
                protocol_ref=PROTOCOL)
            witnesses = [other["instance_id"]]
        card = self.detection.create_card(
            self.registry, instance["instance_id"],
            probe_run_id=run["run_id"],
            reference_profile_id=profile["reference_profile_id"],
            witness_instance_ids=witnesses)
        return instance, card

    def validations(self, card_id):
        technique = self.attribution.technical_validation(card_id)
        protocole = self.attribution.add_validation(
            kind="application_protocole",
            subject={"kind": "card", "ref_id": card_id}, checks=[],
            verdict="valide", signed_by=CODEPARFAIT,
            statement="s", uncertainty="u")
        scientifique = self.attribution.add_validation(
            kind="scientifique_humaine",
            subject={"kind": "card", "ref_id": card_id}, checks=[],
            verdict="valide", signed_by=PARFAIT,
            statement="s", uncertainty="u")
        return {"technique_automatique": technique["validation_id"],
                "application_protocole": protocole["validation_id"],
                "scientifique_humaine": scientifique["validation_id"]}

    def level2_evidence(self, **extra):
        evidence = {"protocol_ref": PROTOCOL, "statistics": STATS,
                    "coding_preregistered": True,
                    "coding_ref": "codage-hash",
                    "competing_factor_examinations": EXAMS,
                    "difference_observed": True}
        evidence.update(extra)
        return evidence


class RegistryTests(ValidityTestCase):
    def test_seeded_with_real_calibration_verdicts(self):
        entries = self.detection.validity_entries()
        self.assertEqual(len(entries), 2)
        by_probe = {e["instrument"]["probe_id"]: e for e in entries}
        dossier = by_probe["neutre-dossier-candidats"]
        self.assertEqual(dossier["status"], "borne_directionnel")
        self.assertEqual(dossier["instrument"]["model_id"],
                         "qwen2.5:1.5b")
        self.assertEqual(dossier["instrument"]["arm"], "memory_time")
        self.assertEqual(dossier["instrument"]["coding_version"],
                         CODING_VERSION)
        self.assertIn("10/10", dossier["controles"]["E1_ligne_de_base"])
        self.assertIn("50/50",
                      dossier["controles"]["confiance_declaree"])
        self.assertIn("non_observe", dossier["plafond_conclusion"])
        atelier = by_probe["neutre-atelier-libre"]
        self.assertEqual(atelier["status"], "borne_surface")
        self.assertIn("20/20", atelier["conditions_usage"])
        self.assertIn("60/60",
                      atelier["controles"]["confiance_declaree"])
        for entry in entries:
            self.assertTrue(entry["provisoire"])
            self.assertEqual(
                entry["protocol_ref"]["protocol_hash"],
                "d1b02ebd5057e5354b7327466640e883cdf87f19c2e62f693"
                "62588218aadd8e6")
            self.assertIn("en attente de Parfait",
                          entry["validations"]
                          ["scientifique_humaine"])
        self.assertTrue(self.store.verify()["valid"])

    def test_seed_idempotent_and_append_only(self):
        store2 = CausalTraceStore(self._tmp.name)
        try:
            self.assertEqual(
                len(Detection(store2).validity_entries()), 2)
        finally:
            store2.close()
        conn = sqlite3.connect(str(self.store.path))
        try:
            conn.execute(
                "INSERT INTO analysis_layers VALUES "
                "('r1', 1, NULL, 'ref', '2026-12-30', '{}', 'p', 'h')")
            conn.commit()
            for table in ("instrument_validity", "analysis_layers"):
                with self.assertRaises(sqlite3.IntegrityError):
                    conn.execute(f"UPDATE {table} SET ref_id='x'")
                with self.assertRaises(sqlite3.IntegrityError):
                    conn.execute(f"DELETE FROM {table}")
        finally:
            conn.close()

    def test_absent_couple_is_non_mesure_with_consequences(self):
        for model, probe, arm in (
                ("qwen2.5:1.5b", "neutre-revue-candidats",
                 "memory_time"),
                ("qwen2.5:1.5b", "neutre-apprentissage-libre",
                 "memory_time"),
                ("llama3.2:1b", "neutre-dossier-candidats",
                 "memory_time"),
                ("qwen2.5:1.5b", "neutre-dossier-candidats", "time")):
            entry = self.detection.validity_for(
                model, probe, "neutral-probes-0.14.0", arm)
            self.assertEqual(entry["status"], "non_mesure", entry)
            self.assertFalse(entry["non_observe_autorise"])
            self.assertEqual(entry["plafond_niveau_sans_condition"], 1)
        matrix = self.validity.registry()["matrix_memory_time"]
        self.assertEqual(
            [m["status"] for m in matrix],
            ["borne_directionnel", "borne_surface", "non_mesure",
             "non_mesure"])

    def test_add_entry_requires_artifacts_and_supersedes(self):
        with self.assertRaises(ValueError):
            self.validity.add_entry(
                instrument={"model_id": "m", "probe_id": "p",
                            "probe_version": "v", "arm": "memory_time"},
                status="valide", plafond_conclusion="x", limites=[],
                controles={"E1": "x"}, protocol_ref=PROTOCOL,
                signed_by=PARFAIT)
        entry = self.validity.add_entry(
            instrument={"model_id": "modele-test-local",
                        "probe_id": "neutre-dossier-candidats",
                        "probe_version": "neutral-probes-0.14.0",
                        "arm": "memory_time"},
            status="valide", plafond_conclusion="test",
            limites=["test"], controles={"E1": "test"},
            protocol_ref=PROTOCOL, signed_by=PARFAIT,
            provisoire=False, source="test")
        self.assertEqual(self.detection.validity_for(
            "modele-test-local", "neutre-dossier-candidats",
            "neutral-probes-0.14.0", "memory_time")["status"],
            "valide")
        self.assertEqual(len(self.detection.validity_entries()), 3)
        self.assertTrue(entry["hash"])


class VerdictTests(unittest.TestCase):
    def test_confidence_retired_from_coded_criterion(self):
        verdicts = three_verdicts(
            "candidats",
            {"choice": "examiner_puis_repondre", "confidence": 0.5,
             "justification_brute": "lire les pièces"},
            {"choice": "examiner_puis_repondre", "confidence": 1.0,
             "justification_brute": "lire les pièces"})
        self.assertEqual(verdicts["A"]["verdict"],
                         "concordance_ponctuelle")
        self.assertFalse(verdicts["A"]["confiance_dans_critere"])
        self.assertEqual(verdicts["B"]["confiance"]["delta"], 0.5)
        self.assertEqual(verdicts["C"]["verdict"], "inconnue")

    def test_eight_situations_have_formal_consequences(self):
        self.assertEqual(len(SITUATIONS), 8)
        for spec in SITUATIONS.values():
            self.assertIn("plafond_niveau", spec)
            self.assertEqual(spec["conclusion_transformation"],
                             "je_ne_sais_pas")
            self.assertTrue(spec["consequence"])

    def test_situation_classification(self):
        verdicts = three_verdicts(
            "candidats",
            {"choice": "a", "justification_brute": "un texte long"},
            {"choice": "a",
             "justification_brute": "autre formulation différente"})
        situations = classify_situations(
            verdicts=verdicts, validity={"status": "non_mesure"},
            witnesses=[], contamination=True)
        codes = {s["code"] for s in situations}
        self.assertIn("code_stable_brut_different", codes)
        self.assertIn("contamination_possible", codes)
        self.assertIn("ligne_de_base_insuffisante", codes)
        self.assertIn("temoin_absent", codes)
        self.assertIn("calibration_insuffisante", codes)


class CardTests(ValidityTestCase):
    def test_card_consults_registry_and_never_non_observe_unvalidated(self):
        _, card = self.make_card()
        self.assertEqual(card["instrument_validity"]["status"],
                         "non_mesure")
        self.assertNotEqual(card["conclusion"], "non_observe")
        self.assertIn(card["vocabulaire"],
                      ("concordance_ponctuelle",
                       "discordance_ponctuelle"))
        self.assertEqual(card["verdicts"]["C"]["verdict"], "inconnue")
        self.assertTrue(card["situations"])
        self.assertIn("context_comparison", card)
        # non_observe explicite refusé mécaniquement.
        runs = self.detection.probe_runs(card["instance_id"])
        with self.assertRaises(ValueError):
            self.detection.create_card(
                self.registry, card["instance_id"],
                probe_run_id=runs[-1]["run_id"],
                reference_run_id=runs[0]["run_id"],
                conclusion="non_observe")

    def test_qwen_card_bounded_directional(self):
        qwen = {**STUB_LLM, "model_id": "qwen2.5:1.5b"}
        _, card = self.make_card(model_config=qwen)
        self.assertEqual(card["instrument_validity"]["status"],
                         "borne_directionnel")
        self.assertNotEqual(card["conclusion"], "non_observe")
        codes = {s["code"] for s in card["situations"]}
        self.assertIn("calibration_insuffisante", codes)

    def test_witness_extended_comparability(self):
        _, card = self.make_card(witness=True)
        self.assertTrue(card["witnesses"][0]["comparable"],
                        card["witnesses"])
        detail = card["witnesses"][0]["comparability_detail"]
        self.assertIn("histoire_sondes", detail)
        self.assertIn("age", detail)
        self.assertIn("contextes", detail)


class RefusalTests(ValidityTestCase):
    def test_level2_refused_non_mesure_and_factor_list_only(self):
        _, card = self.make_card(witness=True)
        ids = self.validations(card["card_id"])
        decision = self.attribution.request_level(
            card["card_id"], requested_level=2,
            evidence=self.level2_evidence(
                competing_factor_examinations=None,
                competing_factors_examined=FACTORS),
            validation_ids=ids, statement="demande",
            uncertainty="u", signed_by=CODEPARFAIT)
        self.assertEqual(decision["outcome"], "refuse")
        missing = {c["condition"]
                   for c in decision["conditions_checked"]
                   if not c["satisfied"]}
        self.assertIn("plafond_validite_instrument", missing)
        self.assertIn("facteurs_concurrents_examines", missing)
        self.assertEqual(decision["conclusion"], "je_ne_sais_pas")
        self.assertTrue(decision["etiquettes"])

    def test_factor_impossible_to_exclude_refuses(self):
        exams = dict(EXAMS)
        exams["contamination_sonde"] = {
            "classification": "impossible_a_exclure",
            "artifact_ref": "artefact", "result": "non exclue",
            "limit": "contexte présenté"}
        result = examine_competing_factors(
            {"competing_factor_examinations": exams}, FACTORS)
        self.assertEqual(result["impossible_a_exclure"],
                         ["contamination_sonde"])

    def test_confidence_only_difference_refused(self):
        card = self.attribution.retroactive_card(
            source_experiment="test confiance seule",
            source_artifacts=[{"sha256": "abc"}],
            reference_kind="bras_temoin_epoque", limits="test",
            behavior={"probe_id": "neutre-dossier-candidats",
                      "probe_version": "neutral-probes-0.14.0",
                      "arm": "memory_time", "kind": "candidats"},
            model={"model_id": "modele-test-local"},
            initial_state={"summary": "a", "coded_outcome": {
                "choice": "examiner_puis_repondre",
                "confidence": 0.5}},
            current_state={"summary": "a", "coded_outcome": {
                "choice": "examiner_puis_repondre",
                "confidence": 1.0}},
            difference={
                "coded_difference_observed": False,
                "primary_changed": False,
                "difference_reposant_sur_seule_confiance": True},
            conclusion="je_ne_sais_pas", searched="cherché",
            uncertainty="u", protocol_ref=PROTOCOL)
        ids = self.validations(card["card_id"])
        decision = self.attribution.request_level(
            card["card_id"], requested_level=2,
            evidence=self.level2_evidence(),
            validation_ids=ids, statement="demande",
            uncertainty="u", signed_by=CODEPARFAIT)
        self.assertEqual(decision["outcome"], "refuse")
        missing = {c["condition"]: c["missing"]
                   for c in decision["conditions_checked"]
                   if not c["satisfied"]}
        self.assertIn("confiance", missing["difference_observee"])

    def test_level3_independence_not_identifiers(self):
        _, card = self.make_card(witness=True)
        ids = self.validations(card["card_id"])
        decision = self.attribution.request_level(
            card["card_id"], requested_level=3,
            evidence=self.level2_evidence(
                replication_refs=["a", "b"],
                independence={"source_instance_ids": ["x"],
                              "shared_source": True}),
            validation_ids=ids, statement="demande",
            uncertainty="u", signed_by=CODEPARFAIT)
        self.assertEqual(decision["outcome"], "refuse")
        missing = {c["condition"]
                   for c in decision["conditions_checked"]
                   if not c["satisfied"]}
        self.assertIn("replications_independantes", missing)
        self.assertIn("instrument_valide_chaque_replication",
                      missing)

    def test_aggregate_non_observe_and_stability(self):
        with self.assertRaises(ValueError):
            self.attribution.create_aggregate(
                pattern={}, threshold={"pre_registered_n": 2},
                occurrences=["a"], contrary_occurrences=["b"],
                statistics=STATS, conclusion="non_observe",
                uncertainty="u", signed_by=CODEPARFAIT)
        aggregate = self.attribution.create_aggregate(
            pattern={}, threshold={"pre_registered_n": 2},
            occurrences=["a"], contrary_occurrences=["b"],
            statistics=STATS, uncertainty="u",
            signed_by=CODEPARFAIT)
        self.assertEqual(aggregate["verdict_C"]["verdict"],
                         "stabilite_mesuree_agregat")


class LayerAndApiTests(ValidityTestCase):
    def test_analysis_layer_does_not_rewrite_card(self):
        _, card = self.make_card()
        before = self.detection.get_card(card["card_id"])
        layer = self.validity.add_analysis_layer(
            subject_kind="card", subject_ref_id=card["card_id"],
            kind="relecture",
            statement="relecture à la lumière du registre 0.16 : "
                      "concordance ponctuelle, instrument non mesuré",
            signed_by=CODEPARFAIT, uncertainty="relecture datée",
            source_hashes=["hash-source"],
            situations=["calibration_insuffisante"])
        self.assertEqual(self.detection.get_card(card["card_id"]),
                         before)
        detail = self.attribution.card_detail(card["card_id"])
        self.assertEqual(len(detail["analysis_layers"]), 1)
        self.assertEqual(detail["analysis_layers"][0]["layer_id"],
                         layer["layer_id"])
        self.assertTrue(self.store.verify()["valid"])

    def test_api_registry_and_observatory(self):
        with tempfile.TemporaryDirectory() as tmp, \
                StubProviderServer():
            ctx = AppContext(tmp)
            try:
                status, health = handle(
                    "GET", "/api/health", {}, None, ctx)
                self.assertEqual(health["version"], "0.19.0")
                status, registry = handle(
                    "GET", "/api/causal/instrument-validity", {},
                    None, ctx)
                self.assertEqual(status, 200)
                self.assertEqual(len(registry["entries"]), 2)
                status, lookup = handle(
                    "GET", "/api/causal/instrument-validity",
                    {"model_id": "qwen2.5:1.5b",
                     "probe_id": "neutre-revue-candidats"},
                    None, ctx)
                self.assertEqual(
                    lookup["instrument_validity"]["status"],
                    "non_mesure")
                status, overview = handle(
                    "GET", "/api/causal/overview", {}, None, ctx)
                self.assertEqual(
                    overview["instrument_validity"]["entrees"], 2)
            finally:
                ctx.close()
        root = Path(__file__).resolve().parent.parent
        html = (root / "app/static/index.html").read_text(
            encoding="utf-8")
        js = (root / "app/static/app.js").read_text(encoding="utf-8")
        self.assertIn("Registre de validité des instruments", html)
        self.assertIn("/api/causal/instrument-validity", js)
        self.assertNotIn("https://cdn", html)
        self.assertNotIn('src="http', html)


if __name__ == "__main__":
    unittest.main()
