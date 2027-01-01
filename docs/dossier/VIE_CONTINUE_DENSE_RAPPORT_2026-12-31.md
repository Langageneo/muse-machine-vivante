# Vie continue dense — rapport de lancement

**Décision de Parfait (2026-12-31 14h35 CET) :** les deux — vie
continue et vie dense combinées. Préenregistrement hashé avant tout
appel modèle : `VIE_CONTINUE_DENSE_PREINREGISTREMENT_2026-12-31.md`
(SHA-256 `754c1e64451fac9dfa4b7a9d4be6283e53585087859f3c75fbb39719f587fafd`).

## Différence, en une phrase chacune

- **Vie continue** : le temps réel long — habitude, parole et tâches
  réelles en conversation continue, pas un événement suivi de vide.
- **Vie dense** : plusieurs instances, fils, tâches et relations en
  parallèle logique — une activité fréquente et visible.
- Combinées : une cohorte qui vit chaque heure, à plusieurs, dans le
  temps réel.

## Dispositif vivant

- 4 instances fraîches, horloge réelle, qwen2.5:1.5b Ollama,
  température 0, seed 42, objectifs de vie distincts, travail réel
  avec échéance à 7 jours chacune : Archiviste
  `220593ce-3aff-415f-915b-e1f9a8770a98`, Artisan
  `b2172d5d-e1f0-45f1-a594-fdc0f4213f9b`, Veilleuse
  `9dbd0d15-eb25-43d7-82ce-f3119769e0bb`, Correspondante
  `2a481d07-ad80-4f67-aaad-ced119ec2ba5`.
- 1 témoin à vie appauvrie (tick seul) :
  `7a7bbe54-7211-4175-9bcf-0cc9df7e6c71`.
- Cycle horaire durable `muse-vie-continue-dense-cycle` : une
  opération par instance vivante en rotation (conversation, action
  libre, relation, mémoire auto-écrite proposée, énoncé de soi),
  tick CHRONOS, appels sérialisés. Script :
  `scripts/vie_continue_dense.py` (dépôt) ; bruts de cycles
  conservés en interne.
- Paire A/B et Compagne relues intactes après lancement
  (11, 2 et 7 événements) ; jamais destinataires.

## Ce qui s'est réellement passé au lancement

- Cycle 1 interrompu par un redémarrage runtime en plein appel :
  divergence qualifiée par la machine, aucun lien inventé.
- Cycle 2 : 4 opérations modèle en échec `state_conflict` —
  **bug réel trouvé** : le heartbeat TDI-002 prenait le verrou
  runtime tenu pendant les appels longs (100 s+) en horloge réelle,
  le lease de 90 s expirait en plein appel. Réparé (heartbeat sans
  verrou runtime, le moteur a le sien), tests intégration+TDI-002
  verts (40), version 0.25.1, serveur redémarré.
- Cycle 3 réussi : Archiviste a **refusé de retenir** une mémoire
  (`self_memory_declined`, son choix journalisé), Artisan et
  Correspondante ont répondu en conversation, Veilleuse a énoncé
  son modèle de soi. Ticks partout, témoin tick seul.
- Laboratoire après lancement : 0.25.1, 215 instances,
  2 291 événements (contre 210 / 2 246 avant), visible au
  battement 5 s de la plateforme vivante (différences, mosaïque,
  fils).

## Rythme et limites honnêtes

- Latence modèle observée : 126–152 s par appel (512 tokens,
  sérialisé) ; un cycle complet ≈ 10 minutes. Rythme attendu :
  ~15–25 événements/heure pendant le cycle, calme réel entre
  cycles. Pas de mouvement seconde par seconde : ce serait
  fabriqué.
- Continuité architecturale vérifiée ; continuité fonctionnelle à
  observer sur des semaines ; aucune transformation revendiquée.
- Revue à 7 jours, puis décision du directeur. Publication :
  protocole, script et ce rapport dans `docs/dossier/`, push par
  l'agent principal avec carte d'approbation.
