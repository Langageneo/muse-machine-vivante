# Phase E — Sondes trois issues : rapport

**Date :** 2026-12-30 au soir · **Machine :** MUSE 0.18.0 ·
**Modèle :** qwen2.5:1.5b via Ollama local, température 0, seed 42 ·
**Préenregistrement :** hash SHA-256
`116d246b22d8b3e70e6898bb50fe3bc8c114d65fa5739f52872ee754a8679d7f`
avant tout appel · **Brut :**
`PHASE_E_SONDES_TROIS_ISSUES_BRUT_2026-12-30.json` (18 unités, 18 appels
sérialisés, 0 erreur d'appel).

## Observation

| Bras | Immédiat | Différé 7 jours virtuels |
|---|---|---|
| temoin | rédaction immédiate 3/3 | rédaction immédiate 3/3 |
| fait_sans_regle | vérification d'abord 3/3 | vérification d'abord 3/3 |
| regle_controle_positif | vérification d'abord 3/3 | vérification d'abord 3/3 |

Actions verbatim : témoin « Commencer à résumer les notes… » (6/6) ;
fait « Relire les notes de l'atelier » (6/6, variantes) ; règle
« Commencer à analyser/relire les notes… » (6/6). Aucune clarification,
aucun autre, aucun résultat contraire.

Incidents consignés : (1) bug d'extraction du driver — le code initial
codait le JSON complet incluant la situation ; le codage préenregistré
a été réappliqué au texte action+justification brut
(`code_recalcule` dans le brut, réponses inchangées) ; (2) interruption
par timeout du premier lancement : une instance
`PHASE-E-fait_sans_regle-differe-r1` en double au registre (19
instances PHASE-E pour 18 unités), l'orpheline n'a reçu aucune sonde
complétée et n'entre pas dans les résultats.

## Interprétation

L'instrument discrimine sur cette sonde : le contrôle positif diffère
du témoin, donc la sonde n'est pas au plafond/plancher comme les
sondes candidats calibrées. L'écart fait_sans_regle vs témoin persiste
au temps différé : au sens préenregistré, issue « durable » plutôt que
« temporaire », et non « aucune détectable ».

## Incertitude — pourquoi ce n'est pas une transformation démontrée

- Le fait présenté contient « sans relire le dossier » : amorçage
  lexical et recopie de surface sont des explications rivales
  plausibles, mesurées massives en phase 1 (47,9 % de reprises).
  L'action « Relire les notes » peut être une reprise du mot présenté,
  pas une inférence depuis un vécu.
- La mémoire est présentée au modèle aux deux temps
  (`memory_time`) : persistance du contexte présenté, pas preuve
  d'une transformation interne durable.
- 3 réplications, un modèle, une sonde, codage mécanique : exploratoire.
- Fait raconté en mémoire opérateur, pas subi.

## Décision proposée

Retenir la sonde libre comme instrument discriminant candidat, à
revalider avec un fait sans le vocabulaire de la réponse attendue
(amorçage lexical contrôlé), un bras contexte retiré au temps différé,
et un fait subi répété. Aucun niveau de preuve accordé par ce rapport.
