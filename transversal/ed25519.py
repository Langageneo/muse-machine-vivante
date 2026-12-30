"""Ed25519 pur Python (RFC 8032), bibliothèque standard uniquement.

0.19 : ni ``cryptography`` ni ``nacl`` ne sont installés dans le
laboratoire et le projet interdit les dépendances lourdes ; OpenSSL CLI
existe mais un appel subprocess pour signer serait fragile et non
portable (a-Shell). Cette implémentation n'utilise que ``hashlib``
(SHA-512) et l'arithmétique entière, en coordonnées étendues de la
courbe tordue d'Edwards. Elle est vérifiée par les vecteurs de test
RFC 8032 §7.1 et par interopérabilité OpenSSL (tests + démonstration).

Limites honnêtes : pas de protection contre les canaux auxiliaires
(temps non constant) — adaptée à la signature de manifestes/dossiers
du laboratoire, pas à un HSM. La graine privée (32 octets) n'est
jamais journalisée ni écrite par ce module ; sans graine, la signature
est refusée explicitement, jamais simulée.

Rappel : SHA-256 seul ne prouve pas l'authenticité — il détecte une
modification non recalculée. Seule une signature vérifiée avec une clé
publique obtenue par un canal indépendant authentifie l'émetteur.
"""
from __future__ import annotations

import hashlib
import secrets

ED25519_VERSION = "ed25519-pur-python-rfc8032-0.19.0"

