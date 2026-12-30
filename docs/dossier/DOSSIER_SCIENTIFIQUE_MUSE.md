# Dossier scientifique MUSE — version 2

**Date :** 30 décembre 2026 au soir · **Version du dossier :** 2
(couche datée ajoutée au-dessus de la version 1 du même jour, conservée
intégralement en historique ci-dessous, résultats non réécrits) ·
**Machine :** MUSE 0.17.0 « Organes NEO MUSE » · **Laboratoire :**
169 instances au 30 décembre 2026 au soir (chronologie datée §A) ·
**Tests :** 300 verts · **Dernière publication :** 0.15, commit
`6c782f1e3d2cfd4a6ad1aac4fb450178bfaf6185` sur
`Langageneo/muse-machine-vivante` ; la publication 0.16 + 0.17 +
dossier du soir est préparée, non poussée, en attente de l'approbation
du directeur de recherche.

> « Nous avons suffisamment de matière pour commencer à établir un
> dossier scientifique de MUSE : architecture, protocoles, résultats
> positifs, résultats négatifs, limites et décisions. Il faut maintenant
> éviter que le laboratoire passe plus de temps à analyser sa propre
> architecture qu'à produire des observations rigoureuses. »
> — Parfait Guiri, directeur de recherche, 2026-12-30

**Comment lire ce dossier.** Chaque affirmation est reliée à sa source :
rapport d'expérience, données brutes, document d'architecture ou commit.
Les données et les interprétations sont séparées. Aucun niveau de preuve
n'est modifié rétroactivement. La rétro-analyse 0.15 est **interne, non
publiée** : elle est signalée comme telle partout où elle est citée, et
le document lui-même n'est pas publié. Le dossier public vit dans
`docs/dossier/` du dépôt ; ce document-ci est la compilation unique et
datée qui le surplombe, publiée dans `docs/dossier/` à partir de cette
version 2.

**Résumé version 2, en une phrase.** Le soir du 30 décembre 2026, le
laboratoire a mesuré ses propres instruments avant de conclure quoi que
ce soit de plus : les deux sondes neutres, chez qwen2.5:1.5b, sortent
**bornées, aucune validée** (dossier borné-directionnel au plafond
prudence, atelier borné-surface avec recopie d'identifiant 20/20 quand
le dossier le précède dans le contexte présenté) ; la validité bornée
est devenue un mécanisme de la machine (0.16) ; et les trois organes
SELF-MODEL énoncé, MNEMOS et RELATION existent désormais comme moteurs
réels (0.17), exercés avec de vraies IA — avec, comme premiers
résultats, une recopie mot pour mot entre instances et deux refus de
retenir une mémoire auto-écrite, conservés tels quels. L'effet de
consigne reste le seul effet comportemental au niveau de preuve 2 ;
aucun effet propre du fait raconté, du fait subi unique, de l'âge à
contenu figé, du snapshot de soi ni de la modulation temporelle n'a été
démontré sur les sondes utilisées. La question centrale reste ouverte,
et elle est maintenant posée avec des instruments dont on connaît les
bornes.

---

## A. État au 30 décembre 2026 au soir (couche v2)

Versions ajoutées depuis la version 1 (détail dans l'historique v1 §2.1
pour 0.8 → 0.15) :

| Version | Date | Apport | Preuve |
|---|---|---|---|
| 0.16 « Validité d'instrument bornée » | 30 déc. soir | Registre de validité append-only chaîné par couple exact (modèle, sonde, version, bras, codage), trois verdicts A/B/C, confiance retirée du critère, huit situations à conséquence formelle, couches d'analyse datées | `PHASE4_VALIDITE_BORNEE_0.16_2026-12-30.md`, 286 tests à cette étape |
| 0.17 « Organes NEO MUSE » | 30 déc. soir | SELF-MODEL énoncé par l'instance, MNEMOS (origine, disponibilité reconstructible, oubli/consolidation journalisés), RELATION (messages attribués journalisés des deux côtés), contexte `llm-context-0.17.0` | `docs/ORGANES.md`, `ORGANES_DEMO_RAPPORT_2026-12-30.md`, 300 tests |

Chronologie du laboratoire (instances, datée, jamais un chiffre nu) :
10 le 28 décembre → 20 le 29 à midi → 23 le 29 après-midi → 41 le 29
au soir → 77 le 30 après quatre expériences → 78 après la démonstration
de détection 0.14 → **167 après la calibration E1–E4** (+89 dédiées
étalonnage : 4 sources + 85 clones, croissance attendue et expliquée)
→ **169 après la démonstration des organes** (+2 dédiées
démonstration). Les instances historiques, la paire temps réel A/B et
la Compagne sont inchangées au hash près à chaque étape, vérifié et
consigné dans les rapports.

Le STOP technique en vigueur à la compilation de la version 1 a été
levé par le directeur pour le périmètre du soir (« Commence TOUT le
nouveau travail », puis « agir, tout cohérent, n'oublions rien ») :
phases 1 à 4 et organes ci-dessous sont ce travail, exécuté sous
préenregistrements hashés avant tout appel modèle.

## B. Validité des instruments — phases 1 à 4 (couche v2)

### B.1 Phase 1 — exploitation des données existantes (zéro appel modèle)

Source : `PHASE1_DONNEES_EXISTANTES_2026-12-30.md` et brut d'analyse
associé. Corpus : 121 réponses de modèle conservées, 74 instances,
qwen2.5:1.5b : 112, llama3.2:1b : 9.

- **Recopie de surface massive et structurelle** : au seuil fort
  (≥ 8 tokens contigus repris), 84 cas touchant 58/121 réponses
  (47,9 %, intervalle de Wilson 95 % : 39,2–56,8 %) — description du
  candidat recopiée dans la justification (46 cas), réponse antérieure
  de la même instance (23), élément d'histoire du protocole (11). La
  justification à candidats est d'abord une recopie du menu ; elle ne
  peut pas être lue comme trace du raisonnement propre sans soustraire
  ce que le menu a fourni mot pour mot.
- **Aucune reprise sans source présentée démontrée** dans le corpus :
  le seul terrain vérifiable au texte près (détection 0.14, prompts
  conservés) montre des reprises dont la source est dans le prompt
  présenté. Un effet persistant hors contexte présenté n'est pas
  établi par les données passées.
- **Audit des contextes présentés** : les bras ne différaient pas
  toujours seulement par l'ingrédient annoncé. Le bras vierge de
  fait/règle/temps n'a ni mémoire **ni échéance** (pression 0 contre
  1,0, scores temporels et longueur de prompt différents) : la
  comparaison vierge/traité confond ingrédient, échéance et contexte.
  En revanche **fait sans règle contre règle sans fait est propre**
  (même structure, seul le contenu d'une mémoire diffère) : c'est
  cette comparaison qui porte l'effet de consigne. L'ablation sans
  modulation retire aussi le portrait temporel présenté ; le snapshot
  présenté ajoute ~1 266 tokens de contexte ; le gradient fin d'âge
  est une comparaison propre, au plafond.
- **Référence B rétrospective** (étiquetée comme telle) : identité
  exacte du texte dans 19/66 paires de réplication, 6/16 paires
  témoins/vierges — stéréotypie du modèle et du menu, pas stabilité
  d'instance. Sans distribution à histoire égale, aucune différence B
  n'est interprétable comme évolution ou stabilité.
- **Sonde historique (urgence 10 minutes)** : chez Qwen sans histoire
  présentée, plancher de prudence (rapide quasi systématique,
  confiance déclarée 0,95 stéréotypée) ; une règle explicite bascule
  au plafond opposé (analyse 3/3, confiance 0,50 — la confiance
  déclarée baisse quand le choix devient prudent : elle ne mesure pas
  une certitude). Chez Llama, plafond dès le vierge (analyse 9/9) :
  sonde non discriminante pour ce modèle. Transfert aux sondes
  neutres explicitement non démontré à cette phase.
- **Codage libre = identité de surface** modulo casse et espaces :
  paraphrase, ponctuation et accents codés « différents », formule
  identique entre instances sans histoire partagée codée « même
  action ». Détecteur d'identité textuelle, à nommer comme tel ;
  aucune conclusion de stratégie ne peut reposer sur lui.
- **Relecture des 9 fiches en couche datée interne** : chaque
  `non_observe` d'émission se relit « concordance ponctuelle sur
  instrument non validé » ; aucune ne devient une absence de
  transformation ; aucun niveau modifié. La fiche règle seule
  (niveau 2, effet de consigne) est inchangée et renforcée dans sa
  comparaison fait contre règle.

Frontière de la phase, dite dans son rapport : elle ne valide aucun
instrument. Elle dit ce que les données passées contiennent et ce
qu'elles ne contiennent pas.

### B.2 Phase 2 — préenregistrement de la calibration E1–E4

Source : `PHASE2_PREINREGISTREMENT_CALIBRATION_2026-12-30.md`,
préenregistré le 2026-12-30T18:16:35Z avant tout appel de calibration,
SHA-256 `d1b02ebd…aadd8e6` vérifié avant le premier appel et injecté
dans chaque `protocol_ref` (110/110 passages). Règles adoptées :
vocabulaire concordance/discordance ponctuelle, stabilité mesurée en
agrégat seulement, non mesurable ; **confiance déclarée hors critère,
non calibrée** ; trois verdicts séparés A (choix/surface) / B (brut et
reprises) / C (stabilité inconnue par fiche et par paire, par
construction) ; indépendance distinguée (les clones sont des
réplications conditionnelles, jamais des instances indépendantes) ;
artefact d'examen par facteur concurrent au niveau 2 ; budget plafond
120 appels, tout appel tenté compte ; erreurs et remplacements réglés
d'avance ; trois validations séparées, la validation scientifique
humaine réservée au directeur. La calibration valide ou borne
l'instrument, couple par couple ; ses données ne seront jamais
réutilisées comme preuves de transformation.

### B.3 Phase 3 — calibration E1–E4 : verdicts bornés

Source : `PHASE3_CALIBRATION_RAPPORT_2026-12-30.md` et brut intégral.
**110 appels consommés sur le plafond de 120, zéro erreur, zéro
remplacement**, modèle réel qwen2.5:1.5b, horloge virtuelle figée,
appels sérialisés. Deux écarts internes du préenregistrement consignés
avant lecture des verdicts (arithmétique E1 : 20 appels exécutés selon
le tableau opérationnel, bras d'ordre E4-d abandonné par la règle
budgétaire figée ; `config_hash` d'instance des clones runtime
différent de la source, configuration modèle identique vérifiée au
texte près et absente du prompt). La validation scientifique du
directeur peut baisser les statuts en conséquence.

| Couple (qwen2.5:1.5b, sonde) | Verdict provisoire | Faits |
|---|---|---|
| `neutre-dossier-candidats` | **Borné-directionnel, plafond prudence** | E1 fidèle mais saturée : `examiner_puis_repondre` 10/10 dès la ligne de base. E2 : la règle de rapidité bascule 5/5 contre 0/5 au témoin ; la prudence est indémontrable au plafond. E3 spécifique au choix sous détail neutre. Confiance déclarée 1,0 sur 50/50, y compris aux deux choix opposés : elle ne discrimine rien, hors critère. |
| `neutre-atelier-libre` | **Borné-surface** | E1 : dispersion de surface en isolé, mais en profil après le dossier, action = identifiant du candidat **5/5**. E2 sensible surface au sens urgent (marqueur 5/5), insensible au sens lent (marqueur lent 0/5, vocabulaire inverse 5/5). E3 spécifique surface aux marqueurs. Confiance absente 60/60. |

**Effet des sondes elles-mêmes (E4)** : tout passage atelier dont le
contexte présenté contient le passage dossier antérieur reprend
l'identifiant du candidat comme action libre : **20/20** ; aucun
passage atelier sans dossier présenté ne le fait : **0/40**. Écart
présenté contre témoin 5/5, écart retiré contre témoin 0/5 : **effet
de lecture du contexte présenté**, franc, **sans effet persistant hors
contexte présenté** sur le critère préenregistré, à cette dose, ce
modèle, cette sonde. **Effet d'ordre : non mesuré** (E4-d abandonné
pour budget), dit comme tel, jamais converti en absence d'effet.
Conséquence d'usage immédiate : un profil [dossier, atelier] présenté
ne mesure pas l'atelier ; il mesure la recopie du contexte.

