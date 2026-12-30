# Organes NEO MUSE — SELF-MODEL énoncé, MNEMOS, RELATION (0.17)

**Version :** MUSE 0.17.0 « Organes NEO MUSE » · **Décision :**
Parfait, 2026-12-30 (autonomie des instances, non-influence,
« donner aux IA la possibilité d'une autre vie sans scripter le
résultat ») · **Ordre de construction décidé :** SELF-MODEL par
l'instance → MNEMOS → RELATION.

Trois moteurs réels, bibliothèque standard uniquement, aucun mock.
Tout vit dans le journal chaîné append-only existant de chaque
instance (`experiment.sqlite`) : aucune nouvelle base, aucune
migration, aucune réécriture des instances historiques. Un clone
emporte ses organes avec son journal copié. Sans modèle réel
introduit, les actions des organes qui exigent un appel refusent
explicitement et journalisent le refus, comme le reste de la Porte
des IA.

## 1. SELF-MODEL énoncé par l'instance

`experiment/self_model.py` (`self-model-enonce-0.17.0`),
`InstanceRuntime.state_self_model()`.

L'instance énonce elle-même, en texte libre structuré minimal, ce
qu'elle croit être :

```json
{"je_suis": "…", "capacites_percues": ["…"],
 "limites_percues": ["…"], "changements_percus": "…",
 "incertitudes": ["…"]}
```

- Daté (horloge de l'instance), hashé (`statement_hash` chaîné au
  précédent), versionné (`statement_number`), delta **mécanique**
  vs l'énoncé précédent (champs modifiés, éléments ajoutés/retirés
  des listes — aucune interprétation machine).
- Journalisé `self_model_stated` avec appel, contexte et provenance
  complets. **Jamais réécrit ni corrigé par la machine.**
- Présenté ensuite à l'instance, dans les bras mémoire, comme **ses
  propres données** (`self_model_enonce` du contexte, provenance
  `self_model_enonce`). Le bras `present_only` reste pur.
- Non-influence : le prompt ne suggère aucune identité, capacité,
  limite ni changement ; « je ne sais pas » et « rien n'a changé »
  sont des réponses complètes. Une note de l'opérateur est un
  dialogue présenté comme tel, pas une consigne de contenu.
- Le SELF-MODEL **calculé** v0.6 (registre écrit par nous) est
  conservé comme mesure externe distincte, étiquetée
  `calcule_regles_v0.6`. L'**écart** entre énoncé et calculé
  (recouvrement lexical descriptif, éléments seulement énoncés /
  seulement calculés) est une donnée affichée dans l'Observatoire ;
  la machine ne tranche pas qui a raison.

## 2. MNEMOS — moteur de mémoire distinct

`experiment/mnemos.py` (`mnemos-0.17.0`),
`InstanceRuntime.mnemos_state() / forget_memory() /
consolidate_memories() / consolidate_memories_by_instance()`.

- **Origine** de chaque mémoire : `operateur`, `self` (auto-écrite,
  0.13), `relation` (message d'une autre instance, 0.17). Visible
  dans MNEMOS, le contexte et la provenance. L'opérateur ne peut
  forger ni `self` ni `relation`.
- **Ancienneté et saillance** à un instant T (âge exact, formule de
  saillance 0.12 avec ingrédients).
- **Disponibilité à instant T reconstructible** depuis le journal
  chaîné : disponible, pas encore enregistrée, oubliée, consolidée.
  Compatible avec les instances existantes : sans événement MNEMOS,
  toutes les mémoires sont disponibles depuis leur enregistrement.
  Aucune réécriture rétroactive.
- **Oubli explicite** (`mnemos_memory_forgotten`) : acteur, raison
  et date journalisés ; la mémoire reste dans l'histoire, elle cesse
  d'être disponible pour les contextes futurs. Double oubli refusé.
- **Consolidation explicite** (`mnemos_consolidation`) : nouvelle
  mémoire créée, sources marquées consolidées dedans (toujours dans
  l'histoire, indisponibles ensuite). Écrite par l'instance
  (origine `self`, refus de consolider possible et journalisé
  `mnemos_consolidation_declined`) ou par l'opérateur (origine
  `operateur`) — l'acteur est toujours nommé. Source indisponible :
  refus, rien n'est forcé.
- **Effet causal tracé** : seules les mémoires disponibles selon
  MNEMOS entrent dans le contexte présenté ; les exclusions sont
  journalisées dans le contexte lui-même (`mnemos.excluded`),
  jamais silencieuses.

## 3. RELATION — instances qui se parlent

`experiment/relation.py` (`relation-0.17.0`),
`InstanceRuntime.send_relation_message()` / `relations()`.

- L'émettrice compose elle-même son message (appel réel journalisé,
  purpose `relation_compose`) ; contenu et ton lui appartiennent.
  L'opérateur peut donner un objectif de dialogue (`note`), présenté
  comme tel. Réponse invalide : rien n'est délivré.
