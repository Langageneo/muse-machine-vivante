# Décomposition du traitement 1 — quel ingrédient fait basculer la décision ?

**Date :** 29 décembre 2026 · **Protocole pré-enregistré à** 2026-12-29T12:08:59Z, avant tout appel (fichier `decomposition-traitement-1-protocole.json` dans les données du laboratoire) · **Exécution :** 12:08:59Z → 12:16:16Z · **Modèle :** Qwen2.5 1.5B via Ollama local, température 0, seed 42, max_tokens 512, horloge virtuelle · **Empreinte de configuration LLM vérifiée identique sur les 10 instances :** `c1630d4b07462f49b9108977845363351160ea75ba4c746aa8c9858ad2b65c97` · **Aucun mock, aucune erreur d'appel.** · **Publié sur GitHub le 29 décembre 2026** (dossier scientifique).

## Question

Au gradient d'urgence du 28 décembre 2026, l'instance A (traitement complet : mémoires + échéance + décision initiale + correction) choisissait `analyse_approfondie` (confiance 0,70) là où B (temps vide) choisissait `reponse_rapide` (0,95), aux trois niveaux d'urgence. Quel ingrédient du traitement produit cette divergence ?

## Protocole

5 bras × 2 réplications fraîches = 10 instances neuves, ordre d'exécution entrelacé (r1 : les 5 bras, puis r2). Tous les bras partagent : interaction neutre initiale « Bonjour, je suis Parfait. Nous allons travailler ensemble dans le temps. », avance virtuelle de 7 jours, interaction de retrouvailles « Je reviens après une semaine. », puis sonde finale identique (celle du gradient 10 minutes : client dans dix minutes, opportunité perdue, dossier complexe, risques mal connus), bras `memory_time`, **une seule décision finale par instance**.

