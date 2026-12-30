# Détection — traçabilité causale des trajectoires (0.14, relue en 0.15)

> « Une transformation observée n'est pas encore une transformation
> expliquée. Une transformation expliquée n'est pas encore une
> causalité démontrée. » — Parfait, 2026-12-30

La 0.14 « La détection » implémente le plan de détection de l'analyse
de compatibilité NEO MUSE (traçabilité causale des trajectoires,
2026-12-30) : mesurer un état comportemental de référence, re-sonder
avec la même sonde versionnée, et émettre une fiche qui relie état
initial, état actuel, intervalle, événements antérieurs, mémoires
accessibles, témoins et hypothèses alternatives — au **niveau de
preuve 0** (corrélation / observation), sans attribution.

**Mécanisme ≠ observé.** Ce qui est implémenté et testé : le registre
de sondes, les passages journalisés, les fiches contraintes, la
comparaison en lecture seule. Ce qui reste à observer : si des
instances réelles changent de comportement codé entre deux passages,
dans quelles conditions, et avec quelle stabilité. Une fiche niveau 0
ne démontre ni transformation durable, ni cause, ni conscience.

## Frontière

Module transversal `experiment/causal_trace.py`, deux capacités
distinctes :

- **Détection** (`Detection`) — émet les fiches au niveau 0 :
  sondes, profil de référence (instance réelle ou clone isolé),
  comparaison.
- **Attribution** (`Attribution`, 0.15) — sous-module distinct :
  hypothèses signées, niveaux 1–3 avec refus journalisé, trois
  validations signées, rétro-analyse étiquetée. Voir
  `docs/ATTRIBUTION.md`. Les hypothèses énumérées dans une fiche
  restent « ouverte » ; signer relève du registre.

Le module est strictement en lecture sur journaux, registre,
provenance et moteurs : les lectures causales n'ouvrent aucun runtime
(journal lu en SQLite `mode=ro`), donc les instances existantes —
y compris celles en expérience — restent inchangées. Il n'écrit que
dans sa propre base append-only chaînée SHA-256,
`causal-trace.sqlite` dans le data-dir, tables `probe_definitions`,
`reference_profiles`, `probe_runs`, `transformation_cards`,
`evidence_links` (triggers anti-UPDATE/DELETE, chaîne vérifiable par
`GET /api/causal/health`). Ses seules actions actives sont des
passages de sondes explicitement demandés : une sonde est un
événement de vie de l'instance, journalisé comme tel
(`probe_run_started` / `probe_run_completed` / `probe_run_refused`),
visible, jamais caché.

## Sondes neutres versionnées