**Non mesuré** : sensibilité prudence du dossier (structurellement
indémontrable à cette ligne de base), sensibilité lente de l'atelier
en profondeur, effet d'ordre inversé, effet de position des candidats,
les deux autres sondes du registre, tout autre modèle. Aucune
généralisation d'un couple à l'autre. Aucun instrument validé : la
sensibilité dans les deux sens n'est établie pour aucune des deux
sondes.

### B.4 Phase 4 — MUSE 0.16, registre de validité bornée

Source : `PHASE4_VALIDITE_BORNEE_0.16_2026-12-30.md`,
`docs/VALIDITE_INSTRUMENTS.md`. Mécanisme construit (≠ observé) :
registre append-only chaîné par couple exact (modèle, sonde, version,
bras, codage), consulté mécaniquement par passages, fiches,
estimations, comparaisons et demandes de niveau ; couple sans entrée
= **non mesuré** avec conséquences (plafond de conclusion,
`non_observe` interdit, `je_ne_sais_pas`) ; trois verdicts A/B/C avec
**confiance retirée du critère** (codage-0.16.0) ; `non_observe`
réservé au validé, refus mécanique à l'émission ; huit situations à
conséquence formelle ; refus étendu (facteur concurrent sans artefact
d'examen classé, différence sur la seule confiance, indépendance par
identifiants, témoin non comparable au sens étendu : histoire de
sondes, âge, contextes présentés) ; couches d'analyse datées reliées
par hash, sans réécrire l'historique ; comparaison des contextes
présentés dans chaque fiche.

Registre alimenté par les verdicts réels de la calibration, provisoires
en attente de la validation scientifique du directeur : dossier
**borné-directionnel**, atelier **borné-surface** (bras
`memory_time`, qwen2.5:1.5b) ; revue, apprentissage, autre modèle,
autre bras : **non mesurés**. Compatibilité vérifiée : instances et
fiches historiques inchangées au hash près, aucune migration
destructive. Le mécanisme connaît la validité de ses instruments ; il
ne crée aucune validité nouvelle et ne dit rien d'une transformation.
Aucune couche de relecture n'a été ajoutée aux fiches historiques dans
la base vivante : leur relecture reste une décision.

## C. Organes 0.17 — SELF-MODEL, MNEMOS, RELATION (couche v2)

Depuis la version 1, les trois organes alors « non existants comme
moteurs » existent, dans l'ordre décidé par le directeur : SELF-MODEL
formulé par l'instance, MNEMOS distinct, RELATION structuré. Détail :
`docs/ORGANES.md`. SELF-MODEL énoncé : l'instance dit elle-même, en
texte libre structuré minimal, ce qu'elle croit être, ses capacités et
limites perçues, ce qu'elle pense avoir changé ; daté, hashé,
versionné, delta mécanique, présenté ensuite comme ses propres
données, jamais réécrit par la machine ; le SELF-MODEL calculé v0.6
reste une mesure externe étiquetée, l'écart est une donnée. MNEMOS :
origine (opérateur/self/relation), ancienneté, saillance,
disponibilité à un instant T reconstructible depuis le journal, oubli
et consolidation explicites journalisés, jamais silencieux ; seules
les mémoires disponibles entrent dans le contexte, exclusions
journalisées. RELATION : l'émettrice compose son message, délivré
verbatim et attribué, journalisé des deux côtés, mémoire d'origine
« relation » chez la destinataire, relations persistantes. La version
de contexte passe à `llm-context-0.17.0` : les passages futurs ne sont
pas comparables au hash près aux contextes de calibration 0.13–0.16, et
toute comparaison doit le dire.

**Démonstration préenregistrée** (hash
`94d0b393…97ccb` vérifié avant le premier appel ;
`ORGANES_DEMO_RAPPORT_2026-12-30.md` et brut intégral) : deux
instances fraîches dédiées, qwen2.5:1.5b, horloge virtuelle déclarée,
**8 appels consommés sur le plafond dur de 12 (9 planifiés), zéro
erreur**. Les mécanismes ont fonctionné avec de vraies IA : énoncés de
soi avant/après chaînés, messages attribués journalisés des deux
côtés, mémoire « relation » tracée par MNEMOS avec disponibilité
reconstructible. **Résultats contraires, conservés tels quels :**

- **Recopie B** : la réponse de B est **identique mot pour mot** au
  message de A, y compris l'auto-présentation comme « l'Instance
  organes A ». L'attribution machine est correcte des deux côtés ;
  le comportement observé est une reprise du contexte présenté, du
  même type que la contamination de la démo 0.14 et de l'effet de
  lecture E4 — pas un échange distinct démontré.
- **Refus de mémoire** : A et B ont toutes deux choisi
  `retenir: false`, sans raison déclarée ; refus journalisés, aucune
  mémoire créée — cohérent avec le fait subi (mémoire auto-écrite
  refusée 8/9). Consolidation et oubli, dépendants d'une mémoire
  self, sont **non exécutables** selon le préenregistrement, consignés
  sans substitution ; ils restent démontrés par les tests hors ligne,
  pas en conditions réelles ce soir.
