"""MNEMOS — moteur de mémoire distinct, MUSE 0.17 « Organes NEO MUSE ».

Jusqu'en 0.16, la mémoire vivait dans le store cognition v0.6 et des
événements de journal épars. MNEMOS est le moteur qui la gouverne
explicitement, sans jamais réécrire l'historique :

- **Origine** de chaque mémoire : ``operateur`` (écrite par l'opérateur),
  ``self`` (auto-écrite par l'instance, 0.13), ``relation`` (message
  reçu d'une autre instance, 0.17). L'origine est visible partout,
  y compris dans le contexte présenté au modèle.
- **Ancienneté et saillance** à un instant T : âge exact et saillance
  temporelle (formule 0.12, ingrédients affichés).
- **Disponibilité à instant T reconstructible** : quelles mémoires
  étaient disponibles à T, et pourquoi les autres ne l'étaient pas
  (pas encore enregistrée, oubliée, consolidée dans une autre).
  Reconstruction depuis le journal chaîné append-only + le store
  cognition, compatible avec les instances existantes : aucune
  migration, aucune réécriture rétroactive — une instance ancienne
  sans événement MNEMOS a simplement toutes ses mémoires disponibles
  depuis leur enregistrement.
- **Oubli et consolidation explicites, journalisés, jamais silencieux** :
  oublier une mémoire ne la supprime pas (l'histoire reste lisible) ;
  elle cesse d'être disponible pour les contextes futurs, avec acteur,
  raison et date journalisés (``mnemos_memory_forgotten``). Consolider
  crée une mémoire nouvelle et marque les sources comme consolidées
  dedans (``mnemos_consolidation``) ; les sources restent dans
  l'histoire, indisponibles pour la suite. La consolidation peut être
  écrite par l'instance elle-même (origine ``self``) ou par
  l'opérateur (origine ``operateur``) — l'acteur est toujours nommé.

MNEMOS ne décide pas ce que l'instance doit retenir : il rend la
mémoire gouvernable et traçable. Ce qui est présenté au modèle suit
la disponibilité MNEMOS à l'instant de l'appel, et les exclusions
sont journalisées dans le contexte (provenance), jamais cachées.
"""
from __future__ import annotations

from datetime import datetime, timezone

from .modulation import memory_salience

MNEMOS_VERSION = "mnemos-0.17.0"

ORIGINS = ("operateur", "self", "relation")

#: Provenances du store cognition → origine MNEMOS.
_PROVENANCE_ORIGIN = {
    "self": "self",
    "relation": "relation",
}


def origin_of(memory: dict) -> str:
    return _PROVENANCE_ORIGIN.get(memory.get("provenance"), "operateur")


def parse_instant(value) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        parsed = value
    else:
        try:
            parsed = datetime.fromisoformat(
                str(value).replace("Z", "+00:00"))
        except ValueError:
            return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _event_instant(event: dict, payload_key: str) -> datetime | None:
    payload = event.get("payload") or {}
    return (parse_instant(payload.get(payload_key))
            or parse_instant(event.get("occurred_at")))


