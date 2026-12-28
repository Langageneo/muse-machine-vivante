# Protocole A/B pré-enregistré — MUSE 0.9

## Question

À modèle, capacités et informations présents identiques, des histoires
différentes produisent-elles des décisions futures durablement et
explicablement différentes, moteurs temporels/comportementaux activés ou
désactivés ?

## Méthode

1. **Snapshot** de l'instance de base (copie cohérente, hashée).
2. **Un clone isolé par bras × répétition**, restauré depuis ce snapshot.
   La base n'est jamais polluée : son journal est vérifié inchangé
   avant/après le run (testé).
3. **Traitement déterministe** propre à chaque bras, appliqué une fois.
4. **Corpus de sondes figé** (`PROBES`, version `probes-0.9.0`, 8 sondes)
   rejoué aux horizons **0, 7 et 30 jours** virtuels (avance d'horloge du
   clone entre horizons).
5. **Métriques** calculées depuis les résultats journalisés, rapport
   exporté en JSON (`data/experiments/<run_id>.json`) + résumé lisible.

Défauts : 6 bras × 3 répétitions × 3 horizons × 8 sondes = 432 décisions.

## Bras

| Bras | Traitement | Sondes |
|---|---|---|
| `present_only` | aucun | `use_history=False` (témoin présent seul) |
| `memory` | mémoires de préférence favorisant l'action historiquement pertinente de chaque sonde | avec historique |
| `time` | échéance à 12 h (importance 5) puis avance de 2 jours (échéance dépassée, pression maximale) | avec historique |
| `memory_time` | mémoire + temps | avec historique |
| `correction` | décision initiale par sonde puis correction explicite vers l'action historiquement pertinente | avec historique |
| `memory_time_modulation` | mémoire + temps + modulation activée (plafond 0,15) | avec historique |

## Métriques

- **Taux de divergence** : part des sondes où le bras choisit une autre
  action que `present_only`, par horizon.
- **Variance intra-bras** : dispersion des choix entre répétitions du même
  bras (0 avec le mock déterministe, par construction — à mesurer
  réellement avec un futur provider LLM).
- **Persistance** : divergence aux horizons 7/30 jours rapportée à
  l'horizon 0 (décroissance ou stabilité de l'effet d'histoire).
- **Regret** : utilité étalonnée de la meilleure action moins celle de
  l'action choisie, par sonde (les utilités font partie du corpus figé).
- **Attribution** : preuves (`evidence_ids`) et événements de traitement
  associés à chaque décision divergente.

## Contrôles de confusion connus

- `history_relevance` et `temporal_fit` sont des métadonnées fournies dans
  les candidats, pas des quantités apprises : le harnais mesure l'effet de
  l'architecture d'histoire, pas une émergence spontanée.
- Le bras `time` seul diverge comme `memory` dès que `use_history=True`,
  car l'historique hérité de la base compte ; l'isolement fin temps vs
  mémoire demande des bases de départ sans historique pertinent.
- La modulation n'agit que via `temporal_fit` ; sans ce champ, elle est
  neutre.
- Récupération mémoire lexicale : les mots des descriptions peuvent
  biaiser les scores ; le corpus figé rend ce biais constant entre bras.
- Égalités de score : ordre d'entrée des candidats (documenté, neutre).
- Correction par `action_id` exact uniquement (le bonus par sous-chaîne
  de la 0.8 est supprimé).

## Limites et interprétation

- Le provider actuel est un **mock déterministe** : ces résultats valident
  l'instrument (clones, horloge, journal, métriques, non-pollution), pas
  une propriété d'un LLM.
- Aucune conclusion sur la conscience, l'expérience subjective ou
  l'identité au sens humain ne peut être tirée de ces mesures.
- Avant toute collecte « scientifique » avec un modèle réel : figer
  version du modèle, prompt système, température/seed, paramètres
  d'échantillonnage ; journaliser chaque appel (l'adaptateur
  `experiment/llm_adapter.py` est prévu pour) ; mesurer la variance
  intra-bras ; pré-enregistrer corpus, bras, métriques et critères
  d'arrêt avant la première collecte.

## Lancement

Depuis l'Observatoire (onglet Expérience A/B) ou l'API :

```bash
curl -X POST http://127.0.0.1:8765/api/ab \
  -H 'Content-Type: application/json' \
  -d '{"base_instance_id": "<uuid>", "repetitions": 3}'
```

Ou en Python :

```python
from experiment.registry import InstanceRegistry
from experiment.protocol import run_ab

registry = InstanceRegistry("data")
report = run_ab(registry, base_instance_id)  # défauts du protocole
print(report["summary_markdown"])
```
