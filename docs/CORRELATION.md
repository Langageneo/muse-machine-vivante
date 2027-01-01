# Identifiant de corrélation commun (0.24)

Question de Parfait (31 décembre 2026) : suivre un même événement de
CHRONOS jusqu'à la décision cognitive et à l'action, sans confondre
succession temporelle et causalité — les organes forment-ils un
système intégré ou fonctionnent-ils côte à côte ?

## Schéma

- `correlation_id` (UUID) naît à chaque opération de vie dans
  `InstanceRuntime._begin` (interaction, mémoire, travail, décision,
  action, relation, avance du temps, sonde…) ; une opération
  imbriquée hérite du fil parent ; RELATION partage explicitement le
  même fil entre émettrice et destinataire. Un fait isolé hors
  opération reçoit son propre fil dans `_feed_fact`.
- Le fil traverse tous les organes alimentés par `_feed_fact` :
  journal chaîné, identity, provenance, CHRONOS, TDI-001 et
  TDI-002 quand l'opération l'alimente. Il est porté par les
  colonnes `correlation_id` / `causation_id` du journal (schéma v2,
  inclus dans le hash) et par le bloc `payload.correlation`
  (`version`, `operation`, `organs_fed`, note) recopié dans les
  payloads identity/provenance/CHRONOS/TDI. L'intention outbox porte
  aussi le `correlation_id`.
- `causation_id` désigne un événement journalisé antérieur, et
  `causation_kind` (bloc `payload.correlation`, réparations 0.25)
  dit honnêtement de quel lien il s'agit — la définition ne dépasse
  plus le mécanisme :
  - `declenchement_direct` : déclenchement direct prouvé par le
    code, événement construit depuis le contenu désigné (sortie
    modèle parsée ou rejetée au parsing → décision, action libre,
    mémoire auto-écrite, énoncé de soi, consolidation, message
    RELATION composé ; délivrance RELATION `sent` → `received`,
    dont la causation désigne l'événement d'envoi).
  - `precedent_intra_operation` : précédent événement journalisé de
    la même opération ; succession d'orchestration seulement,
    production non prouvée (ex. snapshot de soi → appel modèle).
  - `orchestration` : parent d'orchestration explicite posé par la
    machine (ex. `time_advanced` parent de `absence_detected` et
    `resumed_after_absence`) ; `parent_id` et `causation_id`
    coïncident alors, sans contradiction.
  - `null` : aucun événement désigné.
  Ces liens sont distincts de la succession (`revision` /
  `prev_hash`) et aucun n'est une causalité comportementale ou
  scientifique.
- Historiques : les événements antérieurs à 0.24 gardent leur hash
  v1 inchangé et portent `correlation_id = null`. Aucune
  reconstruction rétroactive n'est présentée comme un fil réel.

## Lecture

- `GET /api/visual/correlation?id=<correlation_id>` : fil complet,
  toutes instances confondues (RELATION incluse), moteurs traversés.
- Recherche plateforme : un `correlation_id` trouve ses événements.
- Détail d'événement dans la plateforme : bouton « Suivre le fil
  complet (temps → action) », succession et causation distinguées.

## Couverture honnête

Intégré par le fil : journal, identity, provenance, CHRONOS,
TDI-001/002 (via `_feed_fact`). Encore côte à côte : les écritures
internes propres à cognition (lignes mémoire du store), le profil
CHRONOS v0.4 persisté, la base Causal Trace et le transversal ne
portent pas encore le `correlation_id` dans leurs propres lignes ;
ils sont reliés par l'événement journalisé de l'opération, pas par
un fil porté en interne. Traçabilité seulement : aucun
comportement n'est scripté par ce mécanisme.
