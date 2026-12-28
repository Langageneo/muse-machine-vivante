"""Horloge unique injectable de MUSE 0.10.

Une instance vit soit en temps réel (UTC système), soit en temps virtuel
contrôlé : l'instant courant est figé et n'avance que par ``advance()``
explicite. C'est ce qui rend les expériences reproductibles : même départ,
mêmes avances, mêmes décisions attendues. Aucun thread ne fait avancer
l'horloge virtuelle.
"""
from __future__ import annotations

import math
import threading
import time
from datetime import datetime, timedelta, timezone


def _parse_instant(value: datetime | str) -> datetime:
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if not isinstance(value, datetime):
        raise TypeError("instant attendu : datetime ou chaîne ISO 8601")
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("les instants doivent porter un fuseau horaire")
    return value.astimezone(timezone.utc)


class VirtualClock:
    """Horloge d'instance : mode ``real`` ou ``virtual``.

    En mode virtuel, ``monotonic()`` mesure les secondes virtuelles écoulées
    depuis la création (ou la restauration) et avance exactement comme
    ``now()``. En mode réel, ce sont l'horloge système UTC et
    ``time.monotonic()``.
    """

    MODES = ("real", "virtual")

    def __init__(self, start: datetime | str | None = None, mode: str = "virtual"):
        if mode not in self.MODES:
            raise ValueError(f"mode d'horloge inconnu : {mode!r} (real|virtual)")
        self._lock = threading.RLock()
        self._mode = mode
        if start is None:
            start = datetime.now(timezone.utc)
        self._virtual_now = _parse_instant(start)
        self._virtual_monotonic = 0.0

    @property
    def mode(self) -> str:
        return self._mode

    def now(self) -> datetime:
        with self._lock:
            if self._mode == "real":
                return datetime.now(timezone.utc)
            return self._virtual_now

    def now_iso(self) -> str:
        return self.now().isoformat()

    def monotonic(self) -> float:
        with self._lock:
            if self._mode == "real":
                return time.monotonic()
            return self._virtual_monotonic

    def advance(self, seconds: float = 0, hours: float = 0, days: float = 0) -> datetime:
        """Avance le temps virtuel. Interdit en mode réel et en négatif."""
        total = float(seconds) + 3600.0 * float(hours) + 86400.0 * float(days)
        if not math.isfinite(total):
            raise ValueError("avance temporelle non finie interdite")
        if total < 0:
            raise ValueError("le temps virtuel ne recule jamais")
        with self._lock:
            if self._mode != "virtual":
                raise ValueError("advance() exige le mode virtuel")
            self._virtual_now = self._virtual_now + timedelta(seconds=total)
            self._virtual_monotonic += total
            return self._virtual_now

    def set_mode(self, mode: str) -> None:
        if mode not in self.MODES:
            raise ValueError(f"mode d'horloge inconnu : {mode!r} (real|virtual)")
        with self._lock:
            if mode == self._mode:
                return
            if mode == "virtual":
                # On fige l'instant réel courant comme point de départ virtuel.
                self._virtual_now = datetime.now(timezone.utc)
                self._virtual_monotonic = 0.0
            self._mode = mode

    def state(self) -> dict:
        with self._lock:
            return {
                "mode": self._mode,
                "now_iso": self.now_iso(),
                "monotonic": self.monotonic(),
            }

    @classmethod
    def from_state(cls, state: dict) -> "VirtualClock":
        if not isinstance(state, dict):
            raise TypeError("état d'horloge attendu : dict")
        clock = cls(start=state.get("now_iso"), mode=state.get("mode", "virtual"))
        monotonic = state.get("monotonic", 0.0)
        if isinstance(monotonic, (int, float)) and math.isfinite(float(monotonic)):
            clock._virtual_monotonic = max(0.0, float(monotonic))
        return clock
