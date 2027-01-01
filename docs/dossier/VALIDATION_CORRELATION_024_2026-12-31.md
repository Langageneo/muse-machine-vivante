# NEO MUSE — Validation indépendante de la corrélation commune 0.24

Mandat de Parfait du 2026-12-31 11h51 CET. Orientation validée,
robustesse à établir, aucun nouvel organe, aucun chantier
architectural nouveau, rien poussé sur GitHub.

Méthode : trois volets indépendants — (A) audit du brut de
démonstration en lecture seule, (B) inspection du code de
propagation, (C) tests de robustesse réels sur copies dédiées
(interruptions, kill -9, bases manquantes, restauration, rejeu).
Historiques vivants non modifiés ; digest des journaux protégés
A/B et Compagne identique avant/après. Bruts du volet C dans
`hidden_files/validation-correlation-024/`.

Distinctions tenues partout : corrélation (même opération) ≠
succession (revision/prev_hash) ≠ déclenchement technique ≠
causalité comportementale ou scientifique. Aucun niveau n'implique
le suivant.

## Verdict d'ensemble

Le fil est réel et hashé dans le journal, recopié en payload dans
plusieurs organes, absent des lignes propres de cognition, des
ticks/profils CHRONOS, de Causal Trace et du transversal.
Intégration transversale partielle : ni « tous intégrés », ni
« simplement juxtaposés ». La démonstration livrée ne porte pas
les affirmations les plus fortes du rapport 0.24 ; plusieurs
limites sont démontrées par test, une est grave et non résolue
(perte silencieuse de base). L'architecture n'est pas encore
pleinement opérationnelle.

## 1. Continuité du fil CHRONOS → snapshot → LLM → cognition → autonomie

Hypothèse : un même correlation_id traverse la trajectoire.
Résultat (brut, 17 événements, 13 fils, 17 event_id uniques,
prev_hash cohérent) : aucun fil ne traverse la trajectoire
complète. CHRONOS seul (rév. 4-6, causation chaînée), mémoire
seule, snapshot+appel (rév. 12-13, échoué), appel+action
(rév. 16-17, sans snapshot, bras present_only). La trajectoire
n'existe que comme succession de révisions.
Code : le scope composé n'existe que pour ask_llm,
decide_with_llm, act_free ; write_self_memory, state_self_model,
consolidation, RELATION (composition) et sondes fragmentent en
trois fils pour une opération vécue.
Statut : 2 — limite démontrée et documentée (démonstration) ;
3 — non résolu (fragmentation des opérations sans scope).

causation_id : mécanisme = précédent événement journalisé dans le
même fil (`_feed_fact`), sans validation d'existence ni de fil.
Parfois production directe réelle (parsing llm_call → free_action),
parfois succession d'orchestration étiquetée production
(snapshot → llm_call, advance_time où parent_id et causation_id se
contredisent). Le cas le plus net, RELATION sent → received, n'a
pas de causation_id. La définition déclarée est plus forte que le
mécanisme.
Statut : 3 — sémantique à corriger ou renommer honnêtement
« prédécesseur intra-opération ».

organs_fed est une liste statique déclarée, pas une preuve
d'alimentation ; couverture fraîche mesurée inférieure au déclaré
(interact → TDI-002 0 occurrence, advance → chronos 2/3, genèse →
identity 0). Statut : 3.

## 2. Trois timeouts 504

