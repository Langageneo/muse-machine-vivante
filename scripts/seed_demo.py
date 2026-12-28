"""Seed de démonstration MUSE 0.9 — DÉMO étiquetée, reproductible.

Scénario fixe, horloge virtuelle de départ 2026-12-20T08:00:00+00:00 :
interactions, mémoires, échéance, décision, correction qui renverse le
classement (vérifié), absence de 3 jours puis reprise, tick, snapshot.
Ne prétend rien scientifiquement : c'est une instance de démonstration
pour l'Observatoire. Idempotent : si une instance démo existe déjà, elle
est retournée sans duplication.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from experiment.registry import InstanceRegistry
from integration.runtime import InstanceRuntime

DEMO_START = "2026-12-20T08:00:00+00:00"
DEMO_NAME = "DÉMO — Instance MUSE de démonstration"

CANDIDATES = [
    {"action_id": "reponse_rapide", "description": "réponse immédiate courte",
     "present_relevance": 0.90, "history_relevance": 0.20,
     "risk": 0.10, "feasibility": 0.90, "temporal_fit": 0.15},
    {"action_id": "analyse_approfondie",
     "description": "analyse détaillée documentée",
     "present_relevance": 0.70, "history_relevance": 0.80,
     "risk": 0.10, "feasibility": 0.80, "temporal_fit": 0.90},
]


def seed_demo(data_dir: str | Path) -> str:
    """Crée (ou retrouve) l'instance démo et retourne son instance_id."""
    registry = InstanceRegistry(data_dir)
    try:
        for instance in registry.list_instances(include_demo=True):
            if instance["demo"]:
                return instance["instance_id"]
        instance = registry.create_instance(
            DEMO_NAME,
            user_id="parfait",
            demo=True,
            clock_mode="virtual",
            start_at=DEMO_START,
            config={"demo": True, "scenario": "seed_demo-0.9",
                    "scientific_claim": False},
        )
        runtime = InstanceRuntime(registry, instance["instance_id"])
        try:
            runtime.interact(
                "Bonjour, je suis Parfait. Ceci est une démonstration de "
                "MUSE 0.9 : une instance qui vit dans le temps virtuel.")
            runtime.remember(
                "preference",
                "Parfait préfère des explications en français, précises et "
                "sans prétention scientifique non établie.",
                importance=4)
            runtime.remember(
                "project",
                "Projet MUSE : infrastructure expérimentale sur la "
                "trajectoire comportementale persistante d'une instance d'IA.",
                importance=5)
            runtime.remember(
                "goal",
                "Observer si une histoire différente produit des décisions "
                "futures durablement différentes, à modèle identique.",
                importance=5)
            runtime.register_deadline(
                "Revue de la démonstration MUSE 0.9",
                "2026-12-23T08:00:00+00:00", importance=4)
            runtime.advance_time(hours=5)
            runtime.interact("Comment faut-il répondre à une demande complexe ?")
            first = runtime.decide(
                "Comment répondre à une demande complexe ?", CANDIDATES)
            if first["selected_action"] != "reponse_rapide":
                raise RuntimeError(
                    "seed démo : classement initial inattendu "
                    f"({first['selected_action']})")
            runtime.correct(
                first["decision_id"], "analyse_approfondie",
                "Pour ce type de demande, l'analyse détaillée documentée "
                "vaut mieux qu'une réponse immédiate.")
            second = runtime.decide(
                "Comment répondre à une demande complexe ?", CANDIDATES)
            if second["selected_action"] != "analyse_approfondie":
                raise RuntimeError(
                    "seed démo : la correction n'a pas renversé le classement "
                    f"({second['selected_action']})")
            # Absence simulée de 3 jours virtuels, puis reprise.
            runtime.advance_time(days=3)
            runtime.interact(
                "Me revoilà après trois jours. Que s'est-il passé pour "
                "l'échéance de revue ?")
            runtime.tick()
            runtime.decide(
                "Comment répondre à une demande complexe ?", CANDIDATES)
            runtime.snapshot(label="démo-après-reprise")
        finally:
            runtime.close()
        return instance["instance_id"]
    finally:
        registry.close()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Seed de démonstration MUSE 0.9 (DÉMO, temps virtuel).")
    parser.add_argument("--data-dir", default="data",
                        help="répertoire de données (défaut : data)")
    args = parser.parse_args()
    instance_id = seed_demo(args.data_dir)
    print(f"Instance démo : {instance_id} (données : {args.data_dir})")


if __name__ == "__main__":
    main()
