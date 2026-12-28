# MUSE 0.9 — Machine vivante & Observatoire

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
hors-ligne (bibliothèque standard uniquement).

```bash
cd muse-0.9
python3 -m app.server --demo
```

Puis ouvrir **http://127.0.0.1:8765/** — l'Observatoire.

`--demo` crée (une seule fois, de façon reproductible) une instance
clairement étiquetée **DÉMO** en temps virtuel : plusieurs jours simulés,
interactions, mémoires, échéance, décision, correction qui renverse un
classement, absence de 3 jours et reprise, snapshot. La démo sert à voir la
machine vivre dès le premier lancement ; ce n'est ni une trajectoire réelle
ni une preuve scientifique.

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
- **Mémoire & décisions** — mémoires, décisions avec barres de scores par
  candidat, rationale et preuves, corrections et leur effet.
- **Expérience A/B** — lancement du protocole pré-enregistré, graphique
  comparatif de divergence par bras et par horizon, métriques, limites.
- **Moteurs** — cartes CHRONOS / TDI-002 / TDI-001 / cognition / identity /
  provenance avec leur état réel, et bascule de la modulation temporelle.

Contrôles fonctionnels depuis l'interface : créer/choisir une instance,
interagir, mémoriser, décider, corriger, enregistrer une échéance, avancer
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
- **Moteurs alimentés** : cognition v0.6 (mémoire, scoring auditable,
  correction par `action_id` exact), TDI-002 (sessions à bail, heartbeat,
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
  pour les bras expérimentaux. Un clone restauré prend les mêmes décisions
  sur corpus figé (testé).
- **Protocole A/B pré-enregistré** : corpus de 8 sondes figé et versionné,
  6 bras (présent seul / mémoire / temps / mémoire+temps / correction /
  mémoire+temps+modulation), clones isolés (la base mesurée n'est jamais
  polluée), horizons 0/7/30 jours, métriques de divergence, persistance,
  variance intra-bras, regret et attribution. Voir `docs/PROTOCOL.md`.
- **Modulation temporelle versionnée** (`temporal-modulation-0.9.0`),
  désactivée par défaut, activable par instance comme bras expérimental,
  plafond borné, kill-switch testé, provenance par décision modulée.
- **Adaptateur LLM journalisé** : interface prête (prompt exact, contexte
  et provenance, paramètres, seed/température, sortie brute, latence),
  mais **aucun appel externe sans configuration explicite** ; le mock
  déterministe reste le bras de contrôle, un faux provider local sert aux
  tests. Il n'y a pas de LLM réel branché en 0.9.

## Tests

```bash
python3 -m unittest discover -s tests -t . -v
```

Une seule commande lance toute la suite depuis la racine : les 123 tests
d'origine de la 0.8 adaptés (imports packages, logique préservée) plus les
tests 0.9 (frontières moteurs, journal, registre, runtime, outbox/crash,
snapshot/clone/reprise, protocole A/B, API bout-en-bout sur serveur
éphémère).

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

- La « décision » actuelle est un scoring linéaire déterministe sur des
  candidats fournis avec leurs scores ; `history_relevance` est une
  métadonnée fournie, pas apprise. La variance intra-bras du mock est donc
  nulle par construction.
- Les divergences mesurées en démo montrent que le harnais fonctionne et
  que l'histoire *peut* changer les décisions dans cette architecture ;
  elles ne prouvent rien sur un LLM réel, et rien sur la conscience.
- La récupération mémoire est lexicale, pas sémantique.
- Effacement vs append-only : la purge complète multi-bases n'est pas
  implémentée en 0.9 (le journal est append-only par conception) ; c'est un
  chantier explicite avant tout usage avec des données personnelles
  sensibles.

## Documentation

- `docs/ARCHITECTURE.md` — architecture réelle, flux, stockage, fermeture.
- `docs/PROTOCOL.md` — protocole A/B pré-enregistré, métriques, limites.
- `docs/API.md` — API JSON documentée.
- `docs/MES-001.md` — standard d'intégration du projet.
- `MANIFEST.json` — empreintes de 100 % des fichiers livrés
  (`python3 -m tools.manifest verify`).