Brut : une seule réponse 504 préservée, sans numéro de tentative,
call_id, event_id ni correlation_id — non rattachable. Trois
échecs inférés par succession, non journalisés comme tels ;
rapport dit « 3 journalisés », note du brut dit 2, préservé : 1.
Chaque reprise naît sous un nouveau fil ; snapshot et appel en
fils séparés pour les deux premières tentatives. Aucun doublon
d'event_id, aucune action fille d'une tentative échouée ; mais
4 llm_call journalisés pour 1 complétion prouvée, compteurs sans
statut. Événements llm_call indiscernables succès/timeout dans la
projection.
Code : aucun retry sur timeout, attempts/latence journalisés en
succès seulement, aucune clé d'idempotence envoyée, aucun
identifiant provider conservé, statut « error » et non « inconnu ».
Le modèle a pu traiter malgré le timeout : rien ne permet de le
savoir ni de le réconcilier. Reprise opérateur = nouvel appel,
nouveau fil, sans lien retry_of ; double génération possible et
invisible.
Action finale : filiation événementielle exacte prouvée
(rév. 16 → 17, même fil, causation = event_id de l'appel) ;
déclenchement par le contenu de la sortie non prouvé dans le brut
(ni prompt, ni sortie, ni mapping) — co-création compatible.
Statut : 1 filiation événementielle ; 3 identifiabilité des
tentatives, statut inconnu, déclenchement par la sortie.

## 3. Cohérence des six bases — tests réels sur copies

- Migration/invariants : digest 33 événements v1 identique
  avant/après, correlation/causation null 33/33, aucun lien
  rétroactif, nouvelle écriture v2 chaînée. Statut 1.
  Nuance : ouvrir un ancien journal mute le fichier (colonnes),
  lignes et hashes inchangés ; null v2 ≠ antérieur à 0.24 sans
  schema_version. Le test historique existant ne crée aucun v1.
- Interruption entre écritures (injection + kill -9 réel) :
  outbox pending détectée, divergence_detected journalisée une
  seule fois, chaîne valide, aucun lien inventé. Mais divergence
  sous nouveau fil (fil d'origine introuvable par corrélation),
  orphelins identity/TDI-002 non réconciliés, health.ok=true
  malgré divergence. Statut 2.
- Exception en processus : intention marquée failed, pas de
  divergence à la réouverture malgré écritures partielles — moins
  visible qu'un crash. Hors outbox (tick, pause, profils,
  transversal…) : interruption sans signal. Statut 3.
- Retry après timeout : 2 interactions, 2 fils, aucune
  idempotence, double comptage ; TDI-002 compte 2 pour 1 message
  logique. Statut 2.
- Base manquante : cognition/chronos/tdi001/provenance recréées
  vides en silence, health ok ; identity erreur à l'usage ;
  experiment.sqlite renommée → nouvelle genèse fabriquée
  révision 1, health.ok=true, histoire disparue, organes
  orphelins. Causation orpheline fabriquée acceptée, verify
  valide. Statut 3 — le plus grave.
- Restauration : 3 fils restaurés exacts (event_id, révision,
  causation, hash), chaîne valide ; snapshot_created absent de la
  restauration. Statut 1, nuance documentée.
- Rejeu lecture seule : fil exact, hashes recalculés OK ; mais
  chemin de lecture non strictement ro (migration registre) et
  organs_traversed surdéclaré. Statut 2.
- Tests existants : 5 tests corrélation verts — ne vaut pas
  validation (aucun crash, base manquante, retry, restauration).

Atomicité : aucune transaction inter-bases ; outbox = détecteur,
pas reprise. Aucun code ne complète, défait, déduplique ou
compare les lignes d'organes au journal.

## 4. Organes côte à côte — recommandation

Principe : colonne seulement si garantie ou requête réelle ; le
levier décisif serait un intent_id pré-alloué porté par chaque
ligne avec unicité, permettant déduplication et réconciliation.
- Journal : porter (fait) + validation causation.
- Outbox : porter en colonne + event_id produit ; réutiliser le
  fil d'origine pour divergence_detected.
- Identity/provenance/TDI-001 : porter seulement avec intent_id ;
  corriger exceptions genèse/provenance externe (fil null v2).
- CHRONOS événements : ne plus perdre le bloc sur start/stop.
- TDI-002 : porter dans écritures directes ou supprimer doublon.
- Store cognition : porter correlation_id + intent_id (lignes qui
  entrent dans les contextes futurs, orphelines identifiables).
- Ticks v0.3, profils v0.4, Causal Trace, transversal, registre :
  référencer ou rester indépendants — agrégats et gouvernance ne
  sont pas des opérations de vie ; ne pas forcer.
- RELATION : scope complet composition → envoi → réception,
  causation réception = envoi, fil sur mémoire destinataire.
- Appels modèle : attempts/latence en erreur, statut inconnu,
  retry_of, identifiant provider si disponible.

## 5. Invariants

Vérifiés : aucun historique réécrit, aucun hash changé, aucune
corrélation rétroactive, v1 null, bruts consultables, A/B et
Compagne protégées (digest identique), sauvegardes avant
manipulation sur copies. Statut 1.

## Réponses aux cinq questions

1. Fiabilité technique : fil journal fiable et hashé ; fiabilité
   transversale partielle, déclaration d'organes surestimée.
2. Relations inter-organes : incomplètes — payload recopié, pas
   de référence ligne ↔ événement propre, fragmentation des
   opérations sans scope, trajectoire complète non traversée.
3. Reprises après erreur : intégrité du journal préservée, pas
   d'attribution fausse ; mais tentatives non identifiables,
   statut modèle inconnu non dit, double comptage possible.
4. Intégrés : journal (fort), identity/provenance/TDI-001/CHRONOS
   événements (payload), TDI-002 (conditionnel), outbox (faible).
   Reliés extérieurement : store cognition, ticks/profils CHRONOS,
   Causal Trace, transversal, registre — par événement ou
   identifiants métier, pour des raisons parfois légitimes.
5. Avant « pleinement opérationnelle » : corriger le rapport 0.24
   (504, triplet snapshot-appel-action, tick 6 bases absent du
   brut) ou compléter le brut ; identifiabilité des tentatives et
   statut inconnu ; sémantique causation honnête ; organs_fed
   constaté non déclaré ; scope sur toutes les opérations
   composées ; divergence rattachée au fil d'origine et health
   non-ok ; perte de base détectée, jamais fausse genèse ;
   validation causation orpheline ; idempotence ou retry_of ;
   test historique avec vraie fixture v1.

Aucune causalité scientifique n'est démontrée ni revendiquée par
cette validation : traçabilité technique seulement, influence
comportementale et causalité restent à établir par témoins,
ablations et comparaisons contrôlées.
