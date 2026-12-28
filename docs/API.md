# API JSON — Observatoire MUSE 0.9

Base locale : `http://127.0.0.1:8765` (loopback uniquement, contrôle
Host/Origin). Corps POST : objet JSON, 64 Ko maximum. Erreurs :
`{"error": {"code": "...", "message": "..."}}` avec codes 400/403/404/
405/409/413/500, jamais de stacktrace. Champs inconnus rejetés,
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
| `GET /api/instances/<id>/decisions?limit` | décisions (scores, rationale, preuves, modulation) |
| `GET /api/instances/<id>/deadlines` | échéances |
| `GET /api/instances/<id>/export` | export JSON complet de l'instance |
| `GET /api/ab` | runs A/B précédents (résumés) |
| `GET /api/ab/<run_id>` | rapport A/B complet |

## Actions

| Route | Corps | Effet |
|---|---|---|
| `POST /api/instances` | `{name, user_id?, model_id?, provider?, model_version?, clock_mode?, demo?}` | crée une instance (201) |
| `POST /api/instances/<id>/interact` | `{text, actor?}` | interaction journalisée, moteurs alimentés |
| `POST /api/instances/<id>/remember` | `{kind, content, importance?}` | mémoire persistée (201) |
| `POST /api/instances/<id>/decide` | `{query, candidates:[{action_id, description, present_relevance, history_relevance?, risk?, feasibility?, temporal_fit?}], use_history?}` | décision auditée |
| `POST /api/instances/<id>/correct` | `{decision_id, corrected_action, explanation}` | correction par action exacte |
| `POST /api/instances/<id>/deadline` | `{title, due_at, importance?}` | échéance TDI-002 (201) |
| `POST /api/instances/<id>/advance` | `{seconds?, hours?, days?}` | avance l'horloge virtuelle (absence/reprise journalisées dès 1 jour) |
| `POST /api/instances/<id>/tick` | `{}` | tick CHRONOS + trajectoire |
| `POST /api/instances/<id>/modulation` | `{enabled, max_bonus?}` | bascule modulation (kill-switch) |
| `POST /api/instances/<id>/snapshot` | `{label?}` | snapshot hashé (201) |
| `POST /api/instances/<id>/clone` | `{name?}` | clone isolé, nouvel UUID (201) |
| `POST /api/instances/<id>/pause` | `{}` | pause propre |
| `POST /api/instances/<id>/resume` | `{}` | reprise |
| `POST /api/ab` | `{base_instance_id, arms?, repetitions?, horizons_days?}` | run du protocole A/B (201) |

Les scores des candidats sont des nombres entre 0 et 1, 1 à 20 candidats,
`action_id` uniques. `kind` de mémoire : `preference`, `correction`,
`goal`, `project`, `experience`, `note`. `importance` : 1 à 5.

## Statiques

Liste blanche stricte : `/`, `/index.html`, `/app.js`, `/styles.css`.
Tout le reste (sauvegardes, données, traversal) renvoie 404.
