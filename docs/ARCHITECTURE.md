# Architecture MUSE 0.15 « Attribution encadrée » — état réel

Version 0.15.0 — « Attribution encadrée » (0.11 : vraies IA uniquement ; 0.12 : le temps causal ; 0.13 : l'autonomie ; 0.14 : la détection). Bibliothèque standard Python ≥ 3.11 uniquement, zéro
dépendance, zéro CDN, fonctionne hors-ligne. Conventions : SQLite, UUID,
SHA-256, UTC aware normalisé, dataclasses immuables, `threading.RLock`,
identité d'instance distincte de l'identité du modèle.

## Principe

La 0.11 ne réécrit pas les noyaux 0.8 (CHRONOS, TDI-002, cognition v0.6) :
elle les corrige aux frontières et ajoute une **couche expérimentale
versionnée** (`experiment/`) reliant les quatre dimensions :

- **Identité** — quelle instance étudions-nous ? (`experiment/registry.py`,
  Identity Evolution)
- **Histoire** — quels événements ont constitué sa trajectoire ?
  (`experiment/journal.py`, journal unifié chaîné)
- **État** — qu'est-ce qui a durablement changé ? (moteurs + snapshot/clone)
- **Comportement** — ces changements influencent-ils ses décisions
  futures ? (cognition, modulation, protocole A/B)

## Arborescence

```
app/            serveur loopback + API JSON + Observatoire statique
engines/
  chronos/      journal d'événements, runtime temporel (ticks), trajectoires
  cognition/    mémoire, classement par règles (pas une IA), corrections, modèle de soi (v0.6)
  identity/     identité d'instance, chaîne SHA-256 par instance
  temporal/     TDI-001 (journal temporel), TDI-002 (sessions à bail, échéances)
experiment/     couche expérimentale : horloge virtuelle, journal unifié,
                registre d'instances, modulation, protocole A/B,
                Porte des IA (llm_gateway, llm_context, llm_adapter),
                autonomie 0.13 (autonomy : schémas action libre /
                mémoire self), snapshot de soi réglable,
                traçabilité causale (causal_trace : sondes neutres, profil
                de référence, fiches niveau 0, comparaison)
integration/    InstanceRuntime : alimente réellement tous les moteurs
provenance/     registre append-only chaîné SHA-256
scripts/        seed de démonstration DÉMO reproductible
tools/          génération/vérification du MANIFEST
tests/          suite complète, une commande depuis la racine
docs/           cette documentation
```

L'ancien `integration/engine_registry.py` (faux dès la 0.8) est supprimé :
l'état des moteurs affiché vient du runtime réel, pas d'un registre figé.
`chronos_v03_fixed.py` est renommé `chronos_v03.py`. Aucun fichier
`.bak`/`.pre*`, aucune base, aucun WAL dans l'arbre livré.

## Données runtime

Hors code livré, dans `--data-dir` (défaut `./data`) :

```
data/
  registry.sqlite              instances, configurations hashées, horloges, modulation
  instances/<uuid>/
    cognition.sqlite           cognition + TDI-002 (cohabitation historique)
    chronos.sqlite             journal CHRONOS + ticks + profils
    tdi001.sqlite              journal temporel TDI-001
    identity.sqlite            identités + chaîne d'événements
    provenance.sqlite          registre de provenance
    experiment.sqlite          journal unifié + outbox
  snapshots/<snapshot_id>/     copies backup SQLite + manifeste hashé
  experiments/<run_id>.json    rapports A/B exportés
  causal-trace.sqlite          traçabilité causale : base propre append-only
                               chaînée SHA-256 (sondes, profils,
                               passages, fiches niveau 0, liens)
```

## Flux d'une action

Chaque fait significatif (interaction, mémoire, décision, correction,
échéance, avance du temps, snapshot, clone, bascule de moteur…) suit le
même chemin dans `InstanceRuntime` :

1. **Outbox** : intention enregistrée (`pending`) dans `experiment.sqlite`.
2. **Écriture moteur principal** (cognition, TDI-002, …).
3. **Alimentation croisée** : `identity.record_event`,
   `provenance.append` (type fin dans le payload), événement CHRONOS,
   événement TDI-001 (et TDI-002 quand pertinent).
4. **Journal unifié** : événement append-only, révision monotone,
   `occurred_at`/`recorded_at` UTC, cause/parent, empreinte chaînée.
5. **Outbox complétée**.

Un crash entre l'écriture moteur et la complétion laisse une intention
`pending` : à la réouverture, elle devient un événement
`divergence_detected`, marquée `diverged` et visible dans
`state().health`. Testé par injection de crash. Les ouvertures/fermetures
ordinaires ne journalisent rien (sessions TDI et ticks CHRONOS les
tracent), ce qui garantit qu'un run A/B ne pollue pas l'instance de base.

## Horloge

`experiment/clock.py` : horloge unique injectable, murale + monotone,
injectée dans le Store cognition, TDI-001/002, identity, CHRONOS
(`step(now)`, `profile(now)`). Mode `real` : horloge système UTC. Mode
`virtual` : temps figé sauf `advance()` explicite — durées, absences et
reprises simulables de façon déterministe et rejouable. L'état d'horloge
est persisté dans le registre.

## Snapshot, clone, restauration

Checkpoint WAL puis API backup SQLite de chaque base de l'instance,
manifeste de snapshot avec SHA-256 par fichier, tête de journal et hash
d'état. La restauration vérifie les hashes avant copie et crée une
nouvelle instance. Le clone copie les bases, crée une **nouvelle identité
pour le nouvel UUID** référençant parent, snapshot et tête de journal du
parent ; la chaîne identity du parent n'est jamais réécrite et reste
vérifiable sous l'ancien UUID (exposée comme lignée héritée). Le journal
fusionne les segments de lignée, reliés par `parent_journal_head`.

## Modulation temporelle

Policy `temporal-modulation-0.9.0`, **désactivée par défaut**, activable
par instance comme bras expérimental : bonus borné par `max_bonus`
(défaut 0,15), fonction monotone de la pression TDI-002 et de l'attention
CHRONOS, pondérée par le `temporal_fit` du candidat. Elle s'applique au
classement par règles d'analyse et est présentée au modèle réel comme
état temporel dans le contexte du bras modulation ; chaque classement
modulé porte sa provenance (pression, attention, ajustements, plafond).
Kill-switch : `set_modulation(False)` journalisé, effet immédiat, testé.

## Fermeture et transactions

- Toutes les connexions : `journal_mode=WAL`, `synchronous` explicite
  (NORMAL ; FULL pour identity/provenance/journal), `foreign_keys=ON`,
  `busy_timeout=10000`.
- `close()` idempotent partout, drapeaux `_closed` homogènes, checkpoint
  WAL TRUNCATE à la fermeture (best-effort si une transaction externe est
  encore ouverte), context managers, usage après fermeture →
  `RuntimeError` claire.
- Fuite de connexions TDI-001 de la 0.8 corrigée ; provenance thread-safe
  (RLock + `check_same_thread=False`) ; lectures Store sous verrou.
- Serveur : `ThreadingHTTPServer` loopback, verrou global sérialisant
  accès runtime (les moteurs SQLite ne sont pas supposés thread-safe),
  SIGINT/SIGTERM ferment runtimes, registre et serveur proprement.
- Ticks : aucun tick automatique en mode virtuel, pas de boucle 1 s ;
  `tick()`/`advance_time()` explicites, historique paginé (plafond
  10 000). En mode réel, seul un thread heartbeat TDI-002 (bail 90 s)
  tourne, arrêté proprement à la fermeture.

## Ce qui n'est pas là (honnêtement)

- **Seules de vraies IA** via la Porte des IA, sur configuration
  explicite et action de l'opérateur ; aucun provider simulé n'existe.
  Sans modèle introduit : état explicite « aucun modèle introduit »,
  refus journalisés. Aucun streaming, pas d'outils/fonctions du modèle,
  pas de vision : texte seul. Voir `docs/LLM_GATEWAY.md`.
- Le scoring historique est un **classement par règles (pas une IA)**,
  hors du chemin de décision : les décisions d'instance viennent
  uniquement du modèle réel, et la correction porte sur elles.
- Pas de purge complète multi-bases (journal append-only par conception).
- Pas d'authentification : instrument local loopback uniquement.
- Chaînes SHA-256 non signées/non ancrées : cohérence interne, pas preuve
  d'intégrité face à un accès fichier.
- Récupération mémoire lexicale, pas sémantique.

## Porte des IA (0.11)

`experiment/llm_gateway.py` (providers, secrets, redaction, erreurs typées),
`experiment/llm_context.py` (assemblage de contexte par bras, provenance,
anti-injection), `experiment/llm_adapter.py` (compatibilité journalisée).
Le runtime expose `ask_llm`, `decide_with_llm`, `test_llm_connection`,
`llm_calls` ; chaque appel entre au journal unifié et alimente identity,
provenance, CHRONOS et TDI, clé exclue. Le protocole A/B est toujours
décidé par le modèle réel de la base, sur clones isolés, bras de
contrôle = même modèle présent seul. Détail :
`docs/LLM_GATEWAY.md`.

## Autonomie (0.13)

`experiment/autonomy.py` porte les schémas minimaux des réponses libres
(action libre, mémoire auto-écrite) et leur validation stricte ; les
prompts vivent dans `experiment/llm_context.py` (aucun candidat imposé,
aucun texte de stratégie ajouté). Le runtime expose `act_free`,
`write_self_memory`, `create_work`/`deliver_work`/`review_work`,
`works`/`consequences`, `set_self_snapshot_enabled`. Points d'architecture :

- **Mémoire self** : même table cognition que les autres mémoires,
  `provenance="self"`, origine visible en contexte et en API ;
  l'opérateur ne peut pas forger cette origine (`remember` la refuse).
- **Travaux/conséquences** : aucun stockage parallèle — l'état est
  dérivé en pliant les événements `work_created`/`work_delivered`/
  `work_consequence`/`work_accepted` du journal chaîné. Le clone copie
  le journal, donc les travaux ; la conséquence est un fait vécu
  journalisé (temps perdu mesuré sur l'horloge de l'instance), présenté
  en contexte sans règle énoncée.
- **Snapshot réglable** : clé `self_snapshot_enabled` dans l'objet
  modulation du registre (aucune migration de schéma) ; absente sur les
  anciennes instances, le défaut effectif suit la modulation comme en
  0.12. Ablation indépendante, bascule journalisée `engine_toggled`.
- Mécanismes implémentés et testés ≠ comportement démontré : voir les
  limites du README.

## Traçabilité causale — détection (0.14) et attribution encadrée (0.15)

`experiment/causal_trace.py`, module transversal à deux capacités
distinctes : `Detection` (sondes neutres `neutral-probes-0.14.0` sans
réponse attendue, profil optionnel réel ou clone isolé — source
copiée en lecture seule, jamais ouverte —, fiches
`transformation-card-0.15.0` émises au niveau 0, incertitude
obligatoire, témoins vérifiés comparables, comparaison lecture
seule) et `Attribution` (hypothèses signées, niveaux 1–3 mécanisés
avec refus journalisé, trois validations signées séparément,
agrégats niveau 1 à contraires obligatoires, rétro-analyse
étiquetée, conclusion `je_ne_sais_pas`, aucun appel modèle).
Frontière : lecture stricte sur journaux/registre/provenance/moteurs
— les lectures causales n'ouvrent aucun runtime (journal SQLite
`mode=ro`) — et écriture uniquement dans `causal-trace.sqlite`
(append-only, triggers, chaînes SHA-256 par table, tables de
détection + `alternative_hypotheses`, `level_decisions`,
`validations`, `aggregates`). Seules actions actives : passages de
sondes explicitement demandés, journalisés comme événements de vie
via `runtime.record_detection_event` (types restreints), snapshot
de soi joint en mode « latest ». Aucune migration destructive :
les lignes 0.14 restent lisibles. (À cette époque, RELATION et MNEMOS
n'existaient pas comme moteurs et SELF-MODEL restait calculé par
règles v0.6 ; voir la section 0.17 ci-dessous.)
Détail : `docs/DETECTION.md`, `docs/ATTRIBUTION.md`.


