"""RELATION — instances qui se parlent, MUSE 0.17 « Organes NEO MUSE ».

Jusqu'en 0.16, chaque instance vivait seule : dialogue avec
l'opérateur, travaux, conséquences — mais aucune autre instance dans
son histoire. RELATION ouvre le canal entre instances, structuré et
sans injection cachée :

- L'instance émettrice compose elle-même son message (appel modèle
  réel journalisé, purpose ``relation_compose``) ; la machine ne
  rédige rien à sa place et ne suggère ni contenu ni ton. L'opérateur
  peut donner un objectif de dialogue (``note``), présenté comme tel,
  comme pour les travaux 0.13 — dialogue oui, script non.
- Le message est journalisé des DEUX côtés, dans le journal chaîné
  append-only de chaque instance : ``relation_message_sent`` chez
  l'émettrice, ``relation_message_received`` chez la destinataire,
  avec le même ``message_id`` et l'identité émettrice attribuée
  (instance, nom, modèle). Aucun message anonyme, aucun canal caché.
  Causation portée (0.25) : ``sent`` désigne l'appel modèle de
  composition dont le message parsé est issu, ``received`` désigne
  l'événement ``sent`` (délivrance mécanique du contenu), tous deux
  ``causation_kind="declenchement_direct"`` ; le payload reçu porte
  aussi ``sent_event_id``.
- Pour la destinataire, le message reçu est un événement de vie
  attribué et une mémoire d'origine ``relation`` (MNEMOS) : il entre
  dans ses contextes futurs comme donnée observée, jamais comme
  instruction (garde anti-injection du contexte, inchangée).
- Les relations sont persistantes et dérivées du journal : qui,
  quand, combien de messages dans chaque sens, premier/dernier
  échange. Rien n'est stocké hors des journaux chaînés des deux
  instances ; un clone emporte son histoire de relation copiée.

Ce module porte le schéma du message et la lecture (fold) des
relations depuis un journal. L'envoi effectif (composition par le
modèle, double journalisation, mémoire destinataire) vit dans
``integration.runtime.InstanceRuntime.send_relation_message``.
"""
from __future__ import annotations

from .autonomy import _parse_json_object
from .llm_gateway import LLMError

RELATION_VERSION = "relation-0.17.0"

RELATION_MESSAGE_SCHEMA = {
    "type": "object",
    "required": ["message"],
    "properties": {
        "message": {"type": "string", "maxLength": 4000},
        "intention": {"type": "string", "maxLength": 1000},
    },
    "additionalProperties": False,
}


def parse_relation_message(text: str) -> dict:
    """Valide le message composé par l'instance émettrice.

    Texte conservé tel quel (blancs de bord retirés pour le champ
    court ``intention`` seulement ; le message est conservé verbatim).
    Invalide = ``LLMError`` explicite, aucun message inventé, rien
    n'est délivré.
    """
    data = _parse_json_object(
        text, '{"message": "<ton message, en français>", '
              '"intention": "<optionnel>"}')
    unknown = sorted(set(data) - {"message", "intention"})
    if unknown:
        raise LLMError("invalid_response",
                       f"réponse du modèle : champs inconnus {unknown}")
    message = data.get("message")
    if not isinstance(message, str) or not message.strip():
        raise LLMError(
            "invalid_response",
            "réponse du modèle : « message » absent ou vide "
            "(le message appartient à l'instance émettrice)")
    if len(message) > 4000:
        raise LLMError(
            "invalid_response",
            "réponse du modèle : « message » dépasse 4000 caractères")
    intention = data.get("intention")
    if intention is not None:
        if not isinstance(intention, str) or len(intention) > 1000:
            raise LLMError(
                "invalid_response",
                "réponse du modèle : « intention » texte ≤ 1000 "
                "caractères")
        intention = intention.strip() or None
    return {"message": message, "intention": intention}