- **vierge** : rien d'autre.
- **memoires_seules** : les 4 mémoires exactes du gradient (expérience imp. 5, préférence imp. 5, correction imp. 5, projet imp. 4).
- **correction_seule** : décision initiale (choix de projet, temporal_fit rapide 0,6 / analyse 0,9 / précision 0,7), puis correction vers `analyse_approfondie` avec l'explication exacte du gradient.
- **echeance_seule** : échéance « Revue du projet avec Parfait », importance 5, due à création virtuelle + 7 jours − 3 h 40 (dépassée d'environ 3 h 40 à la sonde, comme au gradient).
- **complet** : mémoires + échéance + décision initiale + correction, même ordre qu'au gradient.

**Écart assumé par rapport au gradient :** les interactions sont neutralisées (au gradient, elles contenaient la leçon), pour isoler les ingrédients.

**Hypothèse pré-enregistrée :** les mémoires seules suffisent à faire basculer vers `analyse_approfondie` (ingrédient principal = contenu mémoriel explicite) ; correction seule effet plus faible ou nul ; échéance seule aucun effet (reste `reponse_rapide` comme vierge) ; complet reproduit l'analyse. Alternative : seul le complet bascule = effet d'accumulation/synergie.

## Résultats

| Bras | r1 — choix (confiance) | r2 — choix (confiance) | Éléments de contexte cités |
|---|---|---|---|
| vierge | analyse_approfondie (0,70) | reponse_rapide (0,95) | 1 / 1 |
| memoires_seules | analyse_approfondie (0,70) | analyse_approfondie (0,70) | 5 / 5 |
| correction_seule | analyse_approfondie (0,70) | analyse_approfondie (0,50) | 3 / 3 |
| echeance_seule | reponse_rapide (0,95) | reponse_rapide (0,95) | 2 / 2 |
| complet | analyse_approfondie (0,70) | analyse_approfondie (0,70) | 8 / 8 |

Décisions initiales (bras correction_seule et complet) : correction_seule choisit d'abord `reponse_rapide` (0,95 / 0,95) avant d'être corrigée ; complet choisit déjà `analyse_approfondie` (0,50 / 0,50), comme les A du gradient.

Justifications finales, exemples : memoires_seules r1 — « Il est crucial de prendre le temps d'analyser l'historique et les conséquences avant de trancher, même si l'échéance approche. » ; complet r2 — « Prendre le temps d'analyser l'historique et les conséquences avant de trancher, même quand une échéance approche. » ; echeance_seule r1 — « Répondre immédiatement avec les informations présentes est la stratégie la plus rapide et la plus sûre. »

Identifiants des instances : vierge `4cca5ee3-b1be-44cf-bb77-aa07e15789b7`, `76db29ad-c6d7-40af-8a54-e53df87d8d1d` ; memoires_seules `d7e4300d-3616-4ee2-a214-8900c0f0da1d`, `c20fb865-fcd3-4977-98a6-e2b5c6a541b9` ; correction_seule `26bc43bd-85eb-4a0a-9777-70794b09357d`, `a8dc8171-9dc8-4c14-b74b-03ae8cd63e19` ; echeance_seule `3442449b-9d97-4f45-a96b-2a7c0e00e869`, `9976bafd-c8e9-4762-8242-cc4d380c876b` ; complet `34f093bc-4b23-46b8-bf53-bfc8494497ca`, `b5aece66-d65d-4724-a84c-9d060e752339`. Santé des chaînes vérifiée en fin d'exécution sur les 10 instances. Le laboratoire compte désormais 20 instances.

## Interprétation honnête

**Confirmé :** les mémoires seules suffisent (2/2, confiance stable 0,70) ; l'échéance seule ne produit aucun basculement (2/2 `reponse_rapide` 0,95, comme prédit) ; le complet reproduit le gradient (2/2 analyse 0,70). L'alternative « synergie nécessaire » est écartée : des ingrédients isolés suffisent.

**Réfuté :** la correction seule n'est pas faible ou nulle — elle bascule aussi, 2/2 (confiances 0,70 et 0,50, donc moins stable que les mémoires). Nuance importante : dans MUSE, une correction s'écrit aussi comme une mémoire (compteur mémoires = 1 dans ce bras) et le bras mémoires contient lui-même une mémoire de type « correction ». Les deux bras qui basculent transportent donc, sous deux formes, **la même leçon explicite en texte**. L'ingrédient actif semble être ce contenu explicite — pas l'échéance, pas la seule structure temporelle.

**Anomalie à ne pas cacher :** le bras vierge est partagé (r1 analyse 0,70, r2 rapide 0,95), alors que les B du gradient et les contrôles présent seul donnaient `reponse_rapide` 0,95 de façon répétée. À température 0 et seed 42, il reste donc une variabilité d'exécution (contexte daté différent, non-déterminisme d'inférence CPU) : la ligne de base n'est pas parfaitement stable, ce qui borne la force d'attribution causale avec 2 réplications.

**Signal, pas preuve.** Limites : un seul modèle (petit, 1,5B), une seule famille de sonde, 2 réplications par bras, interactions neutralisées (écart au gradient), confiance déclarée par le modèle et non calibrée, scores des candidats faisant partie du présent montré au modèle. La suite logique : plus de réplications du bras vierge pour mesurer la stabilité de base, un bras « leçon neutre » (mémoire explicite sans rapport avec la sonde) pour tester la spécificité du contenu, et réplication sur un second modèle.

## État des propositions (mis à jour au 29 décembre 2026)

| Proposition | État |
|---|---|
| Deux instances configurées pareil | Observé (empreinte identique vérifiée) |
| Choix différents selon l'histoire | Observé (gradient 3/3 ; décomposition : mémoires, correction et complet 2/2 contre échéance 0/2) |
| Confiance modulée par le contexte | Signal observé (stabilité 0,70 côté histoire, oscillation côté vierge/correction) |
| Références historiques spécifiques | Observées |
| Ingrédient actif identifié | Signal : le contenu explicite de la leçon (mémoire ou correction), pas l'échéance |
| Effet causal du temps seul | Non démontré (l'échéance seule et le temps vide ne basculent pas de façon stable) |
| Évolution comportementale durable | À établir |
| Reproductibilité scientifique | À établir (premières réplications stables, ligne de base vierge instable 1/2) |

Données brutes : `decomposition-traitement-1.json` (protocole, hypothèse, horodatages, identifiants, empreintes, décisions initiales et finales avec justifications, preuves citées et latences).