## Relu en 0.16 — validité d'instrument bornée

La calibration E1–E4 (30 décembre 2026) a borné les deux sondes du
profil par défaut chez qwen2.5:1.5b (dossier borné-directionnel,
atelier borné-surface ; aucun instrument validé). Le registre de
validité par couple exact, les trois verdicts A/B/C, le retrait de
la confiance du critère codé, les huit situations et le refus
étendu sont décrits dans `docs/VALIDITE_INSTRUMENTS.md`. Les fiches
et niveaux historiques restent inchangés ; les relectures sont des
couches datées append-only.

## Organes NEO MUSE (0.17)

Trois modules distincts, aucun nouvel état hors du journal chaîné
append-only existant et du store cognition :

- `experiment/self_model.py` — énoncé de soi de l'instance (parse,
  hash chaîné, delta mécanique, écart descriptif vs calculé v0.6,
  fold depuis le journal). Événement `self_model_stated`.
- `experiment/mnemos.py` — disponibilité mémoire reconstructible à T
  (origine operateur/self/relation, âge, saillance, raisons),
  oubli/consolidation explicites. Événements
  `mnemos_memory_forgotten`, `mnemos_consolidation`,
  `mnemos_consolidation_declined`. Le contexte présenté ne contient
  que les mémoires disponibles ; les exclusions y sont journalisées.
