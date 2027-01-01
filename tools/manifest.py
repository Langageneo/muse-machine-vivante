"""Génération et vérification du MANIFEST.json de MUSE 0.25.1.

Le manifeste couvre 100 % des fichiers livrés (code, docs, tests, seed),
hors données runtime (data/, bases SQLite/WAL/SHM, caches) et hors lui-même.

Usage :
    python3 -m tools.manifest generate   # (ré)écrit MANIFEST.json
    python3 -m tools.manifest verify     # vérifie, code de sortie 1 si écart
"""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST_PATH = ROOT / "MANIFEST.json"
VERSION = "0.25.1"

EXCLUDED_DIRS = {"__pycache__", ".git", ".venv", "venv"}
EXCLUDED_SUFFIXES = (".sqlite", ".sqlite-wal", ".sqlite-shm", ".db", ".pyc", ".bak", ".b64")
EXCLUDED_NAMES = {"MANIFEST.json", "MANIFEST.sig.json", ".DS_Store"}  # signature détachée hors couverture (circulaire sinon)


def _is_delivered(path: Path) -> bool:
    rel = path.relative_to(ROOT)
    # 0.18 : seul le data/ racine (runtime) est exclu ; les données
    # scientifiques publiques docs/dossier/data/ sont couvertes.
    if rel.parts and rel.parts[0] == "data":
        return False
    if any(part in EXCLUDED_DIRS for part in rel.parts):
        return False
    if path.name in EXCLUDED_NAMES:
        return False
    if path.name == ".env" or (
            path.name.startswith(".env.") and path.name != ".env.example"):
        return False
    name = path.name
    if name.endswith(EXCLUDED_SUFFIXES) or ".pre" in name:
        return False
    return path.is_file()


def delivered_files() -> list[Path]:
    return sorted(p for p in ROOT.rglob("*") if _is_delivered(p))


def _entry(path: Path) -> dict:
    data = path.read_bytes()
    return {
        "path": path.relative_to(ROOT).as_posix(),
        "size_bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def build_manifest() -> dict:
    files = [_entry(p) for p in delivered_files()]
    return {
        "project": "MUSE",
        "version": VERSION,
        "title": "MUSE 0.25.1 « Réparations corrélation et vie continue dense » — Machine vivante & Observatoire",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "coverage": "100% des fichiers livrés hors données runtime et hors MANIFEST.json lui-même",
        "file_count": len(files),
        "total_bytes": sum(f["size_bytes"] for f in files),
        "files": files,
    }


def generate() -> dict:
    manifest = build_manifest()
    MANIFEST_PATH.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return manifest


def verify() -> list[str]:
    """Retourne la liste des écarts (vide = manifeste exact)."""
    if not MANIFEST_PATH.exists():
        return ["MANIFEST.json absent"]
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    listed = {f["path"]: f for f in manifest.get("files", [])}
    actual = {e["path"]: e for e in (_entry(p) for p in delivered_files())}
    problems: list[str] = []
    for path in sorted(set(listed) - set(actual)):
        problems.append(f"listé mais absent: {path}")
    for path in sorted(set(actual) - set(listed)):
        problems.append(f"présent mais non listé: {path}")
    for path in sorted(set(listed) & set(actual)):
        if listed[path]["sha256"] != actual[path]["sha256"]:
            problems.append(f"hash différent: {path}")
        elif listed[path]["size_bytes"] != actual[path]["size_bytes"]:
            problems.append(f"taille différente: {path}")
    return problems


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    command = argv[0] if argv else "verify"
    if command == "generate":
        manifest = generate()
        print(f"MANIFEST.json généré: {manifest['file_count']} fichiers, "
              f"{manifest['total_bytes']} octets")
        return 0
    if command == "verify":
        problems = verify()
        if problems:
            print("MANIFEST NON CONFORME:")
            for problem in problems:
                print(f"  - {problem}")
            return 1
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        print(f"MANIFEST conforme: {manifest['file_count']} fichiers vérifiés")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
