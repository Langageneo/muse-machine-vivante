"""Modulation temporelle versionnée de MUSE 0.12 « Le temps causal ».

Active par défaut pour les NOUVELLES instances (kill-switch conservé,
choix explicite on/off à la création pour les ablations) ; les instances
existantes gardent leur configuration, jamais réécrite en silence.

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

POLICY_VERSION = "temporal-modulation-0.12.0"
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


# ---------------------------------------------------------------------------
# 0.12 — le temps comme quantité causale dans la représentation.
# Mécanisme implémenté (à distinguer du comportement, qui reste à observer) :
# ces fonctions transforment des quantités — saillance des mémoires selon
# leur âge, pression d'échéance calculée, temporal_fit effectif des
# candidats selon l'état temporel réel. Elles n'écrivent AUCUN texte de
# consigne et ne désignent aucune réponse attendue : aucun action_id,
# aucune stratégie n'est privilégiée par construction verbale.
# ---------------------------------------------------------------------------

#: Demi-vie de saillance (jours) par type de mémoire. Les corrections
#: persistent plus longtemps que les faits de projet : c'est un choix de
#: mécanisme explicite, versionné ici, pas une vérité apprise.
SALIENCE_TAU_DAYS = {
    "correction": 180.0,
    "preference": 120.0,
    "experience": 90.0,
    "project": 60.0,
}
SALIENCE_TAU_DEFAULT_DAYS = 45.0
DEADLINE_PRESSURE_HORIZON_SECONDS = 7 * 86400.0


def memory_salience(*, importance, kind, age_seconds) -> dict:
    """Saillance temporelle = (importance/5) × exp(-âge/tau(kind)).

    Retourne la valeur et ses ingrédients, pour journalisation complète.
    """
    tau_days = SALIENCE_TAU_DAYS.get(str(kind), SALIENCE_TAU_DEFAULT_DAYS)
    age_days = max(0.0, float(age_seconds or 0.0)) / 86400.0
    imp = max(0.0, min(5.0, float(importance or 0))) / 5.0
    value = imp * math.exp(-age_days / tau_days)
    return {
        "salience": round(value, 6),
        "age_days": round(age_days, 6),
        "tau_days": tau_days,
        "importance_factor": round(imp, 6),
        "formula": "importance/5 * exp(-age_days/tau_days)",
    }


def deadline_pressure(*, seconds_remaining, overdue=False) -> float:
    """Pression calculée depuis la distance réelle à l'échéance.

    1 si dépassée, décroît linéairement jusqu'à 0 à l'horizon (7 jours).
    Complète la pression TDI-002 (on prend le maximum des deux, journalisé).
    """
    if overdue:
        return 1.0
    if seconds_remaining is None:
        return 0.0
    remaining = float(seconds_remaining)
    if remaining <= 0:
        return 1.0
    return round(_clamp01(
        1.0 - remaining / DEADLINE_PRESSURE_HORIZON_SECONDS, "pressure"), 6)


def effective_temporal_fit(candidate: dict, *, pressure: float,
                           absence_seconds: float = 0.0) -> dict:
    """temporal_fit effectif, calculé depuis l'état temporel réel.

    charge = clamp01(0,7×pression + 0,3×absence/7j)
    horizon = charge×present_relevance + (1-charge)×history_relevance
    fit_effectif = 0,5×fit_d'origine + 0,5×horizon

    Quand la pression monte, l'horizon penche vers le présent ; quand elle
    tombe, vers l'histoire. Formule générique : elle ne connaît ni les
    action_id ni la réponse attendue d'aucune expérience.
    """
    base = _clamp01(candidate.get("temporal_fit", 0.5), "temporal_fit")
    present = _clamp01(candidate.get("present_relevance", 0.0),
                       "present_relevance")
    history = _clamp01(candidate.get("history_relevance", 0.0),
                       "history_relevance")
    absence_factor = _clamp01(
        max(0.0, float(absence_seconds or 0.0)) / (7 * 86400.0), "absence")
    load = _clamp01(0.7 * _clamp01(pressure, "pressure")
                    + 0.3 * absence_factor, "load")
    horizon = _clamp01(load * present + (1.0 - load) * history, "horizon")
    effective = _clamp01(0.5 * base + 0.5 * horizon, "effective_fit")
    return {
        "temporal_fit_original": base,
        "temporal_fit_effective": round(effective, 6),
        "temporal_load": round(load, 6),
        "horizon_fit": round(horizon, 6),
        "absence_factor": round(absence_factor, 6),
        "formula": ("0.5*fit_origine + 0.5*(charge*present + "
                    "(1-charge)*history) ; charge=0.7*pression+0.3*absence/7j"),
    }
