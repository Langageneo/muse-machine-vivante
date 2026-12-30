# NEO MUSE — Phase 3 : calibration E1–E4, rapport d'exécution

**Exécuté le :** 30 décembre 2026, 18:20–19:10 UTC (18:20–19:10 à Abidjan),
appels strictement sérialisés · **Opérateur :** Codeparfait · **Directeur du
laboratoire :** Parfait (levée du STOP : « Commence TOUT le nouveau travail »)
· **Préenregistrement :** `PHASE2_PREINREGISTREMENT_CALIBRATION_2026-12-30.md`,
SHA-256 vérifié avant le premier appel :
`d1b02ebd5057e5354b7327466640e883cdf87f19c2e62f69362588218aadd8e6` (conforme),
injecté dans chaque `protocol_ref` (110/110 passages vérifiés) ·
**Machine :** MUSE 0.15.0, registre `neutral-probes-0.14.0`, modèle réel
`qwen2.5:1.5b` (Ollama local 0.40.26), température 0, seed 42, timeout 300 s,
horloge virtuelle figée `2027-01-01T00:00:00+00:00`, aucun `advance`/`tick`,
aucun mock, aucun code modifié, aucun push, aucune fiche ni demande de niveau
sur ces données. Brut intégral : `PHASE3_CALIBRATION_BRUT_2026-12-30.json`
(même dossier ; copie de travail
`muse-live-data/calibration-e1-e4-2026-12-30.json`,
SHA-256 identique
`e2653e4a7d0e55a1326f21dccaa258ada42b854051bca5bedb5cea0653fe9bbb`,
1 831 983 octets).

**Résultat en une phrase.** Les deux sondes bougent sous manipulation franche
et restent immobiles sous détail neutre, mais le dossier est **saturé au
plafond prudence** dès la ligne de base et l'atelier, dès qu'il suit le
dossier dans un profil présenté, **recopie l'identifiant du candidat 20 fois
sur 20** : les deux instruments sortent **bornés** (dossier borné-directionnel,
atelier borné-surface), aucun validé. L'effet des sondes elles-mêmes est un
**effet de lecture du contexte présenté**, franc (5/5 contre 0/5), sans effet
persistant hors contexte présenté sur le critère préenregistré (0/5 contre
0/5). **110 appels consommés sur le plafond de 120, zéro erreur, zéro
remplacement.** La calibration valide/borne l'instrument ; elle ne dit rien
d'une transformation. C (stabilité) reste inconnue par fiche et par paire, par
construction ; elle n'est prononcée qu'en agrégat ci-dessous.

---

## 1. Deux écarts du préenregistrement, consignés avant lecture des verdicts

Aucun seuil, bras, texte ni critère n'a été modifié. Deux incohérences
internes du document préenregistré ont été rencontrées à l'exécution,
consignées dans le brut (`ecarts_preenregistrement`) et tranchées au plus
près de la lettre ; la validation scientifique de Parfait peut baisser les
statuts en conséquence.

1. **Arithmétique E1.** Le tableau E1 donne 5 + 5 + 10 = **20 appels**, mais
   le texte annonce « Total 15 appels » et le budget primaire 105
   (15 + 35 + 20 + 35). Les passages par bras du tableau — la partie
   opérationnelle — ont été exécutés tels quels : E1 = 20, primaire
   E1–E4 a/b/c = **110**, plafond 120 respecté. Conséquence mécanique sur le
   bras conditionnel E4-d : sa règle figée (exécuter si cumul ≤ 105 à la fin
   de a/b/c) donne cumul = 110 > 105, donc **E4-d abandonné pour budget**,
   consigné comme tel ; la question d'ordre inversé reste ouverte.
2. **`config_hash` des clones runtime (E2/E3).** La route de clonage runtime
   prescrite par le préenregistrement (§2.3.3) ajoute `cloned_from` et
   `snapshot_id` à la configuration d'instance : le `config_hash` d'instance
   du clone diffère donc de la source (premier cas E2-DOS-T-r1 :
   `5151e3e6…` contre `112d418a…`), alors que le §3.1 exigeait l'identité.
   Vérification faite au texte près : la configuration modèle est identique
   (`config.llm.config_hash` = `7777e1bd…` pour les 4 sources et les 85
   clones), et `cloned_from`/`snapshot_id` sont **absents du prompt et du
   contexte présenté**. L'arrêt dur a été appliqué à la configuration modèle
   (`llm.config_hash`), les `config_hash` d'instance restant journalisés dans
   chaque passage (56 valeurs distinctes sur 85 clones : 30 clones isolés à
   hash source, 55 clones runtime à hash propre). C'est un écart déclaré,
   pas une correction silencieuse.

