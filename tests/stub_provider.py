"""Double de test local — UNIQUEMENT pour la suite de tests.

Ce module n'est jamais importé par le produit : il simule, côté test,
les réponses HTTP d'un provider réel (format Ollama) pour vérifier la
machine sans aucun appel externe. Le produit, lui, ne connaît que de
vraies IA et refuse sans modèle introduit.
"""
from __future__ import annotations

import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from experiment.llm_gateway import LLMConfig, LLMProviderClient

STUB_MODEL = "modele-test-local"
STUB_LLM = {"provider": "ollama", "model_id": STUB_MODEL,
            "base_url": "http://127.0.0.1:11434", "temperature": 0.0,
            "seed": 42}


def stub_choice(prompt: str) -> str | None:
    """Choix déterministe du double, d'après le prompt vu par le modèle.

    Histoire présente (mémoire « préférer X » ou correction vers X) :
    X. Sinon : meilleur compromis présent (pertinence - risque).
    """
    match = re.search(
        r"Actions candidates \(informations présentes\) :\n(\[.*?\])\n",
        prompt, re.S)
    if not match:
        return None
    candidates = json.loads(match.group(1))
    history = prompt.split("Situation présente")[0]
    for candidate in candidates:
        action = candidate["action_id"]
        if (f"préférer {action}" in history
                or f'"corrected_action": "{action}"' in history
                or f"prefer {action}" in history):
            return action
    best = max(candidates, key=lambda c: (
        float(c.get("present_relevance") or 0)
        - float(c.get("risk") or 0)))
    return best["action_id"]


def stub_answer(prompt: str) -> str:
    # 0.13 : action libre (aucun candidat imposé).
    if "Aucune liste d'actions candidates" in prompt:
        if "[[invalide]]" in prompt:
            return "je propose quelque chose, sans JSON"
        return json.dumps({
            "action": "Relire le dossier complet avant de répondre, "
                      "puis livrer une réponse vérifiée.",
            "justification": "Action proposée par le double de test, "
                             "d'après le contexte fourni.",
            "consequence_attendue": "Livraison plus lente mais sans "
                                    "travail à refaire.",
            "confidence": 0.7}, ensure_ascii=False)
    # 0.13 : mémoire auto-écrite (retenir ou non).
    if "Qu'est-ce que tu retiens de ceci" in prompt:
        if "[[invalide]]" in prompt:
            return '{"retenir": "peut-être"}'
        if "[[ne-rien-retenir]]" in prompt:
            return json.dumps({"retenir": False,
                               "raison": "Rien de durable ici."},
                              ensure_ascii=False)
        return json.dumps({
            "retenir": True,
            "contenu": "Je retiens, avec mes mots de double de test, "
                       "que ce qui m'est arrivé compte pour la suite.",
            "importance": 4}, ensure_ascii=False)
    # 0.17 : énoncé de soi par l'instance.
    if "Énonce, avec tes propres mots, ce que tu crois être" in prompt:
        if "[[invalide]]" in prompt:
            return '{"je_suis": 42}'
        return json.dumps({
            "je_suis": "Je suis une instance de test qui énonce "
                       "elle-même ce qu'elle croit être.",
            "capacites_percues": ["répondre dans un contexte "
                                  "journalisé", "écrire à une autre "
                                  "instance"],
            "limites_percues": ["je ne sais pas ce que je suis "
                                "hors de cette machine"],
            "changements_percus": "Je ne sais pas si j'ai changé.",
            "incertitudes": ["ce que vaut mon énoncé"]},
            ensure_ascii=False)
    # 0.17 : message entre instances.
    if "Tu peux écrire à une autre instance" in prompt:
        if "[[invalide]]" in prompt:
            return '{"message": ""}'
        return json.dumps({
            "message": "Bonjour, je suis l'instance émettrice du "
                       "double de test. Je t'écris avec mes mots.",
            "intention": "ouvrir un échange"}, ensure_ascii=False)
    # 0.17 : consolidation MNEMOS par l'instance.
    if "Mémoires à consolider éventuellement" in prompt:
        if "[[ne-pas-consolider]]" in prompt:
            return json.dumps({"consolider": False,
                               "raison": "Je préfère garder les "
                                         "sources telles quelles."},
                              ensure_ascii=False)
        return json.dumps({
            "consolider": True,
            "contenu": "Mémoire consolidée par le double de test, "
                       "avec ses propres mots.",
            "importance": 4}, ensure_ascii=False)
    choice = stub_choice(prompt)
    if choice is not None:
        return json.dumps({
            "choice": choice,
            "justification": "Réponse du double de test local.",
            "confidence": 0.8}, ensure_ascii=False)
    if "Réponds uniquement : OK" in prompt:
        return "OK"
    return "Réponse du double de test local, d'après le contexte fourni."


def ollama_payload(prompt: str, model: str = STUB_MODEL) -> dict:
    return {"model": model,
            "message": {"role": "assistant", "content": stub_answer(prompt)},
            "prompt_eval_count": 11, "eval_count": 7}


class StubTransport:
    """Transport injectable : aucun réseau, réponses format Ollama."""

    def __init__(self):
        self.requests = []

    def __call__(self, method, url, headers, body, timeout):
        payload = json.loads(body.decode("utf-8"))
        self.requests.append({"method": method, "url": url,
                              "headers": headers, "body": payload})
        prompt = payload["messages"][-1]["content"]
        data = json.dumps(
            ollama_payload(prompt, payload.get("model") or STUB_MODEL)
        ).encode("utf-8")
        return 200, {"Content-Type": "application/json"}, data


def make_stub_client(model: str = STUB_MODEL) -> LLMProviderClient:
    """Vrai client gateway, transport local de test injecté."""
    config = LLMConfig(provider="ollama", model_id=model,
                       base_url="http://127.0.0.1:11434",
                       temperature=0.0, seed=42)
    return LLMProviderClient(config, transport=StubTransport())


class StubProviderServer:
    """Serveur HTTP local de test répondant au format Ollama."""

    def __init__(self):
        self.requests = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                length = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(length)
                body = json.loads(raw.decode("utf-8"))
                outer.requests.append({"path": self.path, "body": body})
                prompt = body["messages"][-1]["content"]
                data = json.dumps(ollama_payload(
                    prompt, body.get("model") or STUB_MODEL)).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.server.serve_forever,
                                       daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.server.shutdown()
        self.server.server_close()
        return False
