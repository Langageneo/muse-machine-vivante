# MUSE 0.12 — Le temps causal, Machine vivante & Observatoire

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

Une seule commande lance toute la suite depuis la racine : les tests
d'origine adaptés plus les tests de la machine, du protocole et de la Porte
des IA (serveurs HTTP locaux de test par format de provider, erreurs
typées, redaction des clés, contexte par bras, décision structurée, A/B
sans pollution, refus sans modèle, API bout-en-bout). Les doubles de
test vivent uniquement dans `tests/` et ne sont jamais importables par
le produit. Aucun test n'appelle un provider externe.

## Données, export, restauration

Les données runtime vivent hors du code livré, dans le dossier `--data-dir`
(défaut `./data`) : `registry.sqlite`, `instances/<uuid>/*.sqlite`,
`snapshots/<id>/`, `experiments/<run_id>.json`. Elles ne sont jamais dans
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
- `docs/LLM_GATEWAY.md` — Porte des IA : providers, sécurité des clés, coût, limites.
- `docs/MES-001.md` — standard d'intégration du projet.
- `MANIFEST.json` — empreintes de 100 % des fichiers livrés
  (`python3 -m tools.manifest verify`).
