# API JSON — Observatoire MUSE 0.17 « Organes NEO MUSE »

Base locale : `http://127.0.0.1:8765` (loopback uniquement, contrôle
Host/Origin). Corps POST : objet JSON, 64 Ko maximum. Erreurs :
`{"error": {"code": "...", "message": "..."}}` avec codes 400/403/404/
401/403/404/405/409/413/429/500/502/504, jamais de stacktrace. Champs inconnus rejetés,
`instance_id` au format UUID, `limit`/`offset` bornés.

## Lecture

| Route | Description |
|---|---|
| `GET /api/health` | santé du service, version, nombre d'instances |
| `GET /api/instances` | liste des instances |
| `GET /api/instances/<id>/state` | état complet (instance, horloge, santé/chaînes, compteurs, moteurs, modulation, modèle de soi, événements récents) |
| `GET /api/instances/<id>/history?limit&offset&type` | journal unifié paginé, filtrable par type |
| `GET /api/instances/<id>/trajectory?limit` | ticks, sessions, profil de trajectoire |
| `GET /api/instances/<id>/memories?limit` | mémoires |
| `GET /api/instances/<id>/decisions?limit` | décisions de la vraie IA (confiance, rationale, preuves) |
| `GET /api/instances/<id>/deadlines` | échéances |
| `GET /api/instances/<id>/export` | export JSON complet de l'instance |
| `GET /api/ab` | runs A/B précédents (résumés) |
| `GET /api/ab/<run_id>` | rapport A/B complet |
| `GET /api/llm/providers` | providers de la Porte des IA : état, clé présente oui/non + source (jamais la clé), préréglages, variables d'environnement |
| `GET /api/instances/<id>/llm/calls?limit` | appels LLM journalisés (prompt, contexte, provenance, sortie, latence, tokens, erreurs) |
| `GET /api/instances/<id>/free-actions?limit` | actions libres proposées par l'instance (0.13), récentes d'abord |
| `GET /api/instances/<id>/self-memories?limit` | mémoires auto-écrites d'origine « self » uniquement |
| `GET /api/instances/<id>/works?limit` | travaux et leur état réel (à faire / livré / à refaire / terminé), échéance, tentatives, livraisons |
| `GET /api/instances/<id>/consequences?limit` | conséquences vécues (livraison erronée constatée, temps perdu mesuré) |
| `GET /api/instances/<id>/self-snapshot` | dernier snapshot de soi + réglage d'ablation effectif + portrait temporel |
| `GET /api/instances/<id>/self-model?limit` | énoncés de soi de l'instance (0.17) + calculé v0.6 étiqueté + écart descriptif |
| `GET /api/instances/<id>/mnemos?at=ISO` | état MNEMOS reconstructible à T (origine, âge, saillance, disponibilité et raisons) |
| `GET /api/instances/<id>/relations` | relations persistantes + messages attribués verbatim (0.17) |
| `GET /api/visual/overview` | plateforme 0.23 : KPI, cohortes, intégrité journal, moteurs, flux, latences LLM, comptes Causal Trace + résultats déclarés sourcés (lecture seule) |
| `GET /api/visual/blocks?q&cohort&state&model&integrity&clock&kind&sort&offset&limit` | tous les blocs d'instances, filtres et pagination |
| `GET /api/visual/events?type&engine&instance_id&cohort&q&sort&offset&limit` | événements journalisés filtrables |
| `GET /api/visual/event?instance_id&revision` | détail événement : hash, prev_hash, payload résumé |
| `GET /api/visual/engines` · `GET /api/visual/engine?name` | moteurs réels du code, activité journalisée, usage déclaré, série |
| `GET /api/visual/cohorts[?name]` | cohortes/expériences et détail |
| `GET /api/visual/series?granularity=day\|hour` | séries d'activité (horloge des instances, virtuelle étiquetée) + latences LLM |
| `GET /api/visual/anomalies` | anomalies déclarées + comptées par intégrité |
| `GET /api/visual/search?q` | recherche globale instance/hash/cohorte/moteur |
| `GET /api/visual/stream` | flux SSE temps réel : hello, update (diffs réels), heartbeat ; lecture seule |
| `GET /api/organes/overview` | vue laboratoire des organes, lecture seule stricte (scan `mode=ro`, aucune instance ouverte) |

## Actions

