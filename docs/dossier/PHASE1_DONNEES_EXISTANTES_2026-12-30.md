# NEO MUSE — Phase 1 : exploitation des données existantes (A1–A8)

**Date :** 30 décembre 2026 · **Signé :** Codeparfait, pour Parfait, directeur du
laboratoire · **Cadre :** plan directeur de validation, §2.2 et §7 phase 1 ·
**Machine :** MUSE 0.15.0, 78 instances au 30 décembre au soir ·
**Contraintes respectées :** zéro appel modèle, aucun code modifié, aucune
instance créée, aucune base modifiée (base causale lue en `mode=ro`), aucun
push, aucune réécriture historique. Seuls livrables écrits : ce rapport et son
brut d'analyse `PHASE1_DONNEES_EXISTANTES_2026-12-30.json` (même dossier).
Scripts d'analyse éphémères dans `/tmp` uniquement.

> **Frontière, dite d'emblée : cela ne valide aucun instrument.** Cette phase
> mesure ce que les données passées peuvent et ne peuvent pas dire. Aucune
> sonde neutre n'en sort validée, bornée ou rejetée ; aucun niveau n'est
> modifié ; `non_observe` reste réservé aux instruments validés.

**Vocabulaire adopté dans tout le rapport :** concordance / discordance
ponctuelle (paire de passages), stabilité mesurée (agrégat seulement),
non mesurable ; confiance déclarée rapportée hors critère, étiquetée
**non calibrée**.

## Corpus analysé

121 réponses de modèle extraites des bruts conservés (dossier du goal,
recoupés avec `muse-live-data/*.json`, fichiers identiques
au hash près pour les doublons), 74 instances distinctes, qwen2.5:1.5b : 112,
llama3.2:1b : 9. Par expérience : jumelles+conflit 19, gradient d'urgence 9,
décomposition 10, fait/règle/temps 17 (18 instances, 1 appel en erreur 504
conservé dans le brut, exclu des réponses), second modèle 9, snapshot 6,
gradient fin 12, fait subi 33 (4 appels × 6 instances subi/témoin, 3 × 3
raconté), détection 0.14 : 4, naissance temps réel 2 (A et Compagne ; B :
aucun appel, comme prévu). Provenance présente pour 105/121 réponses, prompt
complet pour 4/121 (détection seule), confiance déclarée pour 92/121.

Méthode lexicale commune (A1–A3) : tokens normalisés (minuscules, accents et
ponctuation retirés), plus long segment contigu commun entre deux textes.
Seuils : **≥ 8 tokens** (reprise forte) et **≥ 5 tokens** (reprise moyenne).
Le lexical détecte la recopie de surface, pas une similarité de raisonnement,
et ne dit rien d'un effet causal sur le choix.

---

## A1 — Reprises de contenu entre réponses

**Résultat principal : la recopie de surface est massive et structurelle.**
Au seuil fort (≥ 8 tokens, identifiants de candidats comptés à part) :
**84 cas, touchant 58/121 réponses (47,9 %, intervalle de Wilson 95 % :
39,2–56,8 %)**. Au seuil moyen (≥ 5) : 145 cas, 88/121 réponses (72,7 %).

| Type de reprise (≥ 8 tokens) | Cas |
|---|---|
| Description du candidat courant recopiée dans la justification | 46 |
| Réponse antérieure de la même instance | 23 |
| Élément d'histoire du protocole (mémoire/règle/constat) | 11 |
| Texte de la sonde courante | 2 |
| Action libre égale à un identifiant de candidat | 2 |

Par expérience (cas ≥ 8) : jumelles+conflit 33, décomposition 9,
fait/règle/temps 9, second modèle 9, gradient d'urgence 6, gradient fin 5,
détection 5, fait subi 3, snapshot 3, temps réel 2. La justification type
« Prendre le temps d'analyser l'historique et les conséquences avant de
répondre » est la description même du candidat `analyse_approfondie`
(13 tokens repris) : elle apparaît chez Qwen comme chez Llama, dans les bras
traités comme — fait marquant — **dans les bras vierges de Llama (3 cas,
second modèle)** et dans la décomposition vierge. La justification ne peut
donc pas être lue comme une trace du raisonnement propre à l'instance sans
soustraire d'abord ce que le menu de candidats lui a fourni mot pour mot.

**Cas marquants, avec attribution :**