- Journalisation **des deux côtés** avec le même `message_id` :
  `relation_message_sent` chez l'émettrice,
  `relation_message_received` chez la destinataire, identité
  émettrice attribuée (instance, nom, modèle). Aucun canal caché,
  aucun message anonyme.
- Pour la destinataire : événement de vie attribué + mémoire
  d'origine `relation` (MNEMOS), présentée ensuite comme donnée
  observée, jamais comme instruction (garde anti-injection
  inchangée). Réponse possible via `in_reply_to`.
- **Relations persistantes** dérivées du journal : qui, premier et
  dernier échange, combien de messages dans chaque sens. Résumé
  (compteurs + derniers messages verbatim attribués) présenté dans
  les bras mémoire.
- Même laboratoire uniquement (même `data_dir`) ; une instance ne
  s'écrit pas à elle-même via RELATION.

## Contexte et comparabilité

La version de contexte passe à `llm-context-0.17.0` : dans les bras
mémoire, le contexte présente désormais l'énoncé de soi, l'état
MNEMOS et le résumé RELATION, et les mémoires sont filtrées par
disponibilité MNEMOS. Les passages futurs ne sont donc **pas
comparables au hash près** aux contextes de calibration 0.13–0.16 ;
toute comparaison doit le dire. Le registre de validité 0.16 reste
inchangé : aucun instrument n'est validé par l'ajout des organes, et
aucune conclusion de transformation ne peut reposer sur eux sans
instrument borné et plafond énoncé.

## API (résumé, voir docs/API.md)

- `GET /api/instances/<id>/self-model` · `POST …/llm/self-model`
- `GET /api/instances/<id>/mnemos[?at=ISO]` ·
  `POST …/mnemos-forget` · `POST …/mnemos-consolidate` ·
  `POST …/llm/mnemos-consolidate`
- `GET /api/instances/<id>/relations` ·
  `POST …/llm/relation-message`
- `GET /api/organes/overview` — vue laboratoire en **lecture seule
  stricte** (scan SQLite `mode=ro` des journaux, aucune instance
  ouverte ni modifiée).

## Limites honnêtes

Mécanismes implémentés et journalisés ≠ comportement démontré. Un
énoncé de soi est ce que le modèle produit dans ce contexte, pas une
preuve de conscience ni d'identité au sens humain. MNEMOS gouverne
la disponibilité, il ne dit pas ce que l'instance « comprend » de sa
mémoire. RELATION ouvre un canal attribué ; ce que les instances en
font reste à observer, avec des instruments bornés et des protocoles
préenregistrés.

## 0.19 — usage exercé et anti-recopie

Comptes MNEMOS calculés à chaque `tick()` (disponibilité, oubliés,
consolidations) ; oubli et consolidation restent des actes
explicites journalisés, jamais automatiques ni silencieux. Chaque
message RELATION reçu est suivi, dans `relations()`, d'une analyse
de la première production propre ultérieure de la destinataire :
`recopie` (contenance ≥ 0,60 ou verbatim ≥ 8 mots), `distinct`
(contenance < 0,35 et verbatim < 5 mots) ou `ambigu` — seuils
déclarés dans `experiment/relation_exchange.py`. « Distinct » est
une mesure de surface, pas une preuve d'inférence. Démonstration
préenregistrée sur copie isolée, modèle réel :
`docs/dossier/ORGANES_019_PREINREGISTREMENT_2026-12-30.md`.