def fold_relations(events: list[dict], own_instance_id: str) -> dict:
    """Relations et messages depuis le journal chaîné d'une instance.

    Lecture seule, ordre chronologique du journal. Les relations sont
    persistantes par construction : elles vivent dans l'histoire.
    """
    messages = []
    relations: dict[str, dict] = {}
    for event in events:
        kind = event.get("type")
        if kind not in ("relation_message_sent",
                        "relation_message_received"):
            continue
        payload = event.get("payload") or {}
        sent = kind == "relation_message_sent"
        counterpart_id = (payload.get("recipient_instance_id") if sent
                          else payload.get("sender_instance_id"))
        counterpart_name = (payload.get("recipient_name") if sent
                            else payload.get("sender_name"))
        at = (payload.get("sent_at") if sent
              else payload.get("received_at")) or event.get("occurred_at")
        message = {
            "message_id": payload.get("message_id"),
            "direction": "envoye" if sent else "recu",
            "counterpart_instance_id": counterpart_id,
            "counterpart_name": counterpart_name,
            "sender_instance_id": payload.get("sender_instance_id"),
            "sender_name": payload.get("sender_name"),
            "recipient_instance_id": payload.get(
                "recipient_instance_id"),
            "recipient_name": payload.get("recipient_name"),
            "text": payload.get("text"),
            "intention": payload.get("intention"),
            "in_reply_to": payload.get("in_reply_to"),
            "at": at,
            "sent_at": payload.get("sent_at"),
            "received_at": payload.get("received_at"),
            "memory_id": payload.get("memory_id"),
            "call_id": payload.get("call_id"),
            "provider": payload.get("provider"),
            "model_id": payload.get("model_id"),
            "event_id": event.get("event_id"),
            "journal_revision": event.get("revision"),
            # 0.25 : causation portée par l'événement (sent désigne
            # l'appel de composition, received désigne sent).
            "causation_id": event.get("causation_id"),
            "causation_kind": (payload.get("correlation") or {}).get(
                "causation_kind"),
            "sent_event_id": payload.get("sent_event_id"),
        }
        messages.append(message)
        relation = relations.setdefault(counterpart_id, {
            "counterpart_instance_id": counterpart_id,
            "counterpart_name": counterpart_name,
            "first_at": at,
            "last_at": at,
            "sent": 0,
            "received": 0,
            "message_ids": [],
        })
        relation["counterpart_name"] = (
            counterpart_name or relation["counterpart_name"])
        relation["last_at"] = at
        relation["sent" if sent else "received"] += 1
        relation["message_ids"].append(payload.get("message_id"))
    ordered = sorted(
        relations.values(),
        key=lambda r: (str(r["first_at"] or ""),
                       str(r["counterpart_instance_id"] or "")))
    for relation in ordered:
        relation["total"] = relation["sent"] + relation["received"]
    return {
        "version": RELATION_VERSION,
        "instance_id": own_instance_id,
        "relations": ordered,
        "messages": messages,
        "counts": {
            "relations": len(ordered),
            "sent": sum(r["sent"] for r in ordered),
            "received": sum(r["received"] for r in ordered),
            "total": len(messages),
        },
        "note": ("relations dérivées du journal chaîné ; chaque message "
                 "est attribué à son instance émettrice, journalisé "
                 "des deux côtés, sans injection cachée"),
    }


def relations_context_summary(folded: dict, *, recent: int = 6) -> dict:
    """Résumé de relation présenté dans le contexte (données, pas règles).

    Compteurs par relation + derniers messages verbatim attribués.
    Les messages reçus vivent aussi comme mémoires d'origine
    ``relation`` ; ce résumé ajoute le fil des deux sens.
    """
    return {
        "version": RELATION_VERSION,
        "counts": folded["counts"],
        "relations": [
            {k: r[k] for k in (
                "counterpart_instance_id", "counterpart_name",
                "first_at", "last_at", "sent", "received", "total")}
            for r in folded["relations"]],
        "recent_messages": [
            {k: m[k] for k in (
                "message_id", "direction", "counterpart_instance_id",
                "counterpart_name", "text", "at", "in_reply_to")}
            for m in folded["messages"][-recent:]],
    }