def fold_mnemos_events(events: list[dict]) -> dict:
    """Index des événements MNEMOS/relation du journal chaîné."""
    forgotten: dict[str, dict] = {}
    consolidations: list[dict] = []
    consolidated_into: dict[str, dict] = {}
    consolidation_sources: dict[str, list[str]] = {}
    relation_by_memory: dict[str, dict] = {}
    for event in events:
        payload = event.get("payload") or {}
        kind = event.get("type")
        if kind == "mnemos_memory_forgotten":
            forgotten[payload.get("memory_id")] = {
                "memory_id": payload.get("memory_id"),
                "actor": payload.get("actor"),
                "reason": payload.get("reason"),
                "forgotten_at": payload.get("forgotten_at")
                or event.get("occurred_at"),
                "event_id": event.get("event_id"),
            }
        elif kind == "mnemos_consolidation":
            entry = {
                "consolidation_id": payload.get("consolidation_id"),
                "source_memory_ids": list(
                    payload.get("source_memory_ids") or []),
                "new_memory_id": payload.get("new_memory_id"),
                "actor": payload.get("actor"),
                "origin": payload.get("origin"),
                "consolidated_at": payload.get("consolidated_at")
                or event.get("occurred_at"),
                "event_id": event.get("event_id"),
            }
            consolidations.append(entry)
            consolidation_sources[entry["new_memory_id"]] = (
                entry["source_memory_ids"])
            for source_id in entry["source_memory_ids"]:
                consolidated_into[source_id] = entry
        elif kind == "relation_message_received":
            if payload.get("memory_id"):
                relation_by_memory[payload["memory_id"]] = {
                    "message_id": payload.get("message_id"),
                    "sender_instance_id": payload.get(
                        "sender_instance_id"),
                    "sender_name": payload.get("sender_name"),
                    "received_at": payload.get("received_at")
                    or event.get("occurred_at"),
                    "in_reply_to": payload.get("in_reply_to"),
                }
    return {
        "forgotten": forgotten,
        "consolidations": consolidations,
        "consolidated_into": consolidated_into,
        "consolidation_sources": consolidation_sources,
        "relation_by_memory": relation_by_memory,
    }


def mnemos_state(memories: list[dict], events: list[dict], *,
                 at: datetime) -> dict:
    """État MNEMOS reconstructible à l'instant T.

    ``memories`` : toutes les mémoires du store cognition (lecture).
    ``events`` : journal chaîné complet de la lignée. Rien n'est écrit.
    """
    index = fold_mnemos_events(events)
    rows = []
    for memory in memories:
        memory_id = memory.get("memory_id")
        recorded = parse_instant(
            memory.get("recorded_at") or memory.get("created_at"))
        age_seconds = (
            max(0.0, (at - recorded).total_seconds())
            if recorded is not None else None)
        forgotten = index["forgotten"].get(memory_id)
        forgotten_at = (
            parse_instant(forgotten["forgotten_at"]) if forgotten else None)
        consolidation = index["consolidated_into"].get(memory_id)
        consolidated_at = (
            parse_instant(consolidation["consolidated_at"])
            if consolidation else None)

        if recorded is None or recorded > at:
            available, reason = False, "pas_encore_enregistree"
        elif forgotten_at is not None and forgotten_at <= at:
            available, reason = False, "oubliee"
        elif consolidated_at is not None and consolidated_at <= at:
            available, reason = False, "consolidee"
        else:
            available, reason = True, "disponible"

        rows.append({
            "memory_id": memory_id,
            "kind": memory.get("kind"),
            "content": memory.get("content"),
            "importance": memory.get("importance"),
            "provenance": memory.get("provenance"),
            "origin": origin_of(memory),
            "recorded_at": memory.get("recorded_at"),
            "occurred_at": memory.get("occurred_at"),
            "age_seconds": (round(age_seconds, 3)
                            if age_seconds is not None else None),
            "age_days": (round(age_seconds / 86400.0, 6)
                         if age_seconds is not None else None),
            "salience": memory_salience(
                importance=memory.get("importance"),
                kind=memory.get("kind"), age_seconds=age_seconds),
            "available_at_t": available,
            "availability_reason": reason,
            "forgotten": forgotten,
            "consolidated_into": (
                consolidation["new_memory_id"] if consolidation else None),
            "consolidation_of": index["consolidation_sources"].get(
                memory_id, []),
            "relation": index["relation_by_memory"].get(memory_id),
            "supersedes": memory.get("supersedes"),
        })
    rows.sort(key=lambda r: (str(r.get("recorded_at") or ""),
                             str(r.get("memory_id") or "")))
    by_origin = {origin: 0 for origin in ORIGINS}
    available_by_origin = {origin: 0 for origin in ORIGINS}
    for row in rows:
        by_origin[row["origin"]] += 1
        if row["available_at_t"]:
            available_by_origin[row["origin"]] += 1
    return {
        "version": MNEMOS_VERSION,
        "at": at.astimezone(timezone.utc).isoformat(),
        "memories": rows,
        "counts": {
            "total": len(rows),
            "available_at_t": sum(1 for r in rows if r["available_at_t"]),
            "by_origin": by_origin,
            "available_by_origin": available_by_origin,
            "forgotten": len(index["forgotten"]),
            "consolidations": len(index["consolidations"]),
        },
        "consolidations": index["consolidations"],
        "note": ("disponibilité reconstructible à T depuis le journal "
                 "chaîné ; oublier/consolider ne supprime jamais "
                 "l'histoire, seulement la disponibilité future"),
    }


