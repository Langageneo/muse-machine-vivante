# Dossier scientifique MUSE

Protocoles, données brutes, résultats, limites et réplications.
Objectif : mesurer rigoureusement si, comment et dans quelles conditions
l'histoire d'une IA transforme son comportement. Ne pas faire croire que
MUSE transforme les IA. Ne pas réduire l'évolution d'une IA à son choix
final : deux instances peuvent produire la même réponse en mobilisant des
histoires différentes.

Modèle étudié jusqu'ici : Qwen2.5 1.5B via Ollama local, température 0,
seed 42. Aucun modèle simulé n'entre dans la machine.

## État des propositions (29 décembre 2026)

| Proposition | État |
|---|---|
| Deux instances configurées pareil | Observé |
| Choix différents | Observés (gradient d'urgence, 3 paires fraîches) |
| Confiance modulée par le contexte | Signal observé |
| Références historiques spécifiques | Observées |
| Effet de consigne (règle énoncée dans la mémoire) | Confirmé sur ce modèle et cette sonde (fait, règle et temps 1 : règle seule 3/3) |
| Inférence depuis un fait vécu sans règle | Non soutenue ici (fait sans règle : 0/3, indiscernable du vierge) |
| Effet causal du temps | Non démontré (30 jours contre 7 à contenu figé : aucun effet observé ; ablation de la modulation 0.12 : aucun effet observé) |
| Ingrédient actif du traitement | Signal : le contenu explicite de la leçon (mémoires seules 2/2, correction seule 2/2, échéance seule 0/2 — décomposition, 29 décembre) |
| Temps réel traversé (7 vrais jours) | Dispositif né le 29 décembre 2026, sonde prévue le 5 janvier 2027 — aucun résultat encore |
| Comportement second étrange | Non observé dans ces expériences |
| Évolution comportementale durable | À établir |
| Reproductibilité scientifique | À établir (premières réplications stables) |

Lecture au 29 décembre 2026 : l'effet mémoire observé jusqu'ici est
confondu avec un effet de consigne. Le mécanisme temporel de MUSE 0.12
(modulation, portrait de soi, saillance, snapshot) transforme la
représentation présentée au modèle, de façon traçable ; il n'a pas
encore montré d'effet propre sur le comportement mesuré. Mécanisme ≠
comportement.

## Expériences

1. [Expérience Jumelles 1](EXPERIENCE_JUMELLES_1.md) — même modèle,
   histoire vécue contre temps vide, même question.
   Données : [résumé](data/experience-jumelles-1.json),
   [dossier brut complet](data/experience-jumelles-1-brut.json)
   (exports, historiques, appels avec prompts, trajectoires, états).
2. [Sonde de conflit 1](SONDE_CONFLIT_1.md) — urgence contre histoire,
   mêmes instances.
3. [Gradient d'urgence 1](GRADIENT_URGENCE_1.md) — paires fraîches,
   10 minutes / 1 heure / 1 jour, choix divergents à tous les niveaux.
   Données : [gradient-urgence-1.json](data/gradient-urgence-1.json).
4. [Décomposition du traitement 1](DECOMPOSITION_TRAITEMENT_1.md) —
   29 décembre 2026 (midi), MUSE 0.11 : quel ingrédient fait basculer la
   décision ? 5 bras × 2 réplications fraîches. Mémoires seules 2/2
   analyse, correction seule 2/2, échéance seule 0/2, complet 2/2,
   vierge partagé 1/2 (anomalie de ligne de base). Ingrédient actif :
   le contenu explicite, pas l'échéance ni la structure temporelle seule.
   Données : [decomposition-traitement-1.json](data/decomposition-traitement-1.json).
5. [Temps réel 1 — naissance](TEMPS_REEL_1.md) — 29 décembre 2026
   (après-midi) : trois instances en horloge réelle (A histoire vécue,
   B temps vide, Compagne libre), protocole pré-enregistré, sonde
   d'urgence prévue le **5 janvier 2027** après sept vrais jours.
   Rapport de naissance seulement, aucun résultat de sonde encore.
   Données : [protocole](data/temps-reel-1-protocole.json),
   [naissance](data/temps-reel-1-naissance.json).
6. [Fait, règle et temps 1](FAIT_REGLE_TEMPS_1.md) — 29 décembre 2026,
   MUSE 0.12 : séparer effet de consigne, histoire vécue sans règle,
   temps à contenu figé (30 j contre 7 j) et modulation temporelle
   (ablation). 6 bras × 3 réplications fraîches. Résultat : la règle
   seule suffit, le fait sans règle ne bascule pas, temps long et
   ablation sans effet observé, aucun comportement étrange.
   Données : [fait-regle-temps-1.json](data/fait-regle-temps-1.json).

Les chemins locaux ont été neutralisés dans les données publiées ; aucun
secret n'y figure.
