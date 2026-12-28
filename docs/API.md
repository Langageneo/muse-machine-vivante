# API JSON — Observatoire MUSE 0.11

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

## Actions

| Route | Corps | Effet |
|---|---|---|
| `POST /api/instances` | `{name, user_id?, model_id?, provider?, model_version?, clock_mode?, demo?, llm?}` | crée une instance (201) ; `llm` introduit une IA (voir ci-dessous) |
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

Les scores des candidats sont des nombres entre 0 et 1, 1 à 20 candidats,
`action_id` uniques. `kind` de mémoire : `preference`, `correction`,
`goal`, `project`, `experience`, `note`. `importance` : 1 à 5.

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
