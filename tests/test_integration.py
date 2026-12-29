"""Tests d'intégration MUSE 0.11 : équivalents des 15 tests 0.8 réécrits
pour InstanceRuntime, plus runtime vivant, snapshot/clone, outbox,
reprise après interruption, modulation, seed démo."""
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock as _unittest_doubles

patch = _unittest_doubles.patch

from experiment.registry import InstanceRegistry
from integration.runtime import InstanceRuntime
from provenance.schemas import EventSource, EventType, ProvenanceEvent
from scripts.seed_demo import seed_demo
from tests.stub_provider import STUB_LLM, make_stub_client

START = "2026-12-20T08:00:00+00:00"
CANDIDATES = [
    {"action_id": "reponse_rapide", "description": "réponse immédiate courte",
     "present_relevance": 0.90, "history_relevance": 0.20,
     "risk": 0.10, "feasibility": 0.90, "temporal_fit": 0.15},
    {"action_id": "analyse_approfondie",
     "description": "analyse détaillée documentée",
     "present_relevance": 0.70, "history_relevance": 0.80,
     "risk": 0.10, "feasibility": 0.80, "temporal_fit": 0.90},
]
SAFE_RISKY = [
    {"action_id": "safe", "description": "safe option",
     "present_relevance": 0.8, "risk": 0.1, "feasibility": 1.0},
    {"action_id": "risky", "description": "risky option",
     "present_relevance": 0.9, "risk": 0.8, "feasibility": 1.0},
]


class RuntimeTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.registry = InstanceRegistry(Path(self.tmp.name) / "data")

    def tearDown(self):
        self.registry.close()
        self.tmp.cleanup()

    def make_runtime(self, name="Instance", **kwargs):
        kwargs.setdefault("start_at", START)
        instance = self.registry.create_instance(name, **kwargs)
        return InstanceRuntime(self.registry, instance["instance_id"])

    def make_runtime_with_model(self, name="Instance IA"):
        """Instance avec une vraie config Ollama ; transport de test local."""
        return self.make_runtime(name, config={"llm": dict(STUB_LLM)})


