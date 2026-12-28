"""Frontières 0.11 des moteurs : fermeture, horloges, correction exacte,
ajustements, lectures UI, canonicalisation. (Chantier A, nouveau fichier.)"""
import json
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from engines.chronos import (Event, Journal, SQLiteJournal, TemporalRuntime,
                            TrajectoryEngine)
from engines.cognition.muse_v06 import (Candidate, CognitionEngine, Decision,
                                        SelfModel,
                                        Store, digest)
from engines.identity.identity_evolution import IdentityEvolutionEngine
from engines.temporal.tdi_001 import TemporalLedger
from engines.temporal.tdi_002 import TemporalDynamicsEngine
from provenance.ledger import ProvenanceLedger
from provenance.schemas import EventSource, EventType, ProvenanceEvent

FIXED = "2026-12-20T08:00:00+00:00"


def make_event(event_id="e1", at=FIXED):
    return Event(event_id, "fact", at, at, "test", {"key": "k"})


class CloseBoundariesTests(unittest.TestCase):
    def test_sqlite_journal_double_close_and_use_after_close(self):
        with tempfile.TemporaryDirectory() as tmp:
            journal = SQLiteJournal(Path(tmp) / "c.sqlite")
            journal.append(make_event())
            self.assertEqual(journal.count(), 1)
            journal.close(); journal.close()  # idempotent
            with self.assertRaises(RuntimeError):
                journal.append(make_event("e2"))
            with self.assertRaises(RuntimeError):
                journal.count()

    def test_memory_journal_close(self):
        journal = Journal()
        journal.append(make_event())
        self.assertEqual(journal.count(), 1)
        journal.close(); journal.close()
        with self.assertRaises(RuntimeError):
            journal.all_events()

    def test_temporal_runtime_close_is_terminal_journal_stays_open(self):
        with tempfile.TemporaryDirectory() as tmp:
            journal = SQLiteJournal(Path(tmp) / "c.sqlite")
            runtime = TemporalRuntime(journal)
            runtime.step(FIXED)
            runtime.step("2026-12-20T09:00:00+00:00")
            self.assertEqual(runtime.count(), 2)
            self.assertEqual(len(runtime.ticks(limit=1)), 1)
            self.assertEqual(runtime.ticks(limit=1)[0]["observed_at"],
                             "2026-12-20T09:00:00+00:00")
            self.assertEqual(runtime.ticks(limit=1, offset=1)[0]["observed_at"],
                             FIXED)
            runtime.close(); runtime.close()
            with self.assertRaises(RuntimeError):
                runtime.step(FIXED)
            journal.append(make_event())  # journal propriété de l'appelant
            journal.close()

    def test_trajectory_profile_verifies_stored_digest(self):
        with tempfile.TemporaryDirectory() as tmp:
            journal = SQLiteJournal(Path(tmp) / "c.sqlite")
            runtime = TemporalRuntime(journal)
            runtime.step(FIXED)
            engine = TrajectoryEngine(journal, runtime)
            profile = engine.profile(FIXED)
            self.assertTrue(profile["digest_verified"])
            self.assertEqual(profile["digest_mismatches"], [])
            journal._db.execute(
                "UPDATE temporal_ticks SET state_digest=?", ("0" * 64,))
            journal._db.commit()
            profile = engine.profile(FIXED)
            self.assertFalse(profile["digest_verified"])
            self.assertEqual(len(profile["digest_mismatches"]), 1)
            engine.close(); engine.close()
            with self.assertRaises(RuntimeError):
                engine.profile(FIXED)
            journal.close()

    def test_identity_double_close_and_use_after_close(self):
        with tempfile.TemporaryDirectory() as tmp:
            engine = IdentityEvolutionEngine(Path(tmp) / "i.sqlite")
            engine.create_instance("id-1", "model")
            engine.close(); engine.close()
            with self.assertRaises(RuntimeError):
                engine.record_event("id-1", "X", {})
            with self.assertRaises(RuntimeError):
                engine.verify_chain("id-1")

    def test_tdi001_double_close_and_use_after_close(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = TemporalLedger(Path(tmp) / "t.sqlite")
            ledger.record_event("ping")
            ledger.close(); ledger.close()
            with self.assertRaises(RuntimeError):
                ledger.record_event("ping")
            with self.assertRaises(RuntimeError):
                ledger.snapshot()

    def test_tdi002_record_after_close(self):
        with tempfile.TemporaryDirectory() as tmp:
            engine = TemporalDynamicsEngine(Path(tmp) / "t.sqlite",
                                            user_id="parfait")
            engine.record_event("ping")
            engine.close(); engine.close()
            with self.assertRaises(RuntimeError):
                engine.record_event("ping")
            with self.assertRaises(RuntimeError):
                engine.snapshot()

    def test_provenance_double_close_and_use_after_close(self):
        ledger = ProvenanceLedger(":memory:")
        ledger.close(); ledger.close()
        with self.assertRaises(RuntimeError):
            ledger.count()

    def test_store_double_close_and_use_after_close(self):
        store = Store(":memory:")
        store.close(); store.close()
        with self.assertRaises(RuntimeError):
            store.add_memory("u", "note", "x")
        with self.assertRaises(RuntimeError):
            store.verify_identity()


class PragmaTests(unittest.TestCase):
    def _pragma(self, conn, name):
        return conn.execute(f"PRAGMA {name}").fetchone()[0]

    def test_pragmas_everywhere(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            journal = SQLiteJournal(tmp / "c.sqlite")
            self.assertEqual(self._pragma(journal._db, "journal_mode"), "wal")
            self.assertEqual(self._pragma(journal._db, "synchronous"), 1)  # NORMAL
            self.assertEqual(self._pragma(journal._db, "foreign_keys"), 1)
            self.assertEqual(self._pragma(journal._db, "busy_timeout"), 10000)
            journal.close()

            store = Store(tmp / "s.sqlite")
            self.assertEqual(self._pragma(store.db, "journal_mode"), "wal")
            self.assertEqual(self._pragma(store.db, "synchronous"), 1)
            self.assertEqual(self._pragma(store.db, "foreign_keys"), 1)
            self.assertEqual(self._pragma(store.db, "busy_timeout"), 10000)
            store.close()

            identity = IdentityEvolutionEngine(tmp / "i.sqlite")
            self.assertEqual(self._pragma(identity.db, "journal_mode"), "wal")
            self.assertEqual(self._pragma(identity.db, "synchronous"), 2)  # FULL
            self.assertEqual(self._pragma(identity.db, "foreign_keys"), 1)
            self.assertEqual(self._pragma(identity.db, "busy_timeout"), 10000)
            identity.close()

            ledger = ProvenanceLedger(tmp / "p.sqlite")
            self.assertEqual(self._pragma(ledger._conn, "journal_mode"), "wal")
            self.assertEqual(self._pragma(ledger._conn, "synchronous"), 2)  # FULL
            self.assertEqual(self._pragma(ledger._conn, "foreign_keys"), 1)
            self.assertEqual(self._pragma(ledger._conn, "busy_timeout"), 10000)
            ledger.close()


class ClockInjectionTests(unittest.TestCase):
    def test_store_clock_drives_memory_decision_correction_tick(self):
        store = Store(":memory:", clock=lambda: FIXED)
        engine = CognitionEngine(store)
        memory = store.add_memory("u", "note", "bonjour",
                                  occurred_at="2026-12-19T10:00:00+02:00")
        self.assertEqual(memory.recorded_at, FIXED)
        self.assertEqual(memory.occurred_at, "2026-12-19T08:00:00+00:00")
        ranking = engine.rank_by_rules("u", "q", [Candidate("a", "A", .8)])
        self.assertEqual(ranking.created_at, FIXED)
        self.assertFalse(ranking.is_ai_decision)
        decision = Decision("d-clock", "u", "q", "a", {"a": .8}, [],
                            ["test"], FIXED, "llm:test:modele-test")
        store.record_decision(decision)
        correction = engine.apply_correction("u", decision.decision_id,
                                             "b", "mieux")
        self.assertEqual(correction.recorded_at, FIXED)
        self.assertEqual(correction.action_id, "b")
        store.record_tick("u", "waiting")
        row = store.db.execute(
            "SELECT occurred_at FROM temporal_events "
            "WHERE event_type='temporal_tick'").fetchone()
        self.assertEqual(row[0], FIXED)
        store.close()

    def test_store_rejects_naive_clock_and_occurred_at(self):
        store = Store(":memory:", clock=lambda: "2026-12-20T08:00:00")
        with self.assertRaises(ValueError):
            store.add_memory("u", "note", "x")
        store.close()
        store = Store(":memory:", clock=lambda: FIXED)
        with self.assertRaises(ValueError):
            store.add_memory("u", "note", "x",
                             occurred_at="2026-12-20T08:00:00")
        store.close()

    def test_identity_clock_aware_normalized_naive_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            paris = timezone(timedelta(hours=1))
            engine = IdentityEvolutionEngine(
                Path(tmp) / "i.sqlite",
                clock=lambda: datetime(2026, 12, 20, 9, 0, tzinfo=paris))
            identity = engine.create_instance("id-1", "model")
            self.assertEqual(identity.created_at, FIXED)
            event = engine.record_event(
                "id-1", "OBS", {}, occurred_at="2026-12-20T10:00:00+02:00")
            self.assertEqual(event.occurred_at, FIXED)
            self.assertEqual(event.recorded_at, FIXED)
            with self.assertRaises(ValueError):
                engine.record_event("id-1", "OBS", {},
                                    occurred_at="2026-12-20T08:00:00")
            engine.close()
            naive = IdentityEvolutionEngine(
                Path(tmp) / "j.sqlite",
                clock=lambda: datetime(2026, 12, 20, 8, 0))
            with self.assertRaises(ValueError):
                naive.create_instance("id-2", "model")
            naive.close()


class CorrectionExactnessTests(unittest.TestCase):
    def test_substring_false_positive_no_bonus(self):
        # F11 : corriger vers "budget" ne doit pas bonifier l'action "b".
        store = Store(":memory:", clock=lambda: FIXED)
        engine = CognitionEngine(store)
        first = Decision("d-budget", "u", "q", "b", {"b": .5}, [],
                         ["test"], FIXED, "llm:test:modele-test")
        store.record_decision(first)
        engine.apply_correction("u", first.decision_id, "budget", "préféré")
        decision = engine.rank_by_rules("u", "q", [Candidate("b", "b", .5),
                                            Candidate("budget", "B", .5)])
        self.assertEqual(decision.top_action, "budget")
        self.assertAlmostEqual(decision.scores["budget"]
                               - decision.scores["b"], 0.25, places=6)
        store.close()

    def test_correction_memory_without_action_id_gives_no_bonus(self):
        store = Store(":memory:", clock=lambda: FIXED)
        engine = CognitionEngine(store)
        store.add_memory("u", "correction", "Prefer action cautious please",
                         importance=5)
        decision = engine.rank_by_rules(
            "u", "q", [Candidate("cautious", "c", .5),
                       Candidate("other", "o", .5)])
        self.assertEqual(decision.scores["cautious"],
                         decision.scores["other"])
        store.close()

    def test_action_id_migration_on_legacy_database(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "legacy.sqlite"
            conn = sqlite3.connect(path)
            conn.executescript("""
            CREATE TABLE memories(memory_id TEXT PRIMARY KEY, user_id TEXT NOT NULL,
              kind TEXT NOT NULL, content TEXT NOT NULL, importance INTEGER NOT NULL,
              provenance TEXT NOT NULL, occurred_at TEXT NOT NULL,
              recorded_at TEXT NOT NULL, supersedes TEXT);
            INSERT INTO memories VALUES('m1','u','note','ancien',3,
              'user_explicit','2026-01-01T00:00:00+00:00',
              '2026-01-01T00:00:00+00:00',NULL);
            """)
            conn.commit(); conn.close()
            store = Store(path, clock=lambda: FIXED)
            columns = {r[1] for r in store.db.execute("PRAGMA table_info(memories)")}
            self.assertIn("action_id", columns)
            self.assertEqual(store.list_memories("u")[0]["content"], "ancien")
            self.assertTrue(store.verify_identity())
            store.close()


class RuleRankingBoundariesTests(unittest.TestCase):
    def test_score_adjustments_and_policy_version_traced(self):
        store = Store(":memory:", clock=lambda: FIXED)
        engine = CognitionEngine(store)
        decision = engine.rank_by_rules(
            "u", "q", [Candidate("a", "A", .9), Candidate("b", "B", .5)],
            score_adjustments={"b": 0.5},
            policy_version="temporal-modulation-0.9.0")
        self.assertEqual(decision.top_action, "b")
        self.assertEqual(decision.policy_version, "temporal-modulation-0.9.0")
        self.assertTrue(any("score_adjustment=+0.5000" in r
                            for r in decision.rationale))
        with self.assertRaises(ValueError):
            engine.rank_by_rules("u", "q", [Candidate("a", "A", .9)],
                          score_adjustments={"a": float("nan")})
        store.close()

    def test_tie_keeps_input_order_not_lexicographic(self):
        store = Store(":memory:", clock=lambda: FIXED)
        engine = CognitionEngine(store)
        decision = engine.rank_by_rules("u", "q", [Candidate("zebra", "Z", .5),
                                            Candidate("alpha", "A", .5)])
        self.assertEqual(decision.top_action, "zebra")
        store.close()


class ReadingsTests(unittest.TestCase):
    def test_list_and_counts(self):
        store = Store(":memory:", clock=lambda: FIXED)
        engine = CognitionEngine(store)
        store.add_memory("u", "note", "un")
        store.add_memory("u", "note", "deux")
        decision = Decision("d-read", "u", "q", "a", {"a": .8}, [],
                            ["test"], FIXED, "llm:test:modele-test")
        store.record_decision(decision)
        engine.apply_correction("u", decision.decision_id, "b", "mieux")
        self.assertEqual(len(store.list_memories("u", limit=2)), 2)
        self.assertEqual(len(store.list_memories("u", limit=2, offset=2)), 1)
        decisions = store.list_decisions("u")
        self.assertEqual(decisions[0]["selected_action"], "a")
        self.assertIsInstance(decisions[0]["evidence_ids"], list)
        corrections = store.list_corrections("u")
        self.assertEqual(corrections[0]["corrected_action"], "b")
        counts = store.counts("u")
        self.assertEqual(counts["memories"], 3)
        self.assertEqual(counts["decisions"], 1)
        self.assertEqual(counts["corrections"], 1)
        json.dumps({"m": store.list_memories("u"), "d": decisions,
                    "c": corrections, "counts": counts})
        store.close()

    def test_self_model_report_json_serializable(self):
        model = SelfModel(["cap"], ["lim"])
        model.record_outcome(True, "accuracy", .9)
        report = model.report()
        self.assertIsInstance(report["capabilities"], list)
        self.assertIsInstance(report["limitations"], list)
        json.dumps(report)


class CanonicalDigestTests(unittest.TestCase):
    def test_digest_strict_rejections(self):
        self.assertEqual(digest({"b": 1, "a": [1, 2]}),
                         digest({"a": [1, 2], "b": 1}))
        with self.assertRaises(TypeError):
            digest({"x": {1, 2}})
        with self.assertRaises(TypeError):
            digest({1: "clé non-chaîne"})
        with self.assertRaises(ValueError):
            digest({"x": float("inf")})
        with self.assertRaises(TypeError):
            digest(object())

    def test_provenance_same_instant_same_hash(self):
        paris = ProvenanceEvent("e1", EventType.ORIGIN,
                                "2026-12-20T09:00:00+01:00",
                                "2026-12-20T09:05:00+01:00",
                                "parfait", EventSource.DECLARED, {"k": 1})
        utc = ProvenanceEvent("e1", EventType.ORIGIN, FIXED,
                              "2026-12-20T08:05:00+00:00",
                              "parfait", EventSource.DECLARED, {"k": 1})
        self.assertEqual(paris.occurred_at, FIXED)
        self.assertEqual(paris.compute_hash(), utc.compute_hash())


if __name__ == "__main__":
    unittest.main()
