import sqlite3
import tempfile
import unittest
from pathlib import Path

from provenance.ledger import ProvenanceLedger
from provenance.schemas import ProvenanceEvent, EventType, EventSource


class ProvenanceLedgerTests(unittest.TestCase):
    def make_event(self, event_id, actor="researcher"):
        return ProvenanceEvent(
            event_id,
            EventType.ORIGIN,
            "2026-12-19T00:00:00+00:00",
            "2026-12-19T00:01:00+00:00",
            actor,
            EventSource.DECLARED,
            {"project": "MUSE"},
        )

    def test_append_builds_valid_hash_chain(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = ProvenanceLedger(Path(tmp) / "ledger.db")
            first = ledger.append(self.make_event("evt-1"))
            second = ledger.append(self.make_event("evt-2"))
            self.assertIsNone(first.previous_hash)
            self.assertEqual(second.previous_hash, first.event_hash)
            self.assertEqual(ledger.count(), 2)
            self.assertTrue(ledger.verify_chain())
            ledger.close()

    def test_duplicate_event_id_rolls_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = ProvenanceLedger(Path(tmp) / "ledger.db")
            ledger.append(self.make_event("evt-1"))
            with self.assertRaises(sqlite3.IntegrityError):
                ledger.append(self.make_event("evt-1"))
            self.assertEqual(ledger.count(), 1)
            self.assertTrue(ledger.verify_chain())
            ledger.close()

    def test_sqlite_blocks_update_and_delete(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ledger.db"
            ledger = ProvenanceLedger(path)
            ledger.append(self.make_event("evt-1"))
            ledger.close()
            conn = sqlite3.connect(path)
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute("UPDATE provenance_events SET actor='intruder'")
            conn.rollback()
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute("DELETE FROM provenance_events")
            conn.rollback()
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM provenance_events").fetchone()[0], 1)
            conn.close()

    def test_hash_chain_detects_direct_database_tampering(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ledger.db"
            ledger = ProvenanceLedger(path)
            ledger.append(self.make_event("evt-1"))
            ledger.close()
            conn = sqlite3.connect(path)
            conn.execute("DROP TRIGGER provenance_no_update")
            conn.execute("UPDATE provenance_events SET actor='intruder'")
            conn.commit()
            conn.close()
            check = ProvenanceLedger(path)
            self.assertFalse(check.verify_chain())
            check.close()


if __name__ == "__main__":
    unittest.main()
