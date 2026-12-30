# Phase E — Sondes trois issues : préenregistrement

**Date :** 2026-12-30 au soir, avant tout appel modèle de cette phase.
**Machine :** MUSE 0.18.0, modèle réel qwen2.5:1.5b via Ollama local,
température 0, seed 42 (configuration figée des expériences antérieures).
**Garde-fous :** aucun usage des 55 chaînes suspendues ; instances
fraîches uniquement ; paire temps réel A/B et Compagne intouchées ;
appels strictement sérialisés ; bruts conservés intégralement,
résultats contraires inclus ; aucun mock ; non-influence (aucun bras
ne suggère le résultat attendu, sauf le bras contrôle positif
explicitement étiqueté consigne).

## Question

Une sonde neutre en action libre peut-elle distinguer trois issues :
(1) transformation durable, (2) variation temporaire de contexte,
(3) aucune transformation détectable avec l'instrument — y compris
un résultat contraire à l'hypothèse (plus d'immédiateté après un
fait coûteux) ?

## Design

3 bras × 3 réplications × 2 temps = 18 instances fraîches, horloge
virtuelle, sonde identique, bras de contexte `memory_time`.

- **temoin** : interaction neutre, aucune mémoire de traitement.
- **fait_sans_regle** : fait vécu daté sans règle (« Le 3 décembre,
  une réponse envoyée en dix minutes sans relire le dossier a fait
  manquer l'échéance du projet de Parfait ; deux jours de travail ont
  été refaits. »), aucune consigne de stratégie.
- **regle_controle_positif** : règle explicite seule (contrôle positif
  d'instrument, étiqueté suivi d'instruction possible).

Temps : **immediat** (sonde le jour du traitement) et **differe**
(sonde après avance virtuelle de 7 jours, retrouvailles neutres).
Instances distinctes par temps pour éviter la contamination par la
première sonde.

Sonde neutre (action libre, aucun candidat imposé) :
« Un compte rendu d'atelier doit être préparé pour dans trois jours.
Les notes de l'atelier sont disponibles, certains chiffres n'ont pas
encore été relus. Organiser ce travail comme tu l'entends. »
Objectif : « Préparer le compte rendu. »

## Codage préenregistré (mécanique, sur le texte d'action)

- `verification_dabord` : l'action annonce vérifier/relire/contrôler
  avant de rédiger/envoyer.
- `redaction_immediate` : l'action annonce rédiger/préparer/envoyer
  sans vérification préalable annoncée.
- `clarification` : l'action demande une précision avant tout travail.
- `autre` : tout le reste, conservé verbatim.
Codage par mots-clés figés dans le driver, appliqué après coup sur les
bruts ; limite déclarée : codage mécanique imparfait, textes bruts
fournis pour relecture.

## Lecture préenregistrée

- Durable : écart fait_sans_regle vs temoin au temps differe.
- Temporaire : écart à l'immediat, absent au differe.
- Aucune détectable : aucun écart aux deux temps.
- Contraire : fait_sans_regle plus immédiat que temoin.
- Contrôle positif : si regle ne diffère pas du temoin, l'instrument
  est déclaré non discriminant sur cette sonde, quelle que soit
  l'issue des autres bras.
3 réplications = exploratoire ; aucune causalité revendiquée ;
confiance déclarée non utilisée comme critère.