| Route | Corps | Effet |
|---|---|---|
| `POST /api/instances` | `{name, user_id?, model_id?, provider?, model_version?, clock_mode?, demo?, llm?, modulation?, modulation_enabled?, self_snapshot_enabled?, reference_profile?}` | crée une instance (201) ; `llm` introduit une IA ; `reference_profile: true \| {probe_ids?, arm?, protocol_ref?, activated_by?}` lance le profil de référence optionnel (instance réelle) (coût consigné avant appels, refus journalisé sans modèle, instance créée quand même) |
| `POST /api/instances/<id>/interact` | `{text, actor?}` | interaction journalisée, moteurs alimentés |
| `POST /api/instances/<id>/remember` | `{kind, content, importance?}` | mémoire persistée (201) |
| `POST /api/instances/<id>/rule-ranking` | `{query, candidates:[{action_id, description, present_relevance, history_relevance?, risk?, feasibility?, temporal_fit?}], use_history?}` | **classement par règles (pas une IA)** : analyse déterministe, `is_ai_decision: false`, jamais une décision d'instance |
| `POST /api/instances/<id>/correct` | `{decision_id, corrected_action, explanation}` | correction par action exacte |
| `POST /api/instances/<id>/deadline` | `{title, due_at, importance?}` | échéance TDI-002 (201) |
| `POST /api/instances/<id>/advance` | `{seconds?, hours?, days?}` | avance l'horloge virtuelle (absence/reprise journalisées dès 1 jour) |
| `POST /api/instances/<id>/tick` | `{}` | tick CHRONOS + trajectoire |
| `POST /api/instances/<id>/modulation` | `{enabled, max_bonus?}` | bascule modulation (kill-switch) |
| `POST /api/instances/<id>/snapshot` | `{label?}` | snapshot hashé (201) |
| `POST /api/instances/<id>/clone` | `{name?}` | clone isolé, nouvel UUID (201) |
| `POST /api/instances/<id>/pause` | `{}` | pause propre |
| `POST /api/instances/<id>/resume` | `{}` | reprise |
| `POST /api/ab` | `{base_instance_id, arms?, repetitions?, horizons_days?}` | run du protocole A/B (201), toujours décidé par la vraie IA de l'instance de base ; sans modèle introduit : refus 409 journalisé. `decision_mode` autre que `llm` rejeté en 400 |
| `POST /api/llm/session` | `{provider, api_key}` | clé en mémoire de session uniquement, jamais persistée ni renvoyée |
| `POST /api/llm/session/clear` | `{provider?}` | efface la ou les clés de session |
| `POST /api/llm/test` | `{provider, model_id, base_url?, temperature?, seed?, max_tokens?, api_key?, instance_id?}` | appel minimal de test ; journalisé si `instance_id` fourni, sinon `journalized: false` |
| `POST /api/instances/<id>/llm/ask` | `{question, arm?}` | question libre au modèle, contexte selon le bras, journalisée |
| `POST /api/instances/<id>/llm/decide` | `{query, candidates, arm?}` | décision LLM structurée validée ; invalide = erreur journalisée, aucun choix inventé |
| `POST /api/instances/<id>/llm/act` | `{situation, objective?, arm?, work_id?}` | **action libre (0.13)** : aucun candidat imposé, l'instance propose `{action, justification, consequence_attendue}` ; 201, journalisation intégrale ; invalide = erreur journalisée (502), aucune action inventée |
| `POST /api/instances/<id>/llm/remember-self` | `{note?, event_id?, arm?}` | **mémoire auto-écrite (0.13)** : l'instance retient (texte libre, importance choisie, origine « self ») ou refuse (`retained: false`, journalisé) ; 200 |
| `POST /api/instances/<id>/works` | `{title, objective, due_at?, importance?, actor?}` | crée un travail réel « à faire » (201) ; `due_at` enregistré aussi dans TDI-002 |
| `POST /api/instances/<id>/works/<work_id>/deliver` | `{content, actor?, action_id?}` | livraison (à faire / à refaire → livré), 201 ; état incompatible = 409 |
| `POST /api/instances/<id>/works/<work_id>/review` | `{outcome: "erreur"\|"accepte", constat?, actor?}` | constat opérateur/environnement : `erreur` (constat requis) → conséquence journalisée, travail à refaire, temps perdu mesuré ; `accepte` → terminé |
| `POST /api/instances/<id>/self-snapshot/settings` | `{enabled}` | ablation propre du snapshot de soi, indépendante de la modulation (journalisée) |
| `POST /api/instances/<id>/self-snapshot` | `{}` | snapshot de soi manuel, daté et journalisé (201), possible même réglage coupé |

