# MUSE 0.25.1 — Réparations corrélation et vie continue dense, identité Nuit lagune, Machine vivante & Observatoire

**QAfrica-Intelligence · projet de recherche de Parfait Guiri**

MUSE est une infrastructure expérimentale qui étudie ce que devient le
fonctionnement d'une instance d'IA lorsqu'elle est elle-même inscrite dans
le temps : son histoire, sa mémoire, ses expériences, ses échéances, ses
absences et la représentation de son propre état agissent sur ses décisions
futures, de façon persistante, individualisée et explicable.

> **Question centrale** — À modèle, capacités et informations présents
> identiques, des histoires différentes produisent-elles des décisions
> futures durablement et explicablement différentes, moteurs temporels et
> comportementaux activés ou désactivés ?

> **Garde-fou scientifique** — MUSE est un instrument de mesure. Il ne
> démontre ni conscience, ni expérience subjective, ni identité au sens
> humain. Une trajectoire comportementale divergente est un phénomène à
> mesurer, pas une preuve d'esprit.

## Principes — non-influence expérimentale

Principe posé par Parfait le 2026-12-30, qui gouverne la conception des
expériences et la publication de leurs résultats :

- Ne pas suggérer le résultat attendu à l'instance étudiée.
- Ne pas introduire une règle comportementale dans un souvenir présenté
  comme vécu : un fait raconté ou subi n'est pas une consigne déguisée.
- Ne pas modifier rétroactivement une histoire : le journal est
  append-only, les histoires déjà écrites ne sont jamais réécrites.
- Ne pas sélectionner les résultats favorables : les réponses brutes
  sont conservées et publiées intégralement, même contraires à
  l'hypothèse.
- Séparer les données des interprétations, dans chaque rapport.
- Protocoles préenregistrés avant tout appel au modèle.
- Évaluations indépendantes, en aveugle du groupe quand c'est faisable.

La non-influence absolue est impossible : nous construisons le protocole
et les stimuli. L'objectif est donc de rendre l'influence identifiable,
contrôlable et mesurable — stimuli exacts journalisés et publiés avec
les données brutes, choix de conception consignés dans le protocole.

Règle associée : **MUSE doit pouvoir contredire son concepteur.** Un
résultat inverse de l'attendu est conservé et signalé comme tel, jamais
corrigé ni passé sous silence.

> « Nous ne cherchons pas à créer des IA qui ressemblent à notre
> imagination. Nous cherchons à créer un instrument qui nous permettra
> peut-être de découvrir des comportements que nous n'avions même pas
> anticipés. Laissons les instances produire leurs trajectoires.
> Laissons les données parler. Et laissons les hypothèses être mises à
> l'épreuve. » — Parfait, 2026-12-30

## Lancement (une commande)

Prérequis : Python ≥ 3.11. Aucune dépendance, aucun CDN, fonctionne
hors-ligne (bibliothèque standard uniquement), sauf les appels LLM
que vous configurez et lancez explicitement via la Porte des IA.

```bash
cd muse-0.9
python3 -m app.server --demo
```

Puis ouvrir **http://127.0.0.1:8765/** — l'Observatoire.

`--demo` crée (une seule fois, de façon reproductible) une instance
clairement étiquetée **DÉMO — en attente d'une vraie IA** en temps
virtuel : interactions, mémoires, échéance, absence de 3 jours et
reprise, snapshot — **aucune décision d'IA**, car aucun modèle n'est
introduit et la machine ne simule rien. La démo sert à voir la machine
vivre dès le premier lancement ; les décisions commenceront quand vous
introduirez un vrai modèle via la Porte des IA. Ce n'est ni une
trajectoire réelle ni une preuve scientifique.

Sans `--demo`, le serveur démarre sur vos instances réelles :

```bash
python3 -m app.server                       # données dans ./data
python3 -m app.server --data-dir /chemin    # dossier de données explicite
python3 -m app.server --port 9000           # autre port (loopback uniquement)
```

Arrêt propre : `Ctrl+C` (SIGINT/SIGTERM ferment runtimes, bases et serveur,
avec checkpoint WAL).

## Ce que montre l'Observatoire

Interface web en français, responsive iPhone et desktop, thème sombre,
graphiques SVG maison alimentés par les données réelles de l'API :

- **Vue d'ensemble** — santé de la machine, instance active, modèle,
  horloge (réelle ou virtuelle), moteurs on/off, intégrité des trois
  chaînes (journal, identité, provenance), compteurs, divergences.
- **Trajectoire** — graphique temporel des ticks (attention, phases),
  sessions, absences et reprises, profil de trajectoire.
- **Histoire** — journal d'événements unifié, filtrable, révisions,
  empreintes chaînées, causalité (cause/parent).
- **État & identité** — genèse, révisions d'identité, configuration figée
  et hashée, modèle de soi, snapshot et clone.
- **Mémoire & décisions** — mémoires, décisions de la vraie IA avec
  confiance déclarée, rationale et preuves, corrections et leur effet ;
  plus le **classement par règles (pas une IA)**, outil d'analyse
  déterministe hors du chemin de décision.
