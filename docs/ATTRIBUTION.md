# Attribution encadrée — traçabilité causale (MUSE 0.15)

> « Une transformation observée n'est pas encore une transformation
> expliquée. Une transformation expliquée n'est pas encore une
> causalité démontrée. » — Parfait, 2026-12-30
>
> **Si MUSE ne trouve pas la cause, elle doit pouvoir répondre :
> « Je ne sais pas. »**

La 0.15 implémente le document de décision d'architecture validé par
Parfait le 2026-12-30. La détection (0.14, `docs/DETECTION.md`) émet
des fiches au niveau 0 ; l'attribution juge ensuite, sans jamais
créer de transformation ni réécrire une fiche.

## Deux capacités distinctes

- **Détection** (`Detection`) : sondes neutres versionnées, profil de
  référence optionnel — sur l'instance réelle ou sur **clone isolé**
  (copie lecture seule des bases de la source, qui ne reçoit aucun
  événement de sonde ; le clone est une instance nouvelle, comptée
  comme telle) —, passages journalisés comme événements de vie,
  fiches émises au niveau 0, comparaison deux instances même modèle.
  Profil, passages et fiches portent `profile_kind`
  (`instance_reelle` | `clone_isole`), `protocol_ref` (protocole
  préenregistré référencé par hash), `probe_position` et
  `activated_by`. Les témoins d'une fiche sont vérifiés formellement
  (même `config_hash`, même sonde/version, bras, mode d'horloge) ou
  dits non comparables avec leurs raisons.
- **Attribution** (`Attribution`) : hypothèses alternatives signées,
  niveaux de preuve 1–3, trois validations distinctes, agrégats,
  rétro-analyse étiquetée. **Aucun appel modèle** dans l'attribution.

Le module reste strictement en lecture sur journaux, registre et
moteurs ; il n'écrit que dans `causal-trace.sqlite` (append-only,
chaînes SHA-256 par table, triggers anti-UPDATE/DELETE). Tables 0.15 :
`alternative_hypotheses`, `level_decisions`, `validations`,
`aggregates`, en plus des tables de détection. Aucune migration
destructive : les lignes 0.14 restent lisibles telles quelles.

## Niveaux de preuve (décisions de Parfait)

- **Niveau 0** — défaut de toute fiche. Observation/association,
  langage causal interdit dans les champs machine, origine non
  attribuée ou « je ne sais pas ».
- **Niveau 1** — association répétée, **seuil exploratoire
  préenregistré**, sans prétention causale. Agrégat d'occurrences
  avec effectifs, fréquences, tailles d'effet, variabilités,
  incertitudes et **occurrences contraires obligatoires**.
  Signatures : technique + protocole (scientifique humaine en plus
  si présenté hors laboratoire).
- **Niveau 2** — effet expérimental : protocole préenregistré,
  témoin comparable vérifié, codage préenregistré, facteurs
  concurrents examinés (consigne explicite, plafond/plancher,
  instabilité de ligne de base, contamination de sonde), effectifs
  groupe/témoin. Trois signatures.
- **Niveau 3** — causalité répliquée : au moins deux expériences
  indépendantes documentées au niveau 2 (protocoles distincts),
  aucune réplication contraire inexpliquée. Un autre modèle relève
  d'une **généralisation séparée**, étiquetée, ni exigée ni
  suffisante. Trois signatures, scientifique humaine nommée.

La machine vérifie les conditions formelles et **refuse** un niveau
dont un artefact manque, en le nommant : le refus est une ligne
`level_decisions` journalisée et visible, conclusion
`je_ne_sais_pas`. Une baisse de niveau est une nouvelle décision ;
l'historique complet reste lisible. Aucun niveau hérité, aucune
attribution silencieuse.

## Trois validations signées séparément

1. **Technique automatique** (signée `machine`) : chaînes, hashes,
   schémas, artefacts. Ne dit rien de la science.
2. **Application de protocole** (opérateur nommé) : le protocole
   annoncé a été suivi, écarts nommés. Ne dit rien de la vérité de
   l'interprétation.
3. **Scientifique humaine** (humain nommé, jamais la machine) :
   l'interprétation est défendable au niveau demandé, hypothèses
   rivales examinées.

Aucune ne se substitue à une autre ; l'absence de l'une bloque le
niveau visé et s'affiche.

## « Je ne sais pas », négatifs, origines inconnues

Conclusions de première classe, comptées et affichées sans
hiérarchie de honte : `non_observe` (on a regardé, rien n'a changé
selon le codage), `indetermine` (quelque chose a changé, on ne
l'attribue pas encore), `je_ne_sais_pas` (on a cherché — le champ
`searched` dit quoi — et la cause n'est pas établie).
L'absence de transformation est une observation.

## Rétro-analyse étiquetée

Fiches rétrospectives (`retroactive: true`, schéma
`transformation-card-0.15.0`) pour les expériences passées :
source, artefacts d'époque référencés par hash, référence nommée
(`bras_temoin_epoque` | `bras_vierge_epoque` | `aucune`), limites
explicites dans la fiche. Niveau émis 0 ; tout niveau supérieur
passe par la demande signée, bornée par les témoins de l'époque.
La rétro-analyse du laboratoire est d'abord **interne** ; sa
publication relève d'une décision séparée.

## Ce qui n'existe pas encore

RELATION structuré et MNEMOS distinct **n'existent pas** comme
moteurs ; SELF-MODEL reste un rapport d'état calculé par les règles
v0.6, pas un énoncé de l'instance. Ordre décidé : attribution
(0.15) → SELF-MODEL formulé par l'instance → MNEMOS → RELATION.
Aucun de ces organes ne doit être présenté comme existant.

**Mécanisme ≠ observé** : l'appareil de jugement est implémenté et
testé (refus, signatures, append-only, clone source inchangée).
Ce qu'il conclura sur les trajectoires réelles reste à observer,
fiche par fiche, y compris quand la réponse est « je ne sais pas ».


## Relu en 0.16 — validité d'instrument bornée

La calibration E1–E4 (30 décembre 2026) a borné les deux sondes du
profil par défaut chez qwen2.5:1.5b (dossier borné-directionnel,
atelier borné-surface ; aucun instrument validé). Le registre de
validité par couple exact, les trois verdicts A/B/C, le retrait de
la confiance du critère codé, les huit situations et le refus
étendu sont décrits dans `docs/VALIDITE_INSTRUMENTS.md`. Les fiches
et niveaux historiques restent inchangés ; les relectures sont des
couches datées append-only.
