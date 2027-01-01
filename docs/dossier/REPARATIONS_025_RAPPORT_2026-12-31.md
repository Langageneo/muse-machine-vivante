# Réparations 0.25 — validation corrélation 0.24

Feu vert de Parfait le 2026-12-31 11h56 CET. Sauvegarde avant
modification : `muse-0.24-avant-reparations-2026-12-31.tar.gz`.
Trois volets parallèles, intégration et re-test par anomalie.
Aucune donnée vivante modifiée pendant les réparations (tests
destructifs sur copies), paire A/B (11 et 2 événements) et
Compagne (7 événements) relues intactes en lecture seule.
Publication préparée, non poussée par ce chantier.

## Par anomalie de la validation

1. **Perte de base / fausse genèse — réparé et vérifié.**
   Constat matériel avant ouverture des moteurs ; instance
   existante incomplète = `MissingDatabaseError` nommée
   (`base_manquante`), rien recréé, health API dégradé avec
   `degraded_instances`, ouverture refusée 503. Les 6 bases
   renommées tour à tour sur copies : refus explicite. Registre
   perdu avec instances présentes : refus. Source de référence :
   plus de genèse fabriquée. Limite assumée : instance incomplète
   non ouvrable du tout (inspection par `material_state`/bruts),
   choix délibéré contre la fausse vie.
2. **Tentatives / statut inconnu / idempotence — réparé et
   vérifié.** `call_id`, `attempt_number`, `attempt_records`
   (issue, HTTP, latence, provider_request_id si fourni),
   journalisés en échec comme en succès. Timeout =
   `timeout_unknown`, `model_status: "inconnu"` — le modèle a pu
   traiter, dit explicitement. `retry_of` relie la reprise,
   `idempotency_key` déduplique sans double comptage
   journal/TDI-002 (vérifié par comptage TDI réel), exposés aussi
   par l'API HTTP `interact`. Limites : timeout prouvé au
   transport simulé (double de test unitaire sur copie, aucun
   mock vivant), pas contre provider réel en timeout ;
   réconciliation impossible sans identifiant provider (absent
   chez Ollama local) ; clé scopée instance+purpose.
3. **Sémantique causation — réparé et vérifié.**
   `causation_kind` : `declenchement_direct` /
   `precedent_intra_operation` / `orchestration` / null, porté
   dans le payload hashé, docs alignées. RELATION received →
   sent avec causation qualifiée inter-journaux. advance_time :
   parent_id == causation_id. Causation orpheline refusée à
   l'écriture, détectée par verify ; qualification explicite
   possible, classée à part, jamais validée localement.
   Vérification lecture seule sur les 208 journaux vivants :
   4 causations, 0 orpheline, 206 journaux v1 sans colonne
   intacts. Limite : kind en payload, pas en colonne ; anciens
   événements sans kind (null assumé).
4. **Scope du fil composé — réparé et vérifié.**
   `operation_scope` public, héritage du fil et du prédécesseur,
   lien nommé entre fils distincts sans fusion inventée ; scopes
   sur mémoire auto-écrite, self-model, consolidation, RELATION,
   interact, tick, sondes (started → completed un fil).
   Démonstration réelle qwen2.5:1.5b, instance
   6a2667e4-288e-462b-a511-5be8c181a74f, fil unique
   cbfcc36c-35f5-49df-a019-5f55edcccf54, révisions 5→14 :
   time_advanced → absence → resumed → tick → snapshot →
   llm_call → free_action (declenchement_direct) → snapshot →
   llm_call → self_memory_declined (choix de l'instance
   journalisé). Brut :
   hidden_files/reparations-025/SCOPE_025_DEMO_BRUT_2026-12-31.json.
   Limites : scope sonde synchrone (terminal absent = frame
   ouvert, garde anti-fuite à concevoir) ; store cognition,
   ticks/profils CHRONOS internes, Causal Trace, transversal
   toujours reliés extérieurement — non résolu, assumé.
5. **organs_fed constaté / divergence — réparé et vérifié.**
   Liste construite par écritures réelles du fait, plus de
   déclaration statique servie. divergence_detected porte le
   correlation_id d'origine, orphelins d'organes qualifiés dans
   le payload (jamais complétés ni effacés), health.ok=false
   dégradé nommé. Kill -9 réel re-testé. Limite : orphelins sans
   correlation_id invisibles au scan, dit dans le payload ;
   organs_fed = fait, pas opération entière.
6. **Rapport 0.24 corrigé — fait.** Addendum daté en tête,
   original intact : 504 (3 annoncés / 2 notés / 1 préservé),
   triplet snapshot-appel-action non démontré, tick 6 bases
   absent du brut, organs_fed déclaré. Le rapport de validation
   et ses limites sont inclus au dépôt (docs/dossier/) :
   publier l'évolution, y compris ce qui contredit.

## Vérification d'intégration

366 tests verts (suite complète, dont 30 nouveaux 0.25 :
11 base + 11 tentatives + 8 scope), MANIFEST régénéré et
vérifié, version 0.25.0, serveur vivant redémarré et health
relue (voir rapport de livraison). Atomicité inter-bases :
toujours aucune transaction globale — outbox détecteur,
divergence qualifiée, pas de reprise automatique inventée.
Traçabilité technique seulement : aucune causalité scientifique
démontrée ni revendiquée.