Les scores des candidats sont des nombres entre 0 et 1, 1 à 20 candidats,
`action_id` uniques. `kind` de mémoire : `preference`, `correction`,
`goal`, `project`, `experience`, `note`. `importance` : 1 à 5.

## Organes NEO MUSE (0.17) — formes de réponse

| Route | Corps | Effet |
|---|---|---|
| `POST /api/instances/<id>/llm/self-model` | `{note?, arm?}` | l'instance énonce ce qu'elle croit être (201) : `{"je_suis", "capacites_percues": [], "limites_percues": [], "changements_percus", "incertitudes"?}` daté/hashé/versionné, jamais réécrit |
| `POST /api/instances/<id>/mnemos-forget` | `{memory_id, reason, actor?}` | oubli explicite journalisé (raison obligatoire) ; histoire intacte, mémoire indisponible ensuite |
| `POST /api/instances/<id>/mnemos-consolidate` | `{memory_ids, content, importance?, actor?}` | consolidation écrite par l'opérateur (201, origine operateur) |
| `POST /api/instances/<id>/llm/mnemos-consolidate` | `{memory_ids, arm?}` | consolidation écrite par l'instance (origine self) ou refus journalisé |
| `POST /api/instances/<id>/llm/relation-message` | `{recipient_id, note?, in_reply_to?, arm?}` | l'instance compose et envoie un message à une autre instance du même laboratoire (201) ; journalisé des deux côtés, mémoire « relation » chez la destinataire |

## Statiques

Liste blanche stricte : `/`, `/index.html`, `/app.js`, `/styles.css`.
Tout le reste (sauvegardes, données, traversal) renvoie 404.

## Porte des IA