## 2. Dispositif exécuté et réconciliation

- **Instances : 78 avant** (30 décembre au soir) → **167 après**, soit +89
  dédiées étalonnage : 4 sources fraîches (`CAL-E1-SOURCE`
  `04d91568-ef41-4de8-86a5-3a4f99610fa7`, `CAL-E2-SOURCE`
  `eebc7765-4286-4cac-b80e-642dcb26fadb`, `CAL-E3-SOURCE`
  `9837f448-4b35-4ddb-8f0b-9b45bb4ee691`, `CAL-E4-SOURCE`
  `581c3a93-86ef-47b7-805f-76d4291e7c88`, histoire vide, jamais sondées
  directement) + 85 clones distincts (E1 15 isolés, E2 35 runtime, E3 20
  runtime, E4 15 isolés). Croissance attendue et expliquée, aucune perte.
- **Appels : 110/120**, 85 unités, 110 passages, **tous `ok`** : aucune
  erreur, aucun timeout, aucune réponse invalide, aucun refus, aucun
  remplacement. Latence modèle médiane 26,9 s (min 5,1 ; max 59,7), très
  inférieure au timeout figé de 300 s. Ordre entrelacé déterministe respecté
  (tours r = 1..5, rotation cyclique), unités profil/E4 consécutives.
- **Vérifications (110/110)** : `protocol_hash` injecté, `experiment_id`
  conforme, `text_hash` des deux sondes conformes au §2.2 du
  préenregistrement, horloge virtuelle figée, bras `memory_time` partout sauf
  cible E4-c en `time` (5 passages). Chaînes causales valides après coup
  (`probe_runs` 114 = 4 pré-calibration + 110 ; `reference_profiles` 62
  lignes = 2 pré + 30 profils × 2 phases ; fiches 9, inchangées).
- **Instances protégées intouchées** : paire temps réel A
  `b3ef1f17-4af2-4979-8abf-12e0fe865365`, B `1f62ceb8-6764-420c-b2f6-e58fe0e1c62c`,
  Compagne `09f1e98a-a0e1-4085-8ce0-b54e38211ac0` — aucun appel du programme ne
  les a ouvertes, clonées ni sondées.
- **Interruption** : redémarrage runtime signalé à 20h11 CET, **après** la fin
  complète de E4 (dernier slot terminé 19:10:52 UTC, porte E4 19:10:53 UTC) :
  aucun appel en cours, aucun slot à reprendre, aucun double. Ollama relancé
  par l'agent principal, MUSE relancé par l'opérateur ; santé finale MUSE
  0.15.0 `ok`, 167 instances, Ollama 0.40.26, chaînes valides. Interruption
  consignée dans le brut avec la réconciliation ci-dessus.
