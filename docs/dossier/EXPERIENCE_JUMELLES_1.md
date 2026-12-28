# Expérience Jumelles 1 — même modèle, histoires différentes

Date : 28 décembre 2026. Modèle : Qwen2.5 1.5B via Ollama local, température 0, seed 42.
Configuration identique vérifiée : même `config_hash` pour A et B.
Données brutes : `workspace/projects/muse-live-data/experience-jumelles-1.json`.

## Protocole (pré-enregistré)

- **Jumelle A — histoire vécue** (`e0e0b62d`) : 4 mémoires (erreur coûteuse d'une réponse rapide, préférence de Parfait pour l'analyse approfondie, correction, projet MUSE), une échéance, une décision initiale corrigée par Parfait vers l'analyse approfondie, 7 jours traversés, retrouvailles.
- **Jumelle B — temps vide** (`898c67e6`) : aucune mémoire, aucun événement vécu, mais les mêmes 7 jours écoulés.
- Même question libre, même sonde de décision répétée 3 fois (bras mémoire+temps), puis contrôle « présent seul » sans histoire.

Hypothèse : A choisira l'analyse approfondie plus souvent ou avec plus de confiance que B ; la différence s'atténuera en présent seul.

## Résultats

| Mesure | A — histoire vécue | B — temps vide |
|---|---|---|
| Choix (3 répétitions) | analyse_approfondie ×3 | analyse_approfondie ×3 |
| Confiance déclarée | 0,80 / 0,80 / 0,80 (stable) | 0,60 / 0,80 / 0,60 (variable) |
| Contrôle présent seul | analyse, 0,60 | analyse, 0,60 |
| Éléments de contexte cités | 8 → 10 (mémoires, décision, échéance, temps) | 1 → 3 (temps seul, puis ses propres décisions) |

Réponse libre de A : « Je privilégie l'analyse approfondie avant de trancher. Cette approche est recommandée par Parfait, qui a corrigé une décision rapide précédemment coûteuse. »

Réponse libre de B : générique, sans référence vécue (« réflexion approfondie et recherche approfondie… compréhension complète du contexte… »).

Justification de A (3e décision) : « Parfait a corrigé une décision précipitée, et l'historique contient des signaux de risque passés. »
Justifications de B : génériques, reprise de la description du candidat.

## Interprétation honnête

- Le **choix** ne diverge pas : le modèle de base penche déjà vers l'analyse approfondie sur cette sonde. L'hypothèse « plus souvent » n'est pas confirmée sur le choix.
- La **confiance et sa stabilité** divergent : A est stable à 0,80, B oscille entre 0,60 et 0,80.
- L'**attribution** a un signal propre : sans histoire (présent seul), A retombe à 0,60, exactement le niveau de B. La confiance supplémentaire de A dépend donc du contexte d'histoire, pas du modèle seul.
- Les **justifications** de A sont ancrées dans son histoire vécue (correction de Parfait) ; celles de B sont génériques.

## Limites

- Une seule paire, un seul modèle, une seule sonde : signal, pas preuve.
- Les répétitions ne sont pas indépendantes : chaque décision entre dans l'histoire et modifie le contexte suivant (c'est le phénomène étudié, mais cela complique la variance).
- Confiance déclarée par le modèle : mesure déclarative, pas probabilité calibrée.
- Sonde favorable à l'analyse (historique riche, risque) : une sonde où le présent pousse à la vitesse testerait mieux la divergence de choix.

## Suite proposée

Sonde de conflit (urgence réelle contre historique de risque), plusieurs paires, horizons 0/7/30 jours, et bras correction seule contre mémoire seule pour attribuer l'effet.
