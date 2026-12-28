import sqlite3
from concurrent.futures import ThreadPoolExecutor
import tempfile
import unittest
from pathlib import Path

from engines.identity.identity_evolution import IdentityEvolutionEngine


class TestIdentityEvolution(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "identity_test.sqlite"
        self.engine = IdentityEvolutionEngine(self.db_path)

    def tearDown(self):
        self.engine.close()
        self.temp_dir.cleanup()



    def test_create_instance_rolls_back_on_genesis_failure(self):
        q = chr(39)
        sql = "CREATE TRIGGER fail_genesis BEFORE INSERT ON identity_events WHEN NEW.event_type=" + q + "GENESIS" + q + " BEGIN SELECT RAISE(ABORT," + q + "forced_failure" + q + "); END"
        self.engine.db.execute(sql)
        self.engine.db.commit()
        with self.assertRaises(sqlite3.IntegrityError):
            self.engine.create_instance("rollback-test", "model-x")
        count = self.engine.db.execute("SELECT COUNT(*) FROM identities WHERE instance_id = ?", ("rollback-test",)).fetchone()[0]
        self.assertEqual(count, 0)
    def test_create_instance_rejects_non_dict_configuration_without_persisting(self):
        with self.assertRaises(ValueError):
            self.engine.create_instance("instance-test", "model-test", [1, 2])
        count = self.engine.db.execute("SELECT COUNT(*) FROM identities").fetchone()[0]
        self.assertEqual(count, 0)

    def test_create_instance_rejects_non_finite_configuration_without_persisting(self):
        with self.assertRaises(ValueError):
            self.engine.create_instance("instance-test", "model-test", {"value": float("nan")})
        count = self.engine.db.execute("SELECT COUNT(*) FROM identities").fetchone()[0]
        self.assertEqual(count, 0)

    def test_create_identity_and_genesis(self):
        identity = self.engine.create_instance("id-a", "model-a", {"mode": "test"})
        history = self.engine.get_history("id-a")
        self.assertEqual(identity.instance_id, "id-a")
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0].event_type, "GENESIS")
        self.assertEqual(history[0].revision, 1)
        self.assertTrue(self.engine.verify_chain("id-a"))

    def test_record_events_and_revisions(self):
        self.engine.create_instance("id-a", "model-a")
        self.engine.record_event("id-a", "OBSERVATION", {"value": 1})
        self.engine.record_event("id-a", "FEEDBACK", {"value": 2})
        history = self.engine.get_history("id-a")
        self.assertEqual([e.revision for e in history], [1, 2, 3])
        self.assertEqual([e.event_type for e in history], ["GENESIS", "OBSERVATION", "FEEDBACK"])
        self.assertTrue(self.engine.verify_chain("id-a"))

    def test_identity_isolation(self):
        self.engine.create_instance("id-a", "model-a")
        self.engine.create_instance("id-b", "model-b")
        self.engine.record_event("id-a", "OBSERVATION", {"value": 10})
        history_a = self.engine.get_history("id-a")
        history_b = self.engine.get_history("id-b")
        self.assertEqual(len(history_a), 2)
        self.assertEqual(len(history_b), 1)
        self.assertEqual(self.engine.get_identity("id-b").model_id, "model-b")
        self.assertTrue(self.engine.verify_chain("id-a"))
        self.assertTrue(self.engine.verify_chain("id-b"))

    def test_identity_update_is_rejected(self):
        self.engine.create_instance("id-a", "model-a")
        with self.assertRaises(sqlite3.IntegrityError):
            self.engine.db.execute("UPDATE identities SET model_id=? WHERE instance_id=?", ("altered", "id-a"))

    def test_identity_delete_is_rejected(self):
        self.engine.create_instance("id-a", "model-a")
        with self.assertRaises(sqlite3.IntegrityError):
            self.engine.db.execute("DELETE FROM identities WHERE instance_id=?", ("id-a",))
        self.assertTrue(self.engine.verify_chain("id-a"))


    def test_event_update_is_rejected(self):
        self.engine.create_instance("id-a", "model-a")
        self.engine.record_event("id-a", "OBSERVATION", {"value": 1})
        with self.assertRaises(sqlite3.IntegrityError):
            self.engine.db.execute("UPDATE identity_events SET event_type=? WHERE instance_id=? AND revision=?", ("ALTERED", "id-a", 2))
        self.assertTrue(self.engine.verify_chain("id-a"))

    def test_event_delete_is_rejected(self):
        self.engine.create_instance("id-a", "model-a")
        self.engine.record_event("id-a", "OBSERVATION", {"value": 1})
        with self.assertRaises(sqlite3.IntegrityError):
            self.engine.db.execute("DELETE FROM identity_events WHERE instance_id=? AND revision=?", ("id-a", 2))
        self.assertTrue(self.engine.verify_chain("id-a"))

    def test_tampering_is_detected_and_isolated(self):
        self.engine.create_instance("id-a", "model-a")
        self.engine.create_instance("id-b", "model-b")
        self.engine.record_event("id-a", "OBSERVATION", {"value": 1})
        self.engine.db.execute("DROP TRIGGER identity_events_no_update")
        self.engine.db.execute("UPDATE identity_events SET event_type=? WHERE instance_id=? AND revision=?", ("ALTERED", "id-a", 2))
        self.assertFalse(self.engine.verify_chain("id-a"))
        self.assertTrue(self.engine.verify_chain("id-b"))

    def test_verify_chain_rejects_non_standard_json_constant(self):
        self.engine.create_instance("id-a", "model-a")
        self.engine.db.execute("DROP TRIGGER identity_events_no_update")
        self.engine.db.execute("UPDATE identity_events SET payload=? WHERE instance_id=? AND revision=?", ("{\"value\": NaN}", "id-a", 1))
        self.assertFalse(self.engine.verify_chain("id-a"))

    def test_verify_chain_rejects_non_standard_identity_configuration(self):
        self.engine.create_instance("id-a", "model-a")
        self.engine.db.execute("DROP TRIGGER identities_no_update")
        self.engine.db.execute("UPDATE identities SET configuration=? WHERE instance_id=?", ("{\"value\": NaN}", "id-a"))
        self.assertFalse(self.engine.verify_chain("id-a"))

    def test_verify_chain_rejects_non_dict_identity_configuration(self):
        self.engine.create_instance("id-a", "model-a")
        self.engine.db.execute("DROP TRIGGER identities_no_update")
        self.engine.db.execute("UPDATE identities SET configuration=? WHERE instance_id=?", ("[]", "id-a"))
        self.assertFalse(self.engine.verify_chain("id-a"))

    def test_second_genesis_is_rejected(self):
        self.engine.create_instance("id-a", "model-a")
        with self.assertRaises(ValueError):
            self.engine.record_event("id-a", "GENESIS", {"model_id": "modele-test"})
        self.assertEqual(len(self.engine.get_history("id-a")), 1)
        self.assertTrue(self.engine.verify_chain("id-a"))

    def test_record_event_recovers_after_transaction_error(self):
        self.engine.create_instance("valid-id", "model-a")
        with self.assertRaises(KeyError):
            self.engine.record_event("missing-id", "OBSERVATION", {"value": 1})
        event = self.engine.record_event("valid-id", "OBSERVATION", {"value": 2})
        self.assertEqual(event.revision, 2)
        self.assertTrue(self.engine.verify_chain("valid-id"))
    def test_unknown_identity_is_rejected(self):
        with self.assertRaises(KeyError):
            self.engine.get_identity("missing-id")
        with self.assertRaises(KeyError):
            self.engine.get_history("missing-id")
        with self.assertRaises(KeyError):
            self.engine.record_event("missing-id", "OBSERVATION", {"value": 1})
    def test_concurrent_writes_preserve_revision_chain(self):
        other = IdentityEvolutionEngine(self.db_path)
        try:
            self.engine.create_instance("race", "test-model")
            with ThreadPoolExecutor(max_workers=2) as pool:
                futures = [pool.submit(lambda engine=engine: [engine.record_event("race", "OBSERVATION", {"worker": n}) for n in range(20)]) for engine in (self.engine, other)]
                for future in futures:
                    future.result()
            history = self.engine.get_history("race")
            self.assertEqual(len(history), 41)
            self.assertEqual([event.revision for event in history], list(range(1, 42)))
            self.assertTrue(self.engine.verify_chain("race"))
        finally:
            other.close()

    def test_record_event_rejects_circular_payload_without_persisting(self):
        self.engine.create_instance("instance-test", "model-test")
        payload = {}
        payload["self"] = payload
        with self.assertRaises(ValueError):
            self.engine.record_event("instance-test", "OBSERVATION", payload)
        history = self.engine.get_history("instance-test")
        self.assertEqual(len(history), 1)

    def test_record_event_rejects_non_string_payload_key_without_persisting(self):
        self.engine.create_instance("instance-test", "model-test")
        with self.assertRaises(ValueError):
            self.engine.record_event("instance-test", "OBSERVATION", {1: "invalid"})
        history = self.engine.get_history("instance-test")
        self.assertEqual(len(history), 1)

    def test_record_event_rejects_non_dict_payload_without_persisting(self):
        self.engine.create_instance("invalid-payload", "model-a")
        with self.assertRaises(ValueError):
            self.engine.record_event("invalid-payload", "OBSERVATION", [1, 2])
        self.assertEqual(len(self.engine.get_history("invalid-payload")), 1)
        self.assertTrue(self.engine.verify_chain("invalid-payload"))

if __name__ == "__main__":
    unittest.main()