class Equivalent08Tests(RuntimeTestCase):
    """Les 15 tests d'intégration 0.8, réécrits en InstanceRuntime."""

    def test_01_heartbeat_explicite_renouvelle_la_session(self):
        runtime = self.make_runtime()
        try:
            before = runtime.state()["engines"]["tdi002"]["event_count"]
            result = runtime.tick()  # heartbeat TDI-002 + step Chronos
            self.assertIsNone(result["heartbeat_error"])
            after = runtime.state()["engines"]["tdi002"]["event_count"]
            self.assertGreater(after, before)
        finally:
            runtime.close()

    def test_02_echec_heartbeat_ne_bloque_pas_chronos(self):
        runtime = self.make_runtime()
        try:
            with patch.object(runtime.temporal, "heartbeat",
                              side_effect=RuntimeError("injected")):
                result = runtime.tick()
            self.assertIn("injected", result["heartbeat_error"])
            self.assertIsNotNone(result["phase"])  # Chronos a tourné
            self.assertIn("injected",
                          runtime.state()["health"]["heartbeat_error"])
        finally:
            runtime.close()

    def test_03_close_arrete_le_thread_heartbeat_reel(self):
        instance = self.registry.create_instance(
            "Temps réel", clock_mode="real")
        runtime = InstanceRuntime(self.registry, instance["instance_id"])
        thread = runtime._heartbeat_thread
        self.assertIsNotNone(thread)
        self.assertTrue(thread.is_alive())
        runtime.close()
        self.assertFalse(thread.is_alive())

    def test_04_close_attend_l_operation_en_cours(self):
        runtime = self.make_runtime()
        entered, release, finished = (threading.Event(), threading.Event(),
                                      threading.Event())
        original_append = runtime.provenance.append

        def blocking_append(event):
            entered.set()
            release.wait(5)
            return original_append(event)

        runtime.provenance.append = blocking_append
        worker = threading.Thread(
            target=lambda: (runtime.interact("bonjour"), finished.set()))
        worker.start()
        self.assertTrue(entered.wait(2))
        timer = threading.Timer(0.5, release.set)
        timer.start()
        try:
            runtime.close()  # doit attendre la fin de interact()
            self.assertTrue(finished.is_set())
        finally:
            release.set()
            timer.join(2)
            worker.join(2)
        self.assertFalse(worker.is_alive())

    def test_05_provenance_base_separee(self):
        runtime = self.make_runtime()
        try:
            provenance_db = Path(runtime.provenance.db_path)
            cognition_db = runtime.dir / "cognition.sqlite"
            self.assertNotEqual(provenance_db, cognition_db)
            self.assertTrue(provenance_db.is_file())
        finally:
            runtime.close()

    def test_06_evenement_provenance_explicite_enregistre(self):
        runtime = self.make_runtime()
        try:
            before = runtime.provenance.count()
            event = ProvenanceEvent(
                event_id="integration-origin-001",
                event_type=EventType.ORIGIN,
                occurred_at="2026-12-20T08:00:00+00:00",
                recorded_at="2026-12-20T08:00:01+00:00",
                actor="researcher", source=EventSource.DECLARED,
                payload={"project": "MUSE", "scope": "integration-test"})
            stored = runtime.record_provenance_event(event)
            self.assertTrue(stored.verify_hash())
            self.assertEqual(runtime.provenance.count(), before + 1)
            self.assertTrue(runtime.provenance.verify_chain())
        finally:
            runtime.close()

    def test_07_provenance_hors_base_cognition(self):
        runtime = self.make_runtime()
        try:
            runtime.interact("bonjour")  # alimente la provenance
            with sqlite3.connect(runtime.dir / "cognition.sqlite") as conn:
                tables = {r[0] for r in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'")}
            self.assertNotIn("provenance_events", tables)
        finally:
            runtime.close()

    def test_08_echec_initialisation_ferme_les_composants(self):
        instance = self.registry.create_instance("Échec", start_at=START)
        with patch("integration.runtime.Store") as store_cls, \
                patch("integration.runtime.CognitionEngine"), \
                patch("integration.runtime.TemporalDynamicsEngine") as temporal_cls, \
                patch("integration.runtime.ProvenanceLedger",
                      side_effect=RuntimeError("forced failure")):
            with self.assertRaisesRegex(RuntimeError, "forced failure"):
                InstanceRuntime(self.registry, instance["instance_id"])
            store_cls.return_value.close.assert_called()
            temporal_cls.return_value.close.assert_called()

    def test_09_close_idempotent(self):
        runtime = self.make_runtime()
        runtime.close()
        runtime.close()
        self.assertTrue(runtime._closed)
        self.assertEqual(runtime.instance["life_state"], "paused")

    def test_10_close_ferme_la_provenance(self):
        runtime = self.make_runtime()
        ledger = runtime.provenance
        runtime.close()
        with self.assertRaises(RuntimeError):
            ledger.count()

    def test_11_interaction_alimente_temporel_et_memoire(self):
        runtime = self.make_runtime()
        try:
            runtime.interact("bonjour")
            runtime.remember("preference", "réponses concises")
            state = runtime.state()
            self.assertTrue(state["health"]["ok"])
            self.assertLess(
                state["engines"]["tdi002"]["absence_duration_seconds"], 0.1)
            self.assertEqual(
                state["engines"]["tdi002"]["continuity_state"],
                "first_recorded_session")
            self.assertEqual(state["counters"]["memories"], 1)
        finally:
            runtime.close()

    def test_12_isolation_memoire_entre_instances(self):
        first = self.make_runtime("A", user_id="user-A")
        first.remember("preference", "prefers concise explanations")
        first.close()
        second = self.make_runtime("B", user_id="user-B")
        try:
            self.assertEqual(second.memories(), [])
        finally:
            second.close()

    def test_13_decision_enregistree_partout(self):
        runtime = self.make_runtime_with_model()
        try:
            before = runtime.state()["counters"]
            decision = runtime.decide_with_llm(
                "choose", SAFE_RISKY, client=make_stub_client())
            self.assertEqual(decision["selected_action"], "safe")
            after = runtime.state()["counters"]
            for key in ("decisions", "journal_events", "identity_events",
                        "provenance_events", "chronos_events"):
                self.assertGreater(after[key], before[key], key)
            self.assertEqual(runtime.decisions()[0]["decision_id"],
                             decision["decision_id"])
        finally:
            runtime.close()

    def test_14_integrite_identite(self):
        runtime = self.make_runtime()
        try:
            state = runtime.state()
            self.assertTrue(state["health"]["identity_chain"])
            self.assertTrue(state["engines"]["identity"]["chain_valid"])
            self.assertTrue(state["engines"]["cognition"]["core_identity_valid"])
        finally:
            runtime.close()

    def test_15_modulation_active_par_defaut_012(self):
        # 0.12 « Le temps causal » : active par défaut pour les nouvelles
        # instances ; le kill-switch reste explicite et journalisé.
        runtime = self.make_runtime()
        try:
            self.assertTrue(runtime.state()["modulation"]["enabled"])
            runtime.set_modulation(False)
            self.assertFalse(runtime.state()["modulation"]["enabled"])
            decision = runtime.rank_candidates_by_rules("choose", SAFE_RISKY)
            self.assertFalse(decision["is_ai_decision"])
            self.assertFalse(decision["modulation"]["enabled"])
            self.assertFalse(decision["modulation"]["applied"])
            self.assertEqual(decision["modulation"]["adjustments"], {})
        finally:
            runtime.close()


class LivingRuntimeTests(RuntimeTestCase):
    def test_genese_et_forme_state(self):
        runtime = self.make_runtime()
        try:
            state = runtime.state()
            for key in ("instance", "clock", "health", "counters", "engines",
                        "modulation", "self_model", "recent_events"):
                self.assertIn(key, state)
            for engine in ("chronos", "tdi002", "tdi001", "cognition",
                           "identity", "provenance"):
                self.assertIn(engine, state["engines"])
            self.assertTrue(state["health"]["ok"])
            history = runtime.history()
            self.assertEqual(history[0]["type"], "genesis")
            self.assertEqual(history[0]["revision"], 1)
        finally:
            runtime.close()

    def test_avance_temps_absence_reprise_echeance(self):
        runtime = self.make_runtime()
        try:
            runtime.register_deadline(
                "Revue", "2026-12-21T08:00:00+00:00", importance=5)
            result = runtime.advance_time(days=3)
            self.assertTrue(result["absence"])
            self.assertEqual(result["clock"]["now_iso"],
                             "2026-12-23T08:00:00+00:00")
            types = [e["type"] for e in runtime.history(limit=50)]
            self.assertIn("time_advanced", types)
            self.assertIn("absence_detected", types)
            self.assertIn("resumed_after_absence", types)
            deadline = runtime.deadlines()[0]
            self.assertTrue(deadline["overdue"])
            self.assertGreater(deadline["pressure"], 0.9)
            self.assertEqual(runtime.state()["engines"]["chronos"]["phase"],
                             "attention_required")
        finally:
            runtime.close()

    def test_correction_influence_decision_ulterieure(self):
        runtime = self.make_runtime_with_model()
        try:
            client = make_stub_client()
            first = runtime.decide_with_llm(
                "Comment répondre ?", CANDIDATES, arm="present_only",
                client=client)
            self.assertEqual(first["selected_action"], "reponse_rapide")
            runtime.correct(first["decision_id"], "analyse_approfondie",
                            "analyse détaillée préférable")
            second = runtime.decide_with_llm(
                "Comment répondre ?", CANDIDATES, arm="correction",
                client=client)
            self.assertEqual(second["selected_action"], "analyse_approfondie")
            # Le classement par règles reflète aussi la correction, sans
            # jamais être une décision.
            ranking = runtime.rank_candidates_by_rules(
                "Comment répondre ?", CANDIDATES)
            self.assertEqual(ranking["top_action"], "analyse_approfondie")
            self.assertFalse(ranking["is_ai_decision"])
            with self.assertRaises(ValueError):
                runtime.correct("decision-inconnue", "x", "y")
        finally:
            runtime.close()

    def test_modulation_on_off_plafond_et_provenance(self):
        runtime = self.make_runtime()
        try:
            runtime.register_deadline(
                "Urgence", "2026-12-20T20:00:00+00:00", importance=5)
            runtime.advance_time(days=1)  # échéance dépassée, pression max
            candidates = [
                {"action_id": "present", "description": "option présente",
                 "present_relevance": 0.85, "history_relevance": 0.5,
                 "risk": 0.0, "feasibility": 1.0, "temporal_fit": 0.0},
                {"action_id": "temporel", "description": "option temporelle",
                 "present_relevance": 0.80, "history_relevance": 0.5,
                 "risk": 0.0, "feasibility": 1.0, "temporal_fit": 1.0},
            ]
            runtime.set_modulation(False)  # ablation explicite (0.12 : ON par défaut)
            off = runtime.rank_candidates_by_rules("choisir", candidates)
            self.assertEqual(off["top_action"], "present")
            runtime.set_modulation(True, max_bonus=0.15)
            on = runtime.rank_candidates_by_rules("choisir", candidates)
            self.assertTrue(on["modulation"]["applied"])
            self.assertLessEqual(
                max(on["modulation"]["adjustments"].values()), 0.15)
            self.assertEqual(on["top_action"], "temporel")
            self.assertAlmostEqual(
                on["scores"]["temporel"] - on["base_scores"]["temporel"],
                on["modulation"]["adjustments"]["temporel"], places=6)
            runtime.set_modulation(False)  # kill-switch
            again = runtime.rank_candidates_by_rules("choisir", candidates)
            self.assertEqual(again["top_action"], "present")
            types = [e["type"] for e in runtime.history(limit=50)]
            self.assertEqual(types.count("engine_toggled"), 3)
        finally:
            runtime.close()

    def test_pause_resume(self):
        runtime = self.make_runtime()
        try:
            runtime.pause()
            self.assertEqual(runtime.instance["life_state"], "paused")
            with self.assertRaises(RuntimeError):
                runtime.interact("pendant la pause")
            runtime.resume()
            runtime.interact("après reprise")
            types = [e["type"] for e in runtime.history(limit=50)]
            self.assertIn("paused", types)
            self.assertIn("resumed", types)
        finally:
            runtime.close()

    def test_snapshot_clone_meme_etat_journal_prefixe(self):
        runtime = self.make_runtime()
        try:
            runtime.remember("preference", "réponses en français",
                             importance=4)
            runtime.rank_candidates_by_rules("Comment répondre ?", CANDIDATES)
            source_history = runtime.history(limit=100)
            clone = runtime.clone(name="Clone test")
            self.assertNotEqual(clone["instance_id"], runtime.instance_id)
            self.assertEqual(clone["parent_instance_id"], runtime.instance_id)
            clone_runtime = InstanceRuntime(
                self.registry, clone["instance_id"])
            try:
                # Préfixe de journal identique, puis événement clone.
                clone_history = clone_runtime.history(limit=100)
                self.assertEqual(
                    [e["hash"] for e in clone_history[:len(source_history)]],
                    [e["hash"] for e in source_history])
                self.assertEqual(clone_history[len(source_history)]["type"],
                                 "clone")
                # Même classement par règles sur corpus figé (analyse,
                # pas une décision d'instance).
                source_ranking = runtime.rank_candidates_by_rules(
                    "Comment répondre ?", CANDIDATES)
                clone_ranking = clone_runtime.rank_candidates_by_rules(
                    "Comment répondre ?", CANDIDATES)
                self.assertEqual(clone_ranking["top_action"],
                                 source_ranking["top_action"])
                self.assertEqual(clone_ranking["scores"],
                                 source_ranking["scores"])
                # Identité propre + chaîne du parent intacte et tracée.
                state = clone_runtime.state()
                self.assertTrue(state["health"]["identity_chain"])
                inherited = state["engines"]["identity"]["inherited_parent"]
                self.assertEqual(inherited["instance_id"], runtime.instance_id)
                self.assertTrue(inherited["chain_valid"])
                self.assertGreater(inherited["events"], 0)
            finally:
                clone_runtime.close()
        finally:
            runtime.close()

    def test_restore_snapshot_verifie_et_isole(self):
        runtime = self.make_runtime()
        try:
            runtime.remember("goal", "objectif initial", importance=5)
            manifest = runtime.snapshot(label="point-de-reprise")
            self.assertEqual(len(manifest["state_hash"]), 64)
            runtime.remember("goal", "objectif ajouté après snapshot")
            restored = runtime.restore_snapshot(manifest["snapshot_id"])
            restored_runtime = InstanceRuntime(
                self.registry, restored["instance_id"])
            try:
                contents = [m["content"] for m in restored_runtime.memories()]
                self.assertIn("objectif initial", contents)
                self.assertNotIn("objectif ajouté après snapshot", contents)
                types = [e["type"] for e in restored_runtime.history(limit=50)]
                self.assertIn("restored_from_snapshot", types)
            finally:
                restored_runtime.close()
            with self.assertRaises(KeyError):
                runtime.restore_snapshot("snapshot-inconnu")
        finally:
            runtime.close()

    def test_reprise_apres_interruption_meme_etat(self):
        runtime = self.make_runtime()
        runtime.remember("preference", "réponses en français", importance=4)
        before = runtime.rank_candidates_by_rules(
            "Comment répondre ?", CANDIDATES)
        runtime.simulate_interruption()
        self.assertEqual(
            self.registry.get_instance(runtime.instance_id)["life_state"],
            "interrupted")
        reopened = InstanceRuntime(self.registry, runtime.instance_id)
        try:
            self.assertEqual(reopened.instance["life_state"], "running")
            types = [e["type"] for e in reopened.history(limit=50)]
            self.assertIn("restored", types)
            after = reopened.rank_candidates_by_rules(
                "Comment répondre ?", CANDIDATES)
            self.assertEqual(after["top_action"], before["top_action"])
            self.assertEqual(after["scores"], before["scores"])
        finally:
            reopened.close()

    def test_crash_outbox_divergence_visible(self):
        runtime = self.make_runtime()
        runtime._crash_after = "engine_write"
        with self.assertRaisesRegex(RuntimeError, "simulated crash"):
            runtime.remember("note", "écriture interrompue")
        runtime.close()  # fermeture après crash, sans pause propre
        reopened = InstanceRuntime(self.registry, runtime.instance_id)
        try:
            health = reopened.state()["health"]
            self.assertEqual(health["divergences"], 1)
            self.assertEqual(health["outbox"]["diverged"], 1)
            self.assertEqual(health["outbox_pending"], 0)
            types = [e["type"] for e in reopened.history(limit=50)]
            self.assertIn("divergence_detected", types)
            self.assertTrue(health["journal_chain"]["valid"])
        finally:
            reopened.close()

    def test_history_pagination_et_trajectoire_bornee(self):
        runtime = self.make_runtime()
        try:
            for i in range(6):
                runtime.tick()
                runtime.advance_time(hours=1)
            page = runtime.history(limit=3, offset=3)
            self.assertEqual(len(page), 3)
            self.assertEqual(page[0]["revision"], 4)
            trajectory = runtime.trajectory(limit=2)
            self.assertLessEqual(len(trajectory["ticks"]), 2)
            self.assertIsNotNone(trajectory["profile"])
            self.assertIn("retention", trajectory)
            exported = runtime.export_state()
            self.assertEqual(exported["instance"]["instance_id"],
                             runtime.instance_id)
            self.assertTrue(exported["history"])
        finally:
            runtime.close()

    def test_seed_demo_idempotent_sans_decision_simulee(self):
        data_dir = Path(self.tmp.name) / "demo-data"
        first_id = seed_demo(data_dir)
        second_id = seed_demo(data_dir)
        self.assertEqual(first_id, second_id)
        registry = InstanceRegistry(data_dir)
        try:
            demos = [i for i in registry.list_instances() if i["demo"]]
            self.assertEqual(len(demos), 1)
            self.assertIn("DÉMO", demos[0]["name"])
            runtime = InstanceRuntime(registry, first_id)
            try:
                # Aucune décision d'IA : en attente d'une vraie IA.
                self.assertEqual(runtime.decisions(limit=10), [])
                state = runtime.state()
                self.assertTrue(state["health"]["ok"])
                self.assertFalse(state["llm"]["configured"])
                self.assertEqual(state["llm"]["state"],
                                 "aucun_modele_introduit")
                self.assertIn("vraie IA", demos[0]["name"])
                self.assertGreaterEqual(state["counters"]["memories"], 4)
                types = [e["type"] for e in runtime.history(limit=100)]
                self.assertIn("absence_detected", types)
                self.assertIn("snapshot_created", types)
            finally:
                runtime.close()
        finally:
            registry.close()


if __name__ == "__main__":
    unittest.main()
