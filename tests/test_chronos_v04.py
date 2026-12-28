import tempfile
import unittest
from pathlib import Path

from engines.chronos.chronos import Event, SQLiteJournal
from engines.chronos.chronos_v03 import TemporalRuntime
from engines.chronos.chronos_v04 import TrajectoryEngine, VERSION


def event(i, kind, at, data):
    return Event(i, kind, at, at, "test", data, "observed")


class TrajectoryTests(unittest.TestCase):
    def test_version(self):
        self.assertEqual(VERSION, "0.4")

    def test_empty_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            with SQLiteJournal(Path(tmp) / "db.sqlite") as journal:
                profile = TrajectoryEngine(journal).profile("2026-12-17T10:00:00Z")
                self.assertEqual(profile["sample_size"], 0)
                self.assertEqual(profile["historical_priority_bonus"], 0)

    def test_profile_counts_and_transitions(self):
        with tempfile.TemporaryDirectory() as tmp:
            with SQLiteJournal(Path(tmp) / "db.sqlite") as journal:
                journal.append(event("c", "commitment", "2026-12-17T08:00:00Z", {
                    "key": "deadline", "due": "2026-12-17T08:30:00Z"}))
                runtime = TemporalRuntime(journal)
                runtime.step("2026-12-17T08:00:00Z")  # urgent
                runtime.step("2026-12-17T09:00:00Z")  # overdue
                profile = TrajectoryEngine(journal, runtime).profile("2026-12-17T09:01:00Z")
                self.assertEqual(profile["sample_size"], 2)
                self.assertEqual(profile["phase_counts"]["urgent"], 1)
                self.assertEqual(profile["phase_counts"]["attention_required"], 1)
                self.assertIn("urgent->attention_required", profile["transitions"])

    def test_repeated_high_attention_changes_history_aware_priority(self):
        with tempfile.TemporaryDirectory() as tmp:
            with SQLiteJournal(Path(tmp) / "db.sqlite") as journal:
                journal.append(event("c", "commitment", "2026-12-17T08:00:00Z", {
                    "key": "deadline", "due": "2026-12-17T08:30:00Z"}))
                runtime = TemporalRuntime(journal)
                for hour in (9, 10, 11, 12):
                    runtime.step(f"2026-12-17T{hour:02d}:00:00Z")
                engine = TrajectoryEngine(journal, runtime)
                same_present = {"temporal": {"attention_level": 0}, "facts": ["same"]}
                result = engine.compare_decision_contexts(same_present, "2026-12-17T12:01:00Z")
                self.assertTrue(result["same_present_input"])
                self.assertTrue(result["priority_changed"])
                self.assertEqual(result["baseline"]["priority"], 0)
                self.assertEqual(result["history_aware"]["priority"], 2)

    def test_short_history_does_not_create_bonus(self):
        with tempfile.TemporaryDirectory() as tmp:
            with SQLiteJournal(Path(tmp) / "db.sqlite") as journal:
                journal.append(event("c", "commitment", "2026-12-17T08:00:00Z", {
                    "key": "deadline", "due": "2026-12-17T08:30:00Z"}))
                runtime = TemporalRuntime(journal)
                runtime.step("2026-12-17T09:00:00Z")
                result = TrajectoryEngine(journal, runtime).compare_decision_contexts(
                    {"temporal": {"attention_level": 0}}, "2026-12-17T09:01:00Z")
                self.assertEqual(result["history_aware"]["priority"], 0)

    def test_profile_snapshot_persists(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "db.sqlite"
            with SQLiteJournal(db) as journal:
                runtime = TemporalRuntime(journal)
                runtime.step("2026-12-17T10:00:00Z")
                engine = TrajectoryEngine(journal, runtime)
                engine.snapshot("2026-12-17T10:01:00Z")
                self.assertEqual(len(engine.profile_history()), 1)
            with SQLiteJournal(db) as journal:
                self.assertEqual(journal._db.execute("SELECT COUNT(*) FROM trajectory_profiles").fetchone()[0], 1)

    def test_simulated_cycles_not_misclassified_as_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            with SQLiteJournal(Path(tmp) / "db.sqlite") as journal:
                runtime = TemporalRuntime(journal)
                first = runtime.step("2026-12-17T10:00:00Z")
                second = runtime.step("2026-12-17T10:00:05Z")
                self.assertFalse(first["recovered_after_restart"])
                self.assertFalse(second["recovered_after_restart"])
            with SQLiteJournal(Path(tmp) / "db.sqlite") as journal:
                restarted = TemporalRuntime(journal).step("2026-12-17T10:00:12Z")
                self.assertTrue(restarted["recovered_after_restart"])

    def test_identical_present_fingerprint(self):
        with tempfile.TemporaryDirectory() as tmp:
            with SQLiteJournal(Path(tmp) / "db.sqlite") as journal:
                runtime = TemporalRuntime(journal)
                runtime.step("2026-12-17T10:00:00Z")
                result = TrajectoryEngine(journal, runtime).compare_decision_contexts(
                    {"temporal": {"attention_level": 1}}, "2026-12-17T10:00:01Z")
                self.assertEqual(result["baseline"]["input_digest"], result["history_aware"]["input_digest"])

    def test_invalid_priority_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            with SQLiteJournal(Path(tmp) / "db.sqlite") as journal:
                engine = TrajectoryEngine(journal)
                with self.assertRaises(ValueError):
                    engine.compare_decision_contexts({"temporal": {"attention_level": 5}})


if __name__ == "__main__":
    unittest.main(verbosity=2)
