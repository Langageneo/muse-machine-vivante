# NEO MUSE — Infrastructure transversale (0.18)

**Orientation validée par Parfait le 2026-12-30 au soir** : inspiration
SailPoint Agentic Fabric, pas copie de plateforme, pas six moteurs
autonomes. Une infrastructure transversale qui **observe et vérifie**
les moteurs scientifiques sans réécrire leurs histoires.

## Quatre garanties

1. **Provenance vérifiable** — chaque information conserve sa source ;
   une donnée calculée n'est jamais présentée comme observation brute
   (`nature: observed|computed|declared` sur chaque enregistrement).
2. **Filiation contestable** — cohérent ≠ authentifié. Les 55 clones
   de calibration restent `integrity_unverified` /
   `referentially_consistent` ; aucune réécriture historique.
3. **Résultats contradictoires** — l'Evidence Engine inclut anomalies,
   résultats négatifs et limites d'instruments.
4. **Non-mutation** — un audit ne modifie jamais les données examinées
   (SQLite `mode=ro`) ; une correction crée une nouvelle couche
   référencée (tables append-only de `transversal.sqlite`).

## Six capacités, cinq modules + cycle de vie

| Capacité | Module | Priorité | Contrat |
|---|---|---|---|
| IDENTITY GRAPH | `transversal/identity_graph.py` | P0 | identités, parents, clones, snapshots ; statut par relation |
| AUDIT ENGINE | `transversal/audit_engine.py` | P0 | chaînes segmentées + globale, liaison inter-segments, empreintes, manifestes ; vérification indépendante en lecture seule |
| DISCOVERY ENGINE | `transversal/discovery.py` | P1 | adaptateurs lecture seule par moteur, source originale conservée, déduplication sans effacement |
| POLICY ENGINE | `transversal/policy.py` | P1 | refus par défaut, RBAC+ABAC léger, autorisations temporaires, journal des décisions append-only |
| LIFECYCLE | `transversal/lifecycle.py` | P1 | état opérationnel ≠ expérimental ≠ conservation ; transitions append-only |
| EVIDENCE ENGINE | `transversal/evidence.py` | P1 | dossiers JSON+HTML reproductibles, positifs ET négatifs, manifeste SHA-256 vérifiable par un tiers |

Modèle de preuve commun : `transversal/evidence_model.py`
(`evidence_id, subject_id, source_engine, event_type, observed_at,
recorded_at` bitemporel, `source_reference, protocol_reference,
integrity{algorithm,hash}, verification_status, nature`).

Statuts communs : `verified / referentially_consistent / ambiguous /
incomplete / invalid / not_measured`, chacun émis avec la version du
vérificateur et la liste des contrôles effectivement exécutés.

## Doublons évités (capacités déjà présentes, réutilisées)

- `experiment/causal_trace.py` reste propriétaire des fiches, niveaux
  et validité d'instruments ; l'Evidence Engine les **cite**, ne les
  recalcule pas.
- `provenance/` reste le journal de provenance par instance ;
  l'Audit Engine le **vérifie** en lecture seule.
- `experiment/registry.py` reste la source des fiches d'instance ;
  l'Identity Graph **reconstruit les relations** depuis le registre,
  les configs et les journaux, sans écrire.
- `experiment/journal.py` reste le journal chaîné ; 0.18 ajoute la
  vérification globale et le schéma de clonage futur (continuation
  `prev_hash` + révisions), sans toucher aux historiques.

## Technologies

SQLite, UUID, SHA-256, adaptateurs Python, journal append-only,
interface web existante. **Écart documenté** : Ed25519 n'est ni dans
la stdlib Python ni dans les bibliothèques présentes sur la machine
(vérifié le 2026-12-30 : ni `nacl` ni `cryptography`) ; aucune
dépendance lourde ajoutée. Les manifestes sont hashés SHA-256 et
l'interface `sign_manifest()` refuse explicitement tant qu'aucune
bibliothèque Ed25519 n'est installée — jamais de fausse signature.
Pas de Kafka, Kubernetes ni Neo4j.

## Schéma de clonage futur (0.18)

Un clone créé en 0.18+ continue la chaîne du parent : son premier
événement propre porte `prev_hash = parent_journal_head` et la
révision suivante de celle du segment parent copié. Le fichier
journal du clone est alors valide comme **chaîne unique**
(`EventJournal.verify_global()`), et chaque segment reste vérifiable
séparément. Les 55 clones historiques ne sont pas réécrits : leur
statut reste `integrity_unverified`, liaison référentielle.

## Registre 0.18

Colonnes ajoutées par migration additive (aucune réécriture des
valeurs historiques) : `instance_kind`
(`material|source_reference`), `registered_at_real` (heure réelle
d'enregistrement ; `NULL` = inconnue pour les instances antérieures,
jamais inventée), `virtual_created_at` (naissance dans l'horloge de
l'instance), `operational_state`, `experimental_state`,
`conservation_state`. Comptes annoncés séparément : instances
matérielles + sources de référence.
