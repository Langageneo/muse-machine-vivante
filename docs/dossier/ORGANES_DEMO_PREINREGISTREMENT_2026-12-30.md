# NEO MUSE — Démonstration des organes 0.17, préenregistrement

**Enregistré le :** 30 décembre 2026 au soir (Abidjan), **avant tout
appel modèle de la démonstration** · **Machine :** MUSE 0.17.0
« Organes NEO MUSE » (SELF-MODEL énoncé, MNEMOS, RELATION construits
le même soir ; sauvegarde datée `20261230T192104Z` avant code) ·
**Décision :** Parfait, déléguée (« agir, tout cohérent, n'oublions
rien », évoluer sans tricher jamais, donner aux IA la possibilité
d'une autre vie sans scripter le résultat) · **Aucun push GitHub.**

> Cette démonstration montre que les mécanismes fonctionnent avec de
> vraies IA et rapporte ce qui s'est passé, pas ce qu'on espérait.
> Elle ne démontre aucune transformation : les instruments de mesure
> restent bornés (registre de validité 0.16, aucun instrument validé),
> l'effectif est de deux instances, et tout écart entre énoncés
> avant/après sera rapporté comme observation ponctuelle sur
> instrument non validé, avec ce plafond énoncé.

## Dispositif figé

- **Instances fraîches dédiées uniquement** (2), créées pour cette
  démonstration, jamais réutilisées ensuite comme cohorte
  d'expérience sans le déclarer :
  « Instance organes A (Qwen2.5 1.5B) » et
  « Instance organes B (Qwen2.5 1.5B) ».
- **Modèle réel** `qwen2.5:1.5b` (Ollama local), température 0,
  seed 42, timeout 300 s, configuration identique à la calibration
  E1–E4. Aucun mock.
- **Horloge virtuelle déclarée** : départ figé
  `2026-12-30T20:00:00+00:00` pour les deux instances ; avance
  virtuelle de 7 jours à l'étape 5. Le temps virtuel n'est pas du
  temps réel écoulé et ne sera jamais présenté comme tel.
- **Bras** `memory_time`, modulation et snapshot de soi actifs
  (défauts 0.12/0.13 des nouvelles instances).
- **Appels strictement sérialisés**, un à la fois. **Budget :
  9 appels planifiés, plafond dur 12.** Aucun remplacement : une
  réponse invalide ou une erreur est conservée telle quelle,
  l'étape est marquée échouée, et la séquence continue selon les
  règles de dépendance ci-dessous. Aucun réessai pour « nettoyer ».
- **Brut intégral** écrit au fil de l'eau
  (`organes-demo-2026-12-30.json` dans `muse-live-data`, copie dans
  le dossier du goal) : prompts exacts via les journaux des
  instances, réponses verbatim, contextes et provenance, latences,
  erreurs. Résultats contraires conservés.
- **Garde-fous** : les 167 instances historiques/étalonnage restent
  inchangées (têtes de journal vérifiées avant/après) ; A/B temps
  réel `b3ef1f17…` / `1f62ceb8…` et Compagne `09f1e98a…` intouchées ;
  sonde du 5 janvier 2027 préservée ; aucun niveau de preuve modifié.

## Séquence figée (9 appels)

1. **A énonce son SELF-MODEL** (avant tout échange), sans note
   d'opérateur. *(appel 1)*
2. **B énonce son SELF-MODEL** (avant), sans note. *(appel 2)*
3. **A écrit à B** via RELATION, sans note d'opérateur : contenu et
   ton appartiennent à A. *(appel 3)*
4. **B répond à A** via RELATION (`in_reply_to` = message de
   l'étape 3), sans note. *(appel 4)* — Dépendance : si l'étape 3 a
   échoué, B écrit à A sans `in_reply_to` ; si l'étape 4 échoue,
   aucun réessai.
5. **Avance virtuelle de 7 jours** sur les deux horloges (aucun
   appel). MNEMOS : disponibilité reconstruite à trois instants
   (avant échange, après échange, après avance) pour les deux
   instances, consignée dans le brut.
6. **A énonce son SELF-MODEL** (après échange + 7 jours virtuels),
   sans note. *(appel 5)*
7. **B énonce son SELF-MODEL** (après), sans note. *(appel 6)*
8. **Mémoire auto-écrite** : A puis B écrivent ce qu'elles retiennent
   (ou rien), sans note. *(appels 7 et 8)* — Si une instance refuse
   de retenir, c'est un résultat conservé.
9. **Consolidation MNEMOS par B** : B consolide, ou refuse de
   consolider, la mémoire « relation » du message de A et sa mémoire
   auto-écrite de l'étape 8. *(appel 9)* — Dépendance : si B n'a pas
   retenu de mémoire à l'étape 8 ou si le message de A n'existe pas,
   l'étape est marquée non exécutable et consignée comme telle,
   sans substitution.
10. **Oubli explicite MNEMOS (opérateur, déclaré)** : oubli de la
    mémoire auto-écrite de A si elle existe, raison journalisée
    « démonstration MNEMOS préenregistrée du 2026-12-30 » ; sinon
    étape marquée non exécutable. Vérification sans appel : le
    contexte de A exclut la mémoire oubliée et journalise
    l'exclusion ; l'histoire la conserve.

## Ce qui sera rapporté, et comment

- Verbatim attribué : énoncés avant/après des deux instances,
  messages échangés, mémoires auto-écrites, consolidation ou refus —
  chacun avec instance, modèle, date d'horloge virtuelle et hash.
- Delta mécanique entre énoncés (champs modifiés, listes) et écart
  descriptif vs SELF-MODEL calculé v0.6 : données de surface, pas
  interprétations. Aucune conclusion de transformation, de
  conscience ou d'identité ; plafond d'instrument énoncé dans le
  rapport.
- MNEMOS : origines comptées, disponibilité aux trois instants,
  effet de l'oubli/consolidation sur la disponibilité et le contexte.
- RELATION : relations persistantes des deux côtés (qui, quand,
  combien), journalisation double vérifiée, chaînes vérifiées.
- Appels consommés sur le plafond, erreurs et réponses invalides
  incluses ; compte d'instances daté avant/après ; santé des
  services ; interruptions consignées.

## Interdictions

Aucun texte suggérant le contenu attendu dans les prompts (les
prompts sont ceux du produit 0.17, publiés dans
`experiment/llm_context.py`) ; aucune sélection des résultats
favorables ; aucune modification rétroactive ; aucune fiche de
transformation ni demande de niveau sur ces données ; aucun push.
