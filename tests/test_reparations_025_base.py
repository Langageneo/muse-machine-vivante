"""Réparations 0.25 volet 1 : perte de base, divergence, health,
organs_fed constaté, causation orpheline.

Tests destructifs uniquement sur copies temporaires : chaque base
renommée tour à tour, kill -9 réel, causation fabriquée. Aucune
donnée vivante touchée, aucun modèle appelé.
"""
import json
import os
import signal
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import uuid
from pathlib import Path

from experiment.clock import VirtualClock
from experiment.journal import (EventJournal, MissingDatabaseError,
                                OrphanCausationError, canonical_json)
from experiment.registry import EXPECTED_DB_FILES, InstanceRegistry
from integration.runtime import InstanceRuntime

START = "2026-12-20T08:00:00+00:00"
PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Base025Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.tmp.name) / "data"

    def tearDown(self):
        self.tmp.cleanup()

    def make_lived(self, name="Vécue"):
        """Instance ayant vécu : genèse + interaction + temps + mémoire."""
        registry = InstanceRegistry(self.data_dir)
        inst = registry.create_instance(name, start_at=START)
        rt = InstanceRuntime(registry, inst["instance_id"])
        rt.interact("Premier échange réel.")
        rt.advance_time(days=2)
        rt.remember("experience", "Un fait vécu à retenir.")
        rt.close()
        registry.close()
        return inst["instance_id"]

    # -- 1+2. Perte de base -------------------------------------------
    def test_chaque_base_renommee_refus_explicite_sans_recreation(self):
        for db_name in EXPECTED_DB_FILES:
            with self.subTest(base=db_name):
                self.data_dir = Path(self.tmp.name) / f"data-{db_name}"
                instance_id = self.make_lived()
                inst_dir = self.data_dir / "instances" / instance_id
                (inst_dir / db_name).rename(inst_dir / f"{db_name}.perdue")
                for suffix in ("-wal", "-shm"):
                    sidecar = inst_dir / f"{db_name}{suffix}"
                    if sidecar.exists():
                        sidecar.rename(
                            inst_dir / f"{db_name}.perdue{suffix}")
                registry = InstanceRegistry(self.data_dir)
                try:
                    material = registry.material_state(instance_id)
                    self.assertTrue(material["degraded"])
                    self.assertIn(db_name, material["missing"])
                    with self.assertRaises(MissingDatabaseError) as caught:
                        InstanceRuntime(registry, instance_id)
                    self.assertEqual(caught.exception.status,
                                     "base_manquante")
                    self.assertIn(db_name, caught.exception.missing)
                    # Rien recréé en silence, pas de fausse genèse.
                    self.assertFalse((inst_dir / db_name).exists())
                finally:
                    registry.close()

    def test_journal_vide_ou_sans_evenement_refuse(self):
        instance_id = self.make_lived()
        inst_dir = self.data_dir / "instances" / instance_id
        journal_path = inst_dir / "experiment.sqlite"
        journal_path.rename(inst_dir / "experiment.sqlite.perdue")
        # Base recréée vide par l'ancien comportement : schéma seul.
        clock = VirtualClock.from_state(
            {"mode": "virtual", "now_iso": START})
        EventJournal(journal_path, clock).close()
        registry = InstanceRegistry(self.data_dir)
        try:
            with self.assertRaises(MissingDatabaseError):
                InstanceRuntime(registry, instance_id)
        finally:
            registry.close()

    def test_toutes_bases_perdues_pas_de_retypage_silencieux(self):
        instance_id = self.make_lived()
        inst_dir = self.data_dir / "instances" / instance_id
        for path in list(inst_dir.iterdir()):
            path.unlink()
        registry = InstanceRegistry(self.data_dir)
        try:
            # La migration 0.18 ne retype plus à chaque ouverture.
            self.assertEqual(
                registry.get_instance(instance_id)["instance_kind"],
                "material")
            with self.assertRaises(MissingDatabaseError) as caught:
                InstanceRuntime(registry, instance_id)
            self.assertEqual(set(caught.exception.missing),
                             set(EXPECTED_DB_FILES))
        finally:
            registry.close()

    def test_registre_perdu_refus_explicite(self):
        self.make_lived()
        (self.data_dir / "registry.sqlite").rename(
            self.data_dir / "registry.sqlite.perdu")
        for suffix in ("-wal", "-shm"):
            sidecar = self.data_dir / f"registry.sqlite{suffix}"
            if sidecar.exists():
                sidecar.rename(
                    self.data_dir / f"registry.sqlite.perdu{suffix}")
        with self.assertRaises(MissingDatabaseError):
            InstanceRegistry(self.data_dir)
        self.assertFalse((self.data_dir / "registry.sqlite").exists())

    def test_creation_fraiche_legitime_et_source_reference_refusee(self):
        registry = InstanceRegistry(self.data_dir)
        try:
            inst = registry.create_instance("Fraîche", start_at=START)
            material = registry.material_state(inst["instance_id"])
            self.assertTrue(material["fresh"])
            self.assertFalse(material["degraded"])
            rt = InstanceRuntime(registry, inst["instance_id"])
            try:
                events = rt.journal.list_events(rt.instance_id)
                self.assertEqual([e["type"] for e in events], ["genesis"])
                self.assertTrue(rt.state()["health"]["ok"])
            finally:
                rt.close()
            source = registry.create_instance(
                "Source", start_at=START,
                instance_kind="source_reference")
            with self.assertRaises(MissingDatabaseError) as caught:
                InstanceRuntime(registry, source["instance_id"])
            self.assertEqual(
                caught.exception.status,
                "source_reference_sans_vie_materielle")
        finally:
            registry.close()

    def test_api_health_degrade_et_503_nomme(self):
        from app import api
        instance_id = self.make_lived()
        inst_dir = self.data_dir / "instances" / instance_id
        (inst_dir / "experiment.sqlite").rename(
            inst_dir / "experiment.sqlite.perdue")
        ctx = api.AppContext(self.data_dir)
        try:
            status, health = api.handle(
                "GET", "/api/health", {}, None, ctx)
            self.assertEqual(status, 200)
            self.assertFalse(health["ok"])
            self.assertEqual(health["status"], "degraded")
            self.assertEqual(
                health["degraded_instances"][0]["missing_databases"],
                ["experiment.sqlite"])
            status, body = api.handle(
                "GET", f"/api/instances/{instance_id}/state",
                {}, None, ctx)
            self.assertEqual(status, 503)
            self.assertEqual(body["error"]["code"], "base_manquante")
            self.assertFalse((inst_dir / "experiment.sqlite").exists())
        finally:
            ctx.close()

    def test_clone_reste_possible(self):
        registry = InstanceRegistry(self.data_dir)
        inst = registry.create_instance("Parent", start_at=START)
        rt = InstanceRuntime(registry, inst["instance_id"])
        try:
            rt.interact("Histoire du parent.")
            clone = rt.clone("Clone 025")
        finally:
            rt.close()
        clone_rt = InstanceRuntime(registry, clone["instance_id"])
        try:
            types = [e["type"] for e in clone_rt.journal.list_events(
                clone["instance_id"], limit=100)]
            self.assertIn("clone", types)
            self.assertTrue(clone_rt._journal_verify()["valid"])
        finally:
            clone_rt.close()
            registry.close()

    # -- 3. Causation orpheline ----------------------------------------
    def test_causation_orpheline_refusee_et_verify_detecte(self):
        clock = VirtualClock.from_state(
            {"mode": "virtual", "now_iso": START})
        journal = EventJournal(Path(self.tmp.name) / "j.sqlite", clock)
        first = journal.append("inst", "interaction", {"text": "a"},
                               correlation_id="cid-1")
        with self.assertRaises(OrphanCausationError):
            journal.append("inst", "interaction", {"text": "b"},
                           correlation_id="cid-1",
                           causation_id="event-inexistant")
        with self.assertRaises(OrphanCausationError):
            journal.append("inst", "interaction", {"text": "b"},
                           correlation_id="cid-autre",
                           causation_id=first["event_id"])
        with self.assertRaises(OrphanCausationError):
            journal.append("inst", "interaction", {"text": "b"},
                           causation_id=first["event_id"])
        # Qualification explicite : acceptée, classée à part.
        qualified = journal.append(
            "inst", "relation_message_received",
            {"text": "c",
             "causation_qualification":
                 "inter_instances:emetteur:event-autre-journal"},
            correlation_id="cid-2", causation_id="event-autre-journal")
        self.assertTrue(qualified["event_id"])
        verify = journal.verify("inst")
        self.assertTrue(verify["valid"])
        self.assertEqual(len(verify["qualified_causations"]), 1)
        self.assertEqual(verify["orphan_causations"], [])
        # Orpheline fabriquée en SQL direct (hash correct) : verify
        # la détecte et invalide.
        head = journal.list_events("inst", limit=100)[-1]
        forged = {
            "event_id": str(uuid.uuid4()), "instance_id": "inst",
            "revision": head["revision"] + 1, "schema_version": 2,
            "type": "interaction", "occurred_at": START,
            "recorded_at": START, "parent_id": None, "cause": None,
            "correlation_id": "cid-3",
            "causation_id": "event-fabrique-inexistant",
            "payload": {"text": "forgé"}, "prev_hash": head["hash"],
        }
        forged["hash"] = EventJournal._event_hash(forged)
        conn = sqlite3.connect(str(Path(self.tmp.name) / "j.sqlite"))
        conn.execute(
            "INSERT INTO journal_events (event_id, instance_id,"
            " revision, schema_version, type, occurred_at, recorded_at,"
            " parent_id, cause, payload_json, prev_hash, hash,"
            " correlation_id, causation_id)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (forged["event_id"], "inst", forged["revision"], 2,
             "interaction", START, START, None, None,
             canonical_json(forged["payload"]), forged["prev_hash"],
             forged["hash"], "cid-3", forged["causation_id"]))
        conn.commit()
        conn.close()
        verify = journal.verify("inst")
        self.assertFalse(verify["valid"])
        self.assertTrue(verify["chain_valid"])
        self.assertFalse(verify["causation_valid"])
        self.assertEqual(len(verify["orphan_causations"]), 1)
        self.assertEqual(verify["orphan_causations"][0]["reason"],
                         "inexistant")
        journal.close()

    # -- 4. Divergence rattachée au fil, health dégradé ----------------
    def test_divergence_injection_meme_fil_health_degrade(self):
        registry = InstanceRegistry(self.data_dir)
        inst = registry.create_instance("Crash", start_at=START)
        rt = InstanceRuntime(registry, inst["instance_id"])
        rt._crash_after = "engine_write"
        with self.assertRaises(RuntimeError):
            rt.interact("Message interrompu.")
        pending = rt.journal.outbox_pending(rt.instance_id)
        self.assertEqual(len(pending), 1)
        origin_cid = pending[0]["payload"]["correlation_id"]
        rt.close()
        reopened = InstanceRuntime(registry, inst["instance_id"])
        try:
            thread = reopened.correlation_thread(origin_cid)
            self.assertEqual(
                [e["type"] for e in thread["events"]],
                ["divergence_detected"])
            divergence = thread["events"][0]
            self.assertEqual(divergence["correlation_id"], origin_cid)
            self.assertEqual(
                divergence["payload"]["correlation_id_origine"],
                origin_cid)
            self.assertIn("qualifiés_non_réconciliés",
                          divergence["payload"]
                          ["orphelins_qualification"])
            health = reopened.state()["health"]
            self.assertFalse(health["ok"])
            self.assertEqual(health["status"], "degraded")
            self.assertIn("divergences:1", health["degraded_reasons"])
        finally:
            reopened.close()
        # Seconde réouverture : pas de double divergence.
        again = InstanceRuntime(registry, inst["instance_id"])
        try:
            self.assertEqual(
                again._journal_count("divergence_detected"), 1)
        finally:
            again.close()
            registry.close()

    def test_divergence_kill_reel_orphelins_qualifies(self):
        registry = InstanceRegistry(self.data_dir)
        inst = registry.create_instance("Kill", start_at=START)
        rt = InstanceRuntime(registry, inst["instance_id"])
        rt.interact("Avant le kill.")
        rt.close()
        registry.close()
        child = (
            "import os, signal\n"
            "from pathlib import Path\n"
            "from experiment.registry import InstanceRegistry\n"
            "from integration.runtime import InstanceRuntime\n"
            f"registry = InstanceRegistry(Path({str(self.data_dir)!r}))\n"
            f"rt = InstanceRuntime(registry, {inst['instance_id']!r})\n"
            "original = rt.identity.record_event\n"
            "def kill_after(*args, **kwargs):\n"
            "    result = original(*args, **kwargs)\n"
            "    os.kill(os.getpid(), signal.SIGKILL)\n"
            "    return result\n"
            "rt.identity.record_event = kill_after\n"
            "rt.interact('Tué après écriture identity.')\n"
        )
        proc = subprocess.run(
            [sys.executable, "-c", child], cwd=PROJECT_ROOT,
            capture_output=True, text=True, timeout=60)
        self.assertEqual(proc.returncode, -signal.SIGKILL, proc.stderr)
        journal_path = (self.data_dir / "instances"
                        / inst["instance_id"] / "experiment.sqlite")
        conn = sqlite3.connect(f"file:{journal_path}?mode=ro", uri=True)
        row = conn.execute(
            "SELECT payload_json FROM outbox WHERE status='pending'"
        ).fetchone()
        conn.close()
        self.assertIsNotNone(row)
        origin_cid = json.loads(row[0])["correlation_id"]
        registry = InstanceRegistry(self.data_dir)
        reopened = InstanceRuntime(registry, inst["instance_id"])
        try:
            thread = reopened.correlation_thread(origin_cid)
            self.assertEqual(
                [e["type"] for e in thread["events"]],
                ["divergence_detected"])
            orphans = thread["events"][0]["payload"][
                "organ_orphans_avant_divergence"]
            # L'écriture identity partielle est qualifiée, pas effacée.
            self.assertGreaterEqual(
                sum(orphans.get("identity.sqlite", {}).values()), 1)
            health = reopened.state()["health"]
            self.assertFalse(health["ok"])
            self.assertIn("divergences:1", health["degraded_reasons"])
            self.assertTrue(reopened._journal_verify()["valid"])
        finally:
            reopened.close()
            registry.close()

    # -- 5. organs_fed constaté -----------------------------------------
    def test_organs_fed_constate_pas_declare(self):
        registry = InstanceRegistry(self.data_dir)
        inst = registry.create_instance("Organes", start_at=START)
        rt = InstanceRuntime(registry, inst["instance_id"])
        try:
            genesis = rt.journal.list_events(rt.instance_id)[0]
            fed = genesis["payload"]["correlation"]["organs_fed"]
            # Genèse : identity non alimenté (identity_event=False),
            # TDI-002 alimenté (instance_genesis) sous son vrai nom.
            self.assertNotIn("identity", fed)
            self.assertIn("tdi002", fed)
            self.assertNotIn("tdi002_conditionnel", fed)
            self.assertEqual(
                genesis["payload"]["correlation"]["organs_fed_scope"],
                "fait_constate_par_ecriture")

            event = rt.interact("Échange sans TDI-002 journalisé.")
            fed = event["payload"]["correlation"]["organs_fed"]
            self.assertEqual(
                fed, ["identity", "provenance", "chronos", "tdi001",
                      "journal"])

            rt.remember("experience", "Mémoire avec TDI-002.")
            memory_event = [
                e for e in rt.journal.list_events(
                    rt.instance_id, limit=100)
                if e["type"] == "memory_recorded"][-1]
            self.assertIn(
                "tdi002",
                memory_event["payload"]["correlation"]["organs_fed"])

            # Copie identity : liste constatée jusqu'à identity inclus,
            # jamais la liste statique complète.
            identity_payloads = self._payloads_with_cid(
                rt.dir / "identity.sqlite", event["correlation_id"])
            self.assertTrue(identity_payloads)
            for payload in identity_payloads:
                block = payload.get("correlation") or {}
                if block.get("correlation_id") == event["correlation_id"]:
                    self.assertEqual(block["organs_fed"], ["identity"])

            # advance_time : resumed (chronos start) porte le fil
            # dans chronos.sqlite, organs_fed inclut chronos.
            rt.advance_time(days=2)
            resumed = [
                e for e in rt.journal.list_events(
                    rt.instance_id, limit=100)
                if e["type"] == "resumed_after_absence"][-1]
            self.assertIn(
                "chronos",
                resumed["payload"]["correlation"]["organs_fed"])
            chronos_hits = self._count_cid(
                rt.dir / "chronos.sqlite", resumed["correlation_id"])
            self.assertGreaterEqual(chronos_hits, 3)
        finally:
            rt.close()
            registry.close()

    # -- helpers ---------------------------------------------------------
    @staticmethod
    def _count_cid(db_path: Path, cid: str) -> int:
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        total = 0
        try:
            tables = [r[0] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' "
                "AND name NOT LIKE 'sqlite_%'")]
            for table in tables:
                cols = [r[1] for r in conn.execute(
                    f'PRAGMA table_info("{table}")')]
                for col in cols:
                    try:
                        total += conn.execute(
                            f'SELECT COUNT(*) FROM "{table}" '
                            f'WHERE CAST("{col}" AS TEXT) LIKE ?',
                            (f"%{cid}%",)).fetchone()[0]
                    except sqlite3.Error:
                        pass
        finally:
            conn.close()
        return total

    @staticmethod
    def _payloads_with_cid(db_path: Path, cid: str) -> list[dict]:
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        payloads = []
        try:
            tables = [r[0] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' "
                "AND name NOT LIKE 'sqlite_%'")]
            for table in tables:
                cols = [r[1] for r in conn.execute(
                    f'PRAGMA table_info("{table}")')]
                for row in conn.execute(f'SELECT * FROM "{table}"'):
                    for value in row:
                        if isinstance(value, str) and cid in value:
                            try:
                                parsed = json.loads(value)
                            except (ValueError, TypeError):
                                continue
                            if isinstance(parsed, dict):
                                payloads.append(parsed)
        finally:
            conn.close()
        return payloads


if __name__ == "__main__":
    unittest.main()
