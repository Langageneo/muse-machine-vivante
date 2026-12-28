# Dossier scientifique MUSE

Protocoles, données brutes, résultats, limites et réplications.
Objectif : mesurer rigoureusement si, comment et dans quelles conditions
l'histoire d'une IA transforme son comportement. Ne pas faire croire que
MUSE transforme les IA. Ne pas réduire l'évolution d'une IA à son choix
final : deux instances peuvent produire la même réponse en mobilisant des
histoires différentes.

Modèle étudié jusqu'ici : Qwen2.5 1.5B via Ollama local, température 0,
seed 42. Aucun modèle simulé n'entre dans la machine.

## État des propositions (28 décembre 2026)

| Proposition | État |
|---|---|
| Deux instances configurées pareil | Observé |
| Choix différents | Observés (gradient d'urgence, 3 paires fraîches) |
| Confiance modulée par le contexte | Signal observé |
| Références historiques spécifiques | Observées |
| Effet causal du temps | Non démontré |
| Évolution comportementale durable | À établir |
| Reproductibilité scientifique | À établir (premières réplications stables) |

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

Les chemins locaux ont été neutralisés dans les données publiées ; aucun
secret n'y figure.