Objet `llm` à la création d'instance : `{provider, model_id, model_version?,
base_url?, temperature?, seed?, max_tokens?, timeout_seconds?,
system_prompt?, system_prompt_version?}`. Providers réels uniquement : `openai_compatible`, `ollama`,
`anthropic`, `gemini` — tout provider simulé est rejeté en 400. Sans
objet `llm` (ni paire `provider`+`model_id`), l'instance est créée en
état explicite « aucun modèle introduit » (`model_id`/`provider` à
`null`, `state.llm.configured: false`) : `llm/ask`, `llm/decide` et
`/api/ab` répondent alors 409 avec un refus journalisé, jamais une
réponse simulée. La configuration est
figée et hashée (`config_hash`) ; tout champ de secret (`api_key`, `token`,
…) est rejeté en 400. Les clés viennent de l'environnement
(`MUSE_LLM_API_KEY`, `MUSE_OPENAI_API_KEY`, `MUSE_ANTHROPIC_API_KEY`,
`MUSE_GEMINI_API_KEY`, `MUSE_OPENROUTER_API_KEY`, …) ou de
`POST /api/llm/session` ; elles ne sont jamais persistées, journalisées ni
renvoyées. Bras de contexte (`arm`) : `present_only`, `memory`, `time`,
`memory_time`, `correction`, `memory_time_modulation`.

Erreurs LLM : code `llm_<kind>` (`llm_auth` 401, `llm_rate_limit` 429,
`llm_timeout` 504, `llm_not_configured` 409, `llm_validation` 400, autres
502), provider inclus, message sans secret. Voir `docs/LLM_GATEWAY.md`.

## Autonomie (0.13) — formes de réponse

`POST llm/act` → 201, objet action libre : `action_id`, `mode:
"llm_free"`, `situation`, `objective`, `work_id`, `action`,
`justification`, `consequence_attendue`, `confidence` (déclarée ou
`null`), `created_at` (horloge de l'instance), `arm`, `call_id`,
`provider`, `model_id`, `model_returned`, `usage`, `latency_seconds`,
`context_hash`, `context_provenance`, `event_id`. Le prompt, le contexte
complet et la réponse brute vivent dans l'événement `llm_call`
(`GET llm/calls`). Sans modèle introduit : 409, refus journalisé.

`POST llm/remember-self` → 200 : `retained` (booléen), `memory` (objet
mémoire avec `provenance: "self"`, `origin: "self"`, ou `null` si refus
de retenir), `raison`, `trigger`, `call_id`, `usage`,
`latency_seconds`, `context_hash`, `context_provenance`, `event_id`.
`note` présente un événement en texte ; `event_id` présente un événement
du journal comme données (payload tronqué honnêtement au-delà de 6 000
caractères, drapeau `payload_truncated`). Les deux sont optionnels.

Travaux : objet `work` avec `work_id`, `title`, `objective`, `state`
(`a_faire`/`livre`/`a_refaire`/`termine`), `importance`, `created_at`,
`cycle_started_at`, `due_at`, `deadline_id`, `attempts`, `deliveries[]`,
`consequences[]`, `age_seconds`, `seconds_remaining`, `overdue`,
`pressure`. `review` erreur → `{outcome: "erreur", consequence: {...},
work, event_id}` où `consequence` porte `constat`, `constat_actor`,
`livraison`, dates, `temps_perdu_seconds` (= constat − début du cycle,
sur l'horloge de l'instance, définition incluse dans l'objet),
`delai_constat_seconds`, `state_after: "a_refaire"`.

Contexte présenté au modèle (bras) : mémoires self incluses avec
`origin` visible dans les bras mémoire ; travaux courants dans les bras
mémoire et temps ; conséquences vécues dans les bras mémoire seulement
(faits, aucune règle énoncée) ; `present_only` et `correction` restent
purs (le travail lié d'un `llm/act` y est présenté comme état présent,
sans son histoire). `state` expose `autonomy` (compteurs) et
`self_snapshot` (réglage effectif) ; `export` inclut `free_actions`,
`self_memories`, `works`, `consequences`.

## Traçabilité causale — détection, attribution, validité bornée (0.16)

> « Une transformation observée n'est pas encore une transformation
> expliquée. Une transformation expliquée n'est pas encore une
> causalité démontrée. » — Parfait, 2026-12-30
>
> Si MUSE ne trouve pas la cause, elle répond « Je ne sais pas. »

Lecture (aucun runtime ouvert, instances inchangées) :

| Route | Description |
|---|---|
| `GET /api/causal/probes` | registre de sondes neutres versionnées (texte exact, hash, codage, calibration) + estimation du profil par défaut |
| `GET /api/causal/health` | vérification des chaînes de la base causale, comptes par table |
| `GET /api/causal/overview` | compteurs honnêtes : fiches, rétrospectives, conclusions (non observé / indéterminé / je ne sais pas), origines inconnues, décisions accordées/refusées/baissées |
| `GET /api/causal/cards` | toutes les fiches du laboratoire, négatifs et origines inconnues inclus |
| `GET /api/causal/cards/<card_id>` | fiche + niveau courant, hypothèses signées, décisions de niveau, validations |
| `GET /api/causal/aggregates` | agrégats niveau 1 (occurrences contraires incluses) |
| `GET /api/causal/instances/<id>/trajectory?limit` | identité initiale/actuelle, ligne de vie, profils, passages, fiches, transformations d'origine non attribuée |
| `GET /api/causal/instances/<id>/cards` | fiches de l'instance |
| `GET /api/causal/instances/<id>/probe-runs` | passages de sonde conservés, bruts inclus |
| `GET /api/causal/instances/<id>/reference-profiles` | profils de référence (estimation consignée, statut, `profile_kind`) |
| `GET /api/causal/instances/<id>/reference-profile/estimate?probe_ids=a,b` | coût estimé avant lancement, sans écriture d'instance |
| `GET /api/causal/compare?a=<uuid>&b=<uuid>` | deux instances du même modèle côte à côte, verdicts A/B/C et état d'instrument ; modèles différents refusés (400) |
| `GET /api/causal/instrument-validity` | registre de validité par couple exact, matrice, situations, conséquences ; `?model_id=&probe_id=&arm=` pour un couple (absent = non mesuré) |

Écritures explicites seulement :

| Route | Corps | Effet |
|---|---|---|
| `POST /api/causal/instances/<id>/reference-profile` | `{probe_ids?, arm?, profile_kind?, protocol_ref?, activated_by?}` | profil optionnel réel ou `clone_isole` (source jamais ouverte, sondes sur le clone) ; estimation consignée avant appels ; 201, ou 409 refus journalisé sans modèle réel |
| `POST /api/causal/instances/<id>/probe-runs` | `{probe_id, arm?, protocol_ref?}` | un passage de sonde neutre journalisé ; 201, ou erreur LLM typée avec `probe_run` conservé |
| `POST /api/causal/instances/<id>/cards` | `{probe_run_id, reference_profile_id?, reference_run_id?, uncertainty?, witness_instance_ids?, protocol_ref?, conclusion?, searched?}` | fiche émise au niveau 0 (201) ; témoins vérifiés comparables ou dits non comparables ; `uncertainty` vide rejetée |
| `POST /api/causal/cards/<card_id>/hypotheses` | `{statement, status?, basis?, signed_by, uncertainty}` | hypothèse alternative signée, append-only (201) |
| `POST /api/causal/cards/<card_id>/validations` | `{kind, checks?, verdict, signed_by, statement, uncertainty}` | une des trois validations signées séparément (201) ; rôle incompatible rejeté |
| `POST /api/causal/cards/<card_id>/technical-validation` | `{}` | validation technique automatique signée `machine` (201) |
| `POST /api/causal/cards/<card_id>/level` | `{requested_level, evidence?, validation_ids?, statement, uncertainty, signed_by}` | demande de niveau 1–3 : **201 accordée ou 409 refusée**, décision journalisée et rendue dans les deux cas |
| `POST /api/causal/cards/<card_id>/lower-level` | `{to_level, reason, signed_by, uncertainty}` | baisse de niveau tracée (201) |
| `POST /api/causal/aggregates` | `{pattern, threshold, occurrences, contrary_occurrences, statistics, conclusion?, uncertainty, signed_by}` | agrégat niveau 1 exploratoire (201) ; contraires obligatoires |
| `POST /api/causal/instrument-validity` | `{instrument, status, plafond_conclusion, limites, controles, protocol_ref, signed_by, ...}` | nouvelle entrée signée du registre (201) ; sans artefacts, rejetée |
| `POST /api/causal/cards/<card_id>/analysis-layers` | `{kind?, statement, signed_by, uncertainty, source_hashes?, situations?}` | couche d'analyse datée reliée par hash, sans réécrire la fiche (201) |
| `POST /api/causal/retro-cards` | `{source_experiment, source_artifacts, reference_kind, limits, behavior, initial_state, current_state, conclusion, uncertainty, ...}` | fiche rétrospective étiquetée niveau 0 (201) |

Détail : `docs/DETECTION.md`, `docs/ATTRIBUTION.md` et
`docs/VALIDITE_INSTRUMENTS.md` (registre, plafonds, refus étendu).


## Routes transversales (0.18, étendues 0.19)

- `GET /api/transversal/overview` — comptes séparés, statuts de
  vérification, usage journalisé des organes, chaînes transversales,
  registre d'anomalies déclarées (0.19).
- `GET /api/transversal/graph` — Identity Graph complet (nœuds,
  relations de filiation avec statuts, snapshots).
- `GET /api/transversal/audit/<instance_id>[?record=true]` — audit
  indépendant lecture seule (segments, chaîne unique, liaison,
  identity, provenance) ; `record=true` journalise l'audit dans la
  couche transversale append-only.
- `GET /api/transversal/discovery/<instance_id>?limit=N` — collecte
  multicanale lecture seule, source conservée, doublons référencés.
- `POST /api/transversal/policy/decide` — décision Policy Engine
  (refus par défaut, journalisée).
- `GET|POST /api/transversal/lifecycle/<instance_id>` — états séparés
  et transitions append-only.
- `GET /api/transversal/evidence` — dossier de preuves JSON
  (positifs et négatifs, manifeste SHA-256, anomalies déclarées).
  Non signé par l'API (aucune clé côté serveur) : **SHA-256 seul ne
  prouve pas l'authenticité**. Signature Ed25519 hors ligne :
  `python3 -m tools.sign sign-dossier|verify-dossier|sign-manifest|
  verify-manifest|keygen` (refus explicite sans clé).
- `GET /api/health` (0.19) déclare `chronos_v04` (alimentation aux
  points de cycle, historique antérieur non rétro-rempli) et
  `signature` (Ed25519 pur Python).
- Trajectoire d'instance : `chronos_v04.persisted_profiles`,
  `profile_history` ; `tick` rend `trajectory_persisted` et
  `mnemos_counts` ; `relations` rend `exchange_analysis`
  (recopie/distinct/ambigu) par message reçu.