def available_memory_ids(state: dict) -> set[str]:
    return {r["memory_id"] for r in state["memories"]
            if r["available_at_t"]}


def excluded_summary(state: dict, *, limit: int = 50) -> dict:
    """Exclusions à journaliser dans le contexte (jamais silencieuses)."""
    excluded = [
        {"memory_id": r["memory_id"],
         "reason": r["availability_reason"],
         "origin": r["origin"],
         **({"actor": r["forgotten"]["actor"],
             "forgotten_at": r["forgotten"]["forgotten_at"]}
            if r["availability_reason"] == "oubliee" and r["forgotten"]
            else {}),
         **({"consolidated_into": r["consolidated_into"]}
            if r["availability_reason"] == "consolidee" else {})}
        for r in state["memories"]
        if not r["available_at_t"]
        and r["availability_reason"] != "pas_encore_enregistree"
    ]
    return {
        "version": MNEMOS_VERSION,
        "at": state["at"],
        "counts": state["counts"],
        "excluded_total": len(excluded),
        "excluded": excluded[:limit],
        "note": ("mémoires indisponibles à cet instant (oubli ou "
                 "consolidation explicites et journalisés) ; elles "
                 "restent dans l'histoire, hors du contexte présenté"),
    }


def parse_consolidation(text: str) -> dict:
    """Valide le choix de consolidation de l'instance.

    Même esprit que la mémoire auto-écrite 0.13 : consolider ou non
    appartient à l'instance ; texte conservé tel quel ; invalide =
    erreur explicite, rien d'inventé.
    """
    from .autonomy import _parse_json_object
    from .llm_gateway import LLMError

    data = _parse_json_object(
        text, '{"consolider": true, "contenu": …, "importance": 1..5} '
              'ou {"consolider": false}')
    unknown = sorted(set(data) - {"consolider", "contenu", "importance",
                                  "raison"})
    if unknown:
        raise LLMError("invalid_response",
                       f"réponse du modèle : champs inconnus {unknown}")
    consolider = data.get("consolider")
    if not isinstance(consolider, bool):
        raise LLMError(
            "invalid_response",
            "réponse du modèle : « consolider » booléen requis")
    raison = data.get("raison")
    if raison is not None:
        if not isinstance(raison, str) or len(raison) > 1000:
            raise LLMError(
                "invalid_response",
                "réponse du modèle : « raison » texte ≤ 1000 caractères")
        raison = raison.strip() or None
    if not consolider:
        if data.get("contenu") not in (None, ""):
            raise LLMError(
                "invalid_response",
                "réponse du modèle incohérente : consolider=false "
                "avec un contenu")
        return {"consolider": False, "contenu": None,
                "importance": None, "raison": raison}
    contenu = data.get("contenu")
    if not isinstance(contenu, str) or not contenu.strip():
        raise LLMError(
            "invalid_response",
            "réponse du modèle : « contenu » absent ou vide alors "
            "que consolider=true")
    if len(contenu) > 4000:
        raise LLMError(
            "invalid_response",
            "réponse du modèle : « contenu » dépasse 4000 caractères")
    importance = data.get("importance")
    if (isinstance(importance, bool) or not isinstance(importance, int)
            or not 1 <= importance <= 5):
        raise LLMError(
            "invalid_response",
            "réponse du modèle : « importance » entier entre 1 et 5 "
            "requis (choisie par l'instance)")
    return {"consolider": True, "contenu": contenu,
            "importance": importance, "raison": raison}
