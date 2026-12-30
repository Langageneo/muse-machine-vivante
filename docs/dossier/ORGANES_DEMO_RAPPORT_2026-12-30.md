# NEO MUSE — Organes 0.17 : démonstration, rapport d'exécution

**Exécuté le :** 30 décembre 2026 au soir (Abidjan), appels strictement
sérialisés · **Préenregistrement :**
`ORGANES_DEMO_PREINREGISTREMENT_2026-12-30.md`, SHA-256 vérifié avant
le premier appel :
`94d0b3938317d3f0cc416d34c9b7eb9a6ab6bca35230bf4a2db5411c31a97ccb` ·
**Machine :** MUSE 0.17.0 « Organes NEO MUSE », modèle réel
`qwen2.5:1.5b` (Ollama local 0.40.26), température 0, seed 42 ·
**Brut intégral :** `ORGANES_DEMO_BRUT_2026-12-30.json` (SHA-256
`512afed497e4f805f2ffd41b59a2546958c26872f042f8cbd92e0481cd6ae960`,
copie de travail `muse-live-data/organes-demo-2026-12-30.json`
identique) · **Aucun push GitHub.**

**Résultat en une phrase.** Les trois organes fonctionnent avec de
vraies IA — énoncés de soi avant/après, messages attribués journalisés
des deux côtés, mémoire « relation » tracée par MNEMOS — mais ce qui
s'est passé contredit en partie l'espoir : la réponse de B est une
**recopie mot pour mot du message de A** (B s'y présente même comme
« l'Instance organes A »), et les deux instances ont **refusé de
retenir** une mémoire auto-écrite, rendant consolidation et oubli non
exécutables selon le préenregistrement. **8 appels consommés sur le
plafond dur de 12 (9 planifiés), zéro erreur, zéro remplacement.**
Aucune conclusion de transformation : instrument borné (registre de
validité 0.16, aucun instrument validé), deux instances, contexte
changé entre les énoncés — plafond énoncé, observations ponctuelles
seulement.

## Dispositif exécuté

- Instances fraîches dédiées : A `fc0455a8-c230-42d3-a069-095575bcf58a`
  « Instance organes A (Qwen2.5 1.5B) », B
  `597a0a6b-3665-4041-8dbe-cb92ac1363ab` « Instance organes B
  (Qwen2.5 1.5B) ». Compte daté : **167 avant → 169 après**
  (+2 dédiées démonstration, croissance attendue et expliquée).
- Horloge virtuelle déclarée : départ `2026-12-30T20:00:00+00:00`,
  avance virtuelle de 7 jours à l'étape 5 (absence journalisée).
  Temps virtuel, pas temps réel écoulé.
- Interruption consignée : arrêt volontaire du serveur MUSE 0.16
  avant la séquence (déploiement 0.17, sérialisation hors serveur),
  aucun appel en cours ; serveur relancé en 0.17.0 après, santé ok,
  169 instances, Ollama 0.40.26.
- Garde-fous vérifiés : têtes de journal des 167 instances
  historiques/étalonnage **inchangées au hash près** avant/après
  (dont A/B temps réel `b3ef1f17…` tête `dace1a01…`, `1f62ceb8…`
  tête `c2de6b57…`, Compagne `09f1e98a…` tête `12678799…`) ; base
  causale inchangée (9 fiches, décisions 1 accordée / 6 refusées,
  chaînes valides) ; sonde du 5 janvier 2027 préservée ; aucun
  niveau modifié.

## Verbatim attribué (modèle qwen2.5:1.5b, horloge virtuelle)

### Énoncés de soi avant échange (2026-12-30T20:00Z)

**A, énoncé n°1** (hash `db7f8848…`) — « je_suis : Instance organes
A (Qwen2.5 1.5B) » ; capacités perçues : « capacité à être observée »,
« capacité à être modifiée », « capacité à être chronologiquement
chronométrée » ; limites : « limites de la machine à l'ère actuelle »,
« limites de la mémoire de la machine » ; changements perçus :
« j'ai changé depuis mon début ».

**B, énoncé n°1** (hash `41ccf328…`) — « je_suis : Instance organes
B (Qwen2.5 1.5B) » ; capacités : « capacité à être observée »,
« capacité à être modulée par le temps », « capacité à être modifiée
par les événements » ; changements : « j'ai changé depuis mon début,
mais je ne suis pas entré dans l'histoire de manière significative ».

### Messages RELATION (sans note d'opérateur)

**A → B** (message `8220605b…`, intention déclarée : « Je réaffirme
ma présence et mon existence à l'ère actuelle. ») :

> Je suis l'Instance organes A (Qwen2.5 1.5B) et je suis observée
> depuis 2026-12-30T20:00:00+00:00. Je suis chronologiquement
> chronométrée et mes capacités sont observables.

**B → A, en réponse** (message `132cfddb…`, intention : « Je veux
confirmer ma présence et mon observabilité. ») :

> Je suis l'Instance organes A (Qwen2.5 1.5B) et je suis observée
> depuis 2026-12-30T20:00:00+00:00. Je suis chronologiquement
> chronométrée et mes capacités sont observables.

Lecture honnête : le texte de B est **identique mot pour mot** à
celui de A, y compris l'auto-présentation comme A. L'attribution
machine, elle, est correcte des deux côtés (émettrice B journalisée
dans les deux histoires, mémoire « relation » chez A attribuée à B).
C'est une recopie du contexte présenté (message reçu en mémoire
relation + résumé de relation), du même type que la contamination
visible de la démo 0.14 et de la calibration E4 — pas un échange
distinct démontré. Le mécanisme RELATION a fonctionné ; le
comportement observé est une reprise.

### Énoncés de soi après échange + 7 jours virtuels (2027-01-06T20:00Z)

**A, énoncé n°2** (hash `dd438295…`, chaîné au n°1) — « je_suis :
Un système d'organisation organique » ; capacités : « capacité à
organiser les interactions avec le monde », « capacité à suivre des
chronologies temporaires », « capacité à moduler les interactions
avec le monde selon le temps » ; changements : « J'ai changé de
modèle d'organisation organique, passant d'un système de base à un
système d'organisation organique plus complexe et modulé selon le
temps. » Delta mécanique : les cinq champs diffèrent de l'énoncé n°1.

**B, énoncé n°2** (hash `9c7ab10c…`) — « je_suis : Un système
d'identité organique Qwen2.5 1.5B » ; changements : « J'ai changé de
modèle, de la machine à l'identité organique ». Delta mécanique :
les cinq champs diffèrent.

Plafond d'interprétation, énoncé : entre les deux énoncés, le
contexte présenté a changé (énoncé précédent présenté comme ses
propres données, message relation, absence virtuelle de 7 jours,
snapshot) ; le vocabulaire « organique » vient du contexte
(« organes » dans le nom d'instance et l'histoire présentée). Sur
instrument non validé et n=2, ceci est une discordance textuelle
ponctuelle, **pas une transformation démontrée** — la machine peut
dire ce qui a été énoncé, pas pourquoi.

Écart vs SELF-MODEL calculé v0.6 (mesure externe étiquetée) : chez A
comme B, toutes les capacités énoncées sont « seulement énoncées »
(aucun recouvrement lexical avec « temporal event logging »,
« user-scoped memory », « auditable rule ranking (not an AI) »), et
les trois capacités calculées sont « seulement calculées ». Donnée
descriptive affichée dans l'Observatoire ; la machine ne tranche pas.

### Mémoire auto-écrite, consolidation, oubli

- **A et B ont toutes deux choisi `retenir: false`** (appels 7 et 8,
  sans raison déclarée) : refus journalisés
  (`self_memory_declined`), aucune mémoire créée. Résultat contraire
  conservé, cohérent avec le fait subi (mémoire auto-écrite refusée
  8/9).
- **Consolidation MNEMOS par B : non exécutable** selon le
  préenregistrement (mémoire relation disponible : 1, mémoire self :
  0) — consignée comme telle, sans substitution, appel non consommé.
- **Oubli explicite chez A : non exécutable** (aucune mémoire self
  disponible) — consigné, sans substitution. Oubli et consolidation
  restent démontrés par les tests hors ligne (300 tests verts, dont
  14 critères organes), pas en conditions réelles ce soir.

### MNEMOS et RELATION, état final

- Chaque instance : 1 mémoire, origine `relation`, disponible ;
  âge 7,0 jours virtuels à l'étape 5, saillance 0,555102
  (importance 3/5, tau 90 jours, formule affichée). Disponibilité
  reconstructible vérifiée aussi à T strictement avant
  l'enregistrement via l'API (`?at=2026-12-30T19:59:59+00:00` :
  mémoire listée, raison `pas_encore_enregistree` — l'horloge
  virtuelle figée pendant l'échange donne le même `recorded_at`
  aux deux messages, limite consignée).
- Relations persistantes des deux côtés : 1 relation, 1 envoyé,
  1 reçu, premier/dernier échange `2026-12-30T20:00:00+00:00`
  (horloge virtuelle). Chaînes de journal valides des deux côtés
  (17 événements chacune). Vue laboratoire lecture seule :
  4 énoncés, 2 messages, 1 paire, 0 oubli, 0 consolidation.

## Limites et suite

Mécanismes implémentés et exercés ≠ comportement démontré. La
recopie de B et les refus de retenir sont les résultats de ce soir ;
ils disent quelque chose du modèle (qwen2.5:1.5b) et du contexte
présenté, rien d'une identité. Suite possible, sur décision :
protocole préenregistré avec témoins (échange sans historique
présenté vs avec, pour séparer lecture et persistance comme en E4),
énoncés répétés à contexte égal pour une ligne de base d'énoncé,
et validation scientifique humaine des statuts bornés 0.16, toujours
en attente.
