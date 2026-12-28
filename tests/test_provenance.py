import unittest
from dataclasses import replace
from provenance.schemas import ProvenanceEvent, EventType, EventSource, VerificationStatus

class ProvenanceSchemaTests(unittest.TestCase):
    def event(self):
        return ProvenanceEvent("evt-001", EventType.ORIGIN, "2026-12-18T05:00:00+00:00", "2026-12-18T23:00:00+00:00", "researcher", EventSource.DECLARED, {"project": "MUSE"})

    def test_event_hash_is_valid_and_stable(self):
        event = self.event().with_hash()
        self.assertTrue(event.verify_hash())
        self.assertEqual(event.compute_hash(), event.event_hash)

    def test_canonical_payload_excludes_event_hash(self):
        event = self.event().with_hash()
        self.assertNotIn("event_hash", event.canonical_payload())
        self.assertIn("event_hash", event.to_dict())

    def test_payload_tampering_is_detected(self):
        event = self.event().with_hash()
        altered = replace(event, payload={"project": "OTHER"})
        self.assertFalse(altered.verify_hash())

    def test_first_event_has_no_previous_hash(self):
        self.assertIsNone(self.event().previous_hash)

    def test_invalid_source_is_rejected(self):
        with self.assertRaises(TypeError):
            replace(self.event(), source="declared")

    def test_invalid_timestamp_type_is_rejected(self):
        with self.assertRaises(TypeError):
            replace(self.event(), occurred_at=None)

if __name__ == "__main__":
    unittest.main()
