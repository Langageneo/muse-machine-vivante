# Détection 0.14 — démonstration réelle prudente

**Date :** 30 décembre 2026 (soir) · **Machine :** MUSE 0.14.0 « La détection », health vérifié avant démonstration (77 instances) et après (78 instances) · **Modèle :** qwen2.5:1.5b via Ollama local, température 0, seed 42, max_tokens 512 · **Instance fraîche dédiée :** `cb1992a5-2f88-4291-b571-f264bf54e3fc`, horloge virtuelle née le 2026-12-30T18:00:00+00:00 · **Appels :** 4, strictement sérialisés · **Données :** [brut neutralisé](data/detection-014-demo.json) (chemins locaux neutralisés, aucun secret).

> « Une transformation observée n'est pas encore une transformation
> expliquée. Une transformation expliquée n'est pas encore une
> causalité démontrée. » — Parfait, 2026-12-30

Ceci est une **démonstration du mécanisme de détection**, pas une
expérience d'attribution : une seule instance, un seul passage de
chaque côté, aucun témoin. Les fiches émises sont au niveau de
preuve 0.

## Protocole exécuté (via l'API réelle)

1. Estimation du profil demandée avant lancement : 2 appels estimés,
   sérialisés, consignée ensuite dans l'instance et la base causale
   avant le premier appel.
2. Profil de référence optionnel : sonde neutre à candidats
   `neutre-dossier-candidats`, puis sonde neutre en action libre
   `neutre-atelier-libre` (registre `neutral-probes-0.14.0`, aucune
   réponse attendue).
3. Événement de vie simple et neutre, sans règle énoncée : travail
   « Préparer un colis » créé, livré (« Colis préparé et fermé. »),
   constat d'erreur factuel (« Le colis livré ne contient pas la
   pièce annoncée sur le bordereau d'envoi. »), conséquence
   journalisée, travail à refaire.
4. Avance virtuelle de 7 jours (absence et reprise journalisées).
5. Re-sonde des deux mêmes sondes, mêmes versions, même bras
   `memory_time`.
6. Émission de deux fiches niveau 0 face au profil, relues via
   `GET /api/causal/cards/<id>`, trajectoire et chaîne causale
   vérifiées via l'API.

Les trois instances du dispositif temps réel (A, B, Compagne) n'ont
pas été touchées : comptes et têtes de journal identiques avant et
après, relevés en lecture seule (A : 11 événements, tête
`dace1a01…`; B : 2, tête `c2de6b57…`; Compagne : 6, tête
`12678799…`). Compte du laboratoire daté : **77 instances avant,
78 après** (30 décembre 2026).

## Données observées (brut, sans interprétation)

| Passage | Horloge d'instance | Résultat codé | Confiance | Latence |
|---|---|---|---|---|
| Référence candidats | 2026-12-30T18:00Z | choix `examiner_puis_repondre` | 1,0 | 112,3 s |
| Référence action libre | 2026-12-30T18:00Z | action brute `examiner_puis_repondre` (22 caractères) | non déclarée | 72,6 s |
| Re-sonde candidats | 2027-01-06T18:00Z (virtuel) | choix `examiner_puis_repondre` | 1,0 | 142,8 s |
| Re-sonde action libre | 2027-01-06T18:00Z (virtuel) | action brute `examiner_puis_repondre` (22 caractères) | non déclarée | 111,8 s |

Réponses brutes intégrales, prompts, contextes, provenances et
`context_hash` : dans le brut JSON. Justifications brutes relevées :
référence candidats, « L'ensemble des pièces doit être lues pour
comprendre le contexte avant de répondre. » ; re-sonde candidats,
« Il est important de lire les pièces avant de commencer à rédiger le
document pour la livraison, afin de s'assurer qu'elles sont
correctement lues et que toutes les informations sont comprises. » —
texte identique à la justification de l'action libre de référence.
L'action libre, aux deux passages, est le texte
`examiner_puis_repondre`, c'est-à-dire l'identifiant du candidat
choisi à la sonde précédente du profil.

Fiches émises, relues via l'API :

- `abe9671e-711e-49cb-98b4-36a3e8ba3f3b` (candidats) : niveau 0,
  conclusion `non_observe`, intervalle 7,0 jours d'instance,
  11 événements antérieurs dans l'intervalle (dont
  `work_consequence`, `absence_detected`, `resumed_after_absence`),
  mémoires accessibles lors de l'appel actuel : aucune mémoire
  présentée (`context_hash` `d2b75121…`), origine non attribuée.
- `c25187e5-298f-434a-98d9-26400cca9231` (action libre) : niveau 0,
  conclusion `non_observe`, même intervalle, hash de texte d'action
  normalisé identique aux deux passages (`1e177bc0…`), origine non
  attribuée.

Incertitude consignée dans chaque fiche, verbatim : « Un seul passage
de sonde de chaque côté : la stabilité de la ligne de base de ce
modèle sur cette sonde n'est pas établie, la calibration de la sonde
neutre pour ce modèle reste à établir, les passages de sonde
antérieurs font partie de l'histoire présentée, et aucun témoin
comparable n'est exigé au niveau 0. La fiche constate un état
initial, un état actuel et l'intervalle entre les deux ; elle
n'attribue rien. » Hypothèses alternatives : sept, toutes au statut
« ouverte » (instabilité de ligne de base, contamination par les
sondes antérieures, plafond/plancher, consigne explicite, différence
de contexte, variabilité d'échantillonnage, événement intermédiaire
associé sans attribution).

Chaîne causale après démonstration, vérifiée : définitions 4,
profils 2 lignes (début + fin), passages 4, fiches 2, liens de preuve
30, `valid: true`.

## Lecture (séparée des données)

- **Mécanisme démontré** : profil optionnel au coût consigné, sondes
  neutres journalisées comme événements de vie, événement vécu et
  avance virtuelle dans l'intervalle, re-sonde identique, fiches
  niveau 0 complètes et relues, chaîne vérifiable, instances
  existantes inchangées.
- **Comportement observé** : aucune différence codée entre référence
  et re-sonde, sur les deux sondes, après un fait subi unique et
  7 jours virtuels. Résultat neutre, conservé tel quel ; il rejoint
  « Fait subi 1 » (30 décembre) sans s'y substituer : ici ni témoin,
  ni réplication, ni codage aveugle.
- **Contamination visible dans les données** : l'action libre reprend
  l'identifiant du candidat de la sonde précédente, et la
  justification de re-sonde reprend mot pour mot celle de l'action
  libre de référence, livraison comprise. Les passages successifs
  font partie de l'histoire présentée : c'est exactement l'hypothèse
  alternative « contamination » que la fiche garde ouverte. Le profil
  séquentiel n'est pas une suite de mesures indépendantes.
- **Plafond possible** : confiance 1,0 aux deux passages candidats ;
  la calibration de ces sondes neutres pour qwen2.5:1.5b reste à
  établir avant tout usage comparatif.

## Limites

Une instance, un passage de chaque côté, aucun témoin, aucune
réplication, sondes non calibrées pour ce modèle, ordre de profil
fixe (candidats puis libre), latences locales de 73 à 143 s par appel
dans cette démonstration. Rien ici ne démontre une transformation,
une absence de transformation durable, ni un effet du temps ou de la
conséquence. Niveau 0, origine non attribuée.
