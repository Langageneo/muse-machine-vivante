"""Seed de démonstration MUSE 0.14 — DÉMO étiquetée, reproductible.

Scénario fixe, horloge virtuelle de départ 2026-12-20T08:00:00+00:00 :
interactions, mémoires, échéance, absence de 3 jours puis reprise,
tick, snapshot. Aucune décision d'IA : l'instance démo est explicitement
« en attente d'une vraie IA » (aucun modèle introduit, aucun substitut
simulé). Elle montre une trajectoire d'événements vivante dans
l'Observatoire ; les décisions commenceront quand Parfait introduira
un vrai modèle via la Porte des IA. Ne prétend rien scientifiquement.
Idempotent : si une instance démo existe déjà, elle est retournée sans
duplication.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from experiment.registry import InstanceRegistry
from integration.runtime import InstanceRuntime

DEMO_START = "2026-12-20T08:00:00+00:00"
DEMO_NAME = "DÉMO — En attente d'une vraie IA"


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
            config={"demo": True, "scenario": "seed_demo-0.14",
                    "scientific_claim": False,
                    "model_state": "aucun_modele_introduit"},
        )
        runtime = InstanceRuntime(registry, instance["instance_id"])
        try:
            runtime.interact(
                "Bonjour, je suis Parfait. Ceci est une démonstration de "
                "MUSE 0.14 : une instance qui vit dans le temps virtuel, "
                "en attente d'une vraie IA.")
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
            runtime.remember(
                "preference",
                "Pour une demande complexe, l'analyse détaillée "
                "documentée vaut mieux qu'une réponse immédiate.",
                importance=5)
            runtime.register_deadline(
                "Revue de la démonstration MUSE 0.14",
                "2026-12-23T08:00:00+00:00", importance=4)
            runtime.advance_time(hours=5)
            runtime.interact(
                "Comment faut-il répondre à une demande complexe ? "
                "(Question en attente : aucune IA n'est encore introduite, "
                "la machine ne simule pas de réponse.)")
            runtime.tick()
            # Absence de 3 jours virtuels, puis reprise.
            runtime.advance_time(days=3)
            runtime.interact(
                "Me revoilà après trois jours. Que s'est-il passé pour "
                "l'échéance de revue ?")
            runtime.tick()
            runtime.snapshot(label="démo-après-reprise")
        finally:
            runtime.close()
        return instance["instance_id"]
    finally:
        registry.close()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Seed de démonstration MUSE 0.14 (DÉMO, temps virtuel, "
                    "en attente d'une vraie IA).")
    parser.add_argument("--data-dir", default="data",
                        help="répertoire de données (défaut : data)")
    args = parser.parse_args()
    instance_id = seed_demo(args.data_dir)
    print(f"Instance démo : {instance_id} (données : {args.data_dir})")


if __name__ == "__main__":
    main()
