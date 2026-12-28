import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from engines.chronos.chronos import Event, SQLiteJournal
from engines.chronos.chronos_v03 import TemporalRuntime, VERSION


def E(i, kind, at, data=None, rec=None):
    return Event(i, kind, at, rec or at, "test", data or {}, "observed")


class TemporalRuntimeTests(unittest.TestCase):
    def test_version(self):
        self.assertEqual(VERSION, "0.3")

    def test_first_cycle_initializes(self):
        with tempfile.TemporaryDirectory() as d:
            with SQLiteJournal(Path(d) / "chronos.db") as journal:
                runtime = TemporalRuntime(journal)
                result = runtime.step("2026-12-17T10:00:00Z")
                self.assertEqual(result["phase"], "initializing")
                self.assertEqual(result["elapsed_since_previous_cycle_seconds"], 0)
                self.assertFalse(result["recovered_after_restart"])

    def test_cycle_time_and_history_are_persisted(self):
        with tempfile.TemporaryDirectory() as d:
            with SQLiteJournal(Path(d) / "chronos.db") as journal:
                runtime = TemporalRuntime(journal)
                runtime.step("2026-12-17T10:00:00Z")
                second = runtime.step("2026-12-17T10:00:05Z")
                self.assertEqual(second["elapsed_since_previous_cycle_seconds"], 5)
                self.assertEqual(len(runtime.history()), 2)

    def test_restart_recovers_downtime(self):
        with tempfile.TemporaryDirectory() as d:
            db = Path(d) / "chronos.db"
            with SQLiteJournal(db) as journal:
                TemporalRuntime(journal).step("2026-12-17T10:00:00Z")
            with SQLiteJournal(db) as journal:
                runtime = TemporalRuntime(journal)
                recovered = runtime.step("2026-12-17T10:00:12Z")
                self.assertTrue(recovered["recovered_after_restart"])
                self.assertEqual(recovered["elapsed_since_previous_cycle_seconds"], 12)
                self.assertEqual(len(runtime.history()), 2)

    def test_time_changes_internal_state_without_new_event(self):
        with tempfile.TemporaryDirectory() as d:
            with SQLiteJournal(Path(d) / "chronos.db") as journal:
                runtime = TemporalRuntime(journal)
                first = runtime.step("2026-12-17T10:00:00Z")
                second = runtime.step("2026-12-17T10:00:07Z")
                self.assertEqual(second["state"]["temporal"]["silence_seconds"], 7)
                self.assertNotEqual(first["state_digest"], second["state_digest"])
                self.assertTrue(second["state_changed_since_previous_cycle"])

    def test_state_digest_changes_when_new_event_arrives(self):
        with tempfile.TemporaryDirectory() as d:
            with SQLiteJournal(Path(d) / "chronos.db") as journal:
                runtime = TemporalRuntime(journal)
                first = runtime.step("2026-12-17T10:00:00Z")
                journal.append(E("rule-1", "rule", "2026-12-17T10:00:01Z", {"text": "validation requise"}))
                second = runtime.step("2026-12-17T10:00:02Z")
                self.assertNotEqual(first["state_digest"], second["state_digest"])
                self.assertTrue(second["state_changed_since_previous_cycle"])

    def test_urgency_maps_to_internal_phase(self):
        with tempfile.TemporaryDirectory() as d:
            with SQLiteJournal(Path(d) / "chronos.db") as journal:
                journal.append(E("c1", "commitment", "2026-12-17T08:00:00Z", {
                    "key": "livrer", "due": "2026-12-17T12:00:00Z"
                }))
                runtime = TemporalRuntime(journal)
                result = runtime.step("2026-12-17T11:00:00Z")
                self.assertEqual(result["phase"], "urgent")
                self.assertEqual(result["attention_level"], 2)

    def test_overdue_maps_to_attention_required(self):
        with tempfile.TemporaryDirectory() as d:
            with SQLiteJournal(Path(d) / "chronos.db") as journal:
                journal.append(E("c1", "commitment", "2026-12-17T08:00:00Z", {
                    "key": "livrer", "due": "2026-12-17T09:00:00Z"
                }))
                result = TemporalRuntime(journal).step("2026-12-17T10:00:00Z")
                self.assertEqual(result["phase"], "attention_required")
                self.assertEqual(result["attention_level"], 3)

    def test_background_loop_starts_and_stops(self):
        with tempfile.TemporaryDirectory() as d:
            with SQLiteJournal(Path(d) / "chronos.db") as journal:
                runtime = TemporalRuntime(journal)
                runtime.start(interval_seconds=0.02)
                time.sleep(0.08)
                self.assertTrue(runtime.is_running())
                runtime.stop()
                self.assertFalse(runtime.is_running())
                self.assertGreaterEqual(len(runtime.history()), 2)
                self.assertIsNone(runtime.last_error)

    def test_invalid_interval_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            with SQLiteJournal(Path(d) / "chronos.db") as journal:
                with self.assertRaises(ValueError):
                    TemporalRuntime(journal).start(0)

    def test_history_limit_validated(self):
        with tempfile.TemporaryDirectory() as d:
            with SQLiteJournal(Path(d) / "chronos.db") as journal:
                with self.assertRaises(ValueError):
                    TemporalRuntime(journal).history(0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
