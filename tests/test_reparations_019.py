"""Tests MUSE 0.19 « Réparations NEO MUSE » (données isolées).

Ed25519 pur Python (vecteurs RFC 8032, falsification rejetée, refus
sans clé, dossier signé/vérifié, SHA-256 seul ≠ authenticité),
CHRONOS v0.4 alimenté aux points de cycle sans doublon, MNEMOS
oubli/consolidation explicites + comptes au tick, RELATION recopie
vs distinct, registre d'anomalies (orpheline Phase E, E4-d non
mesuré), extraction runtime/causal sans changement d'interface.
"""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from app.api import AppContext, handle
from experiment.causal_trace import (  # réexports après extraction
    Detection, PROBE_DEFINITIONS, read_journal_events,
    validate_card_payload, verify_journal_readonly,
)
from experiment.registry import InstanceRegistry
from experiment.relation_exchange import analyze_exchange
from integration.runtime import DB_FILES, InstanceRuntime, _jsonable
from tests.stub_provider import STUB_LLM, make_stub_client
from transversal.anomalies import declared_anomalies
from transversal.ed25519 import (
    fingerprint, generate_seed, public_key_from_seed, sign, verify,
)
from transversal.evidence import EvidenceEngine, verify_dossier

RFC_VECTORS = [
    ("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60",
     "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a",
     "",
     "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e0652249015"
     "55fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b"),
    ("c5aa8df43f9f837bedb7442f31dcb7b166d38535076f094b85ce3a2e0b4458f7",
     "fc51cd8e6218a1a38da47ed00230f0580816ed13ba3303ac5deb911548908025",
     "af82",
     "6291d657deec24024827e69c3abe01a30ce548a284743a445e3680d7db5ac3a"
     "c18ff9b538d16f290ae67f760984dc6594a7c15e9716ed28dc027beceea1ec40a"),
]


def _runtime(tmp, name="Reparation019"):
    registry = InstanceRegistry(Path(tmp) / "data")
    instance = registry.create_instance(
        name, config={"llm": STUB_LLM},
        start_at="2026-12-30T08:00:00+00:00")
    return registry, InstanceRuntime(registry, instance["instance_id"])


class Ed25519Test(unittest.TestCase):
    def test_rfc8032_vectors_exact(self):
        for secret, public, message, signature in RFC_VECTORS:
            seed = bytes.fromhex(secret)
            self.assertEqual(public_key_from_seed(seed).hex(), public)
            self.assertEqual(
                sign(seed, bytes.fromhex(message)).hex(), signature)
            self.assertTrue(verify(bytes.fromhex(public),
                                   bytes.fromhex(message),
                                   bytes.fromhex(signature)))

    def test_tamper_and_wrong_key_rejected(self):
        seed = generate_seed()
        public = public_key_from_seed(seed)
        signature = sign(seed, b"manifeste")
        self.assertTrue(verify(public, b"manifeste", signature))
        self.assertFalse(verify(public, b"manifeste falsifie",
                                signature))
        other = public_key_from_seed(generate_seed())
        self.assertFalse(verify(other, b"manifeste", signature))
        forged = bytearray(signature)
        forged[40] ^= 1
        self.assertFalse(verify(public, b"manifeste", bytes(forged)))
        self.assertFalse(verify(b"\x00" * 32, b"manifeste", signature))
        self.assertEqual(len(fingerprint(public)), 32)

    def test_refusal_without_key(self):
        with self.assertRaises(ValueError):
            sign(b"", b"x")
        with self.assertRaises(ValueError):
            sign(None, b"x")
        with self.assertRaises(ValueError):
            public_key_from_seed(b"trop-court")