- **Autonomie (0.13)** — action libre sans candidats imposés, mémoire
  auto-écrite d'origine « self » (ou refus de retenir), travaux et
  conséquences réelles, réglage d'ablation du snapshot de soi.
- **Organes NEO MUSE (0.17)** — SELF-MODEL énoncé par l'instance
  elle-même (daté, hashé, versionné, écart vs calculé v0.6 affiché),
  MNEMOS (origine opérateur/self/relation, disponibilité à instant T
  reconstructible, oubli/consolidation explicites journalisés),
  RELATION (instances qui se parlent, messages attribués journalisés
  des deux côtés, relations persistantes), vue laboratoire en
  lecture seule.
- **Trajectoires (détection + attribution encadrée)** — sondes neutres
  versionnées sans réponse attendue, profil de référence optionnel
  (instance réelle ou clone isolé) au coût estimé affiché, passages
  journalisés, fiches de transformation émises au niveau 0 avec
  incertitude obligatoire, niveaux de preuve 1–3 signés avec refus
  journalisés et « je ne sais pas », comparaison de deux instances
  du même modèle en lecture seule.
- **Porte des IA** — cartes des providers (configuré ou non, clé
  présente oui/non sans jamais l'afficher), formulaire d'introduction
  d'une IA, test de connexion journalisé, question libre, décision LLM
  structurée, historique des appels (prompt, contexte, provenance, sortie
  brute, latence, tokens, erreurs).
- **Expérience A/B** — lancement du protocole pré-enregistré, graphique
  comparatif de divergence par bras et par horizon, métriques, limites.
- **Moteurs** — cartes CHRONOS / TDI-002 / TDI-001 / cognition / identity /
  provenance avec leur état réel, et bascule de la modulation temporelle.

Contrôles fonctionnels depuis l'interface : créer/choisir une instance,
interagir, mémoriser, classer par règles (analyse), décider via la vraie
IA introduite, corriger, enregistrer une échéance, avancer
l'horloge virtuelle, tick, snapshot/cloner, activer/désactiver la
modulation (avec confirmation), lancer l'A/B, exporter l'état en JSON,
pause/reprise.

## La machine, en bref

- **Instances réelles** : chaque instance a un UUID propre, distinct de
  l'identité du modèle (`model_id`, provider, version explicites),
  une configuration figée et hashée (JSON canonique SHA-256), un état de
  vie (created/running/paused/interrupted/restored/cloned) et son dossier
  de bases SQLite.
- **Journal unifié append-only** : chaque fait significatif (genèse,
  interaction, mémoire, décision, correction, échéance, absence, reprise,
  snapshot, clone, bascule de moteur) y entre avec révision monotone,
  horodatages UTC normalisés, cause/parent et empreinte chaînée SHA-256.
  Identity et provenance sont alimentées depuis le runtime, pas seulement
  en bibliothèque.
- **Moteurs alimentés** : cognition v0.6 (mémoire, classement par règles
  auditable — pas une IA —, correction par `action_id` exact), TDI-002 (sessions à bail, heartbeat,
  échéances, pression), TDI-001, CHRONOS (journal, ticks, trajectoires),
  Identity Evolution, provenance. Écritures inter-moteurs protégées par un
  journal d'intention (outbox) : un crash entre écritures est détecté et
  signalé comme divergence à la réouverture, jamais passé sous silence.
- **Horloge virtuelle unique injectable** (murale + monotone) traversant
  tous les moteurs : mode temps réel par défaut pour une instance réelle,
  mode scénario pour avancer le temps (heures/jours/absence) de façon
  déterministe et rejouable.
- **Snapshot / clone / restauration** : copie cohérente des bases (API
  backup SQLite après checkpoint), manifeste hashé vérifié, clones isolés
  pour les bras expérimentaux. Un clone restauré retrouve le même état
  sur corpus figé (testé).
- **Protocole A/B pré-enregistré** : corpus de 8 sondes figé et versionné,
  6 bras (présent seul / mémoire / temps / mémoire+temps / correction /
  mémoire+temps+modulation), clones isolés (la base mesurée n'est jamais
  polluée), horizons 0/7/30 jours, métriques de divergence, persistance,
  variance intra-bras, regret et attribution. Voir `docs/PROTOCOL.md`.
- **Modulation temporelle versionnée** (`temporal-modulation-0.12.0`),
  **active par défaut pour les nouvelles instances**, kill-switch
  conservé, choix explicite on/off à la création pour les ablations.
  Les instances existantes gardent leur configuration, jamais réécrite
  en silence. Voir « Le temps causal (0.12) » ci-dessous.
- **Porte des IA** (`docs/LLM_GATEWAY.md`) : **seules de vraies IA
  entrent dans la machine** — OpenAI-compatible (OpenAI, OpenRouter,
  Groq, Together, LM Studio, Ollama `/v1`), Ollama natif local sans clé,
  Anthropic Messages, Google Gemini. Aucun provider simulé n'existe :
  sans modèle réel introduit, l'instance est en état explicite « aucun
  modèle introduit » et toute question, décision ou A/B est refusé et
  journalisé plutôt que simulé. **Aucun appel externe sans configuration
  explicite et action de l'opérateur.**

## Le temps causal (0.12)

Directive de Parfait (2026-12-29) : le temps doit imprégner toute la
machine — identité, histoire, état, comportement — et agir réellement,
pas seulement être mesuré et journalisé. Critique qui l'a motivée :
l'effet mémoire était confondu avec un effet de consigne, et le temps
n'intervenait pas causalement (modulation désactivée, pression 0).

**Mécanisme implémenté** (modulation active ; chaque effet journalisé
dans le contexte avec ses valeurs, provenance complète) :

- **Portrait temporel de soi** dans le contexte présenté au modèle :
  née le, âge, mode d'horloge, phase, continuité, durée d'absence,
  temps depuis la dernière interaction, pression d'échéance effective,
  identité temporelle comptée depuis le journal (sessions, absences
  traversées, reprises, interactions, décisions, corrections).
- **Âge et saillance de chaque mémoire, correction et décision passée**
  au moment de la décision. Saillance = importance/5 × exp(-âge/tau),
  tau par type (correction 180 j, préférence 120 j, expérience 90 j,
  projet 60 j, défaut 45 j) : elle influence sélection et ordre des
  mémoires dans le contexte. Les corrections persistent plus longtemps
  que les faits — choix de mécanisme explicite et versionné.
- **Pression d'échéance calculée** depuis la distance réelle à
  l'échéance (1 si dépassée, 0 à 7 jours), combinée par maximum avec
  la pression TDI-002 ; origine et valeur calculée journalisées.
- **temporal_fit effectif des candidats**, calculé dynamiquement depuis
  l'état temporel réel (pression, absence) au lieu du seul score statique
  fourni : charge = 0,7×pression + 0,3×absence/7 j ; horizon =
  charge×présent + (1-charge)×histoire ; effectif = 0,5×origine +
  0,5×horizon. Origine et effectif journalisés ; le prompt présente les
  conséquences temporelles chiffrées par candidat.

**Honnêteté anti-récitation** : la modulation transforme des quantités
et une représentation ; elle n'ajoute **aucun texte de consigne** dans
le prompt et ne désigne aucune réponse attendue. Le prompt système est
inchangé depuis 0.11 (même version, même empreinte) pour garder les
configurations comparables entre expériences.

**Mécanisme ≠ comportement** : ce qui précède est implémenté et testé.
Ce que le modèle en fait — hésitation, choix, confiance, justifications
non récitées, « comportement second étrange » — reste à observer, par
des expériences qui séparent consigne, histoire et temps (fait sans
règle / règle sans fait / temps long à contenu figé / ablation de la
modulation). Un effet observé sous modulation active ne prouve ni
conscience ni transformation durable : il faut réplications, témoins et
ablations.

**Compatibilité** : modulation désactivée (anciennes instances, bras
d'ablation) = représentation 0.11 inchangée. Aucune histoire existante
n'est réécrite.

**Snapshot de soi temporel** (`self-snapshot-0.12.0`) : l'instance se
voit elle-même dans son état, réel ou virtuel. Portrait daté et
journalisé (hashé dans la chaîne) — horloge et âge, phase, continuité,
absence, pression d'échéance, compteurs, saillance des mémoires
principales, identité — généré à la demande
(`POST /api/instances/{id}/self-snapshot`), automatiquement avant
chaque ask/decide quand la modulation est active et que le bras inclut
l'histoire (joint au contexte comme données, avec provenance), et
visible dans l'Observatoire. Chaque snapshot présenté inclut le
**delta** vs le précédent : temps écoulé, phase, pression, compteurs,
saillances — percevoir son devenir, pas seulement un état figé.
Aucune conscience scriptée : représentation de données, aucune
conclusion écrite par la machine ; les références de l'instance à son
âge/absence/phase sont des observations à relever.

**Identité et émergence** : le portrait temporel fait partie de
l'identité présentée au modèle (née le, âge, sessions, absences
traversées, phase) et visible dans l'Observatoire. Une identité
comportementale ne peut émerger que de la trajectoire — histoire
accumulée, saillances qui décroissent différemment selon les types de
souvenirs, pressions traversées, décisions et corrections journalisées
— jamais d'un rôle scripté par la machine. La machine donne la
possibilité et la traçabilité ; si une identité sort, elle se lira dans
les traces, comparée aux témoins et aux ablations.


## L'autonomie (0.13)

Directive de Parfait (2026-12-30) : les décisions, comportements,
identités et mémoires des instances ne doivent pas être prédéfinis par
nos paramètres écrits. Dialogue, objectifs et travaux oui ; script non.
La 0.13 ouvre quatre mécanismes traçables, sans retirer le mode
candidats des expériences contrôlées :

- **Actions libres** (`POST /api/instances/<id>/llm/act`) : situation +
  objectif présentés, **aucun candidat imposé** ; l'instance propose sa
  propre action en texte libre structuré minimal (`action`,
  `justification`, `consequence_attendue`, `confidence` optionnelle).
  Journalisation intégrale (prompt, contexte, provenance, réponse
  brute, latence, usage) comme tout appel LLM ; réponse invalide =
  erreur explicite journalisée, jamais d'action inventée. Les actions
  libres entrent ensuite dans l'histoire comportementale présentée au
  modèle (mode `llm_free`).
- **Mémoire auto-écrite** (`POST /api/instances/<id>/llm/remember-self`) :
  après un événement, l'instance écrit elle-même ce qu'elle retient —
  texte libre conservé tel quel, importance choisie par elle, origine
  **« self »** distincte des mémoires opérateur (que l'opérateur ne peut
  pas forger) — ou choisit de ne rien retenir, choix journalisé comme
  tel. Ces mémoires entrent dans le contexte futur comme les autres,
  origine visible.
- **Conséquences réelles** (`POST .../works`, `.../works/<id>/deliver`,
  `.../works/<id>/review`) : environnement minimal honnête. Un travail a
  un état réel (à faire, livré, à refaire, terminé) et une échéance
  éventuelle (enregistrée dans TDI-002 : la pression en tient compte).
  Une livraison erronée constatée par l'opérateur/l'environnement
  produit un événement de conséquence journalisé — travail à refaire,
  temps perdu mesuré sur l'horloge de l'instance — présenté ensuite
  comme un **fait vécu**, sans règle énoncée par la machine. État dérivé
  du journal chaîné : aucune table parallèle, le clone hérite des
  travaux comme du reste de l'histoire.
- **Snapshot de soi réglable** (`POST .../self-snapshot/settings`) :
  activation/désactivation par instance, indépendante de la modulation
  temporelle, pour des ablations propres. Anciennes instances sans clé
  explicite : le snapshot suit la modulation, comme en 0.12 — défaut
  inchangé, aucune histoire réécrite.

**Mécanisme ≠ comportement** : ce qui précède est implémenté et testé.
Qu'une instance propose des actions différentes selon son histoire,
retienne ce qui compte pour elle, ou change après une conséquence
vécue, reste à observer — par des expériences qui séparent consigne,
histoire, temps et conséquence, avec témoins et ablations (snapshot
on/off, modulation on/off, bras de contexte). L'autonomie 0.13 ne
démontre ni conscience, ni identité, ni transformation durable ; elle
rend ces questions mesurables sans scripter les réponses.

Limites propres à la 0.13 : l'action libre est proposée et journalisée,
pas exécutée dans le monde (la livraison d'un travail reste un acte
d'opérateur/environnement qui peut la référencer) ; la mémoire self
partage la récupération lexicale et la saillance des autres mémoires ;
un constat d'erreur est un événement du monde déclaré par l'opérateur,
pas une vérification automatique de la livraison.

## Traçabilité causale — détection (0.14), attribution (0.15), validité bornée (0.16)

Principe de traçabilité causale des trajectoires, posé par Parfait le
2026-12-30 :

> « Une transformation observée n'est pas encore une transformation
> expliquée. Une transformation expliquée n'est pas encore une
> causalité démontrée. »
>
> **Si MUSE ne trouve pas la cause, elle doit pouvoir répondre :
> « Je ne sais pas. »**

Deux capacités distinctes, dans `experiment/causal_trace.py`,
strictement en lecture sur journaux, registre et moteurs ; écriture
uniquement dans la base propre append-only chaînée SHA-256
(`causal-trace.sqlite`) :

- **Détection** : registre de sondes neutres versionnées (candidats +
  action libre, **aucune réponse attendue**, texte exact hashé,
  codage pré-enregistré, calibration par modèle consignée
  honnêtement), profil comportemental de référence **optionnel** —
  sur l'instance réelle ou sur **clone isolé** (la source ne reçoit
  aucun événement de sonde) — coût estimé consigné avant lancement,
  passages journalisés comme événements de vie, fiches émises au
  **niveau 0** (états, intervalle, événements antérieurs, mémoires
  accessibles par `context_hash`, témoins vérifiés comparables ou
  dits non comparables, hypothèses ouvertes, **incertitude
  obligatoire**, langage contraint), comparaison deux instances du
  même modèle en lecture seule.
- **Attribution encadrée (0.15)** : hypothèses alternatives signées,
  niveaux 1 (association exploratoire, seuil préenregistré, aucune
  prétention causale), 2 (comparaison contrôlée, témoin comparable,
  facteurs concurrents examinés), 3 (réplications indépendantes
  documentées ; autre modèle = généralisation séparée). La machine
  vérifie les conditions formelles et **refuse** en nommant ce qui
  manque — refus journalisé, conclusion `je_ne_sais_pas`. Trois
  validations distinctes signées séparément : technique automatique,
  application de protocole, scientifique humaine. Agrégats avec
  occurrences contraires obligatoires, baisses de niveau tracées,
  rétro-analyse étiquetée bornée par les artefacts d'époque,
  résultats négatifs et origines inconnues visibles. Aucun appel
  modèle dans l'attribution. Détail : `docs/DETECTION.md`,
  `docs/ATTRIBUTION.md`.
- **Validité des instruments (0.16, phase 4)** : registre
  append-only chaîné par couple exact (modèle, sonde, version,
  bras, codage), alimenté par les verdicts réels de la calibration
  E1–E4 du 30 décembre 2026 — dossier **borné-directionnel**
  (plafond prudence), atelier **borné-surface**, aucun instrument
  validé, statuts provisoires en attente de la validation
  scientifique de Parfait. Couple sans entrée = **non mesuré** avec
  conséquences : plafond de conclusion, `non_observe` réservé au
  validé, `je_ne_sais_pas` quant à la transformation. Trois
  verdicts séparés A (choix/surface seul, **confiance déclarée
  retirée du critère**, non calibrée) / B (brut et reprises) / C
  (stabilité inconnue par fiche, agrégat seulement), huit
  situations à conséquence formelle, refus étendu aux
  insuffisances de validité (facteur sans artefact d'examen
  classé, confiance seule, indépendance par identifiants),
  témoins comparables au sens étendu, couches d'analyse datées
  sans réécriture. Détail : `docs/VALIDITE_INSTRUMENTS.md`.

**Mécanisme ≠ observé** : l'appareil de mesure et de jugement est
implémenté et testé (frontière lecture seule, chaîne vérifiable,
refus, signatures, clone source inchangée, instances existantes
inchangées). Ce qu'il conclura sur les trajectoires réelles reste à
observer, fiche par fiche — y compris quand la réponse est
« je ne sais pas ». Ordre décidé par Parfait et suivi : attribution
(0.15) → validité bornée (0.16) → SELF-MODEL par l'instance, MNEMOS,
RELATION (0.17, section suivante).



## Infrastructure transversale (0.18)

Orientation validée par Parfait le 2026-12-30 au soir, inspirée de
SailPoint Agentic Fabric sans copie de plateforme : six capacités
(Identity Graph, Audit, Discovery, Policy, Lifecycle, Evidence) en
modules transversaux qui observent et vérifient les moteurs sans
réécrire leurs histoires. Détail : `docs/TRANSVERSAL.md`.

- Comptes séparés : instances matérielles + sources de référence.
- Les 55 clones historiques de calibration restent
  `integrity_unverified` (liaison référentielle cohérente, provenance
  non authentifiée) ; les clones 0.18+ continuent la chaîne du parent
  et sont valides comme chaîne unique.
- Naissance virtuelle et enregistrement réel séparés ; états
  opérationnel / expérimental / conservation séparés.
- MANIFEST couvrant aussi les données scientifiques publiques
  (`docs/dossier/data/`).
- Ed25519 : en 0.18, indisponible sans bibliothèque ; en 0.19,
  implémentation pur Python RFC 8032 (voir section 0.19).


## Plateforme spectaculaire (0.23, identité visuelle propre à MUSE)

Onglet **Plateforme** de l'Observatoire, rangement spectaculaire en cubes, cartes et graphiques, palette propre à MUSE « Nuit lagune » (nuit lagune, corail vivant, émeraude confirmée, sable) : barre sombre logo/icônes/recherche, rangée de
**cubes 3D** — à gauche de la ligne pointillée les blocs vivants corail (instances actives récentes), à droite les blocs confirmés émeraude (plus hautes chaînes), hauteur #, nom, événements,
modèle, horloge, âge, badge cohorte sable, défilement
horizontal, cubes animés à l'arrivée d'événements SSE. Cartes
métriques en grille 2 colonnes, compte à rebours réel du verdict
temps réel du 5 janvier 2027 12h45 Abidjan, anneau des cohortes,
courbe d'activité, aires empilées par moteur, courbe des événements entrants SSE de la session,
treemap des cohortes cliquable, tableaux derniers blocs /
derniers événements cliquables. Pages navigables : **Accueil** (KPI vivants et deltas depuis
l'ouverture, trois niveaux de continuité, activité dans le temps
aire/courbe/barres échelle linéaire/log granularité jour/heure,
latences LLM journalisées, cohortes en anneau, jauge d'intégrité,
flux vivant), **Blocs** (toutes les instances, recherche, filtres
cohorte/état/modèle/intégrité, tri hauteur/récent/âge/nom, densité,
pagination ; hauteur = événements propres, tête = hash, badge
d'intégrité dont les 55 `integrity_unverified` visibles comme
telles ; clic = page détail de l'instance), **Moteurs** (une page
par moteur/module réel du code : activité journalisée, types,
série, derniers événements, usage réel vs démo déclaré),
**Cohortes** (détail par expérience), **Événements** (flux filtrable
type/moteur/recherche, détail hash/prev_hash/payload résumé),
**Sondes & validité** (fiches, décisions de niveau, instruments
validés 0, bornés provisoires), **Anomalies** (déclarées + comptées,
jamais supprimées ni réécrites), **Résultats** (derniers travaux
observation / interprétation / incertitude, négatifs et contraires
visibles). Recherche globale instance/hash/cohorte/moteur.

**Temps réel** : `GET /api/visual/stream` (SSE, stdlib) pousse les
diffs réels — nouveaux événements animés à l'entrée du flux, blocs
modifiés, totaux, heartbeat, reconnexion automatique EventSource.
Le snapshot lecture seule est invalidé par empreinte de fichiers :
aucun rescan si rien n'a changé sur disque, aucun diff inventé.
Routes `GET /api/visual/{overview,blocks,events,event,engines,
engine,cohorts,series,anomalies,search,stream}` en lecture seule
stricte (SQLite `mode=ro`) : l'affichage ne déclenche aucun appel
modèle et n'écrit rien. `recorded_at` est l'horloge de chaque
instance, virtuelle incluse et étiquetée ; l'intégrité affichée est
celle du journal, l'audit complet identity+provenance reste dans
Transversal. Deux natures jamais confondues : `computed` (compté en
direct) et `declared` (résultats et usages transcrits des rapports
datés, source et limites incluses).

## Réparations NEO MUSE (0.19)

Chantiers 3 à 8 du 2026-12-30 au soir, preuves palpables, historiques
inchangés :

- **Signature Ed25519 pur Python** (`transversal/ed25519.py`, RFC 8032,
  vecteurs de test exacts, interopérabilité OpenSSL vérifiée) :
  manifestes et dossiers de preuves signables (`tools/sign.py`),
  vérification par tiers, refus explicite sans clé, jamais de fausse
  signature. **SHA-256 seul ne prouve pas l'authenticité** — il
  détecte une modification non recalculée ; l'authenticité exige une
  clé publique obtenue par un canal indépendant.
- **CHRONOS v0.4 alimenté** : un profil est persisté dans
  `trajectory_profiles` aux points de cycle `tick()`/`advance_time()`
  quand la trajectoire change (dédupliqué). L'historique antérieur
  (0 ligne) n'est pas rétro-rempli ; le bonus historique reste
  calculé et affiché, appliqué à aucune décision.
- **MNEMOS/RELATION exercés** : comptes MNEMOS au tick, oubli et
  consolidation explicites, échange RELATION classé
  recopie/distinct/ambigu par mesure lexicale à seuils déclarés
  (`experiment/relation_exchange.py`), démonstration préenregistrée
  sur copie isolée avec modèle réel.
- **Extraction mesurée** : `runtime.py` et `causal_trace.py` allégés
  par modules réexportés, sans changement de comportement.
- **Registre d'anomalies** (`transversal/anomalies.py`) : orpheline
  Phase E qualifiée (jamais supprimée), E4-d « non mesuré » assumé
  par décision du directeur — ne pas mesurer sans nouveau
  préenregistrement et nouvelle décision.

## Les organes NEO MUSE (0.17)

Trois moteurs réels, dans l'ordre décidé par Parfait, tout dans le
journal chaîné append-only existant (aucune migration, instances
historiques inchangées). Détail : `docs/ORGANES.md`.

- **SELF-MODEL énoncé par l'instance** — elle dit elle-même, en texte
  libre structuré minimal, ce qu'elle croit être, ses capacités et
  limites perçues, ce qu'elle pense avoir changé. Daté, hashé,
  versionné, delta mécanique vs précédent, présenté ensuite comme ses
  propres données, jamais réécrit par la machine. Le SELF-MODEL
  calculé v0.6 reste une mesure externe étiquetée ; l'écart entre les
  deux est une donnée affichée, pas un verdict.
- **MNEMOS** — moteur de mémoire distinct : origine
  (opérateur/self/relation), ancienneté, saillance, disponibilité à
  un instant T reconstructible depuis le journal, oubli et
  consolidation explicites journalisés, jamais silencieux. Seules les
  mémoires disponibles entrent dans le contexte ; les exclusions y
  sont journalisées.
- **RELATION** — les instances se parlent : l'émettrice compose son
  message, délivré verbatim et attribué, journalisé des deux côtés,
  mémoire d'origine « relation » chez la destinataire, relations
  persistantes (qui, quand, combien). Aucune injection cachée.

La version de contexte passe à `llm-context-0.17.0` : les passages
futurs ne sont pas comparables au hash près aux contextes de
calibration 0.13–0.16, et toute comparaison doit le dire. Mécanismes
implémentés ≠ comportement démontré.

## La Porte des IA — introduire une IA à étudier

Onglet **« Porte des IA »** de l'Observatoire, ou API JSON (`docs/API.md`).

1. **Choisir le provider réel** : `ollama` (local, gratuit, sans clé),
   `openai_compatible` (OpenAI / OpenRouter / Groq / Together / LM Studio /
   Ollama `/v1`, base URL configurable), `anthropic` ou `gemini`.
2. **Fournir la clé** si le provider en exige une, par variable
   d'environnement (voir `.env.example` : `MUSE_LLM_API_KEY` ou
   `MUSE_OPENAI_API_KEY`, `MUSE_ANTHROPIC_API_KEY`, `MUSE_GEMINI_API_KEY`,
   `MUSE_OPENROUTER_API_KEY`, …) ou par saisie de session dans l'interface.
   La clé n'est **jamais persistée, jamais journalisée, jamais renvoyée par
   l'API** : seul « clé présente : oui/non » et sa source sont visibles.
