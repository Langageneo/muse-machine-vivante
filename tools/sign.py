"""Signature Ed25519 des manifestes et dossiers de preuves (0.19).

Usage :
    python3 -m tools.sign keygen --seed-file CHEMIN   # refuse d'écraser
    python3 -m tools.sign sign-manifest [--manifest MANIFEST.json]
    python3 -m tools.sign verify-manifest [--manifest MANIFEST.json]
    python3 -m tools.sign sign-dossier DOSSIER.json
    python3 -m tools.sign verify-dossier DOSSIER.json [--trusted-key HEX]

La graine privée vient de --seed-file ou de la variable
MUSE_ED25519_SEED_HEX ; sans clé, la signature est refusée
explicitement (code 2), jamais simulée. SHA-256 seul ne prouve pas
l'authenticité : verify distingue intégrité et authenticité, et
l'authenticité exige une clé publique obtenue par un canal
indépendant (--trusted-key).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from transversal.ed25519 import (  # noqa: E402
    ED25519_VERSION, fingerprint, generate_seed, public_key_from_seed,
    seed_from_hex, sign, verify,
)
from transversal.evidence import signing_message, verify_dossier  # noqa: E402


def _load_seed(args) -> bytes:
    if getattr(args, "seed_file", None):
        return seed_from_hex(Path(args.seed_file).read_text(
            encoding="utf-8"))
    env = os.environ.get("MUSE_ED25519_SEED_HEX", "").strip()
    if env:
        return seed_from_hex(env)
    print("REFUS : aucune clé de signature (--seed-file ou "
          "MUSE_ED25519_SEED_HEX). Aucune fausse signature n'est "
          "produite ; SHA-256 seul ne prouve pas l'authenticité.",
          file=sys.stderr)
    raise SystemExit(2)


def _manifest_message(manifest_hash: str) -> bytes:
    return f"NEO-MUSE-MANIFEST-V1:{manifest_hash}".encode("utf-8")


def cmd_keygen(args) -> int:
    path = Path(args.seed_file)
    if path.exists():
        print(f"REFUS : {path} existe déjà, pas d'écrasement.",
              file=sys.stderr)
        return 2
    seed = generate_seed()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(seed.hex() + "\n")
    public = public_key_from_seed(seed)
    print(json.dumps({"public_key": public.hex(),
                      "fingerprint": fingerprint(public),
                      "seed_file": str(path),
                      "note": "graine privée 0600, hors dépôt ; "
                              "publier la clé publique par un canal "
                              "indépendant"}, ensure_ascii=False))
    return 0


def cmd_sign_manifest(args) -> int:
    seed = _load_seed(args)
    manifest_path = Path(args.manifest)
    data = manifest_path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    public = public_key_from_seed(seed)
    payload = {
        "algorithm": "Ed25519",
        "implementation": ED25519_VERSION,
        "manifest_file": manifest_path.name,
        "manifest_sha256": digest,
        "signed_payload": _manifest_message(digest).decode("utf-8"),
        "public_key": public.hex(),
        "public_key_fingerprint": fingerprint(public),
        "signer_label": args.signer_label,
        "signed_at": datetime.now(timezone.utc).isoformat(),
        "signature": sign(seed, _manifest_message(digest)).hex(),
        "note": ("authenticité établie seulement si la clé publique "
                 "est obtenue par un canal indépendant"),
    }
    out = Path(args.out) if args.out else manifest_path.with_suffix(
        ".sig.json")
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2)
                   + "\n", encoding="utf-8")
    print(json.dumps({"signed": str(out), "manifest_sha256": digest,
                      "fingerprint": payload["public_key_fingerprint"]},
                     ensure_ascii=False))
    return 0


def cmd_verify_manifest(args) -> int:
    manifest_path = Path(args.manifest)
    sig_path = (Path(args.out) if args.out
                else manifest_path.with_suffix(".sig.json"))
    if not sig_path.exists():
        print(json.dumps({
            "valid": False, "signature_present": False,
            "authenticity": "non_prouvee_sha256_seul",
            "note": "aucune signature détachée ; SHA-256 seul ne "
                    "prouve pas l'authenticité"}, ensure_ascii=False))
        return 1
    payload = json.loads(sig_path.read_text(encoding="utf-8"))
    digest = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
    hash_ok = digest == payload.get("manifest_sha256")
    try:
        public = bytes.fromhex(payload["public_key"])
        sig_ok = bool(hash_ok and verify(
            public, _manifest_message(digest),
            bytes.fromhex(payload["signature"])))
    except (KeyError, TypeError, ValueError):
        public, sig_ok = b"", False
    trusted = args.trusted_key
    authenticity = ("signature_invalide" if not sig_ok else
                    "prouvee_cle_de_confiance"
                    if trusted and trusted.lower() == public.hex() else
                    "signature_valide_autre_cle" if trusted else
                    "signature_valide_cle_non_epinglee")
    print(json.dumps({
        "valid": bool(hash_ok and sig_ok), "hash_valid": hash_ok,
        "signature_present": True, "signature_valid": sig_ok,
        "public_key_fingerprint": (fingerprint(public)
                                   if len(public) == 32 else None),
        "authenticity": authenticity}, ensure_ascii=False))
    return 0 if hash_ok and sig_ok else 1


def cmd_sign_dossier(args) -> int:
    seed = _load_seed(args)
    path = Path(args.dossier)
    dossier = json.loads(path.read_text(encoding="utf-8"))
    result = verify_dossier(dossier)
    if not result["hash_valid"]:
        print("REFUS : hash du dossier invalide, pas de signature "
              "sur un corps falsifié.", file=sys.stderr)
        return 1
    public = public_key_from_seed(seed)
    message = signing_message(result["actual"])
    dossier["manifest"]["signature"] = {
        "algorithm": "Ed25519", "implementation": ED25519_VERSION,
        "public_key": public.hex(),
        "public_key_fingerprint": fingerprint(public),
        "signer_label": args.signer_label,
        "signed_payload": message.decode("utf-8"),
        "signature": sign(seed, message).hex(),
    }
    dossier["manifest"]["signature_note"] = (
        "signature Ed25519 présente ; authenticité seulement avec "
        "une clé publique obtenue par un canal indépendant")
    path.write_text(json.dumps(dossier, ensure_ascii=False, indent=2)
                    + "\n", encoding="utf-8")
    print(json.dumps({"signed": str(path),
                      "fingerprint": fingerprint(public)},
                     ensure_ascii=False))
    return 0


def cmd_verify_dossier(args) -> int:
    dossier = json.loads(Path(args.dossier).read_text(encoding="utf-8"))
    trusted = (bytes.fromhex(args.trusted_key)
               if args.trusted_key else None)
    result = verify_dossier(dossier, trusted_public_key=trusted)
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["valid"] else 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("keygen"); p.add_argument("--seed-file", required=True)
    p.set_defaults(fn=cmd_keygen)
    for name, fn in (("sign-manifest", cmd_sign_manifest),
                     ("verify-manifest", cmd_verify_manifest)):
        p = sub.add_parser(name)
        p.add_argument("--manifest", default=str(ROOT / "MANIFEST.json"))
        p.add_argument("--out", default=None)
        p.add_argument("--seed-file", default=None)
        p.add_argument("--signer-label", default=None)
        p.add_argument("--trusted-key", default=None)
        p.set_defaults(fn=fn)
    p = sub.add_parser("sign-dossier"); p.add_argument("dossier")
    p.add_argument("--seed-file", default=None)
    p.add_argument("--signer-label", default=None)
    p.set_defaults(fn=cmd_sign_dossier)
    p = sub.add_parser("verify-dossier"); p.add_argument("dossier")
    p.add_argument("--trusted-key", default=None)
    p.set_defaults(fn=cmd_verify_dossier)
    args = parser.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    raise SystemExit(main())
