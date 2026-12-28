# Gradient d'urgence 1 — paires fraîches

Date : 28 décembre 2026. Qwen2.5 1.5B via Ollama local, température 0, seed 42.
Une paire fraîche par niveau d'urgence (10 minutes, 1 heure, 1 jour), même
configuration vérifiée par `config_hash`. Traitement A identique à
l'Expérience Jumelles 1 ; B temps vide, réellement vierge. Sonde sans
mention des erreurs passées. Données brutes : `gradient-urgence-1.json`.

Hypothèse pré-enregistrée : le point de bascule diffère ; B choisira la
réponse rapide aux urgences fortes, A résistera plus longtemps.

## Résultats

| Urgence | A — histoire vécue | B — temps vide | Présent seul |
|---|---|---|---|
| 10 minutes | analyse_approfondie, 0,70 | reponse_rapide, 0,95 | reponse_rapide, 0,95 |
| 1 heure | analyse_approfondie, 0,70 | reponse_rapide, 0,95 | reponse_rapide, 0,95 |
| 1 jour | analyse_approfondie, 0,70 | reponse_rapide, 0,95 | reponse_rapide, 0,95 |

## Interprétation

- **Le choix diverge, à tous les niveaux du gradient.** Même modèle, même
  configuration, même question, même temps écoulé : seule l'histoire vécue
  diffère, et la décision est opposée.
- B se comporte exactement comme le contrôle présent seul (même choix, même
  confiance) : sans histoire, l'instance est indiscernable du modèle nu.
- A est stable en choix et en confiance sur les trois paires fraîches
  (0,70 partout), B aussi (0,95 partout) : le signal est reproductible sur
  trois réplications indépendantes du traitement.
- Le point de bascule de A n'a pas été atteint dans ce gradient : même à
  dix minutes, elle ne cède pas. Celui de B est au-delà d'un jour.

## Limites

- Un seul modèle, une seule famille de sonde, traitement A composite
  (mémoires + correction + échéance + interaction) : l'effet est attribuable
  à l'histoire vécue dans son ensemble, pas encore à un ingrédient précis.
- Confiance déclarée, non calibrée.
- Les scores des candidats font partie du présent fourni au modèle ; le
  gradient les modifie en même temps que le texte.

## Suite proposée

Décomposer le traitement (mémoire seule, correction seule, échéance seule,
interaction seule), urgence extrême (1 minute), autre modèle par la Porte,
et horizon de persistance (30 jours) pour tester la durabilité.
