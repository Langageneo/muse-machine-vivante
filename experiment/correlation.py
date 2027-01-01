"""Identifiant de corrélation commun MUSE 0.24, sémantique 0.25.

Un ``correlation_id`` naît à chaque opération de vie et traverse tous
les organes touchés (journal, identity, provenance, CHRONOS, TDI).
``causation_id`` désigne un événement journalisé antérieur relié à
celui-ci par le mécanisme, et ``causation_kind`` dit honnêtement de
quel lien il s'agit — la définition ne dépasse plus le mécanisme
(validation indépendante du 2026-12-31) :

- ``declenchement_direct`` : déclenchement direct prouvé par le code.
  L'événement fille est construit depuis le contenu de l'événement
  désigné : sortie modèle parsée/validée (ou rejetée au parsing)
  donnant décision, action libre, mémoire auto-écrite, énoncé de
  soi, consolidation, message RELATION composé ; ou délivrance
  mécanique du message RELATION envoyé vers sa réception.
- ``precedent_intra_operation`` : précédent événement journalisé de
  la même opération. Lien de succession d'orchestration seulement :
  l'événement désigné précède dans le fil, rien ne prouve qu'il a
  produit celui-ci (ex. snapshot de soi avant l'appel modèle).
- ``orchestration`` : parent d'orchestration explicite posé par la
  machine (ex. ``time_advanced`` parent de ``absence_detected`` et
  ``resumed_after_absence``) ; ``parent_id`` et ``causation_id``
  désignent alors le même événement, sans contradiction.
- ``null`` : aucun événement désigné (premier événement du fil, fait
  isolé, événement antérieur à 0.24). Aucune reconstruction
  rétroactive n'est présentée comme un fil réel.

Aucun de ces liens n'est une causalité comportementale ou
scientifique : traçabilité technique seulement, distincte aussi de
la succession temporelle (révision / prev_hash).
"""
from __future__ import annotations

import uuid

CORRELATION_VERSION = "correlation-0.25.0"

# Organes effectivement alimentés par _feed_fact à chaque fait.
ORGANS_FED = ("journal", "identity", "provenance", "chronos",
              "tdi001", "tdi002_conditionnel")

CAUSATION_KINDS = (
    "declenchement_direct",
    "precedent_intra_operation",
    "orchestration",
)

CAUSATION_KIND_DEFINITIONS = {
    "declenchement_direct": (
        "déclenchement direct prouvé : événement construit depuis le "
        "contenu de l'événement désigné (sortie modèle parsée ou "
        "rejetée, délivrance RELATION)"),
    "precedent_intra_operation": (
        "précédent événement journalisé de la même opération : "
        "succession d'orchestration, production non prouvée"),
    "orchestration": (
        "parent d'orchestration explicite posé par la machine ; "
        "parent_id et causation_id coïncident"),
}

NOTE_HISTORIQUE = ("événement antérieur à 0.24 : sans corrélation "
                   "(null), fil non reconstruit rétroactivement")
NOTE_CAUSATION = (
    "causation_id + causation_kind : declenchement_direct = "
    "construit depuis le contenu désigné ; "
    "precedent_intra_operation = précédent du fil, production non "
    "prouvée ; orchestration = parent explicite de la machine. "
    "La succession (révision/prev_hash) seule ne prouve aucune "
    "causalité, et aucun de ces liens n'est une causalité "
    "comportementale ou scientifique")


def new_correlation_id() -> str:
    return str(uuid.uuid4())


def trace_block(correlation_id, causation_id, operation,
                causation_kind=None, parent_correlation_id=None,
                link=None):
    # parent_correlation_id/link (0.25 scope) : fil distinct relié
    # par un lien nommé au fil englobant — relié, jamais fusionné.
    if causation_id is None:
        causation_kind = None
    elif causation_kind not in CAUSATION_KINDS:
        raise ValueError(
            f"causation_kind inconnu : {causation_kind!r} "
            f"(valides : {', '.join(CAUSATION_KINDS)}, ou null sans "
            "causation_id)")
    return {
        "version": CORRELATION_VERSION,
        "correlation_id": correlation_id,
        "causation_id": causation_id,
        "causation_kind": causation_kind,
        "parent_correlation_id": parent_correlation_id,
        "link": link,
        "operation": operation,
        "organs_fed": list(ORGANS_FED),
        "note": NOTE_CAUSATION,
    }
