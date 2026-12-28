import tempfile
import unittest
from pathlib import Path
from datetime import datetime, timezone, timedelta
from engines.temporal.tdi_002 import TemporalDynamicsEngine

class Clock:
    def __init__(self):
        self.wall = datetime(2026,12,18,6,0,tzinfo=timezone.utc)
        self.mono = 10.0
    def wall_now(self): return self.wall
    def monotonic(self): return self.mono
    def advance(self, s):
        self.wall += timedelta(seconds=s)
        self.mono += s

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name)/"tdi.sqlite"
        self.clock = Clock()
    def tearDown(self): self.tmp.cleanup()

    def engine(self, user_id="u1", lease_seconds=3600.0):
        return TemporalDynamicsEngine(self.db,self.clock.wall_now,self.clock.monotonic,3600,user_id=user_id,lease_seconds=lease_seconds)

    def test_absence_duration_updates_from_last_interaction(self):
        e=self.engine()
        e.record_interaction("u1")
        self.clock.advance(300)
        self.assertEqual(e.snapshot()["absence_duration_seconds"],300)
        e.close()

    def test_active_time_and_downtime_are_separate(self):
        e=self.engine()
        self.clock.advance(20)
        self.assertEqual(e.snapshot()["active_time_total_seconds"],20)
        e.close()
        self.clock.advance(600)
        e2=self.engine()
        s=e2.snapshot()
        self.assertEqual(s["continuity_state"],"resumed_after_clean_shutdown")
        self.assertEqual(s["active_time_total_seconds"],20)
        self.assertEqual(s["elapsed_since_session_start_seconds"],0)
        e2.close()

    def test_deadline_pressure_increases_as_deadline_approaches(self):
        e=self.engine()
        due=self.clock.wall+timedelta(seconds=1800)
        e.register_deadline("d1",due,"test",importance=0.8)
        p1=e.snapshot()["temporal_pressure"]
        self.clock.advance(900)
        p2=e.snapshot()["temporal_pressure"]
        self.assertGreater(p2,p1)
        e.close()

    def test_overdue_deadline_is_marked(self):
        e=self.engine()
        due=self.clock.wall+timedelta(seconds=10)
        e.register_deadline("d1",due,"test")
        self.clock.advance(11)
        s=e.snapshot()
        self.assertEqual(s["overdue_deadline_count"],1)
        self.assertTrue(s["anticipated_events"][0]["overdue"])
        e.close()

    def test_crash_recovery_is_not_active_time(self):
        e=self.engine()
        e.record_interaction("u1")
        # simulate crash: no close()
        self.clock.advance(7200)
        e2=self.engine()
        s=e2.snapshot()
        self.assertEqual(s["continuity_state"],"recovered_after_interruption")
        self.assertEqual(s["active_time_total_seconds"],0)
        self.assertEqual(s["absence_duration_seconds"],7200)
        e2.close()

    def test_invalid_importance_rejected(self):
        e=self.engine()
        with self.assertRaises(ValueError):
            e.register_deadline("d",self.clock.wall,"label",1.5)
        e.close()

    def test_users_sessions_are_isolated(self):
        import sqlite3
        e1 = self.engine("u1")
        e1.record_interaction("u1", {"marker": "user-1"})
        e2 = self.engine("u2")
        with sqlite3.connect(self.db) as db:
            status = db.execute("SELECT status FROM sessions WHERE session_id=?", (e1.session_id,)).fetchone()[0]
        self.assertEqual(status, "running")
        e1.close()
        e2.close()

    def test_continuity_uses_latest_completed_session_not_running_session(self):
        first = self.engine("u1")
        self.clock.advance(20)
        first.close()
        self.clock.advance(10)
        second = self.engine("u1")
        self.clock.advance(10)
        third = self.engine("u1")
        snapshot = third.snapshot()
        self.assertEqual(snapshot["continuity_state"], "resumed_after_clean_shutdown")
        self.assertEqual(snapshot["session_gap_seconds"], 20.0)
        second.close()
        third.close()
    def test_same_user_can_have_multiple_running_sessions(self):
        import sqlite3
        e1 = self.engine("u1")
        e2 = self.engine("u1")
        with sqlite3.connect(self.db) as db:
            rows = db.execute("SELECT status FROM sessions WHERE user_id=? ORDER BY started_at", ("u1",)).fetchall()
        self.assertEqual([row[0] for row in rows], ["running", "running"])
        e1.close()
        e2.close()

    def test_unexpired_session_survives_concurrent_startup(self):
        import sqlite3
        e1 = self.engine("u1", lease_seconds=90)
        self.clock.advance(30)
        e2 = self.engine("u1", lease_seconds=90)
        with sqlite3.connect(self.db) as db:
            rows = db.execute("SELECT status FROM sessions WHERE user_id=? ORDER BY started_at", ("u1",)).fetchall()
        self.assertEqual([row[0] for row in rows], ["running", "running"])
        e1.close()
        e2.close()

    def test_closing_one_session_preserves_another(self):
        import sqlite3
        e1 = self.engine("u1")
        e2 = self.engine("u1")
        e1.close()
        with sqlite3.connect(self.db) as db:
            status = db.execute("SELECT status FROM sessions WHERE session_id=?", (e2.session_id,)).fetchone()[0]
        self.assertEqual(status, "running")
        e2.close()

    def test_expired_lease_can_close_owned_running_session(self):
        import sqlite3
        e = self.engine("u1", lease_seconds=90)
        self.clock.advance(91)
        e.close()
        with sqlite3.connect(self.db) as db:
            row = db.execute("SELECT status FROM sessions WHERE session_id=? AND user_id=?", (e.session_id, "u1")).fetchone()
            events = db.execute("SELECT event_type FROM events WHERE session_id=? AND user_id=? ORDER BY seq", (e.session_id, "u1")).fetchall()
        self.assertEqual(row[0], "closed")
        self.assertEqual(events[-1][0], "process_stopped")

    def test_heartbeat_renews_lease_without_creating_interaction(self):
        import sqlite3
        e = self.engine("u1", lease_seconds=90)
        self.clock.advance(30)
        e.heartbeat()
        with sqlite3.connect(self.db) as db:
            row = db.execute("SELECT last_heartbeat_at, lease_expires_at FROM sessions WHERE session_id=?", (e.session_id,)).fetchone()
            count = db.execute("SELECT COUNT(*) FROM events WHERE session_id=? AND event_type=?", (e.session_id, "user_interaction")).fetchone()[0]
        self.assertEqual(row[0], "2026-12-18T06:00:30+00:00")
        self.assertEqual(row[1], "2026-12-18T06:02:00+00:00")
        self.assertEqual(count, 0)
        e.close()

    def test_heartbeat_rejects_expired_lease(self):
        e = self.engine("u1", lease_seconds=90)
        self.clock.advance(91)
        with self.assertRaises(RuntimeError):
            e.heartbeat()
        e.close()

if __name__=="__main__": unittest.main()
