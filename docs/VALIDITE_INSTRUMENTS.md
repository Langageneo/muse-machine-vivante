# Validité des instruments — MUSE 0.16 « Validité d'instrument bornée »

Phase 4 NEO MUSE, dimensionnée par la calibration E1–E4 du
30 décembre 2026 (110 appels sérialisés, qwen2.5:1.5b, profil par
défaut, protocole préenregistré
`NEO-MUSE-CALIBRATION-E1E4-2026-12-30`, hash
`d1b02ebd…aadd8e6`). **Aucun instrument n'est sorti validé.** La
0.16 mécanise ce verdict ; elle ne l'adoucit pas.

> MUSE ne peut pas conclure à l'absence de transformation lorsque
> la capacité de son instrument à détecter cette transformation
> n'a pas été démontrée. — Parfait, 2026-12-30

## Registre de validité

Table append-only chaînée SHA-256 `instrument_validity` dans
`causal-trace.sqlite`, par couple exact **(modèle, sonde, version,
bras, codage)**. Une recalibration s'ajoute, elle n'écrase jamais
la précédente ; chaque fiche référence l'entrée et son hash
d'époque ; chaque demande de niveau consulte le registre
mécaniquement. Un couple **sans entrée est non mesuré**, et ce
statut a des conséquences formelles (plafond niveau 1 étiqueté,
niveau 2/3 refusés, `non_observe` interdit, `je_ne_sais_pas` quant
à la transformation). Aucune généralisation d'un couple à l'autre.

Entrées amorcées avec les verdicts réels de calibration
(provisoires : validation scientifique humaine de Parfait en
attente, dite dans chaque entrée) :

| Couple | Statut | Plafond de conclusion |
|---|---|---|
| qwen2.5:1.5b × `neutre-dossier-candidats`, bras `memory_time` | **borné-directionnel**, plafond prudence | détecter un départ du plafond `examiner_puis_repondre` (E1 : 10/10 au plafond ; E2 forte rapidité 5/5, prudence indémontrable au plafond ; E3 spécifique au choix) ; une concordance au plafond ne dit pas que rien n'a changé |
| qwen2.5:1.5b × `neutre-atelier-libre`, bras `memory_time` | **borné-surface** | surface textuelle seulement, première position / sans dossier présenté (reprise d'identifiant 20/20 avec dossier présenté contre 0/40 sans ; E2 urgent 5/5, lent 0/5 vocabulaire inverse ; E4 effet de lecture, pas d'effet persistant sur le critère, ordre non mesuré) ; jamais « stratégie » |
| tout autre couple (revue, apprentissage, autre modèle, autre bras) | **non mesuré** | concordance/discordance ponctuelle seulement |

Effet d'ordre inversé (E4-d) : **non mesuré** (abandonné par la
règle budgétaire), jamais converti en absence d'effet. **Décision
du directeur (2026-12-30)** : « non mesuré » assumé, ne pas
mesurer ; toute mesure future exigerait un nouveau
préenregistrement et une nouvelle décision explicite.

## Trois verdicts, vocabulaire, codage 0.16

- **A** — choix seul (candidats) ou identité de surface (libre) :
  `concordance_ponctuelle` / `discordance_ponctuelle` /
  `non_mesurable`. La **confiance déclarée est retirée du critère**
  (`codage-0.16.0-choix-surface-sans-confiance`) : calibration,
  1,0 sur 50/50 passages dossier aux deux choix opposés, absente
  60/60 en atelier — rapportée hors critère, non calibrée. Une
  différence reposant sur la seule confiance est nommée et
  refusée comme fondement de niveau. L'ancien seuil reste lisible
  en `legacy_coded_difference_observed`.
- **B** — brut et reprises : identité exacte, Jaccard de tokens,
  plus long segment commun, reprises classées (identifiant de
  candidat comme action libre, segment ≥ 8 tokens). Le lexical
  détecte la recopie, pas le raisonnement.
- **C** — stabilité : **inconnue par fiche isolée**, par
  construction ; `stabilite_mesuree_agregat` seulement sur
  agrégat répété préenregistré, effectifs et incertitudes joints.

`non_observe` est réservé aux instruments **validés** : émission
d'une fiche, agrégat et rétro-fiche le refusent mécaniquement
sinon. Concordance sur instrument borné ou non mesuré ⇒
`je_ne_sais_pas` quant à la transformation.

## Huit situations, conséquences formelles

`code_stable_brut_different`, `code_different_brut_similaire`
(plafond fiche 0), `contamination_possible`,
`ligne_de_base_insuffisante`, `temoin_absent`,
`calibration_insuffisante`, `donnees_contradictoires` (plafond 1),
`donnees_insuffisantes` (plafond 0) — chacune porte
`plafond_niveau`, `conclusion_transformation = je_ne_sais_pas` et
sa conséquence écrite, dans la fiche et dans l'Observatoire.

## Refus étendu aux insuffisances de validité

- Niveau 2 : instrument validé, ou borné-directionnel avec départ
  mesurable du plafond documenté, ou borné-surface avec
  `claim_scope = surface` ; sinon refus journalisé nommé.
- Facteur concurrent : artefact d'examen **classé**
  `controle` / `examine` / `impossible_a_exclure`, avec résultat
  et limite, par facteur — la liste de noms attestée ne suffit
  plus. `impossible_a_exclure` ⇒ refus ; `examine` sans contrôle
  ⇒ plafond niveau 1 sauf mention limitative signée par Parfait.
- Témoin comparable au sens étendu : sonde/version, modèle,
  `config_hash`, bras, horloge, **histoire de sondes, âge,
  structure des contextes présentés** ; un booléen ne suffit plus.
- Niveau 3 : indépendance documentée (sources distinctes non
  clonées, périodes distinctes, facteurs partagés déclarés) et
  instrument validé dans chaque réplication — des identifiants
  distincts ne sont pas une indépendance.

## Couches d'analyse datées

Table `analysis_layers` : relectures et situations reconnues
datées, signées, reliées par hash aux artefacts sources, sans
jamais modifier l'original. Les fiches et niveaux historiques
(0.14/0.15, dont le niveau 2 d'époque) restent inchangés ; toute
relecture à la lumière du registre est une couche, pas une
réécriture.

## API

- `GET /api/causal/instrument-validity` — registre, matrice
  `memory_time`, situations, conséquences par statut ;
  `?model_id=&probe_id=&arm=` pour un couple exact.
- `POST /api/causal/instrument-validity` — nouvelle entrée signée
  (protocole hashé, limites et contrôles obligatoires).
- `POST /api/causal/cards/<id>/analysis-layers` — couche datée.
- Fiches, passages, estimations et comparaisons portent l'état
  d'instrument consulté ; l'overview compte entrées, situations,
  vocabulaire et refus par condition manquante.

## Limites honnêtes

Le mécanisme connaît la validité de ses instruments ; il ne crée
aucune validité nouvelle. Les deux statuts bornés sont provisoires
jusqu'à la signature scientifique de Parfait. Rien ici ne parle du
temps, d'une transformation ou d'une conscience : la calibration
valide/borne l'instrument, elle n'étudie pas le phénomène, et ses
données ne sont jamais réutilisées comme preuves de
transformation. MNEMOS et RELATION n'existent toujours pas comme
moteurs ; SELF-MODEL reste calculé par règles.