_P = 2 ** 255 - 19
_L = 2 ** 252 + 27742317777372353535851937790883648493
_D = (-121665 * pow(121666, _P - 2, _P)) % _P
_I = pow(2, (_P - 1) // 4, _P)


def _xrecover(y: int) -> int:
    xx = (y * y - 1) * pow(_D * y * y + 1, _P - 2, _P) % _P
    x = pow(xx, (_P + 3) // 8, _P)
    if (x * x - xx) % _P != 0:
        x = x * _I % _P
    if (x * x - xx) % _P != 0:
        raise ValueError("point hors courbe")
    if x % 2 != 0:
        x = _P - x
    return x


_BY = 4 * pow(5, _P - 2, _P) % _P
_BX = _xrecover(_BY)
# Coordonnées étendues (X, Y, Z, T), x=X/Z, y=Y/Z, T=XY/Z.
_IDENTITY = (0, 1, 1, 0)
_BASE = (_BX, _BY, 1, _BX * _BY % _P)


def _add(Pt, Qt):
    x1, y1, z1, t1 = Pt
    x2, y2, z2, t2 = Qt
    a = (y1 - x1) * (y2 - x2) % _P
    b = (y1 + x1) * (y2 + x2) % _P
    c = 2 * _D * t1 * t2 % _P
    d = 2 * z1 * z2 % _P
    e, f, g, h = (b - a) % _P, (d - c) % _P, (d + c) % _P, (b + a) % _P
    return (e * f % _P, g * h % _P, f * g % _P, e * h % _P)


def _scalarmult(Pt, e: int):
    if e == 0:
        return _IDENTITY
    q = _scalarmult(Pt, e // 2)
    q = _add(q, q)
    if e & 1:
        q = _add(q, Pt)
    return q


def _encode_point(Pt) -> bytes:
    x, y, z, _t = Pt
    zinv = pow(z, _P - 2, _P)
    ax, ay = x * zinv % _P, y * zinv % _P
    bits = [(ay >> i) & 1 for i in range(255)] + [ax & 1]
    return bytes(sum(bits[i * 8 + j] << j for j in range(8))
                 for i in range(32))


def _decode_point(data: bytes):
    if len(data) != 32:
        raise ValueError("point encodé : 32 octets requis")
    y = int.from_bytes(data, "little") & ((1 << 255) - 1)
    sign = data[31] >> 7
    if y >= _P:
        raise ValueError("coordonnée y non canonique (>= p)")
    x = _xrecover(y)
    if x & 1 != sign:
        x = _P - x
    if sign and x == 0:
        raise ValueError("encodage invalide : x=0 avec bit de signe")
    return (x, y, 1, x * y % _P)


def _is_identity(Pt) -> bool:
    x, y, z, _t = Pt
    return x % _P == 0 and (y - z) % _P == 0


def _hint(data: bytes) -> int:
    return int.from_bytes(hashlib.sha512(data).digest(), "little")


def _clamp(h: bytes) -> int:
    a = int.from_bytes(h[:32], "little")
    a &= (1 << 254) - 8
    a |= 1 << 254
    return a


def generate_seed() -> bytes:
    """Graine privée de 32 octets (secrets). À conserver hors dépôt."""
    return secrets.token_bytes(32)


def public_key_from_seed(seed: bytes) -> bytes:
    if not isinstance(seed, (bytes, bytearray)) or len(seed) != 32:
        raise ValueError("graine Ed25519 : 32 octets requis ; "
                         "sans clé, aucune signature n'est produite")
    h = hashlib.sha512(bytes(seed)).digest()
    return _encode_point(_scalarmult(_BASE, _clamp(h)))


def sign(seed: bytes, message: bytes) -> bytes:
    """Signature Ed25519 déterministe (RFC 8032) de ``message``."""
    if not isinstance(seed, (bytes, bytearray)) or len(seed) != 32:
        raise ValueError("graine Ed25519 : 32 octets requis ; "
                         "refus explicite de signer sans clé")
    if not isinstance(message, (bytes, bytearray)):
        raise TypeError("message : bytes requis")
    message = bytes(message)
    h = hashlib.sha512(bytes(seed)).digest()
    a = _clamp(h)
    public = _encode_point(_scalarmult(_BASE, a))
    r = _hint(h[32:] + message) % _L
    r_point = _encode_point(_scalarmult(_BASE, r))
    k = _hint(r_point + public + message) % _L
    s = (r + k * a) % _L
    return r_point + s.to_bytes(32, "little")


def verify(public_key: bytes, message: bytes, signature: bytes) -> bool:
    """Vérification stricte : [S]B = R + [k]A, S < L, points canoniques,
    clé et R d'ordre non petit. Retourne False (jamais d'exception)
    pour toute signature/clé malformée."""
    try:
        if len(public_key) != 32 or len(signature) != 64:
            return False
        if not isinstance(message, (bytes, bytearray)):
            return False
        message = bytes(message)
        a_point = _decode_point(bytes(public_key))
        r_point = _decode_point(bytes(signature[:32]))
        s = int.from_bytes(signature[32:], "little")
        if s >= _L:
            return False
        # Rejet des points de petit ordre (clé ou R forgés).
        if _is_identity(_scalarmult(a_point, 8)):
            return False
        if _is_identity(_scalarmult(r_point, 8)):
            return False
        k = _hint(bytes(signature[:32]) + bytes(public_key)
                  + message) % _L
        left = _scalarmult(_BASE, s)
        right = _add(r_point, _scalarmult(a_point, k))
        # Égalité projective : X1*Z2 == X2*Z1 et Y1*Z2 == Y2*Z1.
        return ((left[0] * right[2] - right[0] * left[2]) % _P == 0
                and (left[1] * right[2] - right[1] * left[2]) % _P == 0)
    except (ValueError, TypeError):
        return False


def fingerprint(public_key: bytes) -> str:
    """Empreinte courte de clé publique (SHA-256 tronqué, affichage)."""
    if len(public_key) != 32:
        raise ValueError("clé publique Ed25519 : 32 octets requis")
    return hashlib.sha256(bytes(public_key)).hexdigest()[:32]


def seed_from_hex(text: str) -> bytes:
    try:
        seed = bytes.fromhex(text.strip())
    except (ValueError, AttributeError) as exc:
        raise ValueError("graine hexadécimale invalide") from exc
    if len(seed) != 32:
        raise ValueError("graine Ed25519 : 64 caractères hexadécimaux "
                         "(32 octets) requis")
    return seed
