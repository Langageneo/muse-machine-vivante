import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from engines.temporal.tdi_001 import TemporalLedger

class StubClock:
    def __init__(self):
        self.wall = datetime(2026, 12, 18, 6, 0, tzinfo=timezone.utc)
        self.mono = 100.0
    def wall_now(self): return self.wall
    def monotonic(self): return self.mono
    def advance(self, seconds):
        self.wall += timedelta(seconds=seconds)
        self.mono += seconds

class TDI001Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "tdi.sqlite"
        self.clock = StubClock()
    def tearDown(self): self.tmp.cleanup()

    def test_event_persistence(self):
        engine = TemporalLedger(self.db, self.clock.wall_now, self.clock.monotonic)
        engine.record_event("user_returned", {"user": "test"})
        self.assertEqual(engine.snapshot()["events_persisted"], 1)
        engine.close()

    def test_active_duration_uses_monotonic_clock(self):
        engine = TemporalLedger(self.db, self.clock.wall_now, self.clock.monotonic)
        self.clock.advance(12)
        self.assertAlmostEqual(engine.snapshot()["process_elapsed_seconds"], 12)
        engine.close()

    def test_clean_restart_preserves_previous_session(self):
        first = TemporalLedger(self.db, self.clock.wall_now, self.clock.monotonic)
        first.record_event("work_started")
        first.close()
        self.clock.advance(3600)
        second = TemporalLedger(self.db, self.clock.wall_now, self.clock.monotonic)
        snap = second.snapshot()
        self.assertEqual(snap["previous_session"]["status"], "closed")
        self.assertAlmostEqual(snap["previous_session_gap_seconds"], 3600)
        second.close()

    def test_crash_recovery_marks_interruption_not_activity(self):
        first = TemporalLedger(self.db, self.clock.wall_now, self.clock.monotonic)
        first.record_event("checkpoint")
        # Simulate process death: deliberately do not call close().
        self.clock.advance(7200)
        second = TemporalLedger(self.db, self.clock.wall_now, self.clock.monotonic)
        with second._connect() as con:
            row = con.execute(
                "SELECT status FROM temporal_sessions WHERE session_id=?",
                (first._session_id,)
            ).fetchone()
        self.assertEqual(row["status"], "interrupted")
        second.close()

    def test_invalid_event_rejected(self):
        engine = TemporalLedger(self.db, self.clock.wall_now, self.clock.monotonic)
        with self.assertRaises(ValueError):
            engine.record_event("")
        engine.close()

if __name__ == "__main__":
    unittest.main()