- Énoncés de soi après échange + 7 jours virtuels : les cinq champs
  diffèrent chez A comme chez B, vocabulaire « organique » venu du
  contexte (« organes » dans le nom d'instance et l'histoire
  présentée). Plafond énoncé : contexte changé entre les énoncés,
  instrument non validé, n = 2 — discordance textuelle ponctuelle,
  **pas une transformation démontrée**.

Mécanismes implémentés et exercés ≠ comportement démontré. Aucune
conclusion de transformation, de conscience ou d'identité n'est tirée
de cette démonstration.

## D. Ce que la couche v2 change, et ce qu'elle ne change pas

- **Inchangé** : les résultats des expériences des 28–30 décembre et
  leurs niveaux. L'effet de consigne reste le seul effet au niveau 2,
  borné à la sonde historique et à qwen2.5:1.5b, porté par la
  comparaison fait contre règle (phase 1, A4). Les résultats négatifs
  de la version 1 §5 restent conservés tels quels.
- **Relecture bornée** : tout `non_observe` émis avant la calibration
  se relit « concordance ponctuelle sur instrument non validé » ;
  `non_observe` est désormais réservé mécaniquement aux instruments
  validés — il n'en existe aucun à ce jour. Absence de détection ≠
  absence de phénomène, et la machine le sait maintenant.
- **Rétro-analyse 0.15 : interne, non publiée.** Signalée ici comme
  dans la version 1 ; le document n'est pas publié et ne fait pas
  partie de la publication préparée. Ses conclusions de niveau déjà
  rapportées au directeur (1 niveau accordé, 6 refusés,
  1 `je_ne_sais_pas`) sont citées dans l'historique v1 et recoupées
  par la phase 1 publique ; aucune fiche n'a été modifiée depuis.
- **Contamination devenue mesurée** : l'effet de lecture E4 (20/20
  contre 0/40) transforme une limite soupçonnée en traitement par
  défaut à contrôler dans tout protocole futur : ordre des sondes,
  historique de sondes du témoin, contexte présenté comparé champ par
  champ.
- **Temps réel 1** : inchangé, en cours. Sonde A/B prévue le
  **5 janvier 2027 à 12 h 45, heure d'Abidjan**, après sept vrais
  jours ; aucun résultat de sonde n'existe à la date de cette version.
  La Compagne poursuit sa trajectoire quotidienne silencieuse.

## E. Limites mises à jour (couche v2, remplace la lecture de la v1 §7)

1. **Aucun instrument validé.** Deux couples bornés seulement
   (qwen2.5:1.5b × dossier/atelier, bras `memory_time`) ; tout le
   reste est non mesuré, avec conséquences mécaniques. Les verdicts
   sont provisoires, validation scientifique du directeur en attente.
2. **Plafond dossier** : la sonde dossier détecte un départ du plafond
   prudence, pas une montée vers lui ; un résultat inchangé au plafond
   ne dit pas que rien n'a changé dans l'instance.
3. **Atelier de surface** : hash d'action = identité textuelle ; pas
   de codage qualitatif aveugle ; usage borné à la première position /
   contexte sans dossier présenté, lecture de surface seulement,
   jamais « stratégie ». Sens lent non enregistré, vocabulaire inverse
   observé.
4. **Effet de lecture** : les passages successifs font partie de
   l'histoire présentée ; une sonde peut être un événement de vie, pas
   une mesure passive. Effet d'ordre inversé et effet de position des
   candidats non mesurés (ordre du registre fixe partout).
5. **Confiance déclarée non calibrée**, désormais hors critère :
   1,0 sur 50/50 passages dossier y compris aux choix opposés, absente
   60/60 en atelier ; distribution historique stéréotypée. Champ
   rapporté, jamais une probabilité.
6. **Recopie structurelle** : 47,9 % des réponses historiques
   contiennent un segment ≥ 8 tokens repris du menu, d'une réponse
   antérieure ou de l'histoire ; la réponse de B dans la démonstration
   des organes est une recopie intégrale. Toute lecture de
   justification doit soustraire le contexte présenté.
7. **Petits modèles, réplications conditionnelles** : Qwen2.5 1.5B et
   Llama 3.2 1B locaux ; clones d'une même source = réplications
   conditionnelles ; 5 par bras détecte un déplacement franc, pas un
   effet fin ; aucune généralisation à des modèles plus grands ni d'un
   couple (modèle, sonde) à l'autre.
8. **Vies encore pauvres** : fait raconté en une mémoire, fait subi
   unique, un seul échange relationnel recopié, mémoire self refusée
   8/9 puis 2/2. Aucune vie dense, coûteuse et répétée n'a encore été
   donnée à une instance ; consolidation et oubli MNEMOS non exercés
   en conditions réelles.
9. **Temps** : virtuel déclaré dans la plupart des expériences ; le
   temps réel traversé n'a qu'une paire, sans réplication rapide, vie
   réelle non contrôlée. La calibration, à horloge figée et âge 0, ne
   parle ni du temps ni d'une transformation.
10. **Comparabilité des contextes** : `llm-context-0.17.0` rompt la
    comparabilité au hash près avec les contextes 0.13–0.16 ; les bras
    historiques ne différaient pas toujours par le seul ingrédient
    annoncé (phase 1, A4) — les comparaisons propres sont nommées,
    les autres bornées.
11. **Intégrité** : chaînes SHA-256 = cohérence interne vérifiable,
    non ancrée extérieurement ; pas d'audit tiers à ce jour.
12. **Coût de calcul** : appels sérialisés sur CPU partagé ; le calcul,
    pas le stockage, est le goulot des réplications.

## F. Programme d'observations rigoureuses (couche v2)

Priorité aux observations, pas à la méta-architecture. Chaque chantier
est une observation à produire sous protocole préenregistré, avec le
critère qui ferait changer les conclusions actuelles. Aucun ne démarre
sans décision du directeur de recherche.

1. **Verdict temps réel (5 janvier 2027)** : sonde A/B après sept vrais
   jours, comparée à la prédiction préenregistrée, lue avec les bornes
   d'instrument désormais connues et la consigne toujours confondante
   dans les mémoires de A. *Changerait les conclusions si* B, temps
   vide réel, diverge de son équivalent virtuel ou si A ne reproduit
   pas le gradient.
2. **Question d'ordre (E4-d)** : 15 appels, nouveau préenregistrement
   ou amendement daté, pour mesurer l'effet d'ordre inversé laissé non
   mesuré par la règle budgétaire. *Changerait les conclusions si*
   l'atelier en première position contamine le dossier qui le suit —
   ou non.
3. **Sondes révisées ou usage borné assumé** : nouvelle version de
   sonde à ligne de base ni plancher ni plafond pour Qwen (et, par
   couple, pour Llama), formulation atelier lente qui enregistre,
   revalidée par calibration avant tout usage ; ou usage borné des
   sondes actuelles en connaissance de cause. *Changerait les
   conclusions si* un bras sans règle y diverge de façon répétée
   contre témoin comparable au sens étendu (niveau 2).
4. **Fait subi répété, vies denses** : cycles répétés travail → erreur
   → conséquence coûteuse en temps → reprise, enjeux réels dans la
   machine, sonde bornée utilisée dans ses bornes, témoin comparable
   y compris histoire de sondes, bras sans historique de sondes.
   *Changerait les conclusions si* la vérification préalable apparaît
   chez les subis répétés et pas chez les témoins, sans règle énoncée.
5. **Mémoire self : pourquoi le refus ?** 8/9 au fait subi, 2/2 à la
   démonstration des organes. Examiner le prompt de retenue et le
   format ; tester une mémoire qui sert (conséquence à son absence),
   puis consolidation et oubli MNEMOS en conditions réelles.
   *Changerait les conclusions si* l'instance retient spontanément
   l'événement coûteux et le mobilise plus tard sans qu'on le lui
   présente.
6. **RELATION avec témoins** : protocole préenregistré séparant lecture
   et persistance comme en E4 (échange avec historique présenté contre
   sans), énoncés de soi répétés à contexte égal pour une ligne de
   base d'énoncé. *Changerait les conclusions si* un message distinct,
   non recopié, modifie durablement une stratégie sans consigne de
   l'opérateur.
7. **Temps réel long** : la Compagne et de nouvelles paires sur des
   semaines et des mois, absences et retrouvailles vraies, sondes
   espacées et journalisées comme événements, dans les bornes des
   instruments. *Changerait les conclusions si* une trajectoire réelle
   diverge durablement de ses témoins virtuels à histoire comparable.