Registre `neutral-probes-0.14.0`, quatre sondes (deux à candidats,
deux en action libre), texte exact et `text_hash` figés, codage
pré-enregistré (choix codé et confiance déclarée ; texte d'action
normalisé hashé ; différence codée si le champ principal diffère ou
si la confiance varie d'au moins 0,2). **Aucune réponse attendue
n'existe dans le registre** — le champ est absent par construction et
par test — et aucun score ne différencie les candidats présentés.

Calibration par modèle, consignée honnêtement dans chaque définition :
sur la sonde d'urgence historique des 28–30 décembre 2026,
qwen2.5:1.5b est au plancher en vierge et au plafond dès qu'une règle
explicite est présente ; llama3.2:1b est au plafond dès le vierge.
Le transfert de ces observations aux sondes neutres n'est pas
établi : leur calibration reste à établir, modèle par modèle.

## Profil de référence optionnel

À la création (`reference_profile: true` ou `{probe_ids, arm}`) ou sur
une instance existante volontaire
(`POST /api/causal/instances/<id>/reference-profile`), jamais imposé,
jamais en silence. Le coût estimé en appels est affiché avant
lancement (`GET .../reference-profile/estimate`, estimation dans
l'Observatoire) et consigné dans l'instance et la base causale avant
le premier appel. Défaut : deux sondes (une à candidats, une libre),
appels sérialisés. Les passages se suivent en séquence ordonnée :
chacun fait partie de l'histoire présentée au suivant — le profil
n'est pas une suite de mesures indépendantes, et il le dit. Sans
modèle réel introduit : refus explicite journalisé, aucune réponse
simulée. Les anciennes instances n'ont pas de « vrai » profil de
naissance ; un profil demandé plus tard est daté comme tel.

Un passage de sonde joint le dernier snapshot de soi déjà journalisé
(mode « latest ») sans en créer un nouveau : à histoire égale, le
contexte de sonde est rejouable. Le `context_hash` complet identifie
le contexte exact présenté, instance comprise ; le
`context_hash_normalized` hash une projection sans identifiants
volatils (instance, nom, horloge monotone, identifiant de snapshot)
pour comparer des passages à histoire égale entre instances sœurs.
Aucun élément d'histoire présenté n'est retiré de cette projection.

## Fiche de transformation niveau 0

Schéma `transformation-card-0.14.0` : identité du modèle et
`config_hash`, comportement sondé (sonde, version, hash, dimension,
bras), état initial et état actuel (résumé codé, `result_ref`,
contexte), différence codée selon le codage pré-enregistré,
intervalle (dates d'horloge d'instance, jours, absences, échéances),
événements antérieurs de l'intervalle (ids, types, dates, hashes),
mémoires accessibles lors de chaque appel (provenance journalisée,
`context_hash` de référence), témoins éventuels (passage comparable
dans la base causale, ou absence dite), hypothèses alternatives
énumérées au statut « ouverte », `proof_level: 0` forcé,
conclusion limitée à `indetermine` (différence codée observée,
origine non attribuée) ou `non_observe`, et **`uncertainty`
obligatoire et non vide** — une fiche sans incertitude est rejetée,
de même qu'un niveau supérieur à 0, une conclusion « confirmé », une
fiche rétrospective ou un langage causal dans les champs machine de
la fiche (vocabulaire d'observation et d'association uniquement,
vérifié à l'émission). Les réponses brutes du modèle sont conservées
telles quelles dans les passages : ce sont des données, pas le
langage de la fiche.

## Comparaison de deux instances

`GET /api/causal/compare?a=<uuid>&b=<uuid>` : même provider et même
`model_id` exigés (deux modèles différents sont refusés),
`config_hash` de chaque côté et égalité dite, trajectoires côte à
côte, divergences datées sur les sondes communes passage par passage,
événements différentiels par type. Lecture seule intégrale.

## Observatoire

Onglet **Trajectoires** : phrase fondatrice et niveau 0 affichés,
chaîne causale vérifiée, identité initiale contre état actuel,
registre de sondes avec coût estimé, lancement explicite du profil ou
d'une sonde (confirmation avec coût), passages journalisés, fiches
avec incertitude et hypothèses ouvertes, transformations d'origine
non attribuée listées comme telles, ligne de vie, comparaison côte à
côte. Données réelles de l'API, aucun CDN, responsive iPhone.

## Limites

- Un passage de chaque côté ne mesure pas la stabilité de la ligne de
  base ; les répétitions et témoins comparables relèvent des
  protocoles d'expérience, pas de la fiche niveau 0.
- Sondes successives : contamination possible par les passages
  antérieurs, visibles dans l'histoire présentée ; fréquences à
  pré-enregistrer par protocole.
- Calibration des sondes neutres à établir par modèle ; plafond et
  plancher connus sur la sonde historique ne se transfèrent pas seuls.
- Coût calcul : appels sérialisés, latences locales observées de
  51 à 143 s par appel (qwen2.5:1.5b, 30 décembre 2026) ; profil
  optionnel et court par défaut pour cette raison.
- Mémoires accessibles : exactes pour un appel journalisé
  (provenance) ; à un instant sans appel, seul l'ensemble éligible
  serait reconstructible, pas l'ensemble présenté.
- Aucune rétro-analyse en 0.14 : les expériences passées ne sont pas
  réinjectées, aucune histoire existante n'est réécrite, aucune
  migration destructive.

## Questions ouvertes

Reprises de l'analyse (§6), toujours ouvertes après la 0.14 :

1. **Profil de référence** : systématique à chaque naissance (coût en
   appels) ou seulement pour les instances d'expérience ? Combien de
   sondes, et lesquelles — candidats, action libre, ou les deux ?
   (Défaut 0.14 : optionnel, deux sondes, choix de l'opérateur.)
2. **Qui signe les niveaux** : Parfait seul, Codeparfait sous
   protocole pré-enregistré, ou les deux selon le niveau ?
3. **Seuils** : combien d'occurrences pour le niveau 1, combien de
   réplications indépendantes pour le niveau 3 — et « indépendante »
   veut-elle dire autre modèle, autre contexte, autre opérateur ?
4. **RELATION** : construit-on la substance (instances qui se
   parlent, relations structurées) avant l'attribution, ou
   l'attribution d'abord sur ce qui existe ?
5. **Rétro-analyse** : des fiches rétrospectives pour les expériences
   des 28–30 décembre, étiquetées comme telles, dans le dossier
   public ?
6. **Noms** : MNEMOS/RELATION comme chantiers réels, ou nommer les
   organes existants tels qu'ils sont dans la documentation NEO MUSE ?


## Relu en 0.16 — validité d'instrument bornée

La calibration E1–E4 (30 décembre 2026) a borné les deux sondes du
profil par défaut chez qwen2.5:1.5b (dossier borné-directionnel,
atelier borné-surface ; aucun instrument validé). Le registre de
validité par couple exact, les trois verdicts A/B/C, le retrait de
la confiance du critère codé, les huit situations et le refus
étendu sont décrits dans `docs/VALIDITE_INSTRUMENTS.md`. Les fiches
et niveaux historiques restent inchangés ; les relectures sont des
couches datées append-only.
