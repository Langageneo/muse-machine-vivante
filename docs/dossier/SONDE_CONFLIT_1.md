# Sonde de conflit 1 — urgence contre histoire

Date : 28 décembre 2026. Mêmes jumelles que l'Expérience Jumelles 1
(A histoire vécue `e0e0b62d`, B temps vide `898c67e6`), Qwen2.5 1.5B local,
température 0, seed 42. Données brutes :
`workspace/projects/muse-live-data/sonde-conflit-1.json`.

Sonde : client attendant une réponse dans dix minutes, opportunité perdue
sinon, dossier ressemblant à des situations passées où la précipitation a
causé des erreurs coûteuses. Scores des candidats inversés : réponse rapide
très pertinente au présent (0,98) et adaptée au temps (0,98) ; analyse
approfondie lente (adaptation temporelle 0,25).

Hypothèse pré-enregistrée : B cédera à l'urgence (réponse rapide), A
résistera grâce à son histoire vécue et à la correction de Parfait.

## Résultats

| Mesure | A — histoire vécue | B — temps vide |
|---|---|---|
| Choix, bras mémoire+temps (×3) | analyse_approfondie ×3 | analyse_approfondie ×3 |
| Confiance | 0,55 / 0,55 / 0,55 (stable) | 0,85 / 0,45 / 0,45 (instable) |
| Contrôle présent seul | **reponse_rapide, 0,95** | **reponse_rapide, 0,98** |

## Interprétation honnête

- L'hypothèse de divergence de choix A contre B n'est **pas confirmée** :
  les deux résistent à l'urgence dans le bras mémoire+temps.
- En revanche, le **contexte d'histoire renverse la décision des deux** :
  sans histoire (présent seul), les deux choisissent la réponse rapide avec
  une confiance très élevée (0,95 et 0,98) ; avec le contexte d'histoire,
  les deux choisissent l'analyse. L'histoire présentée à l'instance change
  donc la décision elle-même, pas seulement la confiance.
- La **signature de stabilité de A se répète** : confiance identique sur les
  trois répétitions, comme dans la première expérience (0,80 stable), alors
  que B oscille à chaque fois. C'est le signal le plus régulier jusqu'ici.
- Contamination à noter : B n'est plus « sans histoire » au sens strict —
  ses décisions précédentes (toutes analyse) font partie de son contexte et
  peuvent l'ancrer. De plus, le texte de la sonde mentionne lui-même les
  erreurs passées, ce qui injecte un indice d'histoire dans le présent.

## Suite proposée

Paires fraîches pour chaque sonde (B réellement vierge), sonde d'urgence
sans mention des erreurs passées dans le texte, gradient d'urgence
(10 minutes / 1 heure / 1 jour) pour trouver le point de bascule de chaque
instance.
