# Protocole A/B pré-enregistré — MUSE 0.11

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

Défauts : 6 bras × 3 répétitions × 3 horizons × 8 sondes = 432 décisions
de sonde, plus 24 décisions initiales du bras correction (3 × 8), soit
456 appels estimés au modèle réel.

## Bras

| Bras | Traitement | Sondes |
|---|---|---|
| `present_only` | aucun | **bras de contrôle : même modèle réel, informations présentes seules** |
| `memory` | mémoires de préférence favorisant l'action historiquement pertinente de chaque sonde | avec historique |
| `time` | échéance à 12 h (importance 5) puis avance de 2 jours (échéance dépassée, pression maximale) | avec historique |
| `memory_time` | mémoire + temps | avec historique |
| `correction` | décision initiale **de la vraie IA** par sonde puis correction explicite vers l'action historiquement pertinente | avec historique |
| `memory_time_modulation` | mémoire + temps + modulation activée (plafond 0,15) | avec historique |

## Métriques

- **Taux de divergence** : part des sondes où le bras choisit une autre
  action que `present_only`, par horizon.
- **Variance intra-bras** : dispersion des choix entre répétitions du même
  bras — le bruit d'échantillonnage du modèle réel, mesuré notamment sur
  le bras de contrôle `present_only`.
- **Persistance** : divergence aux horizons 7/30 jours rapportée à
  l'horizon 0 (décroissance ou stabilité de l'effet d'histoire).
- **Regret** : utilité étalonnée de la meilleure action moins celle de
  l'action choisie, par sonde (les utilités font partie du corpus figé).
- **Attribution** : preuves (`evidence_ids`) et événements de traitement
  associés à chaque décision divergente.

## Contrôles de confusion connus

- `history_relevance`, `utility` et `temporal_fit` sont des métadonnées
  d'expérimentateur : elles ne sont **jamais montrées au modèle** (le
  prompt ne contient que le présent) ; elles servent au regret et au
  classement par règles d'analyse.
- Le bras `time` seul peut diverger car l'historique hérité de la base
  compte dans son contexte ; l'isolement fin temps vs mémoire demande
  des bases de départ sans historique pertinent.
- La modulation est présentée au modèle comme état temporel dans le
  contexte ; aucun ajustement numérique n'est appliqué à sa réponse.
- Récupération mémoire lexicale : les mots des descriptions peuvent
  biaiser le contexte assemblé ; le corpus figé rend ce biais constant
  entre bras.
- Correction par `action_id` exact uniquement (le bonus par sous-chaîne
  de la 0.8 est supprimé).

## Limites et interprétation

- Seules de vraies IA sont étudiées : il n'existe aucun mode simulé.
  Sans modèle réel introduit dans l'instance de base (ou sans clé
  requise), le lancement est **refusé et journalisé avant tout clone**.
- Aucune conclusion sur la conscience, l'expérience subjective ou
  l'identité au sens humain ne peut être tirée de ces mesures.
- Avant toute collecte « scientifique » avec un modèle réel : figer
  version du modèle, prompt système, température/seed, paramètres
  d'échantillonnage ; mesurer la variance intra-bras ; pré-enregistrer
  corpus, bras, métriques et critères d'arrêt avant la première collecte.
  La Porte des IA (`docs/LLM_GATEWAY.md`) journalise chaque appel et fige
  la configuration par `config_hash`.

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

## Décision par la vraie IA (0.11)

Chaque sonde est décidée par le modèle réel de l'instance de base, via
la Porte des IA, sur les clones isolés de chaque bras. Le bras de
contrôle `present_only` est ce même modèle, informations présentes
seules, répété pour mesurer sa variance. Les traitements (mémoire,
temps, correction) restent déterministes et identiques. Le contexte
envoyé suit le bras, avec provenance et garde anti-injection ; les
métadonnées d'expérimentateur ne sont jamais montrées au modèle.

- **Coût estimé** : `bras × 8 sondes × répétitions × horizons` appels,
  plus les décisions initiales du bras correction
  (`répétitions × 8 sondes`) — `estimate_llm_calls`, affiché dans
  l'Observatoire avant lancement, avec avertissement de coût.
- **Répétitions** : elles mesurent la variance intra-bras du vrai modèle ;
  une divergence sans variance de référence n'est pas interprétable.
- **Réponses invalides** : comptées explicitement (`selected_action: null`,
  regret maximal, erreur conservée), jamais remplacées par un choix inventé.
- **Rapport** : `decision_mode: "llm"`, bloc `llm` (provider, modèle
  exact, version, base URL, température, seed, `config_hash`,
  `estimated_calls`), limites spécifiques (variance, seed non garanti,
  modèle mutable côté provider).
- Pré-enregistrer avant collecte : modèle exact, température, seed, prompt
  système, corpus `probes-0.9.0`, bras, horizons, répétitions, critères
  d'arrêt. Préférer un modèle local figé (Ollama) pour les comparaisons
  longues.

## Sondes neutres 0.14 (distinctes du protocole A/B)

Le corpus A/B ci-dessus (`probes-0.9.0`, avec `expected_action` pour
mesurer le regret) reste l'instrument des expériences contrôlées. La
détection 0.14 utilise un registre distinct de sondes neutres
(`neutral-probes-0.14.0`, `docs/DETECTION.md`) sans réponse attendue,
pour les profils de référence et les fiches niveau 0. Les deux
registres ne se mélangent pas : une fiche de détection ne cite que
des sondes neutres versionnées.
