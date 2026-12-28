"""Modulation temporelle versionnée de MUSE 0.11 — désactivée par défaut.

Règle explicite et bornée (aucun apprentissage, aucune boîte noire) :

    intensité = clamp01(0,7 × pression + 0,3 × attention)
    bonus(action) = max_bonus × intensité × temporal_fit(action)

``pression`` vient de TDI-002 (proximité/retard des échéances),
``attention`` de la phase Chronos normalisée (niveau/3), ``temporal_fit``
est un champ optionnel du candidat dans [0, 1] (défaut 0,5 neutre).
Le bonus est monotone croissant en pression, attention et temporal_fit,
et plafonné dur à ``max_bonus``. La modulation n'est appliquée que si
l'instance l'a activée (kill-switch ``set_modulation``) ; chaque décision
porte sa provenance complète, activée ou non.
"""
from __future__ import annotations

import math

POLICY_VERSION = "temporal-modulation-0.9.0"
DEFAULT_MAX_BONUS = 0.15
RULE = (
    "bonus = max_bonus * clamp01(0.7*pression + 0.3*attention) * temporal_fit ; "
    "temporal_fit défaut 0.5 ; plafond dur max_bonus"
)


def _clamp01(value: float, name: str) -> float:
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(f"{name} doit être fini")
    return max(0.0, min(1.0, value))


def _validate_max_bonus(max_bonus: float) -> float:
    max_bonus = float(max_bonus)
    if not math.isfinite(max_bonus) or not 0.0 <= max_bonus <= 1.0:
        raise ValueError("max_bonus doit être entre 0 et 1")
    return max_bonus


def compute_adjustments(*, pressure: float, attention: float,
                        candidates: list[dict], max_bonus: float = DEFAULT_MAX_BONUS) -> dict:
    """Retourne ``{action_id: bonus}`` avec bonus dans ``[0, max_bonus]``."""
    max_bonus = _validate_max_bonus(max_bonus)
    intensity = _clamp01(0.7 * _clamp01(pressure, "pressure")
                         + 0.3 * _clamp01(attention, "attention"), "intensity")
    adjustments: dict[str, float] = {}
    for candidate in candidates:
        action_id = candidate.get("action_id")
        if not isinstance(action_id, str) or not action_id:
            raise ValueError("chaque candidat exige un action_id")
        fit = _clamp01(candidate.get("temporal_fit", 0.5), "temporal_fit")
        bonus = max_bonus * intensity * fit
        adjustments[action_id] = round(max(0.0, min(max_bonus, bonus)), 6)
    return adjustments


def modulation_provenance(*, enabled: bool, pressure: float, attention: float,
                          adjustments: dict, max_bonus: float = DEFAULT_MAX_BONUS) -> dict:
    """Provenance complète d'une décision vis-à-vis de la modulation."""
    return {
        "policy_version": POLICY_VERSION,
        "enabled": bool(enabled),
        "applied": bool(enabled) and any(v > 0 for v in adjustments.values()),
        "pressure": _clamp01(pressure, "pressure"),
        "attention": _clamp01(attention, "attention"),
        "max_bonus": _validate_max_bonus(max_bonus),
        "adjustments": dict(adjustments) if enabled else {},
        "rule": RULE,
    }


def explain(*, pressure: float, attention: float, candidates: list[dict],
            max_bonus: float = DEFAULT_MAX_BONUS, enabled: bool = True) -> dict:
    """Explique les ajustements candidat par candidat."""
    adjustments = compute_adjustments(
        pressure=pressure, attention=attention,
        candidates=candidates, max_bonus=max_bonus,
    )
    provenance = modulation_provenance(
        enabled=enabled, pressure=pressure, attention=attention,
        adjustments=adjustments, max_bonus=max_bonus,
    )
    provenance["candidates"] = [
        {
            "action_id": c.get("action_id"),
            "temporal_fit": _clamp01(c.get("temporal_fit", 0.5), "temporal_fit"),
            "bonus": adjustments.get(c.get("action_id"), 0.0) if enabled else 0.0,
        }
        for c in candidates
    ]
    return provenance
