"""Registre d'anomalies déclarées NEO MUSE (0.19).

Chaque anomalie connue est qualifiée ici, jamais supprimée ni
réécrite dans les historiques. Le registre est déclaratif (nature
``declared``) : il cite les preuves, il ne modifie aucune instance.
Il est inclus dans les dossiers de preuves et l'aperçu transversal.
"""
from __future__ import annotations

ANOMALIES_VERSION = "registre-anomalies-0.19.0"

DECLARED_ANOMALIES = [
    {
        "id": "ANOM-2026-12-30-A1-55-clones",
        "statut": "integrity_unverified",
        "resume": ("55 clones historiques (CAL-E2/E3) : segments "
                   "internes valides, fichier non valide comme chaîne "
                   "unique, liaison parent référentielle cohérente, "
                   "provenance historique non authentifiée."),
        "traitement": ("conservés sans réécriture ; clones 0.18+ en "
                       "chaîne unique ; ne pas utiliser comme preuve "
                       "d'authenticité"),
        "reference": "EXPERTISE_INTEGRITE_A1_A2_2026-12-30.md",
    },
    {
        "id": "ANOM-2026-12-30-PHASE-E-orpheline",
        "statut": "orpheline_qualifiee_exclue_des_resultats",
        "instance_id": "07972ab0-da2e-4c26-a666-074de3fcc8ae",
        "nom": "PHASE-E-fait_sans_regle-differe-r1",
        "resume": ("Doublon d'interruption du premier lancement Phase E "
                   "(timeout du driver) : 19 instances PHASE-E pour 18 "
                   "unités. L'unité retenue au brut est "
                   "58fb51c8-37b1-445e-bf27-3c53cd83e53e. Correction "
                   "honnête 0.19 : le journal de l'orpheline montre "
                   "llm_call + free_action complétés (tête "
                   "03d4e769f99d37f4f276f30d0663a3ed8ccc2af85e1f5d800"
                   "262c7a2f9a2080b) — la sonde a donc été exécutée "
                   "mais non enregistrée au brut ni retenue dans les "
                   "résultats ; l'affirmation « aucune sonde "
                   "complétée » du rapport Phase E est inexacte au "
                   "sens du journal."),
        "traitement": ("jamais supprimée ni réécrite ; exclue des "
                       "résultats Phase E ; ne pas sonder ni recycler "
                       "comme réplication"),
        "reference": "PHASE_E_SONDES_TROIS_ISSUES_RAPPORT_2026-12-30.md",
    },
    {
        "id": "ANOM-2026-12-30-E4-d-non-mesure",
        "statut": "non_mesure_assume_decision_directeur",
        "resume": ("E4-d (ordre inversé) : non mesuré. Décision du "
                   "directeur (2026-12-30) : « non mesuré » assumé, "
                   "ne pas mesurer. Toute mesure future exigerait un "
                   "nouveau préenregistrement et une nouvelle "
                   "décision explicite."),
        "traitement": "documenté comme non mesuré partout ; aucune "
                      "inférence d'ordre tirée des données existantes",
        "reference": "PHASE3_CALIBRATION_RAPPORT_2026-12-30.md",
    },
    {
        "id": "ANOM-2026-12-30-CHRONOS-V04-historique-vide",
        "statut": "historique_0_ligne_alimentation_0.19",
        "resume": ("CHRONOS v0.4 : trajectory_profiles contenait 0 "
                   "ligne sur l'ensemble du laboratoire au "
                   "2026-12-30 (calcul à la demande non persistant). "
                   "Depuis 0.19, un profil est persisté aux points "
                   "de cycle tick/advance_time quand la trajectoire "
                   "change ; l'historique antérieur reste vide et ne "
                   "doit pas être rétro-rempli."),
        "traitement": "alimentation réelle prospective ; aucun "
                      "backfill des instances historiques",
        "reference": "EXPERTISE_INTEGRITE_A1_A2_2026-12-30.md critère 5",
    },
]


def declared_anomalies() -> dict:
    return {"version": ANOMALIES_VERSION, "nature": "declared",
            "anomalies": [dict(a) for a in DECLARED_ANOMALIES]}
