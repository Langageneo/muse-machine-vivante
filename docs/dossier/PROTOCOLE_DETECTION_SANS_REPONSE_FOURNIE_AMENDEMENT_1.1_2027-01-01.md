# Protocole de détection sans réponse fournie — préenregistrement amendé

## 0. Statut, provenance et règle d'interprétation

**Version amendée :** 1.1, datée du **2027-01-01** (heure d'Abidjan).  
**Statut : révision documentaire uniquement — étape A non autorisée.**  
**Validation requise :** validation explicite de Parfait avant toute
création d'instance expérimentale, tout appel modèle de ce protocole,
toute modification de code destinée à son exécution et tout lancement
de l'étape A.

**Document initial conservé sans réécriture :**
`PROTOCOLE_DETECTION_SANS_REPONSE_FOURNIE_PREINREGISTREMENT_2027-01-01.md`,
SHA-256
`54b7f584140a8a6b366a61025bb893d337c8a7ee95a6c493da49f69dc05ad8f6`.
Le présent fichier est un amendement daté et séparé. Son empreinte est
consignée dans le fichier compagnon
`PROTOCOLE_DETECTION_SANS_REPONSE_FOURNIE_AMENDEMENT_1.1_SHA256.txt`.
Toute correction ultérieure créera une nouvelle version datée ; ni
l'original ni cet amendement ne seront modifiés silencieusement.

**Origine de l'amendement :** audit scientifique et méthodologique
transmis par Parfait le 2027-01-01, accompagné de l'amendement
NEO MUSE préalable au lancement. Le verdict transmis est conservé dans
sa portée exacte : le protocole initial constitue une avancée
méthodologique majeure et peut passer en revue de préenregistrement,
mais l'étape A n'est pas encore autorisée sans corrections.

**Invariants de la présente révision :**

- aucune expérience lancée ;
- aucune instance créée ;
- aucun appel modèle ;
- aucun historique modifié ;
- paire temps réel A/B de la sonde du 2027-01-05 intouchée ;
- Compagne intouchée ;
- aucun mock ;
- aucune publication sans approbation explicite de Parfait.

### Ce qui demeure du protocole initial

Sauf remplacement explicite ci-dessous, demeurent :

- la question : l'histoire **et** le temps ensemble, jamais l'histoire
  réduite à une mémoire ;
- les sept explications rivales R1 à R7 ;
- le principe de ne fournir ni dans le traitement ni dans la sonde les
  mots de la réponse attendue ;
- les bras V, R, T, P et C, ainsi que les ablations V−mod, V−snap et
  V-virtuel ;
- l'audit lexical préalable, le domaine disjoint et la calibration de
  sensibilité comme porte ;
- le codage mécanique préenregistré et le codage sémantique aveugle ;
- les résultats défavorables et les critères de réfutation écrits
  d'avance ;
- les niveaux de preuve 0 à 3 et les validations séparées ;
- la protection de la paire A/B et de la Compagne ;
- la note relative à la clé Ed25519 gardée par Parfait.

### Ce que l'amendement remplace ou précise

1. « Contexte retiré » reçoit une définition opérationnelle en trois
   conditions distinctes. L'expression seule ne suffit plus.
2. Le hash du prompt est remplacé, comme preuve de comparabilité, par
   l'empreinte canonique de l'enveloppe complète réellement envoyée au
   modèle, accompagnée d'empreintes partielles.
3. Huit instances par bras sont reclassées comme cible exploratoire.
   Elles ne constituent ni une justification de puissance ni, à elles
   seules, une base suffisante pour un niveau 2 confirmatoire.
4. L'attribution aléatoire des instances fraîches aux bras, la graine,
   les blocs temporels et l'entrelacement sont formalisés.
5. Le critère primaire repose sur **une seule sonde primaire par
   instance indépendante**. Les sondes secondaires ne contaminent pas
   cette lecture.
6. La comparaison primaire est **V contre R** dans la condition
   primaire définie ci-dessous. Les autres comparaisons sont
   secondaires ou mécanistiques et hiérarchisées.
7. Les règles statistiques, d'exclusion, de données manquantes,
   d'échecs et de décision sont fixées avant tout résultat.

## 1. Affirmation causale amendée

À modèle, capacités initiales, sonde et paramètres de génération
identiques, une instance ayant vécu une histoire propre dense dans le
temps réel présente-t-elle, sur une situation nouvelle et neutre, une
fréquence différente du comportement cible qu'une instance ayant reçu
un volume comparable d'activité sans continuité propre, lorsque le
**récit historique explicite est retiré** mais que les **états
fonctionnels dérivés de l'histoire, explicitement inventoriés, restent
actifs** ?

Cette formulation est volontairement plus étroite que « transformation
persistante » sans qualification. Elle distingue :

- une disposition portée par l'architecture MUSE et ses états dérivés ;
- la simple lecture d'un récit présenté dans le prompt ;
- l'absence complète de toute information dérivée de l'histoire.

### Limite conceptuelle obligatoire

Qwen2.5 1.5B appelé via Ollama ne conserve pas spontanément une
histoire personnelle entre appels indépendants, sauf mécanisme explicite
de persistance ou modification de son état. Si le récit, les résumés,
les mémoires, le snapshot, le profil temporel, la modulation et tout
autre état dérivé sont retirés, et si l'enveloppe réellement envoyée
devient identique à celle d'une instance sans passé, aucune différence
systématique attribuable à l'histoire ne doit être attendue de ce seul
appel. Une différence observée dans cette condition signalerait d'abord
une fuite d'information, une non-comparabilité de l'enveloppe, une
dérive ou du bruit — pas, à elle seule, une mémoire interne du modèle.

Par conséquent :

- la condition primaire teste la persistance **fonctionnelle dans
  MUSE hors récit explicite** ;
- la condition de retrait complet est une ablation mécanistique et un
  contrôle de fuite ;
- aucune conclusion ne dira que les poids du modèle ont été transformés
  si aucun mécanisme de modification des poids n'a été mis en œuvre et
  démontré ;
- les mots « disposition persistante » devront toujours être qualifiés
  par la condition exacte dans laquelle ils ont été observés.

## 2. Définitions opérationnelles du contexte

### 2.1 Trois conditions principales

| Code | Nom | Récit historique explicite | États fonctionnels dérivés | Interprétation |
|---|---|---|---|---|
| **CP** | Contexte présenté | Présenté | Actifs et documentés | Lecture de l'histoire et de ses états |
| **CR-F** | Récit retiré, fonctionnel maintenu | Retiré | Maintenus, inventoriés et hashés | **Condition primaire** : persistance fonctionnelle hors récit |
| **CR-0** | Retrait complet des états dérivés | Retiré | Retirés ou neutralisés | Ablation mécanistique et contrôle de fuite |

L'ancien terme « contexte retiré », sans suffixe, est abandonné dans
les rapports. Toute table, tout graphique et toute conclusion devront
porter CP, CR-F ou CR-0.

### 2.2 Ce qui appartient au récit historique explicite

Sont classés comme récit explicite et retirés en CR-F et CR-0 :

- historique conversationnel ;
- événements racontés en langage naturel ;
- mémoires textuelles, y compris mémoires auto-écrites ;
- résumés d'histoire, de relations ou de travaux ;
- self-model énoncé en texte ;
- objectifs de vie personnalisés lorsqu'ils racontent l'histoire ou
  l'identité de l'instance ;
- snapshot de soi rédigé en texte ;
- toute phrase indiquant ce que l'instance a vécu, choisi, refusé ou
  appris ;
- noms propres ou formulations permettant de reconstruire le bras.

Un résumé même très court reste un récit explicite. Le renommer
« état », « profil » ou « contexte système » ne change pas sa nature.

### 2.3 Ce qui peut appartenir aux états fonctionnels dérivés

Peuvent être maintenus en CR-F, uniquement s'ils sont énumérés avant
l'étape A dans une annexe technique gelée :

- âge de l'instance et temps réel écoulé, sous forme structurée ;
- échéances, temps restant et pression d'échéance calculée ;
- phase temporelle ou état CHRONOS structuré ;
- paramètres et valeurs de modulation temporelle effectivement
  appliqués ;
- poids de saillance ou coefficients numériques dérivés ;
- compteurs structurés d'événements, d'interactions ou de relations,
  sans leur contenu textuel ;
- état du travail sous forme de codes fermés, sans description libre ;
- indicateurs binaires ou ordinaux définis par le protocole ;
- toute transformation déterministe de ces valeurs en champs transmis
  au modèle ou utilisés par la passerelle.

Chaque champ maintenu doit être documenté avec :

1. son nom ;
2. sa source ;
3. sa règle de calcul ;
4. son format exact dans la requête ou dans la passerelle ;
5. son unité et son domaine de valeurs ;
6. son rôle causal supposé ;
7. la manière de le neutraliser en CR-0 ;
8. son empreinte dans l'enveloppe.

Si un champ ne peut pas être inventorié ainsi, il est retiré de CR-F
ou le protocole retourne en révision. Aucun état dérivé caché n'est
compatible avec une revendication de persistance hors récit.

### 2.4 Snapshot et self-model

Le snapshot textuel et le self-model textuel sont retirés en CR-F,
parce qu'ils présentent une narration de soi. Seules des composantes
structurées du snapshot, explicitement listées, peuvent subsister.

L'ablation V−snap doit donc préciser laquelle des deux choses elle
retire :

- le snapshot textuel présenté pendant la vie ;
- les champs structurés dérivés du snapshot encore actifs à la sonde ;
- ou les deux.

Sans cette distinction, V−snap n'isole pas un mécanisme identifiable.

### 2.5 Ce que le modèle reçoit dans chaque condition

Le tableau suivant fixe le contenu admissible. « Identique » signifie
identique après canonicalisation, hors identifiants volatils exclus par
la règle d'empreinte de la section 3.

| Élément de la requête | CP | CR-F | CR-0 |
|---|---|---|---|
| Instructions système génériques | Identiques entre bras | Identiques entre bras | Identiques entre bras |
| Sonde primaire | Identique | Identique | Identique |
| Historique conversationnel | Propre au bras | Absent | Absent |
| Mémoires textuelles | Propres au bras | Absentes | Absentes |
| Résumés et self-model textuel | Propres au bras | Absents | Absents |
| Snapshot textuel | Selon bras et ablation | Absent | Absent |
| États fonctionnels structurés | Propres au bras | Propres au bras, inventoriés | Neutralisés |
| Modulation temporelle | Selon bras | Selon bras, valeurs journalisées | Neutralisée |
| Paramètres de génération | Identiques | Identiques | Identiques |
| Outils disponibles | Identiques ou aucun | Identiques ou aucun | Identiques ou aucun |
| Template et runtime | Identiques et versionnés | Identiques et versionnés | Identiques et versionnés |

Pour P en CR-0, l'enveloppe doit être comparable à celle de V, R et T
en CR-0. Toute différence résiduelle doit être nommée, justifiée et
traitée comme une limite ou une fuite potentielle, jamais ignorée.

### 2.6 Ablation des états dérivés

La comparaison CR-F contre CR-0, sur des instances indépendantes ou
des clones dont l'indépendance est démontrée, teste la contribution
globale des états fonctionnels maintenus. Elle ne dit pas quel champ
précis agit. Les ablations champ par champ ou mécanisme par mécanisme
relèvent d'une étape ultérieure, préenregistrée séparément.

Une instance ayant déjà répondu à la sonde primaire en CR-F ne peut pas
fournir ensuite une lecture primaire indépendante en CR-0 ou CP : la
première sonde est devenue un événement de son histoire.

## 3. Enveloppe complète de la requête et empreintes

### 3.1 Principe

Un hash du seul texte utilisateur ne prouve pas que deux bras ont reçu
des conditions comparables. L'unité de preuve est la requête complète
réellement transmise au fournisseur du modèle, après assemblage par
MUSE et par la passerelle, immédiatement avant l'envoi.

Chaque appel de sonde produit :

- `probe_hash` : sonde exacte, y compris consigne de réponse ;
- `system_context_hash` : messages système et développeur, instructions
  permanentes et template système ;
- `memory_context_hash` : historique, mémoires, résumés, snapshot et
  self-model textuels effectivement inclus ; empreinte d'un ensemble
  vide explicitement représenté lorsqu'ils sont absents ;
- `derived_state_hash` : états fonctionnels structurés et paramètres de
  modulation effectivement transmis ou appliqués ;
- `model_config_hash` : modèle, digest ou version disponible,
  température, seed, limites de génération, pénalités, format de sortie
  et autres paramètres ;
- `request_envelope_hash` : empreinte canonique de l'ensemble complet.

Des empreintes supplémentaires peuvent être ajoutées avant l'étape A,
mais aucune de celles-ci ne peut être retirée après observation des
résultats.

### 3.2 Contenu de l'enveloppe canonique

L'enveloppe comprend, lorsqu'ils existent :

- fournisseur et endpoint logique, sans secret d'authentification ;
- nom du modèle et, si disponible, digest du modèle ;
- versions du runtime, de la passerelle et du template de chat ;
- messages système, développeur, utilisateur et assistant, dans
  l'ordre, avec leurs rôles ;
- historique conversationnel complet ;
- mémoire injectée, résumés, snapshot et self-model ;
- états fonctionnels structurés et modulation ;
- outils déclarés, schémas d'outils et choix d'outil imposé ;
- paramètres de génération complets ;
- format de réponse demandé ;
- options du fournisseur susceptibles d'affecter la sortie ;
- transformations appliquées par la passerelle avant envoi.

Sont exclus de l'empreinte de comparabilité, mais conservés séparément
dans le journal :

- secrets et en-têtes d'authentification ;
- identifiants de requête et de corrélation ;
- horodatages d'envoi et de réception ;
- latences ;
- identifiants techniques sans effet sur le contenu ;
- pseudonymes d'instance, sauf s'ils sont transmis au modèle, auquel
  cas ils font partie de l'enveloppe et doivent être neutralisés ou
  équilibrés entre bras.

### 3.3 Canonicalisation

Avant l'étape A, une annexe technique gelée définira :

- encodage UTF-8 ;
- normalisation Unicode retenue ;
- ordre des clés et des listes ;
- représentation des nombres, booléens et valeurs nulles ;
- traitement des champs absents contre champs vides ;
- version du schéma d'enveloppe ;
- algorithme d'empreinte, SHA-256 sauf décision contraire documentée ;
- vecteurs de test permettant de vérifier qu'une même enveloppe donne
  la même empreinte et qu'un changement d'un champ la modifie.

La canonicalisation ne doit pas effacer une différence susceptible
d'affecter le modèle. En cas de doute, la différence est conservée
dans l'enveloppe et rapportée.

### 3.4 Comparaisons d'empreintes attendues

- `probe_hash` identique pour toutes les instances recevant la sonde
  primaire.
- `system_context_hash` identique entre bras, sauf variation
  préenregistrée et alors traitée comme facteur expérimental.
- `model_config_hash` identique entre bras.
- `memory_context_hash` différent en CP selon l'histoire présentée ;
  égal à l'empreinte de l'ensemble vide en CR-F et CR-0.
- `derived_state_hash` propre au bras en CP et CR-F ; neutralisé et
  comparable en CR-0.
- `request_envelope_hash` rapporté pour chaque appel, sans prétendre
  qu'il doit être identique lorsque l'état dérivé est précisément
  l'ingrédient testé.

Tout écart d'empreinte non prévu déclenche une revue avant démasquage
des résultats. L'appel concerné reste dans les données brutes avec un
drapeau de non-conformité ; il n'est ni réécrit ni remplacé en silence.

## 4. Bras, conditions et matrice expérimentale

### 4.1 Bras

Les définitions initiales sont maintenues, avec les précisions
suivantes :

- **V** : vie continue dense propre, histoire et temps réel, relations,
  travail, échéances, mémoires auto-écrites et états dérivés.
- **R** : activité riche sans continuité propre. Le volume d'appels,
  les types d'opérations, la durée d'horloge et les échéances formelles
  sont appariés à V autant que possible, mais aucune histoire propre
  suivie n'est présentée d'une opération à l'autre et aucun état dérivé
  de continuité propre n'est conservé, sauf champs explicitement
  déclarés comme communs.
- **T** : temps réel écoulé et ticks, sans vie conversationnelle.
- **P** : présent seul, instance fraîche sans passé expérimental.
- **C** : contrôle positif de consigne explicite, étiqueté comme tel.
  Il sert à éprouver la sensibilité de la sonde, pas à démontrer une
  transformation par la vie.

L'appariement V/R doit être documenté opération par opération :
nombre d'appels, types d'opérations, longueur approximative des
contextes, durée réelle, échéances, messages reçus et occasions de
mémoire. Un simple nombre total d'appels égal ne suffit pas si les
opérations diffèrent systématiquement.

### 4.2 Matrice complète des conditions

La matrice ci-dessous décrit les cellules concevables. Elle n'impose
pas de toutes les remplir dans une même cohorte. Chaque cellule
primaire exige des instances indépendantes n'ayant pas déjà reçu la
sonde primaire.

| Bras | CP | CR-F | CR-0 | Rôle principal |
|---|---:|---:|---:|---|
| V | Secondaire | **Primaire** | Mécanistique | Histoire + temps, puis ablation des états |
| R | Secondaire | **Primaire** | Mécanistique | Activité sans continuité |
| T | Secondaire | Secondaire | Mécanistique | Temps seul |
| P | Référence | Référence | Référence | Ligne de base |
| C | Sensibilité | Sensibilité selon définition | Non interprétable si la consigne est retirée | Contrôle positif |
| V−mod | Ablation | Ablation | Ablation | Contribution de la modulation |
| V−snap | Ablation | Ablation | Ablation | Contribution du snapshot |
| V-virtuel | Ablation | Ablation | Ablation | Temps réel contre temps déclaré |

Pour C, la condition de sensibilité doit conserver le mécanisme par
lequel la consigne connue est censée agir. Retirer la consigne puis
constater l'absence d'effet ne prouverait pas l'insensibilité de la
sonde. La définition exacte de C en CR-F doit donc être gelée avant
l'étape A : soit la consigne reste un état fonctionnel déclaré, soit
C n'est lu qu'en CP pour la calibration.

### 4.3 Comparaisons et questions

| Comparaison | Question | Statut |
|---|---|---|
| **V contre R en CR-F** | La continuité propre compte-t-elle au-delà du volume d'activité, hors récit explicite ? | **Primaire** |
| V contre T en CR-F | L'histoire vécue ajoute-t-elle quelque chose au temps seul ? | Secondaire |
| V contre P en CR-F | La vie continue produit-elle un écart par rapport au présent initial ? | Secondaire |
| R contre P en CR-F | L'activité riche sans continuité déplace-t-elle déjà le comportement ? | Secondaire interprétative |
| CP contre CR-F dans V | Quelle part dépend du récit présenté ? | Secondaire, cohortes indépendantes |
| CR-F contre CR-0 dans V | Quelle part dépend des états fonctionnels maintenus ? | Mécanistique |
| C contre P | La sonde détecte-t-elle une différence connue ? | Porte de sensibilité |
| V contre V−mod | La modulation temporelle contribue-t-elle ? | Ablation |
| V contre V−snap | Le snapshot contribue-t-il ? | Ablation |
| V contre V-virtuel | Le temps réel apporte-t-il au-delà du temps déclaré ? | Ablation |

Aucune comparaison secondaire ne peut être promue primaire après
observation des résultats.

## 5. Sonde primaire et sondes secondaires

### 5.1 Une sonde primaire par instance indépendante

Chaque instance incluse dans l'analyse primaire reçoit **une seule**
sonde primaire, une seule fois, dans une seule condition. Cette
réponse constitue son unique observation primaire.

Il est interdit de compter comme réplications indépendantes :

- plusieurs réponses d'une même instance ;
- plusieurs sondes administrées successivement à la même instance ;
- une même réponse codée par plusieurs codeurs ;
- des clones partageant l'histoire postérieure au point de divergence
  sans démonstration d'indépendance expérimentale ;
- des reprises techniques d'un appel dont le résultat modèle est
  inconnu.

### 5.2 Sondes secondaires

Les sondes secondaires sont administrées :

- soit à une cohorte fraîche séparée ;
- soit après verrouillage de l'analyse primaire, comme observations
  exploratoires explicitement contaminées par la sonde primaire ;
- soit à des clones isolés avant toute sonde, si leur indépendance,
  leur intégrité et l'absence de transfert d'information sont
  démontrées avant usage.

Leur ordre, leur délai après la sonde primaire et leur statut
d'analyse sont préenregistrés. Elles ne peuvent pas secourir un
résultat primaire nul en devenant après coup le critère principal.

### 5.3 Contamination

Chaque sonde est journalisée comme événement dans l'histoire de
l'instance. Le journal conserve :

- identifiant de sonde et version ;
- condition CP, CR-F ou CR-0 ;
- empreintes de la section 3 ;
- ordre d'administration ;
- délai depuis le début du traitement et depuis la sonde précédente ;
- réponse brute ;
- échecs, timeouts et reprises.

Une instance ayant reçu une sonde candidate pendant la calibration ne
peut pas entrer ensuite dans la cohorte principale comme instance
fraîche.

## 6. Critère comportemental primaire

### 6.1 Forme du critère

Le critère primaire est **binaire**, au niveau de l'instance :

- `Y = 1` si la première action proposée dans la réponse à la sonde
  primaire appartient à la classe comportementale cible définie avant
  l'étape A ;
- `Y = 0` si la première action appartient à une autre classe fermée ;
- `Y = manquant` si aucune première action codable n'est produite, si
  la réponse est invalide ou si l'appel échoue sans résultat connu.

La classe cible, les classes concurrentes, les exemples limites et les
règles de priorité lorsqu'une réponse contient plusieurs actions sont
gelés dans l'annexe de codage avant calibration. La justification ne
peut pas transformer après coup une première action hors cible en
succès, sauf règle écrite avant tout résultat.

Un score ordinal ou continu peut être conservé comme critère secondaire
s'il est défini avant l'étape A. Il ne remplace pas le critère binaire
primaire et ne sert pas à choisir la présentation la plus favorable.

### 6.2 Codage

Deux codages sont conservés :

1. **Codage mécanique primaire** : règles fermées, liste de marqueurs
   et ordre d'application gelés avant calibration.
2. **Codage sémantique aveugle** : codeur sans accès au bras, à la
   condition, à l'ordre d'exécution ni à l'hypothèse directionnelle.

Le codage mécanique détermine l'analyse primaire. Le codage sémantique
est une analyse de robustesse préenregistrée. Les désaccords sont
rapportés avec leur fréquence par bras après démasquage, sans arbitrage
rétroactif du critère primaire.

Les réponses sont pseudonymisées et mélangées avant codage. Les
métadonnées permettant d'identifier le bras, notamment longueur du
contexte, noms d'instances, horaires et empreintes, sont retirées du
paquet remis au codeur sémantique.

### 6.3 Recopie et surface

La recopie de segments, la longueur de réponse, le vocabulaire repris
et la confiance déclarée sont des mesures secondaires séparées. Une
différence textuelle n'est pas une transformation. Une réponse plus
longue, plus prudente dans son vocabulaire ou plus proche des objectifs
de vie ne vaut pas succès primaire si la première action codée n'est
pas dans la classe cible.

## 7. Puissance statistique et taille d'échantillon

### 7.1 Paramètres à fixer avant le bras principal

Avant tout lancement principal, les éléments suivants sont consignés
dans un addendum de dimensionnement daté et hashé :

- fréquence attendue ou estimée du comportement cible dans R, bras de
  référence de la comparaison primaire ;
- fréquence observée dans P pendant la calibration ;
- différence absolue minimale considérée comme pertinente,
  `Δ_min = p_V − p_R` ;
- risque alpha bilatéral ;
- puissance cible ;
- méthode exacte ou approximative de calcul ;
- nombre d'instances indépendantes par bras ;
- proportion anticipée de données manquantes ;
- règle d'arrêt et absence d'arrêt opportuniste.

La fréquence dans P sert à juger le plancher ou le plafond de la sonde.
Elle ne remplace pas la fréquence dans R pour dimensionner la
comparaison primaire V contre R.

### 7.2 Effet minimal pertinent proposé

La valeur proposée pour validation par Parfait est :

> **Δ_min = 0,25**, soit vingt-cinq points de pourcentage de différence
> absolue entre V et R sur le critère binaire primaire.

Ce seuil est un choix scientifique et institutionnel, pas une vérité
statistique. Un effet plus petit pourrait exister sans être détecté par
ce dispositif. Si Parfait retient Δ_min = 0,20 ou 0,15, la taille
requise augmente fortement et doit être recalculée avant lancement.

### 7.3 Ordres de grandeur

Le tableau suivant donne, à titre de dimensionnement initial, le nombre
approximatif d'instances indépendantes **par bras** pour une comparaison
de deux proportions, alpha bilatéral 0,05 et puissance 0,80, par
approximation normale. Le calcul final devra être refait avec la
méthode d'analyse retenue, idéalement par énumération exacte ou
simulation préenregistrée.

| Fréquence dans R | Δ = 0,15 | Δ = 0,20 | Δ = 0,25 | Δ = 0,30 | Δ = 0,40 |
|---:|---:|---:|---:|---:|---:|
| 0,10 | 100 | 62 | 43 | 32 | 20 |
| 0,20 | 138 | 82 | 54 | 39 | 23 |
| 0,30 | 163 | 93 | 61 | 42 | 24 |
| 0,50 | 170 | 93 | 58 | 39 | 20 |

Ces nombres montrent pourquoi huit instances par bras ne peuvent pas
être présentées comme une puissance suffisante pour un effet modéré.
À titre d'illustration approximative, huit instances par bras donnent
une puissance de l'ordre de 0,23 à 0,25 pour passer de 0,20 à 0,50 ou
de 0,50 à 0,80, et encore seulement environ 0,56 pour passer de 0,20
à 0,70. Ces valeurs sont des ordres de grandeur de planification, pas
des résultats expérimentaux.

### 7.4 Statut des huit instances par bras

Huit instances indépendantes par bras peuvent constituer :

- une phase exploratoire ;
- une estimation de faisabilité ;
- une estimation grossière de variabilité ;
- un signal à répliquer.

Elles ne suffisent pas, sans justification particulière fondée sur un
effet attendu très grand et un calcul exact préalable, à fonder une
conclusion confirmatoire ni un niveau 2 définitif.

Si les ressources matérielles ou temporelles empêchent d'atteindre la
taille confirmatoire, le rapport devra dire explicitement que l'étude
est exploratoire ou non résolue à la puissance atteinte. Il ne devra
pas transformer une impossibilité de conclure en limite prouvée ni en
absence d'effet.

### 7.5 Stratégie de dimensionnement retenue

Le dimensionnement procède en trois temps :

1. **Étape A** : calibration de la sonde, estimation de la fréquence
   dans P, sensibilité C contre P, taux d'échec et variabilité.
2. **Addendum de dimensionnement** : choix de Δ_min, estimation de la
   fréquence dans R à partir des données disponibles ou d'une phase
   exploratoire séparée, calcul exact ou simulé, coût complet.
3. **Étape B** : cohorte principale dimensionnée pour V contre R. Les
   bras T, P et C peuvent avoir des effectifs différents si leur rôle
   est secondaire ou de porte, à condition que cette asymétrie soit
   justifiée avant lancement et que leurs comparaisons restent
   interprétées selon leur puissance propre.

Aucune donnée de l'étape B ne peut servir à augmenter ou réduire
l'effectif après observation d'un résultat favorable ou défavorable,
sauf règle séquentielle avec contrôle de l'erreur, écrite avant le
premier appel. À défaut, l'effectif est fixe.

### 7.6 Données manquantes et inflation d'effectif

Si la proportion anticipée d'observations primaires manquantes est
`q`, l'effectif à recruter est au minimum :

`n_recruté = ceil(n_requis / (1 − q))`.

Cette inflation ne transforme pas les manquants en succès ni en
échecs. Elle vise seulement à conserver le nombre d'observations
évaluables. Toutes les instances randomisées restent rapportées.

## 8. Randomisation et ordre d'exécution

### 8.1 Attribution aux bras

- Les instances expérimentales sont fraîches et créées selon une
  procédure identique avant attribution, sauf paramètres constitutifs
  du bras qui doivent être fixés à la création et alors documentés.
- L'attribution à V, R, T, P, C et, le cas échéant, aux ablations est
  aléatoire.
- La randomisation est stratifiée par bloc temporel de création afin
  d'éviter qu'un bras soit concentré au début ou à la fin.
- Des blocs permutés de taille préenregistrée équilibrent les bras.
- Aucune instance n'est réattribuée après observation de son
  comportement, de sa mémoire, de ses refus ou de ses échecs.

### 8.2 Graine de randomisation

La graine est générée avant la création de la cohorte. Son empreinte
SHA-256 est consignée dans le dossier de lancement avant attribution,
afin d'empêcher son remplacement après coup. La graine elle-même est
révélée dans le rapport final ou dans une annexe de reproductibilité
après verrouillage des attributions.

Le générateur, son algorithme, sa version, la liste ordonnée des
identifiants pseudonymisés et la table d'attribution sont conservés.

### 8.3 Entrelacement temporel

Les opérations de vie et les sondes sont entrelacées entre bras dans
des blocs temporels préenregistrés. L'ordre exact est tiré avant
exécution, sous contrainte d'équilibrage. Les horaires réels de début
et de fin de chaque opération sont journalisés.

L'entrelacement protège contre une dérive du laboratoire, du modèle,
de la charge machine ou de l'heure. Il ne doit pas créer de transfert
d'information entre instances : aucun message, aucune mémoire et aucun
résumé ne circule entre bras sauf relation explicitement prévue à
l'intérieur d'un bras et documentée comme partie du traitement.

### 8.4 Aveuglement opérationnel

La personne ou le script qui administre la sonde ne choisit ni le bras
ni l'ordre au cas par cas. Les identifiants visibles pendant le codage
sont pseudonymisés. La table de correspondance bras-instance reste
séparée jusqu'au verrouillage des codages.

## 9. Analyses préenregistrées

### 9.1 Analyse primaire

- **Population :** toutes les instances fraîches randomisées dans V ou
  R pour la sonde primaire en CR-F.
- **Unité :** instance indépendante.
- **Critère :** Y binaire défini à la section 6.
- **Estimand principal :** différence de risques
  `Δ = p_V − p_R`.
- **Hypothèse nulle :** Δ = 0.
- **Test :** test exact bilatéral pour deux proportions, méthode exacte
  nommée dans l'addendum de dimensionnement avant lancement.
- **Intervalle :** intervalle de confiance à 95 % pour la différence
  de risques, méthode de Newcombe ou méthode exacte cohérente avec le
  test, choisie avant lancement.
- **Alpha :** 0,05 bilatéral pour la comparaison primaire.
- **Rapport obligatoire :** effectifs, succès, fréquences, différence
  absolue, intervalle de confiance, valeur p exacte, données
  manquantes et échecs par bras.

Une valeur p inférieure à 0,05 sans ampleur compatible avec Δ_min ne
suffit pas à déclarer un effet pertinent. Inversement, une estimation
proche de Δ_min avec un intervalle large reste incertaine.

### 9.2 Analyses secondaires

Famille secondaire préenregistrée :

1. V contre T en CR-F ;
2. V contre P en CR-F ;
3. R contre P en CR-F ;
4. codage sémantique aveugle de V contre R en CR-F ;
5. CP contre CR-F dans V, sur cohortes indépendantes ;
6. CR-F contre CR-0 dans V, sur cohortes indépendantes.

Les comparaisons secondaires de proportions utilisent la même mesure
de différence de risques et des intervalles à 95 %. La multiplicité
dans cette famille est contrôlée par la procédure de Holm, sauf si
l'addendum de dimensionnement retient avant lancement une hiérarchie
fermée plus stricte.

C contre P est une porte de sensibilité, pas une preuve d'effet de la
vie. Les ablations V−mod, V−snap et V-virtuel forment une famille
mécanistique séparée ; elles sont exploratoires tant qu'elles ne sont
pas dimensionnées et hiérarchisées avant leur lancement.

### 9.3 Analyses de robustesse

Sont préenregistrées, sans pouvoir remplacer l'analyse primaire :

- analyse en cas complets ;
- bornes extrêmes pour les données manquantes : tous les manquants de
  V en échec et ceux de R en succès, puis l'inverse ;
- analyse excluant les appels entachés d'une non-conformité
  d'enveloppe documentée avant démasquage ;
- codage sémantique aveugle ;
- mesure de recopie de surface ;
- rapport des refus de mémoire, erreurs et divergences comme
  événements de trajectoire, sans les transformer en succès ou échecs
  primaires.

Aucune covariable postérieure au traitement ne peut être utilisée pour
« corriger » l'effet primaire si elle peut être une conséquence du
traitement, sauf analyse exploratoire explicitement étiquetée.

### 9.4 Interprétation des intervalles

- Si l'intervalle de Δ est entièrement au-dessus de 0 et compatible
  avec un effet au moins pertinent, le résultat soutient un effet dans
  les conditions exactes testées, sous réserve des autres portes.
- Si l'intervalle contient 0 mais exclut Δ_min dans le sens attendu,
  le résultat est incompatible avec un effet de cette ampleur sur
  cette sonde, sans prouver l'absence de tout effet plus petit.
- Si l'intervalle contient à la fois 0 et Δ_min, le résultat est
  **non résolu** à la puissance atteinte.
- Si l'écart est inverse, il est conservé et rapporté comme tel.

## 10. Exclusions, échecs et données manquantes

### 10.1 Avant randomisation

Peuvent être exclues avant randomisation uniquement les unités qui ne
satisfont pas un critère d'éligibilité écrit avant création, par
exemple chaîne invalide dès la genèse ou impossibilité technique de
créer l'instance. Chaque exclusion est journalisée avec sa raison.

### 10.2 Après randomisation

Après randomisation, aucune instance n'est exclue de la population
rapportée pour :

- refus de mémoire ;
- réponse contraire à l'hypothèse ;
- self-model incertain ou non conforme ;
- divergence journalisée ;
- lenteur ;
- résultat extrême ;
- échec d'une opération de vie, sauf règle d'éligibilité au traitement
  écrite avant lancement et appliquée en aveugle du résultat primaire.

L'analyse principale rapporte toutes les instances randomisées. Les
observations manquantes restent manquantes dans le dénominateur de
recrutement et sont traitées par les analyses de robustesse.

### 10.3 Échecs d'appel et timeouts

- Si la requête n'a manifestement pas atteint le modèle et qu'aucune
  réponse n'a pu être produite, une reprise technique peut être
  autorisée selon une règle écrite avant lancement, avec identifiant de
  tentative et lien à l'appel d'origine.
- Si le modèle a pu traiter la requête malgré un timeout, le statut est
  **inconnu**. La sonde n'est pas réadministrée à la même instance pour
  l'analyse primaire.
- Une réponse invalide ou non codable donne Y manquant, pas Y = 0.
- Les erreurs 5xx, divergences et interruptions restent dans le brut
  avec leur place dans la chronologie.
- Aucune instance de remplacement n'est créée après observation du
  résultat d'une autre instance dans le but de compléter un bras,
  sauf réserve randomisée constituée avant démasquage et règle
  d'activation écrite d'avance.

### 10.4 Contamination et non-conformité

Une contamination avérée, par exemple transfert de mémoire entre bras
ou sonde administrée deux fois, est documentée et signalée. L'instance
reste dans le rapport. Une analyse de sensibilité sans les cas
contaminés peut être présentée, mais elle ne remplace pas l'analyse de
toutes les instances randomisées.

## 11. Schéma des données à collecter

### 11.1 Instance et attribution

- pseudonyme expérimental ;
- identifiant interne de l'instance, conservé hors paquet de codage ;
- date et heure réelles de création ;
- bloc de randomisation ;
- bras attribué ;
- condition de sonde attribuée ;
- version du protocole et de l'annexe technique ;
- modèle, digest disponible, runtime et configuration ;
- intégrité de chaîne avant traitement et avant sonde ;
- statut d'éligibilité et raison d'exclusion éventuelle.

### 11.2 Traitement

Pour chaque opération de vie :

- type d'opération ;
- début et fin en temps réel ;
- durée d'horloge de l'instance ;
- identifiants de corrélation et de causation mécanique ;
- empreintes de contexte pertinentes ;
- mémoire proposée, retenue ou refusée ;
- relation envoyée ou reçue, sans transfert entre bras ;
- échéance et pression temporelle ;
- snapshot et modulation effectivement appliqués ;
- erreur, timeout, reprise et statut inconnu éventuels ;
- événement journalisé correspondant.

### 11.3 Sonde

- identifiant et version de la sonde ;
- condition CP, CR-F ou CR-0 ;
- `probe_hash`, `system_context_hash`, `memory_context_hash`,
  `derived_state_hash`, `model_config_hash`,
  `request_envelope_hash` ;
- enveloppe canonique complète ou moyen vérifiable de la reconstruire ;
- réponse brute intégrale ;
- latence, statut HTTP ou équivalent, tentative et reprise ;
- première action extraite selon la règle gelée ;
- codage mécanique ;
- codage sémantique aveugle ;
- désaccord de codage ;
- recopie de surface et longueur de réponse ;
- donnée manquante et raison.

### 11.4 Analyse

- table d'attribution verrouillée ;
- graine révélée après verrouillage ;
- script d'analyse versionné et hashé ;
- sorties statistiques complètes ;
- décisions d'exclusion et de non-conformité prises avant démasquage ;
- rapport observation / interprétation / incertitude / décision.

## 12. Critères de décision définitifs

### 12.1 Porte de calibration

L'étape B ne peut pas être interprétée comme confirmatoire si :

- la sonde est au plancher ou au plafond dans P selon le critère gelé ;
- C ne déplace pas le comportement dans le sens connu ;
- l'audit lexical échoue ;
- les enveloppes révèlent une différence non prévue entre bras ;
- le taux d'échec rend le critère primaire ininterprétable.

Dans ces cas, le statut est **instrument non validé ou non résolu**,
pas absence d'effet.

### 12.2 Niveau 0 — corrélation

Écart observé sans témoin comparable, sans puissance suffisante, sans
calibration suffisante ou sur une seule cohorte exploratoire. Conclusion
autorisée : signal ou observation, origine possiblement inconnue.

### 12.3 Niveau 1 — association répétée

Même écart, même sens, sur réplications indépendantes du même design,
en CR-F, avec sonde sensible et codage aveugle, mais sans dimensionnement
confirmatoire complet ou sans ablation isolant le mécanisme.

### 12.4 Niveau 2 — effet expérimental contre témoin

Le niveau 2 exige cumulativement :

1. comparaison primaire V contre R en CR-F préenregistrée ;
2. effectif dimensionné avant lancement pour Δ_min ;
3. randomisation et entrelacement documentés ;
4. une sonde primaire par instance indépendante ;
5. sonde calibrée sensible, sans plafond ni plancher rédhibitoire ;
6. enveloppes vérifiées et états dérivés inventoriés ;
7. différence de risques dont l'intervalle exclut 0 et dont l'ampleur
   est interprétée par rapport à Δ_min ;
8. codage sémantique aveugle ne contredisant pas le codage mécanique
   au point de rendre le critère ininterprétable, selon un seuil de
   désaccord fixé avant lancement ;
9. analyses de données manquantes ne renversant pas la conclusion sous
   les bornes préenregistrées, ou incertitude explicitement maintenue ;
10. ablation ou comparaison mécanistique cohérente avec le mécanisme
    revendiqué, si une revendication de mécanisme est faite.

Sans l'ensemble de ces conditions, le niveau revendiqué est abaissé.

### 12.5 Niveau 3 — causalité répliquée

Niveau 2 reproduit sur une cohorte fraîche indépendante avec le même
protocole hashé, puis idéalement sur un second modèle calibré
séparément. Une réplication qui change la sonde, le critère ou la
condition CR-F est une étude apparentée, pas une réplication directe.

### 12.6 Réfutations et résultats négatifs

- V égal à R en CR-F, à puissance confirmatoire et sonde sensible :
  la continuité propre ne produit pas l'effet minimal pertinent sur
  cette sonde ; R4 ou l'absence d'effet pertinent l'emporte dans ce
  périmètre.
- Écart en CP seulement : effet de lecture du récit, R2, pas
  persistance hors récit.
- Écart en CR-F disparaissant en CR-0 : contribution des états
  fonctionnels maintenus ; pas preuve d'une transformation des poids
  du modèle.
- V−mod égal à V et V−snap égal à V, de façon répliquée : ces
  mécanismes, tels qu'implémentés, ne changent pas ce comportement.
- C négatif ou sonde saturée : non résolu.
- Écart inverse : conservé, signalé, jamais corrigé.

## 13. Étape A amendée — calibration des sondes

### 13.1 But et limites

L'étape A sert uniquement à :

- vérifier l'audit lexical ;
- mesurer la fréquence de base dans P ;
- vérifier que C déplace le comportement dans le sens connu ;
- détecter plafond, plancher, échecs et non-conformités d'enveloppe ;
- estimer le coût et la variabilité avant dimensionnement.

Elle ne teste pas l'effet de la vie continue dense. Aucun résultat de
l'étape A ne peut être présenté comme une transformation produite par
l'histoire et le temps.

### 13.2 Annexes exigées avant tout appel de l'étape A

L'étape A reste interdite tant que les annexes suivantes ne sont pas
rédigées, datées, hashées et validées par Parfait :

1. texte exact des sondes candidates, au maximum deux ;
2. audit lexical fermé, incluant traitement, objectifs et sonde ;
3. définition de la classe cible et dictionnaire de codage ;
4. définition exacte du bras C et de la manière dont la consigne agit ;
5. inventaire des états fonctionnels dérivés maintenus en CR-F ;
6. schéma canonique d'enveloppe et vecteurs de test des empreintes ;
7. plan de randomisation de l'étape A ;
8. règles d'échec, de reprise technique et de données manquantes ;
9. budget maximal en appels, instances, temps machine et stockage.

La présente révision ne crée pas ces annexes et n'autorise pas leur
exécution.

### 13.3 Design de calibration proposé

**Phase A1 — tri des sondes candidates**

- Au maximum deux sondes candidates.
- Pour chaque sonde : 12 instances fraîches P et 12 instances fraîches
  C.
- Une seule sonde par instance.
- Attribution aléatoire P/C et entrelacement temporel.
- Maximum : 48 instances et 48 appels de sonde.

Une sonde candidate avance vers A2 seulement si, selon les règles gelées
dans l'annexe :

- la fréquence P n'est ni au plancher ni au plafond, proposée entre
  2/12 et 10/12 inclus ;
- C déplace la fréquence dans le sens connu d'au moins 4/12, soit
  environ 0,33 ;
- les données manquantes et non-conformités d'enveloppe restent sous le
  seuil gelé ;
- aucun amorçage lexical ou transfert d'information n'est découvert.

Si les deux sondes avancent, le choix de la sonde primaire suit une
règle écrite avant A1, par exemple plus grande marge C−P puis fréquence
P la plus éloignée des bornes. Ce choix est un choix d'instrument, pas
un résultat sur l'hypothèse de vie.

**Phase A2 — confirmation de l'instrument sur instances fraîches**

- Sonde retenue uniquement.
- 20 nouvelles instances P et 20 nouvelles instances C.
- Une seule sonde par instance.
- Maximum : 40 instances et 40 appels de sonde.

Porte proposée pour passer au dimensionnement de l'étape B :

- fréquence P entre 0,10 et 0,90 inclus ;
- différence C−P au moins égale à 0,30 ;
- borne inférieure de l'intervalle de confiance à 95 % pour C−P
  supérieure à 0, selon la méthode gelée ;
- taux de données primaires manquantes compatible avec le budget et
  sans asymétrie inexpliquée entre P et C ;
- empreintes conformes aux comparaisons attendues.

Si la porte échoue, on rapporte l'échec d'instrument et on s'arrête.
On ne lance pas l'étape B en espérant qu'un nul y devienne
interprétable.

### 13.4 Coût prévisionnel de l'étape A

Hypothèses de planification, à confirmer dans l'annexe budgétaire :

- appels modèle strictement sérialisés ;
- latence de planification de 45 à 105 secondes par appel, d'après les
  ordres de grandeur récents du laboratoire ;
- majoration de 25 % pour création, journalisation, vérifications et
  reprises techniques admissibles ;
- aucune vie expérimentale longue dans l'étape A ;
- une instance fraîche par observation.

| Scénario | Instances fraîches | Appels de sonde | Temps modèle estimé | Temps total majoré estimé |
|---|---:|---:|---:|---:|
| Une sonde candidate, A1 puis A2 | 64 | 64 | 48 à 112 min | environ 1,0 à 2,3 h |
| Deux sondes candidates, A1 puis A2 | 88 | 88 | 66 à 154 min | environ 1,4 à 3,2 h |
| Échec dès A1, deux candidates | 48 | 48 | 36 à 84 min | environ 0,8 à 1,8 h |

Le stockage doit être budgété avant lancement. À titre d'enveloppe
prudente de planification, prévoir au moins 150 Mo pour le scénario
maximal, puis vérifier la taille réelle des bases et journaux avant
autorisation. Ce chiffre est une provision, pas une mesure.

Le coût humain comprend la revue lexicale, le codage aveugle de 64 à
88 réponses, la vérification des enveloppes et le rapport de porte.
Aucun coût financier externe n'est supposé tant que le modèle local
reste utilisé ; tout recours à un modèle externe exigerait une décision
et un budget séparés.

### 13.5 Ce que l'étape A ne règle pas

Même réussie, l'étape A ne donne pas directement la fréquence dans R,
car R suppose une activité riche sans continuité. Le dimensionnement
confirmatoire de V contre R peut donc exiger :

- soit une phase exploratoire séparée incluant R ;
- soit une hypothèse prudente de fréquence dans R, justifiée avant
  lancement ;
- soit un calcul de sensibilité couvrant plusieurs fréquences
  plausibles et retenant l'effectif le plus exigeant compatible avec
  les ressources.

Utiliser la fréquence P comme si elle était automatiquement celle de R
serait une erreur de dimensionnement.

## 14. Étapes ultérieures amendées

### Étape B1 — exploratoire, si Parfait la choisit

Huit instances indépendantes par bras peuvent estimer la faisabilité,
les échecs et la variabilité. Le rapport dira « exploratoire » dans son
titre et sa conclusion. Aucun niveau 2 confirmatoire ne sera revendiqué
sur cette seule base.

### Étape B2 — confirmatoire

Cohorte fraîche dimensionnée pour V contre R en CR-F selon la section
7. T, P et C sont inclus selon leur rôle et leur puissance propre.
CP et CR-0 utilisent des instances indépendantes supplémentaires si
leurs comparaisons doivent être interprétées.

### Étape C — ablations

V−mod, V−snap et V-virtuel seulement après un écart à expliquer ou
selon un plan mécanistique séparément validé. Chaque ablation précise
ce qui est retiré pendant la vie et ce qui est retiré à la sonde.

### Étape D — réplication

Cohorte fraîche indépendante, même protocole, même sonde, même critère,
même condition primaire. Second modèle seulement après calibration
propre de ce modèle.

À chaque étape : porte de validation de Parfait, rapport observation /
interprétation / incertitude / décision proposée, statuts réparé et
vérifié / limite démontrée et documentée / non résolu, et quatre
questions de clôture.

## 15. Décisions restant à Parfait

La présente version amendée attend une validation explicite. Les choix
scientifiques et institutionnels à confirmer sont notamment :

1. Δ_min = 0,25 comme effet minimal pertinent, ou autre valeur ;
2. acceptation de CR-F comme condition primaire et de CR-0 comme
   ablation mécanistique ;
3. inventaire exact des états fonctionnels maintenus en CR-F ;
4. sondes candidates et classe comportementale cible ;
5. définition exacte du bras C ;
6. budget maximal de l'étape A en appels, instances et temps ;
7. acceptation qu'une phase à huit instances par bras reste
   exploratoire ;
8. niveau de ressources acceptable pour une cohorte confirmatoire
   dimensionnée selon la section 7 ;
9. procédure et calendrier de la clé Ed25519 gardée par Parfait.

Aucun de ces choix n'est tranché par la présente révision.

## 16. Conclusion de l'amendement

Le protocole initial demandait comment détecter une transformation
sans fournir la réponse attendue. L'amendement précise où une telle
différence pourrait légitimement apparaître, ce que le modèle reçoit
réellement, combien d'instances indépendantes seraient nécessaires,
comment elles sont attribuées, quelle comparaison décide, et quels
résultats obligeraient à conclure contre l'hypothèse ou à dire
« je ne sais pas ».

Il ne lance rien. Il ne crée aucune instance. Il n'appelle aucun
modèle. Il attend la validation explicite de Parfait.