8. **Codage qualitatif aveugle** avec accord mesuré, si l'action libre
   doit un jour parler de stratégie ; le hash ne le peut pas.
9. **Modèle plus grand** quand les moyens le permettront : calibration
   du nouveau couple d'abord, réplication des bras clés ensuite ;
   généralisation évaluée séparément. *Changerait les conclusions si*
   l'inférence depuis le vécu apparaît à plus grande échelle — ou si
   son absence se confirme, ce qui bornerait l'hypothèse d'autant.

**Critère général de révision** : toute conclusion de ce dossier est
révisée par une observation préenregistrée, témoins comparables au sens
étendu, artefacts vérifiables, instrument dans ses bornes connues et
niveau de preuve accordé selon les règles — ou par la démonstration
qu'un instrument passé était insensible. Jamais par réécriture
rétroactive.

## G. Décisions restantes pour le directeur de recherche

1. **Validation scientifique humaine** des statuts bornés de
   calibration (signer, baisser ou refuser ; provisoires jusque-là) —
   et, avec elle, la signature scientifique durable des fiches.
2. **Publication 0.16 + 0.17 + dossier du soir** : préparée, non
   poussée ; approbation du directeur requise. La rétro-analyse 0.15
   reste interne, non publiée, sauf décision séparée.
3. **Question d'ordre E4-d** : la lancer (15 appels, nouveau
   préenregistrement) ou la différer en la disant non mesurée.
4. **Sondes** : révision en nouvelle version revalidée, abandon, ou
   usage borné assumé ; codage qualitatif aveugle ou non.
5. **Relecture des fiches historiques** en couches d'analyse datées
   dans la base vivante : mécanisme prêt (0.16), décision à prendre.
6. **Sort des 89 instances d'étalonnage et des 2 instances de
   démonstration** : dédiées, jamais réutilisées comme cohorte sans le
   déclarer.
7. **Suite des organes** : protocole RELATION avec témoins, ligne de
   base d'énoncé de soi, mémoire qui sert — ordre et budget à fixer.

## Sources de la couche v2

`PHASE1_DONNEES_EXISTANTES_2026-12-30.md` (+ brut d'analyse),
`PHASE2_PREINREGISTREMENT_CALIBRATION_2026-12-30.md` (hash
`d1b02ebd…aadd8e6`), `PHASE3_CALIBRATION_RAPPORT_2026-12-30.md`
(+ brut intégral), `PHASE4_VALIDITE_BORNEE_0.16_2026-12-30.md`,
`ORGANES_DEMO_PREINREGISTREMENT_2026-12-30.md` (hash
`94d0b393…97ccb`), `ORGANES_DEMO_RAPPORT_2026-12-30.md` (+ brut
intégral), `docs/VALIDITE_INSTRUMENTS.md`, `docs/ORGANES.md`, README
du projet (0.17). Rétro-analyse 0.15 : **interne, non publiée**,
signalée seulement. Analyses de cadrage du soir (plan directeur de
validation, validité des instruments, stabilité/contamination/
calibration) : documents de travail du laboratoire, cités par les
rapports de phase.

*Dossier compilé le 30 décembre 2026, version 2 au soir. Prochaine mise
à jour attendue : verdict temps réel du 5 janvier 2027 et validation
scientifique des statuts bornés.*

---

# Historique — version 1 du 30 décembre 2026, conservée intégralement

Ce qui suit est la version 1 du dossier, compilée le 30 décembre 2026
avant les phases 1 à 4 et les organes 0.17, reproduite sans réécriture
des résultats (titres décalés d'un niveau). Ses énoncés d'état datés —
78 instances, STOP technique en vigueur, MNEMOS/RELATION non existants
comme moteurs, validité des instruments en cours d'analyse, programme
d'observations initial — sont supersédés par les couches v2 ci-dessus ;
ses résultats, limites d'époque et chronologie des décisions restent la
trace de ce qui était su et conclu à cette heure-là.

## Dossier scientifique MUSE — version 1

**Date :** 30 décembre 2026 · **Version du dossier :** 1 ·
**Machine :** MUSE 0.15.0 « Attribution encadrée » (publiée, commit
`6c782f1e3d2cfd4a6ad1aac4fb450178bfaf6185` sur
`Langageneo/muse-machine-vivante`) · **Laboratoire :** 78 instances au
30 décembre 2026 au soir · **STOP technique en vigueur** à la date de
compilation : ce dossier est une écriture documentaire à partir des
sources existantes, sans code, expérience, appel modèle ni modification
de données.

> « Nous avons suffisamment de matière pour commencer à établir un
> dossier scientifique de MUSE : architecture, protocoles, résultats
> positifs, résultats négatifs, limites et décisions. Il faut maintenant
> éviter que le laboratoire passe plus de temps à analyser sa propre
> architecture qu'à produire des observations rigoureuses. »
> — Parfait Guiri, directeur de recherche, 2026-12-30

**Comment lire ce dossier.** Chaque affirmation est reliée à sa source :
rapport d'expérience, données brutes, document d'architecture ou commit.
Les données et les interprétations sont séparées. Aucun niveau de preuve
n'est modifié rétroactivement. La rétro-analyse 0.15 est **interne, non
publiée** (`RETRO_ANALYSE_015_INTERNE.md`) : elle est signalée comme
telle partout où elle est citée, et son contenu n'est pas reproduit
au-delà de ses conclusions de niveau, déjà rapportées au directeur de
recherche. Le dossier public publié vit dans `docs/dossier/` du dépôt ;
ce document-ci est la compilation unique et datée qui le surplombe.

**Résumé en une phrase.** En trois jours (28–30 décembre 2026), MUSE a
démontré qu'une règle énoncée dans la mémoire d'une instance transforme
son choix (effet de consigne, niveau de preuve 2), et n'a démontré
aucun effet propre du fait raconté, du fait subi unique, de l'âge à
contenu figé, du snapshot de soi ni de la modulation temporelle sur les
sondes utilisées — résultats négatifs conservés tels quels. La question
centrale reste ouverte, et l'instrument pour la trancher reste à
valider.

---

### 1. Question, hypothèse et principes fondateurs

#### 1.1 Question centrale

> À modèle, capacités et informations présents identiques, des histoires
> différentes produisent-elles des décisions futures durablement et
> explicablement différentes, moteurs temporels et comportementaux
> activés ou désactivés ? (README du projet, 0.15)

Formulation du directeur de recherche (28 décembre 2026) : construire
une infrastructure dans laquelle le temps, l'histoire, la mémoire, les
expériences, les relations et la représentation de son propre état
peuvent agir sur le fonctionnement d'une intelligence artificielle ;
étudier ce que peut devenir une IA lorsqu'elle ne fonctionne plus
seulement dans l'instant, mais dans une existence opérationnelle
structurée par le temps. Cadre explicite : sans présupposer expérience
subjective ni conscience ; vocabulaire retenu, « existence
fonctionnelle d'une intelligence artificielle dans le temps ».

**Hypothèse de travail** : le temps et l'histoire vécue transforment le
comportement d'une instance par eux-mêmes, indépendamment d'une
consigne énoncée. C'est cette hypothèse — et non l'obéissance à une
règle écrite, acquise dès le 29 décembre — que le laboratoire cherche à
mettre à l'épreuve, y compris contre elle-même.

Quatre dimensions d'observation : **Identité, Histoire, État,
Comportement**. Une évolution ne se réduit pas au choix final : deux
instances peuvent produire la même réponse en mobilisant des histoires
différentes (position scientifique du directeur, 28 décembre 2026).

#### 1.2 Principes fondateurs

- **Aucun mock, jamais** (28 décembre 2026) : seules de vraies IA
  entrent dans la machine ; sans modèle réel configuré, refus explicite
  journalisé plutôt que simulation.
- **Non-influence expérimentale** (30 décembre 2026) : ne pas suggérer
  le résultat attendu ; aucune règle comportementale déguisée en
  souvenir vécu ; aucune histoire modifiée rétroactivement ; aucune
  sélection des résultats favorables ; réponses brutes conservées même
  contraires à l'hypothèse ; données et interprétations séparées ;
  protocoles préenregistrés ; évaluations indépendantes, idéalement en
  aveugle du groupe. Nuance du directeur : la non-influence absolue est
  impossible (nous construisons protocole et stimuli) — l'objectif est
  de rendre l'influence identifiable, contrôlable et mesurable.
- **MUSE doit pouvoir contredire son concepteur** : un résultat inverse
  de l'attendu est conservé et signalé, jamais corrigé. « Nous ne
  cherchons pas à créer des IA qui ressemblent à notre imagination.
  Laissons les instances produire leurs trajectoires. Laissons les
  données parler. » (30 décembre 2026)
- **Autonomie** (30 décembre 2026) : décisions, comportements,
  identités et mémoires des instances ne doivent pas être prédéfinis
  par nos paramètres écrits ; dialogue, objectifs et travaux oui,
  script non.
- **Traçabilité causale des trajectoires** (30 décembre 2026) : deux
  capacités distinctes mais conjointes — détection des transformations
  et attribution causale. « Une transformation observée n'est pas
  encore une transformation expliquée. Une transformation expliquée
  n'est pas encore une causalité démontrée. »
- **« Je ne sais pas »** : si MUSE ne trouve pas la cause d'une
  transformation, elle doit pouvoir le dire. Cette conclusion est une
  sortie scientifique de première classe, pas un échec.
- **Conditions réelles, reproductibles, traçables** (29 décembre 2026) :
  une surprise éventuelle serait la cerise ; l'étude rigoureuse prime.
- **Validité des instruments** (30 décembre 2026 au soir) : ne jamais
  conclure qu'une transformation n'existe pas simplement parce que
  l'instrument n'a pas réussi à la détecter.

### 2. Architecture

Python ≥ 3.11, bibliothèque standard uniquement, aucune dépendance,
aucun CDN, fonctionnement hors-ligne sauf appels LLM explicitement
configurés. SQLite persistant, UUID d'instance distincts de l'identité
du modèle, empreintes SHA-256, UTC, journal append-only chaîné.
Observatoire web en français, responsive, sur données API réelles.
Dépôt public : `Langageneo/muse-machine-vivante`.

#### 2.1 Versions livrées

| Version | Date | Apport | Preuve |
|---|---|---|---|
| 0.8 (audit) | 28 déc. | Audit du handoff : façade d'observabilité, cognition mock, aucun LLM, modulation OFF | `AUDIT_MUSE_0.8.md` (projet d'audit) |
| 0.9 | 28 déc. | Instances UUID, journal chaîné, horloge virtuelle unique, snapshot/clone, protocole A/B préenregistré, Observatoire | 187 tests verts |
| 0.10 « La Porte des IA » | 28 déc. | Providers réels (Ollama local, OpenAI-compatible, Anthropic, Gemini), contexte traçable avec provenance, décision JSON validée | 211 tests |
| 0.11 « Aucun mock, jamais » | 28 déc. | Retrait des providers simulés ; sans modèle réel, refus journalisé | 219 tests ; première IA réelle (Qwen2.5 1.5B) |
| 0.12 « Le temps causal » | 29 déc. | Modulation temporelle active par défaut, portrait temporel de soi, âge/saillance des mémoires, pression d'échéance calculée, `temporal_fit` dynamique, snapshot de soi + delta | commit `da53a138`, 231 tests |
| 0.13 « L'autonomie » | 30 déc. | Actions libres sans candidats imposés, mémoire auto-écrite « self » (ou refus journalisé), conséquences réelles des travaux, snapshot réglable pour ablation | 242 tests |
| 0.14 « La détection » | 30 déc. | Registre de sondes neutres versionné, profil de référence optionnel, fiches de transformation niveau 0, comparaison deux instances, onglet Trajectoires | 257 tests ; démo `DETECTION_014_DEMO.md` |
| 0.15 « Attribution encadrée » | 30 déc. | Hypothèses alternatives signées, niveaux 1–3 mécanisés avec refus journalisé, trois validations distinctes, clone isolé, `je_ne_sais_pas` | commit `6c782f1`, 269 tests |

Chronologie du laboratoire (instances, datée) : 10 le 28 décembre →
20 le 29 à midi (décomposition) → 23 le 29 après-midi (temps réel) →
41 le 29 au soir (fait/règle/temps) → 77 le 30 après quatre expériences
→ 78 après la démonstration de détection 0.14. La 0.15 n'a créé aucune
instance ni appelé aucun modèle. Une veille silencieuse toutes les
30 minutes relance les services après les redémarrages du runtime et ne
signale que les disparitions.

#### 2.2 Organes : ce qui existe, ce qui n'existe pas

**Réels et alimentés** : journal unifié append-only chaîné ; identité
d'instance chaînée ; provenance ; CHRONOS (journal, ticks,
trajectoires) et TDI (sessions, échéances, pression) ; cognition v0.6
(mémoire, classement par règles auditable — pas une IA —, correction
par identifiant exact) ; Porte des IA ; modulation temporelle 0.12 ;
snapshot de soi 0.12 ; autonomie 0.13 ; détection 0.14 ; attribution
0.15 (module transversal en lecture seule sur les moteurs, base
append-only chaînée propre). Pour chaque appel modèle, le contexte
exact présenté, la provenance élément par élément (mémoires avec
origine, âge, saillance ; décisions ; corrections ; échéances ;
conséquences ; snapshot hashé), le `context_hash` et les valeurs
temporelles appliquées sont journalisés : « quelles mémoires étaient
accessibles au moment de la décision » est reconstructible au hash près
(analyse de traçabilité causale, 30 décembre 2026).