- `experiment/relation.py` — schéma du message entre instances et
  fold des relations persistantes. Événements
  `relation_message_sent` / `relation_message_received` (même
  `message_id` des deux côtés), mémoire d'origine `relation` chez la
  destinataire (provenance ajoutée au store cognition, rétrocompatible).

Le runtime orchestre les appels modèle réels (purposes `self_model`,
`mnemos_consolidate`, `relation_compose`) avec la même journalisation
intégrale que le reste de la Porte des IA. Contexte
`llm-context-0.17.0` (bras mémoire uniquement ; `present_only` pur).
Vue laboratoire `GET /api/organes/overview` en lecture seule stricte
(SQLite `mode=ro`), sans ouvrir aucune instance historique.

## 0.18 — Infrastructure transversale et rôles clarifiés

Voir `docs/TRANSVERSAL.md` : Identity Graph, Audit, Discovery, Policy,
Lifecycle, Evidence observent et vérifient sans réécrire les histoires.
`transversal.sqlite` est une couche append-only nouvelle (décisions de
politique, transitions de cycle de vie, audits, dossiers).

Rôles réels, établis par l'audit et l'expertise Phase A du 2026-12-30 :

- **CHRONOS v0.2/v0.3** : journal et ticks du cycle expérimental, actifs.
- **CHRONOS v0.4** : jusqu'en 0.18, calcul à la demande seulement
  (`trajectory_profiles` : 0 ligne sur tout le laboratoire). Depuis
  0.19, alimentation réelle : profil persisté aux points de cycle
  `tick()`/`advance_time()` quand la trajectoire change, sans
  doublon, exposé par `trajectory()`/`state()`/Observatoire.
  L'historique antérieur vide n'est pas rétro-rempli ; le bonus
  historique reste calculé et affiché, appliqué à aucune décision —
  ne pas le présenter comme un effet expérimental.
- **TDI-001** : journal temporel alimenté. **TDI-002** : sessions à bail
  et pression d'échéance, heartbeat en mode réel uniquement.
- **MNEMOS / RELATION** : mécanismes implémentés et démontrés ;
  usage scientifique hors démo non démontré. En 0.19 : comptes
  MNEMOS exercés au tick, oubli/consolidation explicites démontrés
  sur copie isolée préenregistrée, échange RELATION distingué de la
  recopie par mesure lexicale à seuils déclarés.
- **Runtime / causal_trace** : points de convergence historiques.
  0.19 extraction mesurée sans changement de comportement :
  `integration/runtime_support.py`, `runtime_works_read.py`,
  `runtime_read.py`, `experiment/causal_validation.py`,
  `experiment/journal_read.py` (noms réexportés, suite verte
  avant/après). Les chemins d'écriture historiques restent dans
  `runtime.py`.