class EvidenceSigningTest(unittest.TestCase):
    def test_unsigned_dossier_sha256_only_not_authenticity(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry, runtime = _runtime(tmp)
            try:
                dossier = EvidenceEngine(
                    registry, Path(tmp) / "data").build_dossier()
            finally:
                runtime.close()
            self.assertIsNone(dossier["manifest"]["signature"])
            self.assertIn("SHA-256 seul ne prouve pas l'authenticité",
                          dossier["manifest"]["signature_note"])
            result = verify_dossier(dossier)
            self.assertTrue(result["valid"])
            self.assertEqual(result["authenticity"],
                             "non_prouvee_sha256_seul")
            # Anomalies déclarées incluses par défaut (orpheline, E4-d)
            ids = [a["id"] for a in dossier["negative_results_and_limits"]
                   ["anomalies_declared"]["anomalies"]]
            self.assertTrue(any("PHASE-E-orpheline" in i for i in ids))
            self.assertTrue(any("E4-d" in i for i in ids))

    def test_signed_dossier_and_tamper_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry, runtime = _runtime(tmp)
            seed = generate_seed()
            try:
                dossier = EvidenceEngine(
                    registry, Path(tmp) / "data").build_dossier(
                        signing_seed=seed, signer_label="test-019")
            finally:
                runtime.close()
            public = public_key_from_seed(seed)
            result = verify_dossier(dossier,
                                    trusted_public_key=public)
            self.assertTrue(result["valid"])
            self.assertEqual(result["authenticity"],
                             "prouvee_cle_de_confiance")
            unpinned = verify_dossier(dossier)
            self.assertEqual(unpinned["authenticity"],
                             "signature_valide_cle_non_epinglee")
            falsified = json.loads(json.dumps(dossier))
            falsified["title"] = "falsifié"
            self.assertFalse(verify_dossier(falsified)["valid"])
            with self.assertRaises(ValueError):
                EvidenceEngine(registry, Path(tmp) / "data"
                               ).build_dossier(signing_seed=b"court")


class ChronosV04Test(unittest.TestCase):
    def test_profiles_persisted_at_cycle_points_without_duplicate(self):
        with tempfile.TemporaryDirectory() as tmp:
            _registry, runtime = _runtime(tmp)
            try:
                self.assertEqual(
                    runtime.trajectory()["chronos_v04"]
                    ["persisted_profiles"], 0)
                tick1 = runtime.tick()
                self.assertTrue(
                    tick1["trajectory_persisted"]["persisted"])
                count1 = runtime.trajectory()["chronos_v04"][
                    "persisted_profiles"]
                self.assertGreaterEqual(count1, 1)
                # Tick sans nouveau cycle temporel : pas de doublon
                # si la trajectoire est inchangée.
                tick2 = runtime.tick()
                count2 = runtime.trajectory()["chronos_v04"][
                    "persisted_profiles"]
                if not tick2["trajectory_persisted"]["persisted"]:
                    self.assertEqual(count1, count2)
                runtime.advance_time(days=1)
                trajectory = runtime.trajectory()
                self.assertGreaterEqual(
                    trajectory["chronos_v04"]["persisted_profiles"],
                    count2)
                self.assertTrue(trajectory["profile_history"])
                self.assertIn("non rétro-rempli",
                              trajectory["chronos_v04"]["alimentation"])
                state = runtime.state()
                self.assertEqual(
                    state["engines"]["chronos"]["v04"]
                    ["persisted_profiles"],
                    trajectory["chronos_v04"]["persisted_profiles"])
            finally:
                runtime.close()


class MnemosRelationCycleTest(unittest.TestCase):
    def test_forget_consolidate_and_tick_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            _registry, runtime = _runtime(tmp)
            try:
                m1 = runtime.remember("experience", "Fait un.")
                m2 = runtime.remember("experience", "Fait deux.")
                m3 = runtime.remember("experience", "Fait trois.")
                runtime.forget_memory(
                    m3["memory_id"], reason="test 0.19 explicite")
                state = runtime.mnemos_state()
                self.assertEqual(state["counts"]["forgotten"], 1)
                row = next(r for r in state["memories"]
                           if r["memory_id"] == m3["memory_id"])
                self.assertFalse(row["available_at_t"])
                consolidated = runtime.consolidate_memories(
                    [m1["memory_id"], m2["memory_id"]],
                    content="Faits un et deux consolidés.")
                self.assertIn("new_memory_id", consolidated)
                tick = runtime.tick()
                self.assertEqual(tick["mnemos_counts"]["forgotten"], 1)
                self.assertEqual(
                    tick["mnemos_counts"]["consolidations"], 1)
                types = [e["type"] for e in runtime.history(limit=100)]
                self.assertIn("mnemos_memory_forgotten", types)
                self.assertIn("mnemos_consolidation", types)
            finally:
                runtime.close()

    def test_relation_exchange_recopie_vs_distinct(self):
        message = ("Le code du casier de l'atelier est ORANGE-731 "
                   "et la clé de secours est chez Nadia, pense à la "
                   "récupérer avant demain matin.")
        recopie = analyze_exchange(message, message)
        self.assertEqual(recopie["classification"], "recopie")
        distinct = analyze_exchange(
            message,
            "Je vais d'abord vérifier l'inventaire des outils, "
            "préparer le bon de livraison et appeler le transporteur "
            "pour confirmer l'horaire de passage du camion.")
        self.assertEqual(distinct["classification"], "distinct")
        self.assertLess(distinct["containment"], 0.35)


class AnomaliesAndExtractionTest(unittest.TestCase):
    def test_declared_anomalies_qualified(self):
        anomalies = {a["id"]: a
                     for a in declared_anomalies()["anomalies"]}
        orphan = anomalies["ANOM-2026-12-30-PHASE-E-orpheline"]
        self.assertEqual(orphan["instance_id"],
                         "07972ab0-da2e-4c26-a666-074de3fcc8ae")
        self.assertIn("jamais supprimée", orphan["traitement"])
        e4d = anomalies["ANOM-2026-12-30-E4-d-non-mesure"]
        self.assertEqual(e4d["statut"],
                         "non_mesure_assume_decision_directeur")

    def test_extraction_interfaces_preserved(self):
        self.assertIn("experiment.sqlite", DB_FILES)
        self.assertEqual(_jsonable({"a": (1, 2)}), {"a": [1, 2]})
        self.assertTrue(PROBE_DEFINITIONS)
        self.assertTrue(callable(validate_card_payload))
        self.assertTrue(callable(read_journal_events))
        self.assertTrue(callable(verify_journal_readonly))
        self.assertTrue(hasattr(InstanceRuntime, "works"))
        self.assertTrue(hasattr(InstanceRuntime, "trajectory"))
        self.assertTrue(hasattr(Detection, "trajectory"))

    def test_health_019_declares_signature_and_chronos(self):
        with tempfile.TemporaryDirectory() as tmp:
            ctx = AppContext(Path(tmp) / "data")
            try:
                status, health = handle("GET", "/api/health", {}, None,
                                        ctx)
            finally:
                ctx.close()
            self.assertEqual(status, 200)
            self.assertEqual(health["version"], "0.22.0")
            self.assertIn("SHA-256 seul ne prouve pas l'authenticité",
                          health["signature"]["note"])
            self.assertIn("depuis 0.19",
                          health["chronos_v04"]["alimentation"])


if __name__ == "__main__":
    unittest.main()