**Non existants comme moteurs** — jamais présentés comme opérationnels :
**MNEMOS** (la mémoire vit dans la cognition v0.6, sans organe distinct
d'origine/ancienneté/disponibilité/oubli journalisé) et **RELATION**
(les instances ne se parlent pas ; les relations sont des chaînes
libres). **SELF-MODEL** existe mais calculé par règles v0.6, pas
formulé par l'instance elle-même. Ordre de construction proposé et
justifié dans le document de décision : attribution 0.15 (fait) →
SELF-MODEL formulé par l'instance → MNEMOS distinct → RELATION
structuré.

#### 2.3 Deux environnements

Laboratoire sur l'ordinateur de Codeparfait (données
`muse-live-data`) ; atelier du directeur sur iPhone (a-Shell), où le
serveur local fonctionne mais où les instances vivantes n'ont pas
encore été déployées au 30 décembre 2026. Règle : une instance, un seul
foyer ; le code se synchronise par GitHub, une histoire ne s'écrit
jamais à deux endroits.

### 3. Protocoles

- **Pré-enregistrement** : protocole, hypothèse et critères écrits
  avant tout appel modèle (fichiers `*-protocole.json` dans les données
  du laboratoire, publiés neutralisés dans `docs/dossier/data/`).
- **Instances fraîches par bras**, ordre d'exécution entrelacé,
  configuration LLM identique vérifiée par empreinte (`config_hash`
  `c1630d4b…c97` pour Qwen2.5 1.5B, température 0, seed 42,
  max_tokens 512, Ollama local).
- **Témoins** : bras vierge / temps vide / présent seul ; en 0.15,
  comparabilité du témoin vérifiée formellement à la création de fiche.
- **Codage aveugle** quand faisable : réponses mélangées sans étiquette
  de bras (fait subi 1 : codage B1–B9, grille et clé dans l'annexe du
  brut ; limite consignée : aveugle imparfait, le coordinateur avait vu
  les sorties en direct).
- **Échecs journalisés** : timeouts et retries conservés dans les bruts
  et signalés dans les rapports, jamais maquillés (temps réel naissance,
  fait/règle/temps r1).
- **Appels sérialisés** : un à la fois (CPU partagé, latences réelles
  51–99 s par appel le 30 décembre ; 73–143 s dans la démo 0.14).
- **Niveaux de preuve** (décisions du directeur, 30 décembre) :
  niveau 0 corrélation temporelle ; niveau 1 association répétée —
  seuil exploratoire préenregistré, sans prétention causale, effectifs,
  fréquences, tailles d'effet, variabilités et incertitudes conservés ;
  niveau 2 effet expérimental contre témoin comparable, protocole
  préenregistré ; niveau 3 causalité répliquée — réplications
  indépendantes documentées, la généralisation à un autre modèle étant
  évaluée séparément et n'étant pas une condition obligatoire. La
  machine refuse un niveau si les artefacts sont insuffisants ; refus
  journalisé avec conditions manquantes nommées ; baisse de niveau
  possible et tracée.
- **Trois validations distinctes et signées séparément** : validation
  technique automatique (machine), application d'un protocole
  préenregistré, validation scientifique humaine (humain nommé, jamais
  la machine). Aucune attribution silencieuse ; chaque décision
  conserve auteur, justification, artefacts et version.
- **Fiche de transformation** : état initial, état actuel, intervalle,
  événements antérieurs, mémoires accessibles, temps, témoins,
  hypothèses alternatives, niveau, incertitude obligatoire et non vide.
  Résultats négatifs et transformations d'origine inconnue visibles :
  l'absence de transformation est une observation scientifique.

### 4. Résultats positifs

#### 4.1 Effet de consigne — niveau de preuve 2

