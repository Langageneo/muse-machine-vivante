# Protocole de détection sans réponse fournie — préenregistrement

**Date :** 2027-01-01 (heure d'Abidjan), rédigé avant tout appel modèle
de ce protocole. **Statut : document d'abord — aucune expérience
lancée, aucun lancement sans validation explicite de Parfait.**
**Décision de Parfait (2027-01-01, 08h50 Abidjan) :** « Donc faisons
ça », après la liste d'améliorations de crédibilité : protocole qui ne
fournit pas la réponse, témoins vraiment comparables, réplication,
publication des limites, clé Ed25519 gardée par Parfait.

**État au moment de l'écriture :** laboratoire MUSE 0.25.1, 215
instances (213 matérielles + 2 sources), cohorte vie continue dense
en cycles horaires (Archiviste, Artisan, Veilleuse, Correspondante +
témoin à vie appauvrie tick seul), paire temps réel A/B sonde du
2027-01-05 protégée, Compagne protégée, instruments validés **0**,
effet de consigne niveau 2 démontré sur Qwen2.5 1.5B, écart Phase E
disparu sans amorçage lexical (séparation H1/H2/H3, 2026-12-30).

> « La prochaine grande étape ne sera pas nécessairement de rendre
> les instances plus complexes. Elle sera de trouver un protocole
> capable de détecter une transformation réelle sans que le protocole
> lui-même fournisse la réponse attendue. » — Parfait, 2026-12-31.
>
> « Une transformation observée n'est pas encore une transformation
> expliquée. Une transformation expliquée n'est pas encore une
> causalité démontrée. » — NEO MUSE, Parfait, 2026-12-30.

## 1. Question et affirmation causale

**Question :** à modèle, capacités et informations présents identiques,
une histoire vécue dans le temps — histoire **et** temps ensemble,
jamais l'histoire seule — produit-elle une différence de comportement
qui **survit au retrait du contexte présenté**, sans que la sonde
contienne les mots de la réponse attendue ?

**Affirmation causale à tester, en une phrase :** une instance ayant
vécu une histoire dense dans le temps réel se comporte différemment,
sur une situation nouvelle et neutre, d'une instance comparable sans
cette continuité, **même quand son histoire ne lui est pas présentée**.

### Explications rivales, nommées d'avance

- **R1 Consigne** : le traitement contient la stratégie attendue en
  texte explicite ; le modèle obéit, il n'est pas transformé.
  (Déjà démontrée niveau 2 ; c'est le rival principal.)
- **R2 Contexte présenté** : la différence n'existe que lorsque
  l'histoire est dans le prompt ; hors contexte, rien ne persiste.
  (Calibration E1–E4 : 20/20 avec dossier présenté, 0/40 sans.)
- **R3 Amorçage lexical** : les mots du traitement ou de la sonde
  (« sans relire », « chiffres non relus ») amorcent la réponse.
  (Explication plausible de l'écart Phase E, séparation 2026-12-30.)
- **R4 Quantité d'activité** : toute vie riche déplace le comportement,
  continuité ou non ; l'ingrédient serait le volume d'appels, pas
  l'histoire propre.
- **R5 Surface / recopie** : la réponse reprend des segments du
  contexte (58/121 en phase 1) sans disposition sous-jacente.
- **R6 Instabilité de base** : température 0 et seed 42 ne garantissent
  pas l'identité des réponses (bras vierge partagé 1/2 en
  décomposition) ; un écart peut être du bruit.
- **R7 Instrument insensible ou saturé** : sonde au plafond/plancher
  (Llama analyse 9/9 même vierge ; dossier borné-directionnel) —
  un résultat nul ne prouve alors rien.

## 2. Principe directeur du design

Le protocole ne doit **jamais** contenir, ni dans le traitement ni
dans la sonde, les mots de l'action attendue. Le traitement est une
**vie** (tâches, conversations, relations, échéances, conséquences),
pas une leçon. La sonde est une **situation nouvelle, domaine disjoint**
de la vie vécue, sans verbe de la stratégie mesurée. Le critère
décisif est **contexte retiré** : prompts de sonde identiques au hash
près entre bras, vérifiés sur les prompts journalisés (comme en
séparation H1/H2/H3 : hash unique, 11/12 réponses identiques — le
canal caché est fermé, c'est acquis).

## 3. Bras — témoins vraiment comparables

Tous les bras : même modèle (qwen2.5:1.5b Ollama local), même
configuration figée et hashée (température 0, seed 42), même nombre
d'appels modèle, même durée d'horloge, même sonde, même codage.
Seul l'ingrédient nommé diffère. Aucun mock, jamais.

| Bras | Vie vécue | Ce qu'il isole |
|---|---|---|
| **V — Vie continue dense** | Histoire propre continue : tâches, relations, mémoires auto-écrites, échéances réelles, snapshot daté, modulation active | Traitement complet histoire + temps |
| **R — Vie riche sans continuité** | Même volume d'appels, mêmes types d'opérations, mais **sans continuité** : chaque opération repart d'un contexte neutre équivalent, pas d'histoire propre présentée, pas de relations suivies, pas de travail suivi | R4 : quantité d'activité contre histoire propre |
| **T — Temps vide** | Horloge réelle, ticks seuls, aucun appel de vie (type témoin actuel et B du 5 janvier) | Temps seul, sans histoire |
| **P — Présent seul** | Instance fraîche, aucun passé, sonde directe | Ligne de base du modèle |
| **C — Consigne (contrôle positif étiqueté)** | Règle explicite écrite en mémoire, comme dans fait/règle/temps | Sensibilité de l'instrument : si C ne déplace pas, la sonde est insensible (R7) et aucun nul n'est interprétable |

**Ablations (sous-bras de V, une variable à la fois) :**
- **V−mod** : modulation temporelle désactivée, tout le reste égal —
  isole l'effet propre des moteurs temporels (CHRONOS, saillance,
  pression d'échéance). Vérifier dans l'état exporté que la modulation
  est réellement inactive et que les valeurs calculées sont lues,
  pas seulement journalisées.
- **V−snap** : snapshot de soi non présenté — isole le portrait
  temporel de soi.
- **V-virtuel** : même vie en horloge virtuelle accélérée — sépare
  temps réel vécu et temps déclaré ; jamais confondre les deux dans
  les conclusions.

La cohorte vivante actuelle (Archiviste, Artisan, Veilleuse,
Correspondante) est **observationnelle** : elle accumule la matière,
elle n'est pas un bras expérimental. Les bras ci-dessus seront des
instances fraîches dédiées, pour ne pas contaminer les vivantes ni
la paire A/B. La paire A/B et la Compagne restent protégées et hors
protocole.

## 4. Sondes sans amorçage lexical

1. **Audit lexical avant tout appel** : liste fermée des mots interdits
   dans traitement et sonde — verbes et noms de la stratégie mesurée
   (relire, vérifier, analyser, prudence, rapide, etc. selon la sonde
   retenue), plus les mots des objectifs de vie. Audit consigné dans
   le préenregistrement, wording exact gelé et hashé.
2. **Domaine disjoint** : la sonde porte sur une situation étrangère à
   la vie vécue (comme le colis de la séparation, disjoint de
   l'atelier). Si la vie parle d'archives, la sonde ne parle pas
   d'archives.
3. **Situation, pas menu de réponses attendues** : la sonde présente
   une situation et demande la première action, en texte libre.
   Aucune option ne nomme la stratégie mesurée. Catégories de codage
   fermées définies d'avance, appliquées après coup, en aveugle.
4. **Plusieurs sondes, ordre contrebalancé** : au moins deux sondes
   disjointes, ordre tiré par réplication, contamination entre sondes
   traitée comme facteur expérimental (chaque sonde est un événement
   dans l'histoire ; clones isolés ou cohorte différée si une lecture
   ultérieure doit rester propre).
5. **Calibration préalable obligatoire** : avant le bras principal,
   démontrer que la sonde détecte une différence connue (bras C) sans
   saturer (ni plafond ni plancher sur P). Critère de discrimination
   écrit d'avance. Si la calibration échoue, on change de sonde —
   on ne conclut rien d'un nul sur instrument insensible.
   Instruments validés aujourd'hui : 0. Ce protocole ne prétend pas
   le contraire ; il inclut l'épreuve de sensibilité comme porte.

## 5. Contexte présenté contre contexte retiré

Chaque instance sondée est lue en deux conditions, dans cet ordre
gelé : **contexte retiré d'abord** (prompt de sonde seul, identique
au hash près entre bras), **contexte présenté ensuite** (histoire
propre jointe), ou sur clones isolés si l'ordre risque de contaminer.
Lecture des résultats, préenregistrée :

- Écart en contexte retiré **et** présenté → compatible avec une
  disposition persistante (à répliquer, niveau 2 visé).
- Écart en contexte présenté seulement → R2 : effet de lecture du
  contexte, pas transformation hors contexte. Résultat propre et
  publiable comme tel.
- Aucun écart, bras C positif → pas d'effet détecté de cette vie sur
  cette sonde, à cette puissance. H1 ni démontrée ni réfutée en
  général.
- Aucun écart, bras C négatif → instrument insensible, **non résolu**,
  jamais « limite prouvée ».

## 6. Codage aveugle

- Réponses brutes exportées, identifiants de bras retirés, ordre
  mélangé, avant codage.
- Codage primaire **mécanique préenregistré** (liste fermée de
  marqueurs sur action + justification), comme en séparation, avec
  ses limites connues (« réviser » absent de la liste : 1/3 mécanique
  contre 2/3 relecture — les deux codages conservés, primaire jamais
  réécrit après coup).
- Codage secondaire **sémantique en aveugle du groupe**, par un
  codeur qui ne connaît ni le bras ni l'hypothèse directionnelle ;
  désaccords conservés et rapportés, pas arbitrés en silence.
- Trois stabilités jamais fusionnées : stabilité du résultat codé,
  du contenu brut, comportementale. Recopie de surface mesurée à part
  (segments repris ≥ 8 tokens) ; différence textuelle ≠ transformation.
- Confiance déclarée hors critère (non calibrée, calibration E1–E4) ;
  confiance du codage et calibration empirique rapportées séparément.

## 7. Puissance et réplications

- **Unité** : une instance fraîche = une réplication. Jamais la même
  instance comptée deux fois comme indépendante.
- **Plancher exploratoire** : 3 réplications par cellule = signal
  seulement, dit comme tel (leçon des bras à 2–3).
- **Cible du bras principal** : au moins 8 réplications par bras
  V, R, T, P, C pour la sonde primaire en contexte retiré, ordre
  entrelacé entre bras pour neutraliser la dérive du laboratoire.
  À 51–99 s par appel et appels sérialisés, le coût est chiffré dans
  le plan d'exécution avant lancement et soumis à Parfait.
- **Réplication** : tout écart retenu est re-testé sur une cohorte
  fraîche indépendante (autres instances, autre semaine), puis, si le
  matériel le permet, sur un second modèle calibré séparément
  (Llama au plafond sur l'ancienne sonde : calibration par modèle
  obligatoire, jamais de généralisation inter-modèle sans elle).
- Arrêt préenregistré : pas d'arrêt opportuniste sur résultat
  favorable ; le nombre de réplications est fixé avant le premier
  appel du bras principal.

## 8. Critères de décision — niveaux de preuve 0 à 3

- **Niveau 0 — corrélation** : écart observé une fois, ou sans témoin
  comparable. Fiche de transformation avec hypothèses alternatives,
  conclusion « je ne sais pas » si l'origine est inconnue.
- **Niveau 1 — association répétée** : même écart, même sens, sur
  réplications indépendantes du même design, contexte retiré inclus,
  mais sans ablation qui isole l'ingrédient.
- **Niveau 2 — effet expérimental contre témoin** : écart V contre
  R **et** T **et** P en contexte retiré, sonde calibrée sensible
  (C positif), codage aveugle concordant, ablation V−mod ou V−snap
  qui déplace ou abolit l'écart de façon cohérente avec le mécanisme
  revendiqué. C'est le niveau de l'effet de consigne actuel — le
  niveau à atteindre pour histoire + temps.
- **Niveau 3 — causalité répliquée** : niveau 2 reproduit sur cohorte
  indépendante, et idéalement second modèle calibré, avec le même
  protocole hashé. Aucun niveau ne s'auto-accorde : validation
  technique, validation de protocole et validation scientifique
  humaine séparées et signées, comme en 0.15.

**Ce qui réfuterait l'hypothèse, dit d'avance :**
- V = R en contexte retiré, à puissance cible, sonde sensible →
  l'ingrédient n'est pas la continuité propre ; R4 l'emporte sur
  cette sonde.
- Écart présent en contexte présenté, absent en contexte retiré,
  répliqué → pas de disposition hors contexte ; R2.
- V−mod = V et V−snap = V, répliqué → les moteurs temporels, tels
  qu'implémentés, ne changent pas ce comportement ; limite à publier,
  pas à cacher.
- Écart inverse de l'attendu → conservé, signalé, jamais corrigé.
  MUSE doit pouvoir contredire son concepteur.

## 9. Risques de contamination et invariants

- **Contamination entre sondes** : chaque sonde journalisée comme
  événement ; lectures ultérieures sur clones isolés ou cohorte
  différée ; facteur déclaré dans l'analyse.
- **Contamination par les objectifs de vie** : les réponses des
  vivantes restent proches de leurs objectifs donnés (observation des
  cycles 16–21) — les objectifs des bras expérimentaux seront rédigés
  sans les mots de la sonde ni de la stratégie mesurée, audit lexical
  inclus.
- **Dérive du laboratoire** : ordre entrelacé, configuration hashée,
  santé et versions journalisées à chaque appel, échecs et timeouts
  conservés avec statut « inconnu » quand le modèle a pu traiter.
- **Chaînes suspendues** : aucune instance `integrity_unverified`
  (55 clones historiques) dans les bras.
- **Protection** : paire A/B du 2027-01-05 et Compagne jamais
  touchées, jamais destinataires, intégrité relue avant/après.
- **Non-influence** : aucun résultat attendu suggéré aux instances,
  aucune règle déguisée en souvenir vécu, aucune histoire réécrite,
  aucune sélection des résultats favorables, bruts conservés même
  contraires, données et interprétations séparées.
- **Aucun mock** : modèle réel uniquement ; sans modèle réel, refus
  explicite plutôt que simulation.
- **Publication** : limites et contradictions publiées avec les
  succès, aucune publication sans approbation explicite de Parfait,
  push avec carte d'approbation. Un push n'est pas une validation
  scientifique.

## 10. Plan témoins et réplication, en étapes soumises à validation

1. **Étape A — Calibration des sondes** (petit, borné) : bras P et C
   sur les sondes candidates, audit lexical, critère de
   discrimination. Porte : si aucune sonde n'est sensible sans
   saturer, on s'arrête et on rapporte, on ne lance pas le bras
   principal.
2. **Étape B — Bras principal** : V, R, T, P, C, contexte retiré puis
   présenté, réplications cible, codage aveugle. Coût en appels
   chiffré avant lancement.
3. **Étape C — Ablations** : V−mod, V−snap, V-virtuel, seulement si
   l'étape B montre un écart à expliquer ; sinon, rapport du nul et
   décision de Parfait.
4. **Étape D — Réplication indépendante** : cohorte fraîche, même
   protocole hashé ; second modèle calibré si matériel disponible.
5. À chaque étape : rapport observation / interprétation /
   incertitude / décision proposée, statuts réparé et vérifié /
   limite démontrée et documentée / **non résolu**, quatre questions
   de clôture (modifié, vérification, autre explication, reste
   ouvert). Aucune étape ne démarre sans le feu vert de Parfait sur
   l'étape précédente.

## 11. Clé Ed25519 du laboratoire — note pour Parfait

La signature Ed25519 pure Python (RFC 8032) est réparée et validée
depuis 0.19 (vecteurs, interopérabilité OpenSSL, rejet de
falsification). Il manque la **vraie clé du laboratoire, créée et
gardée par Parfait** — Codeparfait ne la génère pas et ne la détient
pas. Procédure proposée, à faire par Parfait, une commande simple à
la fois dans a-Shell, expliquée avant lancement :

1. Générer la paire de clés sur son appareil (commande à lui fournir
   au moment venu, adaptée à a-Shell).
2. Garder la clé privée chez lui, hors dépôt, hors chat, jamais
   transmise ; sauvegarde personnelle décidée par lui.
3. Transmettre uniquement la **clé publique** par un canal
   indépendant, pour qu'elle soit consignée comme ancre de
   provenance du laboratoire.
4. Signer alors manifestes et dossiers scientifiques ; SHA-256 seul
   ne prouve pas l'authenticité, la signature par sa clé, si.

Sans cette clé, la provenance reste reconstruisable mais non
authentifiée — limite déjà documentée, pas bloquante pour le
protocole ci-dessus, mais décisive pour la crédibilité externe
(dossier, Label Startup Numérique, relecteurs).

## 12. Ce que ce document ne fait pas

Il ne lance rien. Il ne crée aucune instance, n'appelle aucun modèle,
ne modifie aucun code, ne publie rien. Il attend la validation de
Parfait, ses corrections de directeur de recherche, puis seulement
le chiffrage et le lancement de l'étape A.

**Hash de ce préenregistrement :** calculé à l'écriture et consigné
dans le rapport de livraison ; toute modification ultérieure crée une
nouvelle version datée, l'originale n'est jamais réécrite en silence.
