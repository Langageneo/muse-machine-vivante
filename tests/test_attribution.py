"""Tests MUSE 0.15 « Attribution encadrée ».

Hypothèses signées, niveaux 1-3 mécanisés avec refus journalisé,
trois validations distinctes, agrégats niveau 1, rétro-analyse
étiquetée, « je ne sais pas » de première classe, clone isolé.
Critères : décision d'architecture 0.14/0.15 §9.3 et §10.2.
Le double de test vit dans tests/ uniquement.
"""
import hashlib
import sqlite3
import tempfile
import unittest
from pathlib import Path

from app.api import AppContext, handle
from experiment.causal_trace import (
    Attribution, CausalTraceStore, Detection, InstrumentValidity,
    validate_card_payload, verify_journal_readonly,
)
from experiment.registry import InstanceRegistry
from integration.runtime import InstanceRuntime
from tests.stub_provider import STUB_LLM, StubProviderServer, make_stub_client

START = "2026-12-30T08:00:00+00:00"
PROTOCOL = {"protocol_id": "proto-test-1", "protocol_hash": "hash-abc",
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
# 0.16 : artefact d'examen classé par facteur, la liste de noms
# attestée ne suffit plus.
FACTOR_EXAMS = {
    factor: {"classification": "controle",
             "artifact_ref": f"artefact-test-{factor}",
             "result": "contrôlé dans le dispositif de test",
             "limit": "double de test, aucune portée réelle"}
    for factor in FACTORS}
CODEPARFAIT = {"role": "codeparfait", "name": "Codeparfait"}
PARFAIT = {"role": "parfait", "name": "Parfait"}


class AttributionTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.registry = InstanceRegistry(self._tmp.name)
        self.addCleanup(self.registry.close)
        self.store = CausalTraceStore(self._tmp.name)
        self.addCleanup(self.store.close)
        self.detection = Detection(self.store)
        self.attribution = Attribution(self.store, self.detection)

    def make_card(self, name="Attribution", witness=False):
        instance = self.registry.create_instance(
            name, clock_mode="virtual", start_at=START,
            config={"llm": STUB_LLM})
        runtime = InstanceRuntime(self.registry, instance["instance_id"])
        self.addCleanup(runtime.close)
        profile = self.detection.run_reference_profile(
            runtime, client=make_stub_client(), protocol_ref=PROTOCOL,
            activated_by="test")
        run = self.detection.run_probe(
            runtime, "neutre-dossier-candidats",
            client=make_stub_client(), protocol_ref=PROTOCOL)
        witnesses = []
        if witness:
            other = self.registry.create_instance(
                name + " témoin", clock_mode="virtual", start_at=START,
                config={"llm": STUB_LLM})
            other_runtime = InstanceRuntime(
                self.registry, other["instance_id"])
            self.addCleanup(other_runtime.close)
            # Comparabilité étendue 0.16 : même histoire de sondes
            # et même structure de contexte que l'instance fichée.
            self.detection.run_reference_profile(
                other_runtime, client=make_stub_client(),
                protocol_ref=PROTOCOL, activated_by="test")
            self.detection.run_probe(
                other_runtime, "neutre-dossier-candidats",
                client=make_stub_client(), protocol_ref=PROTOCOL)
            witnesses = [other["instance_id"]]
        card = self.detection.create_card(
            self.registry, instance["instance_id"],
            probe_run_id=run["run_id"],
            reference_profile_id=profile["reference_profile_id"],
            witness_instance_ids=witnesses)
        return instance, card

    def three_validations(self, card_id):
        technique = self.attribution.technical_validation(card_id)
        protocole = self.attribution.add_validation(
            kind="application_protocole",
            subject={"kind": "card", "ref_id": card_id},
            checks=[{"name": "protocole_suivi", "result": "ok",
                     "detail": "écarts nommés : aucun"}],
            verdict="valide", signed_by=CODEPARFAIT,
            statement="protocole préenregistré appliqué",
            uncertainty="application, pas vérité de l'interprétation")
        scientifique = self.attribution.add_validation(
            kind="scientifique_humaine",
            subject={"kind": "card", "ref_id": card_id},
            checks=[{"name": "hypotheses_rivales", "result": "ok",
                     "detail": "examinées"}],
            verdict="valide", signed_by=PARFAIT,
            statement="interprétation défendable au niveau demandé",
            uncertainty="jugement humain, révisable")
        return {"technique_automatique": technique["validation_id"],
                "application_protocole": protocole["validation_id"],
                "scientifique_humaine": scientifique["validation_id"]}


class HypothesisAndValidationTests(AttributionTestCase):
    def test_signed_hypothesis_status_history_append_only(self):
        _, card = self.make_card()
        first = self.attribution.add_hypothesis(
            card["card_id"], statement="instabilité de la ligne de base",
            signed_by=CODEPARFAIT, uncertainty="ouverte")
        second = self.attribution.add_hypothesis(
            card["card_id"], statement="instabilité de la ligne de base",
            status="ecartee",
            basis={"kind": "test", "refs": ["hash-test"]},
            signed_by=PARFAIT, uncertainty="écartée par ce test seul",
            hypothesis_id=first["hypothesis_id"],
            supersedes_row_id=first["row_id"])
        history = self.attribution.hypotheses(card["card_id"])
        self.assertEqual(len(history), 2)
        current = self.attribution.hypotheses_current(card["card_id"])
        self.assertEqual(current[0]["status"], "ecartee")
        self.assertEqual(second["signed_by"]["role"], "parfait")
        with self.assertRaises(ValueError):
            self.attribution.add_hypothesis(
                card["card_id"], statement="x",
                signed_by={"role": "machine", "name": "m"},
                uncertainty="u")

    def test_three_validations_distinct_roles(self):
        _, card = self.make_card()
        with self.assertRaises(ValueError):
            self.attribution.add_validation(
                kind="scientifique_humaine",
                subject={"kind": "card", "ref_id": card["card_id"]},
                checks=[], verdict="valide",
                signed_by={"role": "machine", "name": "m"},
                statement="s", uncertainty="u")
        with self.assertRaises(ValueError):
            self.attribution.add_validation(
                kind="technique_automatique",
                subject={"kind": "card", "ref_id": card["card_id"]},
                checks=[], verdict="valide", signed_by=PARFAIT,
                statement="s", uncertainty="u")
        ids = self.three_validations(card["card_id"])
        self.assertEqual(len(set(ids.values())), 3)


class LevelTests(AttributionTestCase):
    def test_level2_refused_without_witness_and_signatures(self):
        _, card = self.make_card()
        decision = self.attribution.request_level(
            card["card_id"], requested_level=2,
            evidence={"protocol_ref": PROTOCOL, "statistics": STATS,
                      "coding_preregistered": True,
                      "competing_factors_examined": FACTORS},
            statement="demande", uncertainty="u",
            signed_by=CODEPARFAIT)
        self.assertEqual(decision["outcome"], "refuse")
        missing = [c["condition"] for c in decision["conditions_checked"]
                   if not c["satisfied"]]
        self.assertIn("temoin_comparable", missing)
        self.assertIn("validation_scientifique_humaine", missing)
        self.assertEqual(self.attribution.current_level(card["card_id"]), 0)

    def test_level2_granted_with_comparable_witness_and_signatures(self):
        _, card = self.make_card(witness=True)
        self.assertTrue(card["witnesses"][0]["comparable"],
                        card["witnesses"])
        # 0.16 : sans instrument validé au registre, le niveau 2
        # est refusé ; l'entrée validée ci-dessous est un artefact
        # de test dans une base temporaire, pas un verdict réel.
        InstrumentValidity(self.store, self.detection).add_entry(
            instrument={"model_id": "modele-test-local",
                        "probe_id": "neutre-dossier-candidats",
                        "probe_version": "neutral-probes-0.14.0",
                        "arm": "memory_time"},
            status="valide",
            plafond_conclusion="portée de test uniquement",
            limites=["double de test, aucune portée réelle"],
            controles={"E1": "test", "E2": "test", "E3": "test"},
            protocol_ref=PROTOCOL, signed_by=PARFAIT,
            provisoire=False, source="test unitaire")
        ids = self.three_validations(card["card_id"])
        decision = self.attribution.request_level(
            card["card_id"], requested_level=2,
            evidence={"protocol_ref": PROTOCOL, "statistics": STATS,
                      "coding_preregistered": True,
                      "coding_ref": "codage-hash",
                      "competing_factor_examinations": FACTOR_EXAMS,
                      # Différence groupe/témoin déclarée mesurée
                      # dans ce test de mécanique (double déterministe).
                      "difference_observed": True},
            validation_ids=ids,
            statement="effet expérimental mesuré contre témoin comparable",
            uncertainty="n=3, un modèle, une sonde",
            signed_by=CODEPARFAIT)
        self.assertEqual(decision["outcome"], "accorde", decision)
        self.assertEqual(self.attribution.current_level(card["card_id"]), 2)
        # Baisse tracée, historique lisible.
        lowered = self.attribution.lower_level(
            card["card_id"], to_level=0, reason="donnée contraire reçue",
            signed_by=PARFAIT, uncertainty="révision")
        self.assertEqual(lowered["outcome"], "abaisse")
        self.assertEqual(self.attribution.current_level(card["card_id"]), 0)
        self.assertEqual(
            len(self.attribution.level_decisions(card["card_id"])), 2)

    def test_witness_not_comparable_different_config(self):
        _, card = self.make_card()
        other_llm = {**STUB_LLM, "temperature": 0.7}
        other = self.registry.create_instance(
            "Autre config", clock_mode="virtual", start_at=START,
            config={"llm": other_llm})
        runtime = InstanceRuntime(self.registry, other["instance_id"])
        self.addCleanup(runtime.close)
        self.detection.run_probe(
            runtime, "neutre-dossier-candidats",
            client=make_stub_client())
        # Refiche avec ce témoin : comparabilité refusée et dite.
        runs = self.detection.probe_runs(card["instance_id"])
        card2 = self.detection.create_card(
            self.registry, card["instance_id"],
            probe_run_id=runs[-1]["run_id"],
            reference_run_id=runs[0]["run_id"],
            witness_instance_ids=[other["instance_id"]])
        self.assertFalse(card2["witnesses"][0]["comparable"])
        self.assertIn("config_hash différent",
                      card2["witnesses"][0]["comparability_reasons"])

    def test_level1_aggregate_threshold_and_contrary_required(self):
        _, card = self.make_card()
        with self.assertRaises(ValueError):
            self.attribution.create_aggregate(
                pattern={}, threshold={"pre_registered_n": 3},
                occurrences=[card["card_id"]],
                contrary_occurrences=None, statistics=STATS,
                uncertainty="u", signed_by=CODEPARFAIT)
        aggregate = self.attribution.create_aggregate(
            pattern={"event_type": "work_consequence",
                     "probe_id": "neutre-dossier-candidats"},
            threshold={"pre_registered_n": 3,
                       "protocol_ref": PROTOCOL,
                       "registered_at": PROTOCOL["registered_at"]},
            occurrences=[card["card_id"]],
            contrary_occurrences=[], statistics=STATS,
            uncertainty="une seule occurrence, seuil non atteint",
            signed_by=CODEPARFAIT)
        technique = self.attribution.technical_validation(card["card_id"])
        protocole = self.attribution.add_validation(
            kind="application_protocole",
            subject={"kind": "card", "ref_id": card["card_id"]},
            checks=[], verdict="valide", signed_by=CODEPARFAIT,
            statement="s", uncertainty="u")
        decision = self.attribution.request_level(
            card["card_id"], requested_level=1,
            evidence={"protocol_ref": PROTOCOL, "statistics": STATS,
                      "aggregate_id": aggregate["aggregate_id"]},
            validation_ids={
                "technique_automatique": technique["validation_id"],
                "application_protocole": protocole["validation_id"]},
            statement="association exploratoire demandée",
            uncertainty="seuil non atteint", signed_by=CODEPARFAIT)
        self.assertEqual(decision["outcome"], "refuse")
        missing = [c["condition"] for c in decision["conditions_checked"]
                   if not c["satisfied"]]
        self.assertIn("seuil_pre-enregistre_atteint", missing)

    def test_level3_refused_single_experiment_other_model_not_enough(self):
        _, card = self.make_card(witness=True)
        ids = self.three_validations(card["card_id"])
        evidence = {"protocol_ref": PROTOCOL, "statistics": STATS,
                    "coding_preregistered": True,
                    "competing_factors_examined": FACTORS,
                    "replication_refs": [],
                    "generalization": {"other_model": "llama3.2:1b"}}
        decision = self.attribution.request_level(
            card["card_id"], requested_level=3, evidence=evidence,
            validation_ids=ids, statement="demande niveau 3",
            uncertainty="une seule expérience", signed_by=CODEPARFAIT)
        self.assertEqual(decision["outcome"], "refuse")
        missing = [c["condition"] for c in decision["conditions_checked"]
                   if not c["satisfied"]]
        self.assertIn("replications_independantes", missing)


class RetroAndCloneTests(AttributionTestCase):
    def test_retro_card_labeled_and_je_ne_sais_pas(self):
        card = self.attribution.retroactive_card(
            source_experiment="expérience historique test",
            source_artifacts=[{"path": "brut.json", "sha256": "abc"}],
            reference_kind="bras_temoin_epoque",
            limits="pas de profil de référence à la naissance",
            behavior={"probe_id": "sonde-historique"},
            initial_state={"summary": "état témoin d'époque"},
            current_state={"summary": "état groupe d'époque"},
            conclusion="je_ne_sais_pas",
            searched="hypothèses examinées, artefacts relus, cause "
                     "non établie",
            uncertainty="rétro-analyse bornée par l'époque",
            protocol_ref=PROTOCOL)
        self.assertTrue(card["retroactive"])
        self.assertEqual(card["proof_level"], 0)
        with self.assertRaises(ValueError):
            validate_card_payload({**card, "limits": ""})
        overview = self.attribution.overview()
        self.assertEqual(overview["conclusions"]["je_ne_sais_pas"], 1)
        self.assertEqual(overview["retroactive_cards"], 1)

    def test_clone_profile_source_untouched(self):
        instance = self.registry.create_instance(
            "Source", clock_mode="virtual", start_at=START,
            config={"llm": STUB_LLM})
        runtime = InstanceRuntime(self.registry, instance["instance_id"])
        runtime.interact("Premier jour.")
        runtime.close()
        before = verify_journal_readonly(
            self.registry, instance["instance_id"])
        source_dir = self.registry.instance_dir(instance["instance_id"])
        hashes_before = {
            str(p.relative_to(source_dir)): hashlib.sha256(
                p.read_bytes()).hexdigest()
            for p in sorted(source_dir.glob("*.sqlite"))}
        profile = self.detection.run_reference_profile_clone(
            self.registry, instance["instance_id"],
            lambda iid: InstanceRuntime(self.registry, iid),
            client=make_stub_client(), protocol_ref=PROTOCOL,
            activated_by="test")
        self.assertEqual(profile["profile_kind"], "clone_isole")
        self.assertEqual(profile["source_instance_id"],
                         instance["instance_id"])
        self.assertNotEqual(profile["clone_instance_id"],
                            instance["instance_id"])
        self.assertEqual(before, verify_journal_readonly(
            self.registry, instance["instance_id"]))
        hashes_after = {
            str(p.relative_to(source_dir)): hashlib.sha256(
                p.read_bytes()).hexdigest()
            for p in sorted(source_dir.glob("*.sqlite"))}
        self.assertEqual(hashes_before, hashes_after)
        clone = self.registry.get_instance(profile["clone_instance_id"])
        self.assertEqual(clone["parent_instance_id"],
                         instance["instance_id"])
        self.assertEqual(clone["config_hash"],
                         self.registry.get_instance(
                             instance["instance_id"])["config_hash"])

    def test_append_only_all_tables(self):
        self.make_card()
        conn = sqlite3.connect(str(self.store.path))
        try:
            for table in ("alternative_hypotheses", "level_decisions",
                          "validations", "aggregates",
                          "transformation_cards"):
                conn.execute(
                    f"INSERT INTO {table} VALUES "
                    "('r1', 999, NULL, 'ref', '2026-12-30', '{}', "
                    "'p', 'h')")
                conn.commit()
                with self.assertRaises(sqlite3.IntegrityError):
                    conn.execute(f"UPDATE {table} SET ref_id='x'")
                with self.assertRaises(sqlite3.IntegrityError):
                    conn.execute(f"DELETE FROM {table}")
        finally:
            conn.close()
        # Les lignes factices insérées hors store cassent la chaîne :
        # verify() doit le détecter, pas le masquer.
        self.assertFalse(self.store.verify()["valid"])


class ApiAttributionTests(unittest.TestCase):
    def test_api_overview_and_level_refusal_visible(self):
        with tempfile.TemporaryDirectory() as tmp, \
                StubProviderServer() as stub:
            ctx = AppContext(tmp)
            try:
                status, created = handle(
                    "POST", "/api/instances", {}, {
                        "name": "API attribution",
                        "clock_mode": "virtual", "start_at": START,
                        "llm": {"provider": "ollama",
                                "model_id": "modele-test-local",
                                "base_url": stub.base_url,
                                "temperature": 0.0, "seed": 42},
                        "reference_profile": {
                            "protocol_ref": PROTOCOL,
                            "activated_by": "test"},
                    }, ctx)
                self.assertEqual(status, 201, created)
                instance_id = created["instance"]["instance_id"]
                status, probed = handle(
                    "POST",
                    f"/api/causal/instances/{instance_id}/probe-runs",
                    {}, {"probe_id": "neutre-dossier-candidats",
                         "protocol_ref": PROTOCOL}, ctx)
                self.assertEqual(status, 201, probed)
                status, carded = handle(
                    "POST", f"/api/causal/instances/{instance_id}/cards",
                    {}, {"probe_run_id": probed["probe_run"]["run_id"]},
                    ctx)
                self.assertEqual(status, 201, carded)
                card_id = carded["card"]["card_id"]
                status, overview = handle(
                    "GET", "/api/causal/overview", {}, None, ctx)
                self.assertEqual(status, 200)
                self.assertEqual(overview["cards"], 1)
                status, refused = handle(
                    "POST", f"/api/causal/cards/{card_id}/level", {},
                    {"requested_level": 3, "evidence": {},
                     "statement": "demande", "uncertainty": "u",
                     "signed_by": CODEPARFAIT}, ctx)
                self.assertEqual(status, 409)
                self.assertEqual(
                    refused["level_decision"]["conclusion"],
                    "je_ne_sais_pas")
                status, detail = handle(
                    "GET", f"/api/causal/cards/{card_id}", {}, None, ctx)
                self.assertEqual(status, 200)
                self.assertEqual(len(detail["level_decisions"]), 1)
                self.assertEqual(detail["current_level"], 0)
                # Profil clone isolé via API : source sans sonde nouvelle.
                status, before = handle(
                    "GET",
                    f"/api/causal/instances/{instance_id}/probe-runs",
                    {}, None, ctx)
                status, cloned = handle(
                    "POST",
                    f"/api/causal/instances/{instance_id}"
                    "/reference-profile",
                    {}, {"profile_kind": "clone_isole",
                         "protocol_ref": PROTOCOL}, ctx)
                self.assertEqual(status, 201, cloned)
                self.assertEqual(
                    cloned["reference_profile"]["profile_kind"],
                    "clone_isole")
                status, after = handle(
                    "GET",
                    f"/api/causal/instances/{instance_id}/probe-runs",
                    {}, None, ctx)
                self.assertEqual(len(before["probe_runs"]),
                                 len(after["probe_runs"]))
            finally:
                ctx.close()

    def test_observatory_attribution_visible_no_cdn(self):
        root = Path(__file__).resolve().parent.parent
        html = (root / "app/static/index.html").read_text(
            encoding="utf-8")
        js = (root / "app/static/app.js").read_text(encoding="utf-8")
        self.assertIn("Attribution encadrée", html)
        self.assertIn("Je ne sais pas", html)
        self.assertIn("/api/causal/overview", js)
        self.assertNotIn("https://cdn", html)
        self.assertNotIn('src="http', html)


if __name__ == "__main__":
    unittest.main()