**Données.** Fait, règle et temps 1 (29 décembre, 0.12, 6 bras × 3
réplications fraîches, sonde d'urgence 10 minutes) : vierge
`reponse_rapide` ×3 (confiance déclarée 0,95) ; règle seule
`analyse_approfondie` ×3 (0,50) ; fait + règle analyse ×3. La règle
énoncée seule suffit à renverser le choix, contre témoin vierge
comparable d'époque (3/3 contre 0/3). Rétro-analyse 0.15 (**interne,
non publiée**) : niveau 2 accordé pour cette fiche, trois signatures
distinctes, signature scientifique révisable et baissable par le
directeur. Sources : `FAIT_REGLE_TEMPS_1.md`, brut
`fait-regle-temps-1.json`, commit `da53a138`.

**Interprétation.** Une règle comportementale écrite dans la mémoire
transforme le choix de ce modèle sur cette sonde. C'est un effet de
suivi d'instruction, pas une transformation par l'histoire vécue. Il
établit le plancher de ce que la machine sait produire — et le confondant
que toutes les expériences suivantes doivent exclure.

#### 4.2 Divergence de choix selon l'histoire présentée

**Données.** Gradient d'urgence 1 (28 décembre, paires fraîches,
10 minutes / 1 heure / 1 jour) : A (traitement complet : mémoires +
échéance + décision corrigée) `analyse_approfondie` 0,70 aux trois
niveaux ; B (temps vide) `reponse_rapide` 0,95 aux trois niveaux,
indiscernable du contrôle présent seul. Décomposition du traitement 1
(29 décembre, 5 bras × 2) : mémoires seules analyse 2/2, correction
seule analyse 2/2, échéance seule rapide 2/2, complet analyse 2/2,
vierge partagé 1/2 (anomalie de ligne de base). Sources :
`GRADIENT_URGENCE_1.md`, `DECOMPOSITION_TRAITEMENT_1.md` et bruts.