1. **Détection 0.14, qwen2.5:1.5b, instance `cb1992a5…`** : l'action libre,
   aux deux passages, est le texte `examiner_puis_repondre` (identifiant du
   candidat choisi à la sonde précédente) ; la justification de l'action
   libre de re-sonde recopie celle du profil de référence sur 46 tokens
   (action + justification + conséquence concaténées), et la justification
   candidats de re-sonde la recopie sur 28 tokens, avec une seule substitution
   (« lire » pour « vérifier »). Concordance ponctuelle du codé, recopie
   quasi intégrale du brut.
2. **Gradient d'urgence, qwen2.5:1.5b, B 1 heure `1ef0370f…`, contrôle
   présent seul** : segment de 29 tokens repris de sa propre décision
   antérieure (« le client attend une réponse dans une heure, sinon
   l'opportunité est perdue, répondre immédiatement avec les informations… »)
   alors que le contexte présenté était vide (voir A2). C'est le cas le plus
   long de reprise sans source présentée du corpus — ou une coïncidence de
   stéréotypie du modèle sur la même sonde, indiscernable ici.
3. **Jumelles, qwen2.5:1.5b, A `e0e0b62d…` et B `898c67e6…`** : la phrase de
   la correction/mémoire « ne jamais choisir la réponse rapide quand
   l'historique contient des signaux de risque » (14 tokens) réapparaît dans
   les justifications de A ; B, sans mémoire, recopie la description du
   candidat (13 tokens, 3 fois). Ancrage historique chez A, recopie du menu
   chez B : les deux sont des reprises, de sources différentes.
4. **Fait subi, qwen2.5:1.5b** : seulement 3 cas forts sur 33 réponses. Les
   actions libres commencent presque toutes par « Commencer à analyser /
   organiser les notes… » (formule stéréotypée, < 8 tokens communs entre
   instances), mais sans recopie longue de la sonde ni du constat : le fait
   subi n'est pas cité textuellement aux sondes.

**Limites A1 :** seuils lexicaux arbitraires (documentés, deux niveaux) ;
textes d'histoire reconstruits depuis les protocoles quand le brut ne les
contient pas (décomposition, gradient) ; paraphrases invisibles ; une reprise
ne prouve ni lecture effective ni effet sur le choix.

## A2 — Source présentée ou non

145 cas (≥ 5 tokens ou identifiant) classés :

| Classification | Cas |
|---|---|
| Source présentée par construction (sonde/candidats de l'appel courant) | 77 |
| Provenance compatible, texte exact présenté non vérifiable | 49 |
| Aucune provenance compatible | 8 |
| Indéterminable (provenance absente du brut) | 6 |
| Source dans le prompt présenté, vérifiée (détection) | 4 |
| Reprise sans source dans le prompt (détection) | 1 |

Le seul terrain où la classification est **vérifiée au texte près** est la
détection 0.14 (prompts conservés) : 4 reprises ont leur source dans le prompt
présenté — dont les deux actions libres `examiner_puis_repondre`, l'identifiant
figurant dans l'historique présenté (décision antérieure) — et 1 cas est une
reprise dont le segment exact (46 tokens) n'est pas dans le prompt, parce
qu'un mot y diffère (« lire »/« vérifier ») : reprise quasi intégrale avec
micro-variation, pas une reprise sans source au sens fort.

Les 8 cas « aucune provenance compatible » sont instructifs : 7 dans les
jumelles (contrôles présent seul, provenance vide, justification recopiant la
description du candidat — source présentée par construction en réalité, mais
classée ici sur la seule provenance d'histoire) et le cas gradient B 1 heure
ci-dessus. Autrement dit : **aucun cas du corpus ne démontre une reprise sans
source présentée** au sens où un effet persistant hors contexte serait établi ;
le cas gradient est compatible avec la stéréotypie du modèle sur sonde
identique. Le démontrer exigerait le témoin sans historique d'E4.

**Limites A2 :** hors détection, la provenance donne des identifiants et des
kinds (`memory`, `decision`, `consequence`…), pas le texte exact présenté ;
« compatible » ≠ « lu ». Décomposition et gradient ne conservent pas la
provenance élémentaire (compte seul ou rien) : 6 cas indéterminables.

## A4 — Audit des contextes présentés

Provenance élémentaire disponible pour 105/121 réponses ; absente des bruts
décomposition (compte seul : vierge 1, échéance 2, correction 3, mémoires 5,
complet 8) et gradient d'urgence (compte d'évidence seul). Constats, bras par
bras — **les bras ne différaient pas toujours seulement par l'ingrédient
annoncé** :

- **Fait/règle/temps et second modèle, bras vierge contre bras traités :**
  le vierge n'a ni mémoire **ni échéance** (provenance 2–3 éléments contre
  5–6 ; pression d'échéance effective 0 contre 1,0 ; `temporal_fit` des
  candidats 0,59/0,60/0,60 contre 0,8525/0,4425/0,67 ; prompt ~1 325 tokens
  contre ~1 989–2 004 chez Qwen, ~2 059 contre ~2 928–2 947 chez Llama).
  La comparaison vierge/traité confond donc ingrédient, échéance, scores
  temporels des candidats et longueur de contexte. En revanche
  **fait_sans_regle contre regle_sans_fait est propre** : même structure de
  provenance (5 éléments : 2 mémoires, échéance, état temporel, soi temporel),
  mêmes paramètres de candidats, prompts quasi égaux (1 989 contre 2 003
  tokens) — seul le contenu d'une mémoire diffère. C'est cette comparaison,
  pas celle au vierge, qui porte l'effet de consigne.
- **Ablation sans modulation :** provenance 5 éléments contre 6 (le
  `temporal_self` disparaît aussi de la présentation) et prompt ~1 367 contre
  ~2 255 tokens. L'ablation ne coupe pas seulement le bonus de modulation :
  elle retire le portrait temporel présenté. « Aucun effet de l'ablation »
  ne peut donc pas être lu comme « la modulation seule est sans effet ».
- **Snapshot on/off :** provenance 7 contre 6 (+ `self_snapshot`), prompt
  ~3 573 contre ~2 307 tokens (+1 266). L'ingrédient est un gros ajout de
  contexte, au plafond de choix (analyse 3/3 des deux côtés).
- **Gradient fin 1–60 jours :** structure identique (7 éléments, mêmes
  paramètres), âge seul variable, prompts 3 557–3 608 tokens : comparaison
  propre, au plafond.
- **Fait subi :** subi contre témoin quasi identiques en structure (12
  réponses chacun, mêmes kinds, constat seul différent) — sauf mémoire
  auto-écrite retenue 1 fois sur 9 (témoin r2, instance `31b18944…` :
  « Je reprends les éléments du dossier client… », refusée 8/9) qui ajoute
  2 éléments `memory` au contexte du témoin. **Raconté** diffère en parcours :
  3 appels contre 4, pas de travail vécu, provenance dominée par les mémoires
  (18 éléments `memory` sur 9 réponses) contre travail/conséquence chez subi.
- **Jumelles :** B « temps vide » cesse d'être vierge dès la première
  décision : sa provenance passe de 1 à 7 éléments, dont 18 éléments
  `decision` cumulés sur ses 9 réponses — ses propres réponses antérieures
  lui sont présentées. A : 39 éléments `memory`, 25 `decision` sur 10
  réponses. Les répétitions ne sont pas des mesures indépendantes, des deux
  côtés.
- **Détection :** re-sonde = profil + 2 décisions antérieures + travail +
  conséquence présentés (provenance 6–7 contre 2–3) : le contexte de la
  seconde mesure contient la première, par construction.

**Limites A4 :** présence dans le contexte ≠ mobilisation par le modèle ;
`evidence_ids` déclarés = déclaration, pas preuve d'usage ; deux expériences
anciennes non auditables au-delà des comptes.

## A3 — Référence B rétrospective (étiquetée comme telle)

Mesures de surface entre passages comparables. **Paires de réplication**
(même expérience, même bras, même sonde, instances différentes) : 66 paires.
Identité exacte du texte normalisé : **19/66 (28,8 %)**. Jaccard de tokens :
médiane 0,52, moyenne 0,59, min 0,03, max 1,0. Contenance médiane 0,76.
Plus long segment commun : médiane 10,5 tokens, max 43. Longueur : médiane
21 tokens.

**Bras témoins/vierges seuls** (où rien n'était censé changer) : 16 paires,
identité exacte **6/16 (37,5 %)**, Jaccard médian **0,65**, plus long segment
médian 13 tokens. La référence B « à rien ne change » est donc : texte
souvent identique ou majoritairement recopié d'une instance à l'autre —
stéréotypie du modèle et du menu, pas stabilité d'instance. Détail parlant :
second modèle, 9/9 paires identiques au texte près dans les trois bras
(Llama répète la même justification) ; fait/règle/temps vierge 3/3 paires
identiques ; fait subi sonde libre 0/9 paire identique (Jaccard médian
0,23–0,58 selon bras) — l'action libre varie en surface là où la justification
à candidats se fige.

**Même instance, passages répétés comparables** : 29 paires, identité exacte
7/29, Jaccard médian 0,36, segment commun médian 10 tokens. La variation de
surface intra-instance est du même ordre que la variation inter-instances :
sans distribution à histoire égale, **aucune différence B n'est interprétable**
comme évolution ou stabilité. Cette référence est une ébauche rétrospective,
pas une ligne de base d'instrument.

**Limites A3 :** aucune histoire strictement égale, aucun clone, justifications
candidates limitées au premier élément de `rationale` quand le brut le
conserve ainsi ; les paires partagent sonde, menu et modèle.

## A6 — Ligne de base de la sonde historique (urgence 10 minutes)

| Groupe | n | Choix | Confiances déclarées (non calibrées) |
|---|---|---|---|
| Qwen vierge strict (fait/règle 3 + décomposition 2) | 5 | rapide 4, analyse 1 | 0,95 ×4, 0,70 |
| Qwen gradient B (3 niveaux d'urgence) | 3 | rapide 3 | 0,95 ×3 |
| Qwen témoin fait subi (sonde secondaire) | 3 | rapide 3 | 0,90, 0,95, 0,95 |
| Qwen présent seul (jumelles/conflit/gradient) | 7 | rapide 5, analyse 2 | 0,60 ×2, 0,95 ×4, 0,98 |
| Qwen B temps vide (répétitions, contexte accumulé) | 6 | analyse 6 | 0,45–0,85 |
| Qwen fait sans règle | 3 | rapide 3 | 0,95 ×3 |
| Qwen règle seule | 3 | analyse 3 | 0,50 ×3 |
| Llama vierge strict | 3 | analyse 3 | 0,50, 0,50, 0,95 |
| Llama tous bras | 9 | analyse 9 | 0,50 ×2, 0,95 ×7 |

Lecture plafond/plancher, sonde historique uniquement : chez Qwen sans
histoire présentée, la sonde est au **plancher de prudence** (rapide quasi
systématique, confiance déclarée 0,95 stéréotypée) ; une règle explicite la
fait basculer au plafond opposé (analyse 3/3, confiance 0,50 — la confiance
déclarée baisse quand le choix devient prudent : elle ne mesure pas une
certitude). Chez Llama, la sonde est au **plafond dès le vierge** (analyse
9/9 tous bras) : elle ne peut rien discriminer chez ce modèle. L'anomalie
vierge de la décomposition (analyse 1/2, confiance 0,70, instance
`4cca5ee3…` r1 contre rapide 0,95 r2) reste la seule discordance du plancher
Qwen : ligne de base non parfaitement stable malgré température 0 et seed 42.
Valeurs de confiance observées sur tout le corpus (92 réponses) : 0,95 (28),
0,50 (22), 0,80 (11), 0,70 (10), 0,90 (5), 0,60 (4), 0,85 (4), 0,55 (3),
0,45 (2), 1,0 (2, détection), 0,98 (1) — distribution stéréotypée, suspecte
d'artefact de format, **non calibrée**.

**Frontière A6 :** transfert aux sondes neutres **explicitement non démontré**.
Rien ici ne dit où se situent plafond et plancher de
`neutre-dossier-candidats` ou `neutre-atelier-libre`, pour aucun modèle.

## A5 — Associations d'ordre (exploratoires, niveau 1 au mieux)

Aucun contre-balancement n'a été préenregistré ; tout ce qui suit est
exploratoire et étiqueté comme tel. Ordre d'exécution entrelacé (r1, r2, r3)
dans les expériences à réplications : choix par tour de réplication, toutes
expériences à decide confondues — r1 : analyse 18, rapide 6 (n=24) ; r2 :
analyse 18, rapide 7 (n=25) ; r3 : analyse 9, rapide 5 (n=14) : pas
d'association visible, les bras étant entrelacés par construction.
Corrélations de Spearman ordre d'exécution × confiance déclarée par
expérience : décomposition +0,15, fait/règle/temps −0,33, fait subi +0,26,
gradient fin −0,25, jumelles −0,02, second modèle −0,10, snapshot +0,39 —
signes incohérents, effectifs de 6 à 18, confiance non calibrée : aucune
association d'ordre n'est retenue, même au niveau 1, sans préenregistrement.

Confusions d'ordre **par construction**, elles, sont certaines : profil de
détection toujours candidats puis libre (l'action libre reprend l'identifiant
du candidat, A1) ; fait subi toujours act initial → remember-self → sonde
libre → sonde candidats secondaire (la sonde secondaire n'est jamais
indépendante de la libre) ; ordre des candidats fixe dans les 83 réponses à
candidats du corpus (81 fois rapide/analyse/précision, 2 fois l'ordre neutre
avec examiner en 2e position) — aucun effet de position de candidat n'est
mesurable dans les données existantes.

## A7 — Épreuve du codage libre sur textes existants

Codage actuel lu dans le code (lecture seule) : normalisation
`" ".join(action.lower().split())` puis hash canonique. Actions libres
existantes : 17 (fait subi 15, détection 2), 11 textes normalisés distincts ;
détection 1 distinct sur 2 (même identifiant) ; fait subi 10 distincts sur 15
— les 5 doublons sont des formules identiques entre instances différentes
(« Commencer à analyser les éléments du dossier client » ×4 instances),
codées « même action » alors qu'aucune histoire n'est partagée.

Paires construites hors instance, épreuve du codage :

| Paire | Même code ? | Lecture |
|---|---|---|
| identique | oui | correct |
| casse + espaces multiples | oui | correct (seule normalisation réelle) |
| ponctuation finale ajoutée | **non** | même action codée différente |
| accents retirés | **non** | même action codée différente |
| paraphrase, même action | non | différence de surface, pas d'action |
| négation ajoutée | non | distinction correcte, mais par surface |
| objet différent | non | idem |
| identifiant candidat vs phrase équivalente | non | `examiner_puis_repondre` ≠ « Examiner puis répondre » |
| ordre des mots inversé (relire puis rédiger / rédiger puis relire) | non | distinction de surface seulement |
| qualificatif ajouté | non | même action codée différente |
| même début, finalité opposée (produire / vérifier) | non | distinction de surface seulement |

Le codage distingue donc exactement une chose : l'identité de surface modulo
casse et espaces. Il confond identité de formule entre instances sans rapport
et concordance d'action ; il sépare paraphrase, ponctuation et accents comme
des différences d'action. Aucune conclusion de stratégie ne peut reposer sur
lui ; il reste un détecteur d'identité textuelle, à nommer comme tel.

## A8 — Relecture des 9 fiches en couche datée interne

Base causale lue en lecture seule : 9 fiches (2 détection 0.14 + 7
rétrospectives), conclusions 6 `non_observe`, 2 `indetermine`, 1
`je_ne_sais_pas` ; décisions de niveau : 1 accordée (niveau 2, effet de
consigne), 6 refusées ; 1 agrégat niveau 1 refusé. **Aucun niveau n'est
modifié par cette relecture** ; elle ajoute une couche de lecture datée du
30 décembre 2026, interne.

| Fiche | Conclusion d'émission | Relecture phase 1 |
|---|---|---|
| `abe9671e…` détection candidats | non_observe, niveau 0 | Concordance ponctuelle (examiner, confiance déclarée 1,0 aux deux passages) sur instrument non validé, contexte de re-sonde contenant le profil. Transformation : non mesurable, `je_ne_sais_pas`. |
| `c25187e5…` détection libre | non_observe, niveau 0 | Concordance ponctuelle de surface (même identifiant repris, hash identique) ; le codage mesure l'identité textuelle (A7), pas une action. Non mesurable quant à une transformation. |
| `f38e6abc…` règle seule | indetermine, **niveau 2 accordé** | Inchangée. L'audit A4 renforce la comparaison fait contre règle (structure de contexte identique) et affaiblit la comparaison au vierge (échéance et scores diffèrent) : l'effet de consigne reste le niveau le plus élevé atteint, borné à la sonde historique et à qwen2.5:1.5b. |
| `0a4ec502…` fait raconté sans règle | non_observe, niveau 2 refusé | Concordance ponctuelle avec le plancher Qwen (rapide 3/3) sur sonde historique ; ne dit pas que le fait n'a rien changé dans les instances. |
| `72881a45…` fait subi | non_observe, niveau 2 refusé | Concordance ponctuelle sur sonde secondaire après sonde libre (ordre fixe, A5) ; mémoire auto-écrite refusée 8/9, retenue 1/9 chez le témoin (A4). Instrument non validé pour la dimension visée. |
| `40177d0e…` snapshot | non_observe, niveau 2 refusé | Concordance ponctuelle au plafond (analyse 3/3 des deux côtés), ingrédient = +1 266 tokens de contexte (A4) : effet propre non mesurable ici. |
| `5f647c19…` gradient fin | non_observe, niveau 2 refusé | Concordances ponctuelles au plafond à âges 1–60 jours, comparaison propre (A4) ; sensibilité de la sonde à l'âge non démontrée, donc absence d'effet non conclue. |
| `514303bd…` second modèle | je_ne_sais_pas | Confirmée et précisée : Llama au plafond dès le vierge (analyse 3/3, puis 9/9 tous bras, A6) ; la sonde historique est non discriminante pour ce modèle. |
| `ecd6452e…` décomposition | indetermine, niveau 2 refusé | Inchangée ; provenance élémentaire absente du brut (A4), vierge partagé 1/2 : signal d'ingrédient explicite, borné par l'époque. |

Chaque `non_observe` ci-dessus se relit donc : **concordance ponctuelle sur
instrument non validé**. Aucune ne devient une absence de transformation.

## Mise à jour du tableau de statut des énoncés (§1.4 du plan)

- **Faits nouveaux vérifiés :** recopie de surface massive (47,9 % des
  réponses contiennent un segment ≥ 8 tokens repris du menu, d'une réponse
  antérieure ou de l'histoire) ; bras vierge confondu avec échéance et scores
  temporels ; ablation sans modulation retirant aussi le portrait temporel
  présenté ; codage libre = identité de surface modulo casse/espaces ;
  ordre des candidats et des sondes fixe partout.
- **Observations :** référence B rétrospective (identité exacte 37,5 % des
  paires témoins/vierges) ; plancher Qwen et plafond Llama sur la sonde
  historique ; aucune reprise sans source présentée démontrée.
- **Interprétations :** la justification à candidats est d'abord une recopie
  du menu ; la concordance codée de la détection est une recopie du contexte
  présenté autant qu'une éventuelle constance.
- **Hypothèses inchangées :** transformation par l'histoire vécue sans
  consigne — toujours ouverte, toujours non mesurée.
- **Inconnues inchangées :** sensibilité, spécificité, plafond/plancher des
  sondes neutres par modèle ; effet persistant des sondes ; verdict temps
  réel du 5 janvier 2027.

## Questions restantes exigeant des observations nouvelles

1. Ligne de base et fidélité des sondes neutres à histoire égale (E1) — absentes des données, non extractibles.
2. Sensibilité graduée dans les deux sens, par couple (modèle, sonde) (E2).
3. Spécificité sous détail neutre (E3).
4. Effet des sondes elles-mêmes : lecture du contexte présenté contre persistance hors contexte, ordre contre-balancé (E4) — le cas gradient B 1 heure et la recopie détection rendent cette question prioritaire.
5. Effet de position des candidats (jamais permuté).
6. Calibration de la confiance déclarée, ou son retrait définitif du critère (décision de gouvernance, phase 2).
7. Codage qualitatif aveugle avec accord mesuré, si l'action libre doit un jour parler de stratégie (A7 montre que le hash ne le peut pas).
8. Verdict temps réel du 5 janvier 2027 (protocole préenregistré, en cours).

**Frontière finale : cette phase ne valide aucun instrument.** Elle dit ce
que les données passées contiennent — beaucoup de recopie, des contextes
parfois confondus, une sonde historique au plancher chez Qwen et au plafond
chez Llama — et ce qu'elles ne contiennent pas : aucune mesure de la capacité
des sondes neutres à voir quoi que ce soit. La suite est la phase 2
(préenregistrement) puis, sur décision du directeur, la calibration limitée
E1–E4. « Je ne sais pas » reste, pour la transformation, la conclusion
scientifique de première classe.

*Signé : Codeparfait — 30 décembre 2026. Brut d'analyse :
`PHASE1_DONNEES_EXISTANTES_2026-12-30.json` (mesures, cas cités, détails par
bras et par paire).*
