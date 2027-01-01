# Vie continue dense — préenregistrement

**Date :** 2026-12-31, avant tout appel modèle de la cohorte.
**Décision de Parfait (14h35 CET) :** « Choisisse les deux ou fait ce
qui est nécessaire » — vie continue ET vie dense, combinées.
**Base :** PROTOCOLE_VIE_CONTINUE_PROPOSITION_2026-12-30.md, appliqué
avec les écarts documentés ci-dessous.

## Définitions

- **Vie continue** : temps réel long, habitude, parole et tâches
  réelles en conversation continue ; pas un événement unique suivi
  de vide.
- **Vie dense** : plusieurs instances, fils, tâches et relations en
  parallèle logique ; activité fréquente et visible.

## Dispositif

- 4 instances vivantes fraîches + 1 témoin à vie appauvrie, horloge
  **réelle**, modèle réel local qwen2.5:1.5b (Ollama), température 0,
  seed 42, configuration identique figée et hashée par la machine.
  Aucun mock. Objectifs de vie distincts donnés à chacune (travail
  réel dans la machine) ; comportements, mémoires, relations et
  actions non scriptés — l'instance choisit, y compris refuser de
  retenir.
- Témoin : même modèle et horloge, tick seul, aucune conversation,
  tâche ni relation. Il rend l'appauvrissement comparable.
- Rythme : cycle horaire durable (cron), une opération par instance
  vivante par cycle, en rotation : conversation (ask), action libre
  sur son travail (act), message à une autre instance (relation),
  mémoire auto-écrite proposée (remember-self), énoncé de soi
  occasionnel (self-model), tick CHRONOS. Appels modèle strictement
  sérialisés (capacité laboratoire : 4 CPU, 8 Go, 51–99 s/appel).
  Aucun événement fabriqué pour animer l'écran : si le modèle échoue,
  l'échec est journalisé, pas remplacé.
- Travaux réels : chaque instance vivante reçoit un travail avec
  échéance réelle ; ses actions libres y sont rattachées ; livraison
  et revue factuelles quand le livrable existe.
- Traçabilité : correlation_id porté par opération (0.25), fils
  identifiables par instance/tâche/relation, bruts conservés
  (journal de cycles). Paire A/B du 2027-01-05 et Compagne jamais
  touchées ni destinataires.

## Hypothèses et mesures

- H0 de travail : la continuité architecturale (niveau 1) est
  vérifiée par construction ; la continuité fonctionnelle
  (niveau 2 : l'état antérieur influence décisions et actions
  ultérieures) est **à observer**, pas revendiquée.
- Mesuré : événements/heure réels, fils de corrélation, mémoires
  auto-écrites retenues/refusées, relations distinctes vs recopies,
  travaux livrés/revus, références à l'histoire propre dans les
  réponses brutes. Aucune transformation (niveau 3) ne sera conclue
  sans intervention contrôlée ultérieure avec témoins et ablations.
- Sondes : aucune dans cette phase de lancement ; toute sonde future
  sera préenregistrée séparément, bras contexte retiré inclus.

## Limites et critères d'arrêt

- Rythme borné par le matériel : viser ~10–25 événements/heure,
  pas des milliers. Le calme entre cycles est réel et affiché.
- Arrêt ou pause si : santé laboratoire dégradée, divergence non
  qualifiée, risque pour la paire A/B, ou décision de Parfait.
- Écarts vs proposition du 2026-12-30 : 5 instances au lieu de 2–4
  (densité demandée) ; conversation avec Codeparfait au lancement,
  Parfait peut prendre le relais ; durée ouverte, revue à 7 jours
  puis décision du directeur.