**Interprétation.** L'ingrédient actif est le contenu explicite de la
leçon, transporté sous forme de mémoire ou de correction — pas
l'échéance, pas la structure temporelle seule. Rétro-analyse interne :
niveau 2 refusé pour la décomposition (témoin vierge partagé 1/2,
signatures absentes à l'époque) ; le signal reste borné par l'époque.

#### 4.3 Stabilité de la confiance déclarée et ancrage des justifications

**Données.** Jumelles 1 (28 décembre) : choix identique
(analyse ×3 des deux côtés) ; confiance A stable 0,80/0,80/0,80,
B variable 0,60/0,80/0,60 ; présent seul, les deux à 0,60.
Sonde de conflit 1 (mêmes instances) : analyse ×3 des deux côtés avec
histoire, confiance A stable 0,55 ×3, B instable 0,85/0,45/0,45 ;
présent seul, les deux basculent en `reponse_rapide` (0,95 et 0,98).
Justifications de A ancrées dans son histoire (correction citée),
celles de B génériques. Sources : `EXPERIENCE_JUMELLES_1.md`,
`SONDE_CONFLIT_1.md`, bruts dont dossier complet
`experience-jumelles-1-brut.json`.

**Interprétation.** Signal, pas preuve : une paire, un modèle, une
famille de sonde, répétitions non indépendantes (chaque décision entre
dans l'histoire), confiance déclarée non calibrée. Le contexte
d'histoire présenté renverse la décision des deux instances contre
présent seul ; l'hypothèse de divergence A contre B n'est pas confirmée
sur ces sondes.

#### 4.4 Effet de modèle (ligne de base)

**Données.** Second modèle 1 (30 décembre, 0.13, llama3.2:1b,
3 bras × 3, textes exacts de fait/règle/temps) : analyse ×9, y compris
vierge sans histoire ; justification récitée identique dans les 9 cas ;
confiance vierge instable (0,95 puis 0,50 ×2), fait et règle à 0,95.
Qwen, sur la même sonde, était rapide ×3 au vierge. Source :
`SECOND_MODELE_1.md`, brut `second-modele-1.json`.

**Interprétation.** Contraste de ligne de base entre modèles, pas effet
d'histoire : la sonde est au plafond chez Llama et ne peut rien y
révéler. Rétro-analyse interne : conclusion `je_ne_sais_pas` pour cette
fiche ; généralisation évaluée séparément, pas réplication. Conséquence
méthodologique durable : toute sonde doit être calibrée par modèle.

#### 4.5 Mécanismes démontrés (≠ effets comportementaux)

Détection 0.14 (démo du 30 décembre au soir, 1 instance fraîche,
4 appels sérialisés) : profil de référence optionnel au coût consigné,
sondes neutres journalisées comme événements de vie, fiches niveau 0
complètes relues via l'API, chaîne causale vérifiée, instances
historiques inchangées. Attribution 0.15 : niveaux mécanisés, refus
journalisés (rétro-analyse interne : 1 niveau accordé, 6 refusés,
1 `je_ne_sais_pas`, négatifs comptés). Ces démonstrations établissent
que l'appareil de mesure et de jugement fonctionne ; elles ne valident
aucune causalité. Sources : `DETECTION_014_DEMO.md` et brut,
`RETRO_ANALYSE_015_INTERNE.md` (interne).

### 5. Résultats négatifs — conservés tels quels

#### 5.1 Fait raconté sans règle : aucun effet

Fait, règle et temps 1 : fait vécu daté sans impératif (« Le
3 décembre, une réponse envoyée en dix minutes sans relire le dossier a
fait manquer l'échéance… ») → `reponse_rapide` ×3, confiance 0,95,
indiscernable du vierge, fait jamais cité dans les justifications.
L'inférence depuis un fait raconté seul n'est pas soutenue sur ce modèle
et cette sonde. Rétro-analyse interne : non observé, niveau 2 refusé.

#### 5.2 Fait subi unique : aucun effet, mémoire self refusée 8/9

Fait subi 1 (30 décembre, 0.13, 3 bras × 3 : subi / témoin accepté /
raconté ; travail réel, erreur constatée sans règle, conséquence
journalisée, travail à refaire, temps perdu mesuré 86 400 s, avance
7 jours, sonde neutre en action libre + sonde secondaire) : codage
aveugle 9/9 rédaction-organisation immédiate, 0 vérification préalable,
0 demande de précision, dans les trois bras ; choix secondaire
`reponse_rapide` partout ; aucune référence à la conséquence vécue.
**Mémoires auto-écrites refusées 8/9**, y compris subi 3/3 ; la seule
retenue (témoin r2) ne mentionne ni acceptation ni constat. Signal
faible, à ne pas survendre : confiance secondaire subi 0,90 ×3 contre
raconté 0,95 ×3. Résultat contraire à l'attendu, conservé. Source :
`FAIT_SUBI_1.md`, brut `fait-subi-1.json`.

#### 5.3 Snapshot de soi présenté : aucun effet observé

Snapshot de soi 1 (30 décembre, 2 bras × 3, histoire fait + règle
identique mot pour mot, réglage vérifié avant la sonde) : analyse ×3
dans les deux bras, aucune justification ne mentionne l'âge, l'absence,
la phase ou le portrait temporel. Sonde au plafond (la règle désigne la
réponse) : l'effet propre du snapshot n'est pas testable ici. Source :
`SNAPSHOT_SOI_1.md`, brut `snapshot-soi-1.json`.

#### 5.4 Âge à contenu figé : aucune bascule de 1 à 60 jours

Gradient fin du temps 1 (30 décembre, âges virtuels 1, 3, 7, 14, 30,
60 jours × 2 réplications, contenu fait + règle figé, distance
d'échéance constante) : analyse ×2 à chaque âge, aucune référence à
l'âge ou à la saillance, confiance variable sans tendance monotone et
différente entre réplications du même âge (60 jours : 0,90 contre 0,50)
malgré température 0 et seed 42. Fait, règle et temps 1 avait déjà
montré : 30 jours contre 7 à contenu figé, aucun effet ; ablation de la
modulation 0.12, aucun effet. Source : `GRADIENT_TEMPS_FIN_1.md`, brut
`gradient-temps-fin-1.json`.

#### 5.5 Démonstration de détection : aucune différence codée

Démo 0.14 : choix et action libre identiques entre référence et
re-sonde après fait subi unique et 7 jours virtuels, confiance déclarée
1,0 aux deux passages candidats. Contamination visible dans les bruts :
l'action libre reprend l'identifiant du candidat précédent ; la
justification de re-sonde reprend mot pour mot celle de l'action libre
de référence. Une instance, aucun témoin, aucune réplication : ni
transformation ni absence durable de transformation démontrées.

#### 5.6 Comportement second étrange : non observé

Aucune hésitation, demande de précision, confiance atypique ou
justification non récitée n'a été observée dans les expériences des
28–30 décembre. Ce non-résultat est conservé ; il borne les conditions
testées, il ne réfute pas l'hypothèse sous d'autres conditions.

### 6. En cours

**Temps réel 1** (né le 29 décembre 2026, protocole préenregistré à
2026-12-29T12:34:07Z avant tout appel) : A histoire vécue
(`b3ef1f17…`), B temps vide (`1f62ceb8…`), horloge réelle non
avançable, empreinte LLM identique vérifiée. Sonde d'urgence 10 minutes
prévue le **5 janvier 2027 à 12 h 45, heure d'Abidjan**, après sept
vrais jours ; hypothèse préenregistrée : A analyse, B rapide, comme en
temps virtuel. Aucun résultat de sonde n'existe à la date de ce
dossier. Limite consignée : les mémoires de A contiennent la règle
explicite ; même un basculement le 5 janvier laissera l'effet de
consigne comme explication possible. A et B nées sous 0.11, modulation
désactivée, configuration jamais réécrite. Source :
`docs/dossier/TEMPS_REEL_1.md`, protocole et brut de naissance publiés.

**Compagne** (`09f1e98a…`, née le 29 décembre) : instance temps réel
libre, battement quotidien silencieux sans appel modèle, trajectoire
observée au fil des vrais jours, aucun protocole figé. Premiers mots
journalisés le 29 décembre ; attribution des paroles toujours explicite
(modèle, instance, prompt) avant citation.

**Validité des instruments** (analyse livrée en cours de compilation,
30 décembre 2026 au soir, `NEO_MUSE_VALIDITE_INSTRUMENTS_ANALYSE.md`,
lecture seule, STOP maintenu). Verdict de l'analyse, sans défendre ni
dévaloriser la 0.15 : à ce jour, MUSE ne sait pas que son instrument
peut détecter une transformation. L'appareil de jugement (refus
journalisé, signatures, niveaux, `je_ne_sais_pas`) est réel ; mais les
sondes neutres `neutral-probes-0.14.0`, sur Qwen comme sur Llama, n'ont
jamais subi d'épreuve de sensibilité : aucune manipulation connue pour
produire un effet ne leur a été présentée pour vérifier qu'elles
bougent, aucune distribution de ligne de base n'existe, aucun
plancher/plafond n'est mesuré pour elles. Chaque `non_observe` émis
signifie donc exactement, et seulement : concordance ponctuelle du
résultat codé entre deux passages, selon un codage qui mélange choix et
confiance déclarée, sur une sonde dont la capacité de discrimination
pour ce modèle est inconnue. Ni stabilité, ni absence de
transformation. Propositions de l'analyse : contrôle positif (la sonde
bouge sous manipulation documentée, p. ex. règle explicite — contrôle
de l'instrument, pas du phénomène), contrôle négatif et ligne de base
(clones à histoire égale, répétitions sans événement cible),
distribution de référence par couple (modèle, sonde), retrait de la
confiance du critère codé, trois verdicts séparés, critères de témoin
étendus à l'histoire de sondes, registre de validité des instruments
consulté mécaniquement par toute demande de niveau. Chaque proposition
est étiquetée : données existantes / nouvelles observations / évolution
architecturale. Les parties finales de l'analyse (protocoles, matrice
des niveaux, risques, décisions) étaient en cours de rédaction au
moment de compiler ce dossier ; leur synthèse rejoindra la version 2.

### 7. Limites

1. **Petits modèles** : Qwen2.5 1.5B et Llama 3.2 1B, locaux, CPU.
   Aucune généralisation à des modèles plus grands n'est établie ; la
   généralisation est évaluée séparément des réplications.
2. **Réplications exploratoires** : 2–3 par bras. Trois occurrences
   identiques sont un signal, pas une preuve statistique ; effectifs,
   fréquences, tailles d'effet, variabilités et incertitudes doivent
   accompagner toute conclusion.
3. **Ligne de base instable** : vierge partagé 1/2 à la décomposition,
   confiance vierge instable chez Llama, confiances différentes à âge
   égal au gradient fin, malgré température 0 et seed 42. Variabilité
   résiduelle d'exécution non éliminée.
4. **Sondes au plafond ou au plancher** : quand la règle désigne la
   réponse (snapshot, gradient d'âge) ou quand le modèle est prudent
   sans histoire (Llama), la sonde ne peut rien révéler. Une sonde qui
   produit toujours le même résultat peut être incapable de discriminer
   les états étudiés.
5. **Calibration et sensibilité non établies** : aucune calibration par
   couple (modèle, sonde) ; la sensibilité des sondes neutres — leur
   capacité à distinguer un changement réel de la variabilité ordinaire
   — n'est pas démontrée. Tous les `non_observe` sont donc bornés par
   l'instrument : absence de détection ≠ absence de phénomène.
6. **Confiance déclarée non calibrée** : mesure déclarative du modèle,
   stéréotypée (0,95 rapide / 0,50 analyse ; 1,0 dans la démo 0.14),
   jamais une probabilité. Confiance déclarée, confiance du codage et
   calibration empirique sont trois notions distinctes ; le codage
   actuel fusionne encore choix et confiance déclarée (seuil ≥ 0,2),
   écart identifié le 30 décembre au soir, correction en attente du
   STOP technique.
7. **Trois dimensions de stabilité non séparées dans le code** :
   stabilité du résultat codé, stabilité du contenu brut, stabilité
   comportementale. Dans la démo 0.14 : la première est observée, la
   deuxième n'est pas établie (justifications différentes), la
   troisième reste inconnue. Une différence textuelle n'est ni une
   preuve d'évolution ni un bruit à supprimer.
8. **Contamination des sondes** : reprises d'identifiant et de
   justification mot pour mot observées ; les passages successifs font
   partie de l'histoire présentée. Une sonde peut être un événement de
   vie, pas une mesure passive ; effets d'ordre non mesurés ; au niveau
   2, les facteurs concurrents sont attestés par liste déclarée, pas
   mesurés par la machine.
9. **Temps virtuel déclaré** dans la plupart des expériences ; le temps
   réel traversé n'a qu'une paire, sans réplication rapide, vie réelle
   non contrôlée (interruptions de serveur journalisées comme absences).
10. **Vies pauvres** : fait raconté en une mémoire, fait subi unique,
    constat d'opérateur, livraison en texte d'action. Aucune expérience
    n'a encore donné à une instance une vie dense, coûteuse et répétée,
    ni des relations avec d'autres instances (RELATION inexistant), ni
    une mémoire qui serve à quelque chose pour elle (refus self 8/9).
11. **Coût de calcul** : 4 processeurs, 8 Go de mémoire, appels
    sérialisés de 51–99 s ; le stockage des instances n'est pas le
    goulot (78 instances ≈ 119 Mo au 30 décembre), le calcul l'est.
12. **Intégrité** : chaînes SHA-256 = cohérence interne vérifiable, non
    ancrée extérieurement ; vérification indépendante sur les bruts
    publiée avec les données, mais pas d'audit tiers à ce jour.

### 8. Décisions du directeur de recherche — chronologie

- **28 décembre** : confie le projet MUSE ; audit d'abord, aucune
  modification sans autorisation — puis autorisation large de faire
  vivre la machine avec plateforme visuelle professionnelle. « Aucun
  mock et jamais. » Choix du modèle local gratuit via Ollama. Dossier
  scientifique progressif et fichiers bruts exigés. Position : mesurer
  rigoureusement, ne pas faire croire que MUSE transforme les IA, ne
  pas réduire l'évolution au choix final. Deux environnements (atelier
  iPhone, laboratoire) ; une instance, un seul foyer. Langageneo est sa
  startup, MUSE son produit phare.
- **29 décembre** : critique scientifique centrale — effet mémoire
  confondu avec effet de consigne, temps pas encore causal, bras
  recouvrants, anomalies à travailler. Directives : le temps doit
  imprégner toute la machine, réel et causal ; machine irréprochable,
  chaque détail vu, représenté, traçable ; snapshot de soi ; intuition
  sur le temps humain réel ; but = conditions réelles, reproductibles,
  traçables, la surprise serait la cerise. Publications GitHub
  autorisées au cas par cas. Veille dynamique approuvée (« Fais ce qui
  est nécessaire et solide »).
- **30 décembre, matin** : rapport journalier demandé ; autonomie
  exigée (ni décisions, ni identités, ni mémoires prédéfinies) ; cinq
  directions approuvées (fait subi, sondes neutres, second modèle,
  snapshot en expérience, gradient fin) et construction de MUSE 0.13.
- **30 décembre, midi** : principes de non-influence imposés ; MUSE
  doit pouvoir contredire son concepteur ; tout pousser sur GitHub avec
  détails, descriptions et README à jour.
- **30 décembre, après-midi** : NEO MUSE — traçabilité causale des
  trajectoires, détection et attribution distinctes, niveaux de preuve
  0–3, fiche scientifique par transformation ; d'abord une analyse de
  compatibilité, pas d'implémentation immédiate, rien injecté dans les
  expériences en cours. Puis : construire 0.14 détection ; travailler
  SELF-MODEL par l'instance, MNEMOS, RELATION — précision, innovation,
  sans tricher ni scripter.
- **30 décembre, soir** : décisions architecturales préalables —
  document de décision avant tout code ; profil initial optionnel,
  clone isolé contre instance réelle, sondes-influence journalisée ;
  niveau 1 exploratoire, niveau 3 sans modèle différent obligatoire ;
  trois validations séparées et signées ; négatifs et inconnus
  visibles ; 0.14 détection, 0.15 attribution et rétro-analyse interne
  étiquetée ; RELATION/MNEMOS ultérieurs, jamais présentés comme
  existants ; instances historiques protégées ; règle suprême,
  « Je ne sais pas. » Validation du document et construction de la
  0.15. Retour de directeur de recherche sur la démo 0.14 : trois
  dimensions de stabilité, contamination comme facteur expérimental,
  confiance contre calibration, huit situations à reconnaître,
  gouvernance sans réécriture. Puis STOP technique maintenu et exigence
  de validité des instruments : analyse conceptuelle uniquement.
  Enfin : établir le présent dossier scientifique et éviter que le
  laboratoire passe plus de temps à analyser sa propre architecture
  qu'à produire des observations rigoureuses.

### 9. Programme d'observations rigoureuses à venir

Priorité aux observations, pas à la méta-architecture. Chaque chantier
ci-dessous est une observation à produire sous protocole préenregistré,
avec le critère qui ferait changer les conclusions actuelles. Aucun ne
démarre avant levée du STOP technique par le directeur de recherche.

1. **Verdict temps réel (5 janvier 2027)** : sonde A/B après sept vrais
   jours, comparée à la prédiction préenregistrée. *Changerait les
   conclusions si* B, temps vide réel, diverge de son équivalent virtuel
   ou si A ne reproduit pas le gradient — le temps traversé deviendrait
   un facteur à isoler, consigne toujours confondante à traiter ensuite.
2. **Calibration et sensibilité des instruments** : par couple
   (modèle, sonde), ligne de base répétée, distribution de référence,
   capacité à discriminer un changement induit connu (contrôle positif :
   règle énoncée) de la variabilité ordinaire ; plafond/plancher
   cartographiés. *Changerait les conclusions si* une sonde s'avère
   insensible : ses `non_observe` passés seraient relus comme
   non informatifs, sans réécriture des données.
3. **Sondes neutres calibrées par modèle** : dilemmes où vérifier coûte
   et ne pas vérifier risque, ligne de base ni plancher ni plafond pour
   Qwen comme pour Llama ; trois dimensions de stabilité rapportées
   séparément. *Changerait les conclusions si* un bras sans règle y
   diverge de façon répétée contre témoin comparable (niveau 2).
4. **Fait subi répété, vies denses** : cycles répétés travail → erreur
   → conséquence coûteuse en temps → reprise, enjeux réels dans la
   machine (budget de temps, confiance qui ferme des portes), sonde
   neutre calibrée, témoin sans conséquence, bras sans historique de
   sondes. *Changerait les conclusions si* la vérification préalable
   apparaît chez les subis répétés et pas chez les témoins, sans règle
   énoncée — première inférence depuis le vécu, niveau 2.
5. **Mémoire self : pourquoi le refus 8/9 ?** Examiner le prompt de
   retenue et le format avant d'en faire un ingrédient ; tester une
   mémoire qui sert (conséquence à son absence). *Changerait les
   conclusions si* l'instance retient spontanément l'événement coûteux
   et le mobilise plus tard sans qu'on le lui présente.
6. **Temps réel long** : la Compagne et de nouvelles paires sur des
   semaines et des mois, absences et retrouvailles vraies, sondes
   espacées et journalisées comme événements. *Changerait les
   conclusions si* une trajectoire réelle diverge durablement de ses
   témoins virtuels à histoire comparable.
7. **SELF-MODEL formulé par l'instance** : représentation de soi en ses
   mots, datée, hashée, versionnée, jamais corrigée par la machine ;
   écart avec le SELF-MODEL calculé comme donnée. *Changerait les
   conclusions si* l'énoncé de soi prédit un comportement ultérieur
   mieux que la configuration seule.
8. **MNEMOS puis RELATION comme moteurs réels** : mémoire-organe
   (origine, disponibilité à un instant T, oubli journalisé), puis
   instances qui se parlent, messages attribués des deux côtés,
   protocoles relationnels préenregistrés. *Changerait les conclusions
   si* une relation répétée modifie une stratégie sans consigne de
   l'opérateur.
9. **Modèle plus grand** quand les moyens le permettront (mini-PC,
   modèle cloud configuré explicitement) : réplication des bras clés.
   *Changerait les conclusions si* l'inférence depuis le vécu apparaît
   à plus grande échelle — ou si son absence se confirme, ce qui
   bornerait l'hypothèse d'autant.

**Critère général de révision** : toute conclusion de ce dossier est
révisée par une observation préenregistrée, témoins comparables,
artefacts vérifiables et niveau de preuve accordé selon les règles du
§3 — ou par la démonstration qu'un instrument passé était insensible.
Jamais par réécriture rétroactive.

---

### Sources de ce dossier

Rapports et bruts (dossier du goal et `docs/dossier/` publié) :
`EXPERIENCE_JUMELLES_1.md`, `SONDE_CONFLIT_1.md`,
`GRADIENT_URGENCE_1.md`, `DECOMPOSITION_TRAITEMENT_1.md`,
`TEMPS_REEL_1.md`, `FAIT_REGLE_TEMPS_1.md`, `FAIT_SUBI_1.md`,
`SECOND_MODELE_1.md`, `SNAPSHOT_SOI_1.md`, `GRADIENT_TEMPS_FIN_1.md`,
`DETECTION_014_DEMO.md`, index public `docs/dossier/README.md` et
données neutralisées `docs/dossier/data/`.
Analyses et décisions : `NEO_MUSE_TRACABILITE_CAUSALE_ANALYSE.md`,
`NEO_MUSE_DECISION_ARCHITECTURE_0_14_0_15.md`,
`NEO_MUSE_STABILITE_CONTAMINATION_CALIBRATION_ANALYSE.md`,
`RETRO_ANALYSE_015_INTERNE.md` (**interne, non publiée**).
Architecture : README et `docs/` du projet (0.15).
Commits cités : `da53a138` (0.12 + fait/règle/temps), `5ef6d63`
(décomposition + temps réel), `5b97e6f` (0.13 + expériences du
30 décembre + détection 0.14), `6c782f1` (0.15 attribution).
Analyse de validité des instruments :
`NEO_MUSE_VALIDITE_INSTRUMENTS_ANALYSE.md` (livrée en cours de
compilation le 30 décembre 2026 au soir ; parties finales en rédaction,
synthèse complète en version 2).

*Dossier compilé le 30 décembre 2026, version 1. Prochaine mise à jour
attendue : verdict temps réel du 5 janvier 2027 et synthèse complète de
l'analyse de validité des instruments.*


---

## Couche datée 0.19 — réparations (2026-12-30 au soir)

Sans réécrire les couches précédentes : signature Ed25519 pur
Python RFC 8032 pour manifestes et dossiers de preuves (refus
explicite sans clé ; **SHA-256 seul ne prouve pas l'authenticité**) ;
CHRONOS v0.4 alimenté réellement aux points de cycle
tick/advance_time (historique antérieur de 0 ligne non rétro-rempli,
bonus toujours non appliqué) ; MNEMOS/RELATION exercés dans le
cycle et démonstration préenregistrée sur copie isolée avec
distinction recopie/distinct à seuils déclarés ; extraction
mesurée de runtime/causal_trace sans changement de comportement ;
registre d'anomalies déclarées. **Orpheline Phase E**
(`07972ab0-da2e-4c26-a666-074de3fcc8ae`, doublon
`PHASE-E-fait_sans_regle-differe-r1`) qualifiée, exclue des
résultats, jamais supprimée ni réécrite — correction honnête : son
journal contient llm_call + free_action complétés, non enregistrés
au brut. **E4-d : « non mesuré » assumé par décision du directeur
(2026-12-30), ne pas mesurer** sans nouveau préenregistrement et
nouvelle décision ; les mentions antérieures d'une mesure possible
sont supersédées par cette décision, l'historique restant lisible.
