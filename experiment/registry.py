"""Registre des instances MUSE 0.18 (``registry.sqlite``).

Une instance n'est pas un modèle : c'est un individu expérimental défini par
un modèle figé, une configuration hashée, une horloge et un répertoire de
bases propres. Le registre ne fait que créer/lister/mettre à jour les fiches
d'instance ; l'ouverture des moteurs (et la genèse) appartient au runtime.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .clock import VirtualClock
from .journal import MissingDatabaseError, canonical_hash, canonical_json
from .llm_gateway import PROVIDER_CATALOG, LLMConfig, assert_no_secret_keys
from .modulation import DEFAULT_MAX_BONUS, POLICY_VERSION

_UPDATABLE = ("life_state", "clock", "modulation", "name", "demo",
              "operational_state", "experimental_state",
              "conservation_state", "instance_kind")
_LIFE_STATES = ("created", "running", "paused", "interrupted")
_INSTANCE_KINDS = ("material", "source_reference")
# Bases matérielles attendues par instance (même liste que
# integration.runtime_support.DB_FILES ; dupliquée ici pour que le
# registre puisse constater une perte sans importer le runtime).
EXPECTED_DB_FILES = (
    "cognition.sqlite", "chronos.sqlite", "tdi001.sqlite",
    "identity.sqlite", "provenance.sqlite", "experiment.sqlite",
)


class InstanceRegistry:
    def __init__(self, data_dir: str | Path):
        self.data_dir = Path(data_dir)
        self.instances_dir = self.data_dir / "instances"
        self.snapshots_dir = self.data_dir / "snapshots"
        self.experiments_dir = self.data_dir / "experiments"
        # 0.25 : registre absent/vide alors que des instances
        # matérielles existent = perte explicite, jamais un registre
        # neuf silencieux qui ferait disparaître le laboratoire.
        registry_path = self.data_dir / "registry.sqlite"
        if not registry_path.is_file() or registry_path.stat().st_size == 0:
            material_evidence = (
                self.instances_dir.is_dir() and any(
                    child.is_dir()
                    for child in self.instances_dir.iterdir()))
            if material_evidence:
                raise MissingDatabaseError(
                    "registry.sqlite absent ou vide alors que des "
                    f"instances matérielles existent dans "
                    f"{self.instances_dir} — perte explicite, aucun "
                    "registre neuf fabriqué, restauration requise",
                    missing=("registry.sqlite",),
                    path=str(registry_path))
        for directory in (self.data_dir, self.instances_dir,
                          self.snapshots_dir, self.experiments_dir):
            directory.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._closed = False
        self._db = sqlite3.connect(
            str(self.data_dir / "registry.sqlite"), timeout=10,
            check_same_thread=False,
        )
        self._db.row_factory = sqlite3.Row
        with self._lock:
            self._db.execute("PRAGMA journal_mode=WAL")
            self._db.execute("PRAGMA synchronous=FULL")
            self._db.execute("PRAGMA foreign_keys=ON")
            self._db.execute("PRAGMA busy_timeout=10000")
            self._db.execute(
                """
                CREATE TABLE IF NOT EXISTS instances (
                    instance_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    model_id TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    model_version TEXT NOT NULL,
                    demo INTEGER NOT NULL DEFAULT 0,
                    life_state TEXT NOT NULL DEFAULT 'created',
                    clock_json TEXT NOT NULL,
                    modulation_json TEXT NOT NULL,
                    config_json TEXT NOT NULL,
                    config_hash TEXT NOT NULL,
                    parent_instance_id TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            self._db.commit()
            self._migrate_018()

    def _migrate_018(self) -> None:
        """Migration additive 0.18 : typage, bitemporel, états séparés.

        Aucune valeur historique réécrite : registered_at_real reste
        NULL (inconnue) pour les instances antérieures ; le typage
        source_reference ne concerne que les fiches sans aucune base
        matérielle (objets de référence de calibration E1/E4).
        """
        cols = {r[1] for r in self._db.execute(
            "PRAGMA table_info(instances)")}
        additions = {
            "instance_kind": "TEXT NOT NULL DEFAULT 'material'",
            "registered_at_real": "TEXT",
            "virtual_created_at": "TEXT",
            "operational_state": "TEXT",
            "experimental_state": "TEXT",
            "conservation_state": "TEXT",
        }
        added = set()
        for name, decl in additions.items():
            if name not in cols:
                self._db.execute(
                    f"ALTER TABLE instances ADD COLUMN {name} {decl}")
                added.add(name)
        # 0.25 : la migration de données ne court qu'une fois, quand
        # la colonne vient d'être ajoutée. La relancer à chaque
        # ouverture retypait silencieusement en source_reference
        # toute instance ayant perdu ses bases (perte masquée) et
        # mutait le registre sur un chemin de lecture.
        if "virtual_created_at" in added:
            self._db.execute(
                "UPDATE instances SET virtual_created_at=created_at "
                "WHERE virtual_created_at IS NULL")
        if "instance_kind" in added:
            rows = self._db.execute(
                "SELECT instance_id FROM instances").fetchall()
            for row in rows:
                inst_dir = self.instances_dir / row[0]
                material = inst_dir.exists() and any(
                    f.suffix == ".sqlite" and f.stat().st_size > 0
                    for f in inst_dir.iterdir() if f.is_file())
                if not material:
                    self._db.execute(
                        "UPDATE instances SET "
                        "instance_kind='source_reference' "
                        "WHERE instance_id=?", (row[0],))
        self._db.commit()

    # -- interne ---------------------------------------------------------
    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("InstanceRegistry fermé")

    def _row_to_instance(self, row: sqlite3.Row) -> dict:
        instance_id = row["instance_id"]
        return {
            "instance_id": instance_id,
            "name": row["name"],
            "user_id": row["user_id"],
            # Chaîne vide en base = aucun modèle réel introduit (0.11).
            "model_id": row["model_id"] or None,
            "provider": row["provider"] or None,
            "model_version": row["model_version"],
            "demo": bool(row["demo"]),
            "life_state": row["life_state"],
            "clock": json.loads(row["clock_json"]),
            "modulation": json.loads(row["modulation_json"]),
            "config": json.loads(row["config_json"]),
            "config_hash": row["config_hash"],
            "parent_instance_id": row["parent_instance_id"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "instance_kind": row["instance_kind"]
            if "instance_kind" in row.keys() else "material",
            "registered_at_real": row["registered_at_real"]
            if "registered_at_real" in row.keys() else None,
            "virtual_created_at": row["virtual_created_at"]
            if "virtual_created_at" in row.keys() else row["created_at"],
            "operational_state": row["operational_state"]
            if "operational_state" in row.keys() else None,
            "experimental_state": row["experimental_state"]
            if "experimental_state" in row.keys() else None,
            "conservation_state": row["conservation_state"]
            if "conservation_state" in row.keys() else None,
            "dir": str(self.instances_dir / instance_id),
        }

    # -- API ---------------------------------------------------------------
    def create_instance(self, name: str, *, user_id: str = "parfait",
                        model_id: str | None = None,
                        provider: str | None = None,
                        model_version: str = "", demo: bool = False,
                        clock_mode: str = "virtual", start_at: str | None = None,
                        config: dict | None = None,
                        parent_instance_id: str | None = None,
                        modulation_enabled: bool = True,
                        modulation_max_bonus: float | None = None,
                        self_snapshot_enabled: bool | None = None,
                        instance_kind: str = "material") -> dict:
        # 0.12 : modulation temporelle active par défaut pour les
        # nouvelles instances ; choix explicite on/off pour les ablations.
        # Les instances existantes gardent leur configuration.
        # 0.13 : le snapshot de soi a son propre réglage d'ablation,
        # stocké dans le même objet modulation (aucune migration de
        # schéma). Défaut des nouvelles instances : suit la modulation
        # (ablation propre possible ensuite, sans confondre les deux).
        # Les anciennes instances n'ont pas la clé : leur défaut effectif
        # reste « suit la modulation », inchangé.
        if not isinstance(name, str) or not name.strip():
            raise ValueError("name requis")
        if instance_kind not in _INSTANCE_KINDS:
            raise ValueError(f"instance_kind inconnu : {instance_kind!r}")
        if clock_mode not in VirtualClock.MODES:
            raise ValueError(f"clock_mode inconnu : {clock_mode!r}")
        config = {} if config is None else dict(config)
        if not isinstance(config, dict):
            raise TypeError("config doit être un dict")
        # Aucun secret ne doit jamais entrer dans le registre persistant.
        assert_no_secret_keys(config)
        if provider is not None or model_id is not None:
            # Introduction directe d'une vraie IA par provider + modèle :
            # les deux sont requis, le provider doit être réel.
            if not provider or not model_id:
                raise ValueError(
                    "introduire une IA exige provider ET model_id "
                    "d'un vrai modèle ; sans modèle, laissez les deux "
                    "à None (état « aucun modèle introduit »)")
            if provider not in PROVIDER_CATALOG:
                raise ValueError(
                    f"provider inconnu ou simulé refusé : {provider!r} "
                    f"(vraies IA uniquement : "
                    f"{', '.join(sorted(PROVIDER_CATALOG))})")
            if not config.get("llm"):
                llm = LLMConfig(provider=provider, model_id=model_id,
                                model_version=model_version or "")
                config["llm"] = {**llm.public_dict(),
                                 "system_prompt": llm.system_prompt,
                                 "config_hash": llm.config_hash}
        if "llm" in config and config["llm"] is not None:
            # Introduction d'une IA : configuration LLM figée et hashée.
            # Le prompt système est stocké (ce n'est pas un secret) pour
            # rejouer exactement le même appel ; la clé, jamais.
            llm = LLMConfig.from_dict(config["llm"])
            provider = llm.provider
            model_id = llm.model_id
            if llm.model_version:
                model_version = llm.model_version
            config["llm"] = {**llm.public_dict(),
                             "system_prompt": llm.system_prompt,
                             "config_hash": llm.config_hash}
        canonical_json(config)
        start = None
        if start_at is not None:
            start = datetime.fromisoformat(start_at.replace("Z", "+00:00"))
            if start.tzinfo is None:
                raise ValueError("start_at doit porter un fuseau horaire")
            start = start.astimezone(timezone.utc)
        clock = VirtualClock(start=start, mode=clock_mode)
        instance_id = str(uuid.uuid4())
        modulation = {
            "enabled": bool(modulation_enabled),
            "policy_version": POLICY_VERSION,
            "max_bonus": (DEFAULT_MAX_BONUS if modulation_max_bonus is None
                          else float(modulation_max_bonus)),
            "self_snapshot_enabled": (
                bool(modulation_enabled) if self_snapshot_enabled is None
                else bool(self_snapshot_enabled)),
        }
        created_at = clock.now_iso()
        with self._lock:
            self._ensure_open()
            (self.instances_dir / instance_id).mkdir(parents=True, exist_ok=True)
            with self._db:
                self._db.execute(
                    "INSERT INTO instances (instance_id, name, user_id, "
                    "model_id, provider, model_version, demo, life_state, "
                    "clock_json, modulation_json, config_json, config_hash, "
                    "parent_instance_id, created_at, updated_at, "
                    "instance_kind, registered_at_real, "
                    "virtual_created_at, operational_state, "
                    "experimental_state, conservation_state) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        instance_id, name.strip(), user_id,
                        model_id or "", provider or "",
                        model_version, int(bool(demo)), "created",
                        canonical_json(clock.state()), canonical_json(modulation),
                        canonical_json(config), canonical_hash(config),
                        parent_instance_id, created_at, created_at,
                        instance_kind,
                        datetime.now(timezone.utc).isoformat(),
                        created_at, "created", "libre", "vivant",
                    ),
                )
        return self.get_instance(instance_id)

    def get_instance(self, instance_id: str) -> dict | None:
        with self._lock:
            self._ensure_open()
            row = self._db.execute(
                "SELECT * FROM instances WHERE instance_id=?", (instance_id,)
            ).fetchone()
        return self._row_to_instance(row) if row else None

    def counts(self) -> dict:
        """Comptes séparés : matérielles + sources de référence."""
        with self._lock:
            self._ensure_open()
            rows = self._db.execute(
                "SELECT instance_kind, COUNT(*) AS n FROM instances "
                "GROUP BY instance_kind").fetchall()
        result = {"material": 0, "source_reference": 0}
        for row in rows:
            result[row[0] or "material"] = int(row[1])
        result["total"] = result["material"] + result["source_reference"]
        return result

    def list_instances(self, include_demo: bool = True) -> list[dict]:
        sql = "SELECT * FROM instances"
        if not include_demo:
            sql += " WHERE demo=0"
        sql += " ORDER BY created_at, instance_id"
        with self._lock:
            self._ensure_open()
            rows = self._db.execute(sql).fetchall()
        return [self._row_to_instance(r) for r in rows]

    def update_instance(self, instance_id: str, **fields) -> dict:
        unknown = set(fields) - set(_UPDATABLE)
        if unknown:
            raise ValueError(f"champs non modifiables : {sorted(unknown)}")
        with self._lock:
            self._ensure_open()
            current = self.get_instance(instance_id)
            if current is None:
                raise KeyError(f"instance inconnue : {instance_id}")
            if "life_state" in fields and fields["life_state"] not in _LIFE_STATES:
                raise ValueError(f"life_state inconnu : {fields['life_state']!r}")
            if "instance_kind" in fields and \
                    fields["instance_kind"] not in _INSTANCE_KINDS:
                raise ValueError(
                    f"instance_kind inconnu : {fields['instance_kind']!r}")
            merged = {**current, **fields}
            updated_at = merged["clock"]["now_iso"]
            with self._db:
                self._db.execute(
                    "UPDATE instances SET name=?, demo=?, life_state=?, "
                    "clock_json=?, modulation_json=?, updated_at=?, "
                    "operational_state=?, experimental_state=?, "
                    "conservation_state=?, instance_kind=? "
                    "WHERE instance_id=?",
                    (
                        merged["name"], int(bool(merged["demo"])),
                        merged["life_state"], canonical_json(merged["clock"]),
                        canonical_json(merged["modulation"]), updated_at,
                        merged.get("operational_state"),
                        merged.get("experimental_state"),
                        merged.get("conservation_state"),
                        merged.get("instance_kind") or "material",
                        instance_id,
                    ),
                )
        return self.get_instance(instance_id)

    def instance_dir(self, instance_id: str) -> Path:
        return self.instances_dir / instance_id

    def material_state(self, instance_id: str) -> dict:
        """État matériel constaté d'une instance (lecture seule).

        Distingue la création fraîche légitime (fiche « created »,
        aucun fichier : la genèse peut naître) de la perte sur une
        instance existante (elle a vécu — life_state/état
        opérationnel avancé — ou des bases subsistent, et une base
        attendue manque ou est vide). Le runtime refuse alors
        l'ouverture au lieu de recréer une base vide ou une fausse
        genèse ; l'API s'en sert pour le health dégradé.
        """
        instance = self.get_instance(instance_id)
        if instance is None:
            raise KeyError(f"instance inconnue : {instance_id}")
        inst_dir = self.instance_dir(instance_id)
        present, empty, missing = [], [], []
        for name in EXPECTED_DB_FILES:
            path = inst_dir / name
            if path.is_file() and path.stat().st_size > 0:
                present.append(name)
            elif path.is_file():
                empty.append(name)
            else:
                missing.append(name)
        other_files = []
        if inst_dir.is_dir():
            other_files = sorted(
                f.name for f in inst_dir.iterdir()
                if f.is_file() and f.name not in EXPECTED_DB_FILES
                and not f.name.endswith(("-wal", "-shm", "-journal")))
        reasons = []
        if instance["life_state"] != "created":
            reasons.append(f"life_state={instance['life_state']}")
        if instance.get("operational_state") not in (None, "created"):
            reasons.append(
                f"operational_state={instance['operational_state']}")
        if present:
            reasons.append(f"bases présentes: {', '.join(present)}")
        if other_files:
            reasons.append(f"autres fichiers: {', '.join(other_files)}")
        existing = bool(reasons)
        return {
            "instance_id": instance_id,
            "instance_kind": instance.get("instance_kind") or "material",
            "life_state": instance["life_state"],
            "dir": str(inst_dir),
            "present": present,
            "empty": empty,
            "missing": missing,
            "other_files": other_files,
            "existing_evidence": existing,
            "evidence_reasons": reasons,
            "fresh": not existing,
            # Perte = existante mais incomplète. Une fiche fraîche
            # sans bases n'est pas une perte ; une source de
            # référence non plus (elle n'a pas de vie matérielle).
            "degraded": bool(
                existing and (missing or empty)
                and (instance.get("instance_kind") or "material")
                == "material"),
        }

    def close(self) -> None:
        with self._lock:
            if self._closed:
                return
            try:
                self._db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            finally:
                self._db.close()
                self._closed = True

    def __enter__(self) -> "InstanceRegistry":
        self._ensure_open()
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.close()
