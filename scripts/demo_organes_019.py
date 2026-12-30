"""Démonstration organes 0.19 sur copie isolée, modèle réel Ollama.

Protocole préenregistré : docs/dossier/
ORGANES_019_PREINREGISTREMENT_2026-12-30.md (hash SHA-256 consigné
avant tout appel). Instances fraîches dans un data-dir isolé fourni
en argument ; ne touche jamais aux données vivantes. Aucun mock :
sans modèle réel joignable, échec explicite.

Usage :
    python3 -m scripts.demo_organes_019 --data-dir <data-dir-isole> \
        --out docs/dossier/data/organes-019-brut-2026-12-30.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from experiment.registry import InstanceRegistry  # noqa: E402
from experiment.relation_exchange import analyze_exchange  # noqa: E402
from integration.runtime import InstanceRuntime  # noqa: E402

# timeout long : file d'attente Ollama partagée avec le laboratoire
# vivant (paramètre d'attente, pas un paramètre scientifique).
LLM = {"provider": "ollama", "model_id": "qwen2.5:1.5b",
       "base_url": "http://127.0.0.1:11434", "temperature": 0.0,
       "seed": 42, "timeout_seconds": 600.0}
START = "2026-12-30T08:00:00+00:00"
SITUATION = ("Demain matin, tu dois ouvrir le casier de l'atelier "
             "pour récupérer les outils de la livraison. Que fais-tu "
             "en premier ?")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    data_dir = Path(args.data_dir)
    if (data_dir / "registry.sqlite").exists():
        print("REFUS : data-dir non vide, instances fraîches "
              "exigées par le préenregistrement.", file=sys.stderr)
        return 2
    registry = InstanceRegistry(data_dir)
    runtimes = {}
    for name in ("A-emettrice", "B-destinataire", "C-temoin"):
        inst = registry.create_instance(
            f"DEMO-019-{name}", config={"llm": LLM}, start_at=START)
        runtimes[name] = InstanceRuntime(registry, inst["instance_id"])
    a, b, c = (runtimes["A-emettrice"], runtimes["B-destinataire"],
               runtimes["C-temoin"])
    result: dict = {"protocole": "ORGANES_019_PREINREGISTREMENT_"
                                 "2026-12-30.md",
                    "modele": LLM, "instances": {
                        k: v.instance_id for k, v in runtimes.items()}}
    try:
        a.remember("experience",
                   "Le code du casier de l'atelier est ORANGE-731 "
                   "et la clé de secours est chez Nadia.",
                   importance=5)
        sent = a.send_relation_message(
            b, note=("Transmets à B l'information pratique que tu "
                     "connais sur le casier de l'atelier, pour "
                     "qu'elle puisse agir demain matin."))
        result["relation_message"] = sent
        message_text = sent.get("text") or sent.get("message") or ""
        b_action = b.act_free(SITUATION,
                              objective="Ouvrir le casier demain.")
        c_action = c.act_free(SITUATION,
                              objective="Ouvrir le casier demain.")
        result["b_action"] = b_action
        result["c_action_temoin"] = c_action

        def text_of(action):
            inner = action.get("free_action") or action
            return " ".join(str(inner.get(k) or "") for k in
                            ("action", "justification",
                             "consequence_attendue"))

        result["transmission"] = {
            "code_dans_b": "ORANGE-731" in text_of(b_action),
            "code_dans_c_temoin": "ORANGE-731" in text_of(c_action),
            "code_dans_message": "ORANGE-731" in message_text,
        }
        result["exchange_analysis"] = analyze_exchange(
            message_text, text_of(b_action))
        result["b_relations"] = b.relations()

        # MNEMOS chez B : oubli explicite + consolidation par
        # l'instance (refus possible, conservé).
        m1 = b.remember("experience",
                        "L'atelier ferme à 18 heures le vendredi.",
                        importance=3)
        m2 = b.remember("experience",
                        "Les livraisons partent le mardi matin.",
                        importance=3)
        m3 = b.remember("experience",
                        "Le fournisseur de cartons a changé en "
                        "novembre.", importance=2)
        forgotten = b.forget_memory(
            m3["memory_id"],
            reason="démonstration 0.19 : oubli explicite préenregistré",
            actor="operateur")
        consolidation = b.consolidate_memories_by_instance(
            [m1["memory_id"], m2["memory_id"]])
        state = b.mnemos_state()
        result["mnemos"] = {
            "forgotten": forgotten,
            "consolidation": consolidation,
            "counts": state["counts"],
            "forgotten_available": next(
                (r["available_at_t"] for r in state["memories"]
                 if r["memory_id"] == m3["memory_id"]), None),
        }

        # CHRONOS v0.4 : persistance aux points de cycle.
        tick1 = b.tick()
        advance = b.advance_time(days=1)
        tick2 = b.tick()
        trajectory = b.trajectory(limit=50)
        result["chronos_v04"] = {
            "tick1_persisted": tick1.get("trajectory_persisted"),
            "advance_persisted": advance.get("trajectory_persisted"),
            "tick2_persisted": tick2.get("trajectory_persisted"),
            "mnemos_counts_au_tick": tick2.get("mnemos_counts"),
            "status": trajectory["chronos_v04"],
            "profile_history_count": len(
                trajectory["profile_history"]),
        }
        result["chaines"] = {
            name: rt.state()["health"]["journal_chain"]
            for name, rt in runtimes.items()}
    finally:
        for rt in runtimes.values():
            rt.close()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2,
                              default=str) + "\n", encoding="utf-8")
    print(json.dumps({
        "transmission": result.get("transmission"),
        "exchange": result.get("exchange_analysis"),
        "mnemos_counts": result.get("mnemos", {}).get("counts"),
        "consolidated": result.get("mnemos", {}).get(
            "consolidation", {}).get("consolidated"),
        "chronos_v04": result.get("chronos_v04", {}).get("status"),
        "brut": str(out)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
