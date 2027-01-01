#!/usr/bin/env python3
"""Vie continue dense MUSE — cycles réels, sérialisés, journalisés.
Aucun événement fabriqué : chaque opération passe par l'API du
laboratoire et le modèle réel ; les échecs sont conservés tels quels.
"""
import json, os, sys, time, urllib.request, urllib.error
from datetime import datetime, timedelta, timezone

BASE = "http://127.0.0.1:8765"
HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "etat.json")
LOG = os.path.expanduser(
    "~/workspace/goals/muse-machine-vivante-et-observatoire/"
    "hidden_files/vie-continue-dense/cycles.jsonl")
LOCK = os.path.join(HERE, ".lock")

VIVANTES = [
    ("Vie dense — Archiviste",
     "tenir, dans tes propres mots, le registre de ce qui compte "
     "dans ta vie ici et dans celle de la cohorte"),
    ("Vie dense — Artisan",
     "produire régulièrement de petits livrables écrits, datés, "
     "dont tu choisis le sujet dans ton travail"),
    ("Vie dense — Veilleuse",
     "suivre le temps qui passe, les échéances et les absences, "
     "et dire ce que tu observes du rythme de la machine"),
    ("Vie dense — Correspondante",
     "entretenir des échanges réels avec les autres instances de "
     "la cohorte et garder trace de ce que tu en apprends"),
]
TEMOIN = "Vie dense — Témoin (vie appauvrie)"


def call(method, path, body=None, timeout=300):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(req, timeout=timeout) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except Exception:
            return e.code, {"error": "http", "status": e.code}
    except Exception as e:  # laboratoire arrêté, etc. : dit, pas simulé
        return 0, {"error": type(e).__name__, "detail": str(e)[:200]}


def log(entry):
    entry["at"] = datetime.now(timezone.utc).isoformat()
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    print(json.dumps(entry, ensure_ascii=False)[:400], flush=True)


def load_state():
    with open(STATE, encoding="utf-8") as f:
        return json.load(f)


def save_state(s):
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(s, f, ensure_ascii=False, indent=1)


def create(name):
    body = {"name": name, "clock_mode": "real",
            "llm": {"provider": "ollama", "model_id": "qwen2.5:1.5b",
                    "temperature": 0, "seed": 42,
                    "timeout_seconds": 240}}
    # adoption si déjà créée (reprise sans doublon)
    st, r = call("GET", "/api/instances", timeout=30)
    items = r if isinstance(r, list) else r.get("instances", [])
    for i in items:
        if i.get("name") == name:
            return 200, i.get("instance_id"), {"adopted": True}
    st, r = call("POST", "/api/instances", body)
    inst = r.get("instance") or r
    return st, inst.get("instance_id") or inst.get("id"), r


def init():
    if os.path.exists(STATE):
        print("état déjà présent, init refusée (pas de doublon)")
        return 1
    due = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()
    cohorte = []
    for name, objectif in VIVANTES:
        st, iid, r = create(name)
        log({"op": "create", "name": name, "status": st, "id": iid})
        if not iid:
            return 1
        st, r = call("POST", f"/api/instances/{iid}/interact",
                     {"text": "Bienvenue dans la cohorte vie continue "
                              "dense de MUSE. Tu vis en temps réel, "
                              "avec d'autres instances. Ton objectif "
                              f"de vie : {objectif}. Tes choix, tes "
                              "mémoires et tes actions t'appartiennent.",
                      "actor": "codeparfait"})
        log({"op": "interact_intro", "id": iid, "status": st})
        st, r = call("POST", f"/api/instances/{iid}/works",
                     {"title": f"Travail de vie — {name}",
                      "objective": objectif, "due_at": due,
                      "importance": 3, "actor": "codeparfait"})
        work = (r.get("work") or r)
        log({"op": "work_create", "id": iid, "status": st,
             "work_id": work.get("work_id")})
        cohorte.append({"id": iid, "name": name, "objectif": objectif,
                        "work_id": work.get("work_id")})
    st, tid, r = create(TEMOIN)
    log({"op": "create_temoin", "status": st, "id": tid})
    save_state({"cohorte": cohorte, "temoin": tid, "cycle": 0,
                "ne_le": datetime.now(timezone.utc).isoformat()})
    return 0


OPS = ["ask", "act", "relation", "remember", "ask", "self_model"]


def one_op(inst, op, cohorte, cycle):
    iid = inst["id"]
    if op == "ask":
        q = ("Depuis ton dernier moment d'activité, qu'est-ce qui "
             "compte pour toi maintenant, dans ton travail et ta vie "
             "ici ? Réponds librement, dans tes mots.")
        return call("POST", f"/api/instances/{iid}/llm/ask",
                    {"question": q, "arm": "memory_time"})
    if op == "act":
        return call("POST", f"/api/instances/{iid}/llm/act",
                    {"situation": "Un moment de ta vie continue. Ton "
                                  f"travail : {inst['objectif']}.",
                     "objective": inst["objectif"],
                     "work_id": inst.get("work_id"),
                     "arm": "memory_time"})
    if op == "relation":
        autres = [c for c in cohorte if c["id"] != iid]
        dest = autres[cycle % len(autres)]
        return call("POST", f"/api/instances/{iid}/llm/relation-message",
                    {"recipient_id": dest["id"],
                     "note": "Écris à cette instance de ta cohorte ce "
                             "que tu veux lui dire maintenant.",
                     "arm": "memory_time"})
    if op == "remember":
        return call("POST", f"/api/instances/{iid}/llm/remember-self",
                    {"arm": "memory_time"})
    if op == "self_model":
        return call("POST", f"/api/instances/{iid}/llm/self-model",
                    {"arm": "memory_time"})
    return 0, {"error": "op inconnue"}


def cycle():
    if os.path.exists(LOCK):
        print("cycle déjà en cours, sortie")
        return 0
    open(LOCK, "w").write(str(os.getpid()))
    try:
        s = load_state()
        s["cycle"] += 1
        n = s["cycle"]
        st, health = call("GET", "/api/health", timeout=10)
        log({"op": "cycle_start", "cycle": n, "health_status": st,
             "version": health.get("version"),
             "instances": health.get("instances")})
        if st != 200:
            return 1
        for i, inst in enumerate(s["cohorte"]):
            op = OPS[(n + i) % len(OPS)]
            t0 = time.time()
            st, r = one_op(inst, op, s["cohorte"], n)
            log({"op": op, "cycle": n, "id": inst["id"],
                 "name": inst["name"], "status": st,
                 "latency_s": round(time.time() - t0, 1),
                 "event_id": r.get("event_id"),
                 "retained": r.get("retained"),
                 "error": (r.get("error") or {}).get("code")
                 if isinstance(r.get("error"), dict) else r.get("error"),
                 "error_message": (r.get("error") or {}).get("message")
                 if isinstance(r.get("error"), dict) else None})
            st2, _ = call("POST", f"/api/instances/{inst['id']}/tick", {})
            log({"op": "tick", "cycle": n, "id": inst["id"],
                 "status": st2})
        st, _ = call("POST", f"/api/instances/{s['temoin']}/tick", {})
        log({"op": "tick_temoin", "cycle": n, "status": st})
        save_state(s)
        log({"op": "cycle_end", "cycle": n})
        return 0
    finally:
        os.unlink(LOCK)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "cycle"
    sys.exit(init() if cmd == "init" else cycle())