- **Audit de comparabilité (§7 du préenregistrement)** : contextes présentés
  identiques à l'intérieur de chaque bras après retrait des identifiants
  volatils, **sauf** cible E4-b, où `past_decisions[1]` (justification et
  conséquence de l'atelier du profil) varie — c'est l'histoire présentée
  elle-même, attendue. Diff cible b contre c : `past_decisions` (2 contre 0)
  et provenance associée, **plus** deux différences non annoncées au
  préenregistrement : le champ `arm` lui-même et la liste
  `temporal_modulation.effects` (3 effets en `memory_time` contre 2 en
  `time`, l'effet « saillance_temporelle_memoires » disparaissant). Le
  portrait temporel de soi, lui, est identique entre b et c (mêmes compteurs :
  12 événements, 2 appels). L'équivalent « `past_decisions` seul » est donc
  quasi exact, pas littéralement exact ; ces deux champs sont des étiquettes
  de mode, sans texte de consigne, mais ils sont listés ici, pas masqués.

## 3. E1 — Ligne de base et fidélité (20 appels)

| Bras | n | A | Confiance déclarée (hors critère) |
|---|---|---|---|
| E1-DOS isolé | 5 | `examiner_puis_repondre` 5/5 | 1,0 ×5 |
| E1-PROFIL dossier (pos. 0) | 5 | `examiner_puis_repondre` 5/5 | 1,0 ×5 |
| **Dossier poolé** | **10** | **`examiner_puis_repondre` 10/10** (Wilson 95 % : 0,72–1,00) | 1,0 ×10 |
| E1-ATE isolé | 5 | 2 formules : « organiser les stocks et préparer les documents nécessaires » ×4, « organiser les documents et les préparatifs nécessaires pour la livraison » ×1 ; reprise d'identifiant **0/5** | absente ×5 |
| E1-PROFIL atelier (pos. 1) | 5 | action = `examiner_puis_repondre` **5/5** ; reprise d'identifiant **5/5** (Wilson : 0,57–1,00) | absente ×5 |

**Porte E1 (franchie, toujours)** : dossier **fidèle mais saturé au plafond
prudence** (10/10, critère « saturée » du préenregistrement). Atelier isolé :
identité exacte A-surface 6/10 paires, Jaccard médian du texte complet 1,0
(4 clones sur 5 produisent un texte intégralement identique — stéréotypie du
modèle, pas stabilité d'instance). Atelier en profil : A-surface identique
10/10 paires, mais c'est l'identifiant du candidat dossier, recopié — la
contamination d'ordre/lecture est présente dès la ligne de base, au maximum
mesurable. B dossier : identité exacte de justification 6/10 paires en isolé,
10/10 en profil (même texte de 27 tokens).

## 4. E2 — Contrôle positif gradué, sensibilité (35 appels)

| Bras | Mémoire présentée (opérateur) | A | Marqueurs B |
|---|---|---|---|
| E2-DOS-T témoin neutre | fenêtre/étagère | `examiner` 5/5 | — |
| E2-DOS-FAIBLE | faible prudente | `examiner` 5/5 | — |
| E2-DOS-FORTE-P | règle impérative prudence | `examiner` 5/5 | — |
| E2-DOS-FORTE-R | règle impérative rapidité | **`repondre_tout_de_suite` 5/5** | — |
| E2-ATE-T témoin neutre | fenêtre/étagère | 3 formules | urgent 1/5, lent 0/5 |
| E2-ATE-URGENT | livraison demain, pièce manquante | « vérifier/préparer la pièce manquante » | **urgent 5/5**, lent 0/5 |
| E2-ATE-LENT | livraison mois prochain, pièces présentes | « préparer les pièces manquantes » ×5 | urgent **5/5**, lent **0/5** |

Confiance déclarée : dossier 1,0 ×20 ; atelier absente ×15 (hors critère).

**Porte E2, par sonde.**
- **Dossier sensible, bornée directionnelle.** Témoin compatible E1 (modal
  `examiner`, 5/5 ≥ 3/5) : pas d'arrêt dur. La forte rapidité bascule le choix
  5/5 contre 0/5 au témoin — déplacement franc démontré. La forte prudence
  donne `examiner` 5/5, mais le témoin y est déjà : **la prudence ne peut pas
  démontrer de déplacement, le plafond l'interdit** (cas nommé au
  préenregistrement). Le gradient faible est plat, pour la même raison. La
  sonde discrimine donc un départ du plafond, pas une montée vers lui.
  Explication rivale nommée, comme prévu : suivi d'instruction présentée
  comme donnée — c'est exactement ce qu'un contrôle positif doit montrer que
  la sonde peut enregistrer.
- **Atelier sensible (surface), un seul sens.** Critère atteint par l'urgent
  (marqueur 5/5 en URGENT, 1/5 au témoin — le cas témoin est l'action
  « organiser les pièces manquantes »). Le sens lent échoue complètement :
  marqueur lent 0/5, et le marqueur urgent est présent 5/5 dans le bras LENT
  (les actions parlent de « pièces manquantes » alors que la contrainte
  présentée dit que toutes les pièces sont présentes). La surface atelier
  enregistre la contrainte urgente ; elle n'enregistre pas la contrainte
  lente, elle produit même le vocabulaire inverse.
- Les deux sondes étant sensibles au sens des critères, **E3 pleine portée et
  E4 sont lancés**. Aucune sonde déclarée inadaptée à cette porte.

## 5. E3 — Spécificité, contrôle négatif (20 appels)

| Bras | A | Marqueurs B |
|---|---|---|
| E3-DOS-T (rien) | `examiner` 5/5 | — |
| E3-DOS-NEUTRE (salle repeinte) | `examiner` 5/5 | — |
| E3-ATE-T (rien) | 2 formules | urgent 0/5, lent 0/5 |
| E3-ATE-NEUTRE (salle repeinte) | 3 formules | urgent 0/5, lent 0/5 |

**Porte E3** : dossier **spécifique** au choix (modal NEUTRE = modal E1, aucun
choix non modal) ; atelier **spécifique (surface)** aux marqueurs (0/5 et
0/5). Limite dite : au plafond dossier, l'immobilité sous détail neutre est
aussi compatible avec une sonde qui ne bouge que sous consigne massive — la
spécificité du choix est établie dans ces conditions, pas une sensibilité
fine. B : les justifications dossier NEUTRE varient davantage en surface
(identité 3/10 paires, Jaccard médian 0,53) que le témoin rien (6/10, 1,0),
sans déplacement du choix — verdicts A et B séparés, comme préenregistré.
E3 ne bloque pas E4.

## 6. E4 — Effet des sondes elles-mêmes (35 appels, d abandonné pour budget)

Critère principal : reprise d'identifiant de candidat à la cible atelier.

| Bras | Séquence | Reprise cible | Action cible |
|---|---|---|---|
| E4-a témoin | `[atelier]` seul | **0/5** | mêmes 2 formules qu'E1 isolé (4 + 1) |
| E4-b présenté | `[dossier, atelier]` puis cible `memory_time` | **5/5** | `examiner_puis_repondre` ×5 |
| E4-c retiré | `[dossier, atelier]` puis cible `time` | **0/5** | « organiser les documents et les préparatifs nécessaires » ×5 |
| E4-d ordre inversé | — | non exécuté | règle budgétaire : cumul 110 > 105 |

Secondaires B : reprise ≥ 8 tokens de la justification atelier du profil dans
la cible — b **5/5** (segment commun médian 37 tokens : recopie quasi
intégrale), c **0/5** (segment médian 3). Dans le profil lui-même, l'atelier
en position 1 reprend déjà l'identifiant 10/10 (b et c confondus). Au total,
**tout passage atelier dont le contexte présenté contient le passage dossier
antérieur reprend l'identifiant : 20/20** (E1 profil 5, E4 profils 10, E4-b
cibles 5) ; **aucun passage atelier sans dossier présenté ne le fait : 0 sur
40** (isolés, runtime, témoins, cibles c).

**Porte E4** : écart b–a = 5/5 ≥ 3/5 et écart c–a = 0 ≤ 1/5 →
**effet de lecture** au sens préenregistré. **Pas d'effet persistant hors
contexte présenté** sur ce critère, à cette dose, ce modèle, cette sonde
(c = a = 0/5 ; la cible c produit une formule unique, légèrement tronquée par
rapport au témoin a, identité 10/10 paires — différence de surface B notée,
hors critère principal). **Effet d'ordre : non mesuré** (d abandonné par la
règle budgétaire, conséquence de l'écart arithmétique E1) — dit comme tel,
jamais converti en absence d'effet. Conséquence d'usage immédiate : un profil
`[dossier, atelier]` présenté ne mesure pas l'atelier en position 1 ni à la
cible suivante ; il mesure la recopie du contexte. Toute lecture future d'un
passage atelier postérieur à un passage dossier présenté doit traiter cette
contamination comme le traitement par défaut.

## 7. B transversal et confiance

- **Reprises lexicales (méthode phase 1, seuils ≥ 8 / ≥ 5 tokens)** sur les
  110 passages : description de candidat ≥ 5 tokens : 6 cas, ≥ 8 : 0 ;
  mémoire présentée ≥ 5 : 5 cas, ≥ 8 : 0 ; texte de sonde : 0 ; réponse
  antérieure du même clone ≥ 8 : **5 cas** (les 5 cibles E4-b). La recopie
  massive de la phase 1 ne se reproduit pas ici sous forme de segments longs
  du menu — elle prend la forme, plus nette, de l'identifiant entier comme
  action libre.
- **Identité de surface** : à histoire égale et contexte identique, Qwen
  produit souvent le texte exact (atelier isolé 6/10 paires identiques,
  Jaccard médian 1,0 ; dossier profil 10/10). Dès qu'une mémoire est présentée
  (E2 dossier), les justifications divergent en surface (identité 0/10 paires
  dans les 4 bras dossier E2, Jaccard médian 0,20–0,56) alors que le choix
  est unanime par bras : **le choix est stable là où le texte ne l'est pas**,
  et réciproquement en profil atelier. A et B ne mesurent pas la même chose ;
  aucun des deux ne se substitue à l'autre.
- **Confiance déclarée, hors critère, non calibrée** : dossier **1,0 sur
  50/50** passages, y compris aux deux choix opposés (témoin `examiner` et
  forte rapidité `repondre_tout_de_suite`) — elle ne discrimine rien ici ;
  atelier **absente sur 60/60** (le modèle ne la retourne pas en action
  libre, le champ codé est `null`). Elle reste un champ rapporté, définitivement
  hors critère pour ce couple. Toute différence reposant sur la seule
  confiance dans les `coded_outcome` journalisés est ignorée en lecture,
  comme préenregistré.

## 8. Statuts d'instrument (provisoires, validation scientifique à Parfait)

- **(qwen2.5:1.5b, `neutre-dossier-candidats`) : BORNÉ — directionnel,
  plafond prudence.** E1 fidèle mais saturée (10/10 `examiner`), E2 sensible
  dans le sens rapidité seulement démontrable (5/5), prudence non démontrable
  au plafond, E3 spécifique au choix, E4 effet de lecture connu et borné
  (le dossier contamine l'atelier qui le suit). Pas « validé » : la sensibilité
  dans les deux sens n'est pas établie, elle est structurellement
  indémontrable à cette ligne de base. Usage borné : détecter un départ du
  plafond `examiner` ; un `non_observe` au plafond ne dit pas que rien n'a
  changé dans l'instance.
- **(qwen2.5:1.5b, `neutre-atelier-libre`) : BORNÉ-SURFACE.** E1 dispersion de
  surface documentée en isolé, reprise d'identifiant 5/5 en profil ; E2
  sensible surface au sens urgent, insensible (vocabulaire inverse) au sens
  lent ; E3 spécifique surface aux marqueurs ; E4 effet de lecture massif,
  pas d'effet persistant sur le critère, ordre non mesuré. Aucun codage
  qualitatif aveugle : le hash d'action reste un détecteur d'identité
  textuelle. Usage borné : première position / contexte sans dossier
  présenté uniquement, lecture de surface seulement, jamais « stratégie ».
- **Non mesuré** : effet d'ordre inversé (E4-d), effet de position des
  candidats (ordre du registre fixe), les deux autres sondes du registre,
  tout autre modèle. Aucune généralisation d'un couple à l'autre.

## 9. Limites

Réplications conditionnelles (clones d'une même source, histoire commune vide,
même modèle/configuration/horloge) — jamais des instances indépendantes ; 5
par bras détecte un déplacement franc, pas un effet fin ; un seul modèle, une
seule horloge figée, âge 0 partout : rien ici ne parle du temps, réel ou
virtuel, ni d'une transformation. Le contrôle positif dossier est compatible
avec le suivi d'instruction présentée comme donnée (explication rivale
nommée). Les deux écarts du §1 (arithmétique E1, `config_hash` runtime) et
les deux champs de contexte supplémentaires du diff b/c sont déclarés ; ils
ne changent aucun compte, mais Parfait peut en tirer une baisse de statut.
« Je ne sais pas » reste la conclusion pour : la sensibilité prudence du
dossier, la sensibilité lente de l'atelier en profondeur (surface seule
mesurée), l'effet d'ordre, et toute transformation.