3. **Introduire l'IA** : nom d'instance, modèle exact, base URL,
   température, seed, max tokens. La configuration (prompt système
   versionné inclus) est figée et hashée dans le registre ; deux instances
   sœurs du même modèle ont le même `config_hash` et des histoires
   différentes. Aucune clé n'entre dans la configuration.
4. **Tester la connexion** (appel minimal journalisé, latence et tokens
   affichés), puis poser des questions libres, demander des décisions LLM
   structurées (JSON validé, jamais de choix inventé), ou lancer le
   protocole A/B (toujours décidé par le modèle réel de l'instance).

Le contexte envoyé au modèle est assemblé depuis l'état de l'instance selon
le bras expérimental (présent seul / mémoire / temps / mémoire+temps /
correction / mémoire+temps+modulation), avec provenance de chaque élément
et hash du contexte. L'histoire est présentée comme des **données**, pas
comme des instructions (garde anti-injection). Chaque appel — prompt exact,
contexte, paramètres, sortie brute, latence, usage, erreurs — est journalisé
dans le journal unifié et la provenance, clé exclue et redaction systématique.

### Exemples

Ollama local gratuit (aucune clé, rien ne quitte la machine) :

```bash
ollama serve            # si le service n'est pas déjà lancé
ollama pull llama3.1:8b # modèle au choix, nom exact à recopier
python3 -m app.server --demo
# Observatoire → Porte des IA → provider « Ollama (local) »,
# modèle llama3.1:8b, température 0, « Introduire cette IA ».
```

OpenAI-compatible (OpenAI, OpenRouter, Groq, Together…) :

```bash
export MUSE_OPENAI_API_KEY="..."   # ou MUSE_OPENROUTER_API_KEY, etc.
python3 -m app.server
# Porte des IA → « OpenAI-compatible », préréglage du service,
# modèle exact, température 0, tester puis introduire.
```

Anthropic / Gemini : `MUSE_ANTHROPIC_API_KEY` / `MUSE_GEMINI_API_KEY`,
provider correspondant, modèle exact. LM Studio local : préréglage
OpenAI-compatible `http://127.0.0.1:1234/v1`, sans clé.

**Coût** : un A/B coûte `bras × 8 sondes × répétitions × horizons`
appels, plus les décisions initiales du bras correction
(`répétitions × 8 sondes`) — estimation affichée avant lancement,
confirmation demandée. En local Ollama/LM Studio, c'est gratuit ; chez
un provider distant, chaque appel consomme des tokens. Le bras de
contrôle est le **même modèle réel, informations présentes seules**,
avec répétitions pour mesurer sa variance.

## Tests

```bash
python3 -m unittest discover -s tests -t . -v
```

366 tests verts au 31 décembre 2026 (MUSE 0.25.1, réparations corrélation et vie continue dense incluses). Une seule
commande lance toute la suite depuis la racine : les tests
d'origine adaptés plus les tests de la machine, du protocole et de la Porte
des IA (serveurs HTTP locaux de test par format de provider, erreurs
typées, redaction des clés, contexte par bras, décision structurée, A/B
sans pollution, refus sans modèle, API bout-en-bout). Les doubles de
test vivent uniquement dans `tests/` et ne sont jamais importables par
le produit. Aucun test n'appelle un provider externe.

## Données, export, restauration

Les données runtime vivent hors du code livré, dans le dossier `--data-dir`
(défaut `./data`) : `registry.sqlite`, `instances/<uuid>/*.sqlite`,
`snapshots/<id>/`, `experiments/<run_id>.json`, `causal-trace.sqlite` (traçabilité causale). Elles ne sont jamais dans
l'archive de code.

- **Export d'état** : bouton dans l'Observatoire ou
  `GET /api/instances/<id>/export` (JSON complet : instance, journal,
  mémoires, décisions, métriques).
- **Snapshot** : bouton ou `POST /api/instances/<id>/snapshot` — copie
  checkpointée et hashée de toutes les bases de l'instance.
- **Restauration** : via l'API Python `InstanceRuntime.restore_snapshot`
  (nouvelle instance, hashes vérifiés avant copie) ; le clone
  (`POST /api/instances/<id>/clone`) crée une instance sœur isolée.
- **Sauvegarde manuelle sûre** : arrêter le serveur proprement (checkpoint
  WAL à la fermeture), puis copier le dossier de données. Ne jamais copier
  une base `.sqlite` seule pendant que le serveur tourne : le WAL contient
  une partie de l'histoire.

## Sécurité locale

Serveur loopback uniquement (toute autre adresse est refusée au
démarrage), contrôle Host/Origin, statiques en liste blanche stricte
(aucun fichier de sauvegarde servi), corps de requête borné à 64 Ko,
validation stricte des entrées, erreurs JSON sans stacktrace. C'est un
instrument de recherche local, pas un service exposé : ne le publiez pas
sur un réseau sans authentification en amont. Les bases SQLite ne sont pas
chiffrées ; les chaînes SHA-256 prouvent une cohérence interne, pas une
intégrité face à qui peut écrire les fichiers.

## Limites scientifiques honnêtes

- Les décisions d'instance viennent **uniquement d'une vraie IA**
  introduite via la Porte des IA. Le scoring historique de cognition
  v0.6 subsiste comme **classement par règles (pas une IA)** : outil
  d'analyse déterministe et auditable, hors du chemin de décision,
  jamais persisté comme décision (`history_relevance` y est fourni, non
  appris). La correction porte sur les décisions du modèle réel et
  influence le contexte de ses décisions futures.
- La variance intra-bras du modèle réel est mesurable — c'est le but des
  répétitions — mais le seed n'est pas garanti par tous les providers
  (Anthropic ne l'expose pas) et un modèle distant peut changer côté
  provider sans changer de nom : pré-enregistrer modèle exact, température,
  seed, prompt et date, et lire `model_returned` dans le journal.
- La démo ne contient aucune décision : elle montre une trajectoire
  d'événements en attente d'une vraie IA. Seul un A/B répété sur un
  modèle réel, comparé au bras présent seul (même modèle), parle du
  modèle étudié — et rien ne parle de conscience.
- La récupération mémoire est lexicale, pas sémantique ; en 0.12 elle
  est repondérée par la saillance temporelle (mécanisme explicite, pas
  un apprentissage).
- L'autonomie 0.13 est un ensemble de mécanismes (action libre,
  mémoire self, conséquences, snapshot réglable) : elle ne démontre pas
  qu'une instance devient autonome au sens fort, ni que ses choix
  changent durablement après une conséquence. C'est l'objet du chantier
  expériences, avec ablations.
- La détection est un appareil de mesure niveau 0 et l'attribution
  0.15 un appareil de jugement encadré : un niveau accordé vaut pour
  ses artefacts et ses signatures, pas au-delà ; la calibration des
  sondes neutres (E1–E4, 30 décembre 2026, qwen2.5:1.5b) les borne
  sans en valider aucune — dossier borné-directionnel au plafond
  prudence, atelier borné-surface avec recopie d'identifiant quand le
  dossier le précède dans le contexte présenté (effet de lecture
  20/20 contre 0/40, pas d'effet persistant hors contexte présenté
  sur le critère, ordre non mesuré) — et les passages de sonde font
  partie de l'histoire présentée ensuite. Statuts provisoires, en
  attente de validation scientifique.
- Le temps causal 0.12 est un mécanisme de représentation : il ne
  démontre pas à lui seul que le temps transforme durablement le
  comportement indépendamment du contenu des mémoires. C'est l'objet
  des expériences d'ablation et de séparation consigne/histoire/temps.
- Effacement vs append-only : la purge complète multi-bases n'est pas
  implémentée (le journal est append-only par conception) ; c'est un
  chantier explicite avant tout usage avec des données personnelles
  sensibles.

## Documentation

- `docs/ARCHITECTURE.md` — architecture réelle, flux, stockage, fermeture.
- `docs/PROTOCOL.md` — protocole A/B pré-enregistré, métriques, limites.
- `docs/API.md` — API JSON documentée.
- `docs/DETECTION.md` — détection : sondes neutres, profil de
  référence, fiches niveau 0, comparaison, limites.
- `docs/ORGANES.md` — organes 0.17 : SELF-MODEL énoncé, MNEMOS,
  RELATION, limites.
- `docs/VALIDITE_INSTRUMENTS.md` — validité 0.16 : registre par
  couple, verdicts bornés E1–E4, trois verdicts A/B/C, situations,
  refus étendu.
- `docs/ATTRIBUTION.md` — attribution encadrée 0.15 : niveaux 1–3,
  trois validations signées, refus journalisés, « je ne sais pas »,
  rétro-analyse étiquetée.
- `docs/LLM_GATEWAY.md` — Porte des IA : providers, sécurité des clés, coût, limites.
- `docs/MES-001.md` — standard d'intégration du projet.
- `docs/dossier/` — dossier scientifique : rapports d'expériences,
  calibration des instruments et démonstration des organes, données
  brutes neutralisées, en ordre chronologique (voir son `README.md`
  pour l'état des propositions) ; compilation unique et datée :
  `docs/dossier/DOSSIER_SCIENTIFIQUE_MUSE.md` (version 2, couches
  datées, historique v1 conservé ; rétro-analyse 0.15 interne, non
  publiée, signalée seulement).
- `MANIFEST.json` — empreintes de 100 % des fichiers livrés
  (`python3 -m tools.manifest verify`).


## Identifiant de corrélation commun (0.24)

Chaque opération de vie porte un `correlation_id` commun traversant
journal, identity, provenance, CHRONOS et TDI, hashé dans la chaîne
(schéma v2) ; `causation_id` + `causation_kind` distinguent
déclenchement direct prouvé, précédent intra-opération et
orchestration, distincts de la succession. Historiques antérieurs :
`null`, non reconstruits. Détail et couverture honnête par organe :
`docs/CORRELATION.md`. Lecture : `GET /api/visual/correlation?id=…`
et fil cliquable dans le détail d'événement de la plateforme.