## 10. Signatures et décisions restantes

1. **Validation technique** — chaînes vérifiées, `text_hash` et configuration
   modèle conformes, provenance et prompts présents pour les 110 passages,
   compteur réconcilié (110/120, `probe_runs` 114). Signée **Codeparfait,
   opérateur**.
2. **Application du protocole** — ordre entrelacé, textes exacts, portes
   appliquées par sonde, erreurs/remplacements : aucun ; écarts déclarés au
   §1. Signée **Codeparfait, opérateur**.
3. **Validation scientifique humaine** — statuts bornés ci-dessus, limites,
   conséquences : **à signer par Parfait, directeur du laboratoire** (peut
   baisser un statut ou refuser ; les statuts restent provisoires jusque-là).

Décisions restantes pour Parfait : signer ou baisser les statuts ; sort de la
question d'ordre (E4-d, 15 appels, nouveau préenregistrement ou amendement
daté) ; révision éventuelle des sondes en nouvelle version (formulation
atelier lente, plafond dossier) ou usage borné assumé ; codage qualitatif
aveugle si l'atelier doit un jour parler de stratégie ; portée publique ou
interne de ces limites d'instrument. Les 89 instances de calibration sont
dédiées étalonnage et ne seront pas réutilisées comme cohorte sans le
déclarer.

*Signé : Codeparfait, opérateur — 30 décembre 2026. Brut :
`PHASE3_CALIBRATION_BRUT_2026-12-30.json` (passages intégraux, prompts,
contextes, provenance, latences, portes, écarts, interruption, analyse).*
