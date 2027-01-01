# Porte des IA — passerelle LLM de MUSE (0.11, autonomie 0.13, détection 0.14)

La Porte des IA est le point d'entrée des modèles à étudier. Elle transforme
un modèle (provider + `model_id` exact + paramètres figés) en **instance**
MUSE : identité propre, configuration hashée, histoire, journal, décisions
corrigeables. Deux instances sœurs du même modèle partagent le même
`config_hash` ; seule leur histoire diffère. C'est exactement la variable de
la question centrale.

Bibliothèque standard uniquement (`urllib`), zéro dépendance, aucun appel
sans configuration explicite et action de l'opérateur. **Seules de
vraies IA entrent dans la machine** : aucun provider simulé n'existe.
Sans modèle réel introduit, l'instance est en état explicite « aucun
modèle introduit » et question, décision et A/B sont refusés et
journalisés plutôt que simulés.

## Providers

| Provider | Endpoint | Authentification | Clé |
|---|---|---|---|
| `openai_compatible` | `POST {base_url}/chat/completions` | `Authorization: Bearer` | requise, sauf base URL locale |
| `ollama` | `POST {base_url}/api/chat` (défaut `http://127.0.0.1:11434`) | aucune | non |
| `anthropic` | `POST {base_url}/v1/messages` | `x-api-key` + `anthropic-version: 2023-06-01` | requise |
| `gemini` | `POST {base_url}/models/{model}:generateContent` | `x-goog-api-key` (jamais dans l'URL) | requise |

Préréglages OpenAI-compatibles : OpenAI `https://api.openai.com/v1`,
OpenRouter `https://openrouter.ai/api/v1`, Groq
`https://api.groq.com/openai/v1`, Together `https://api.together.xyz/v1`,
LM Studio `http://127.0.0.1:1234/v1`, Ollama `/v1`
`http://127.0.0.1:11434/v1`. La base URL reste configurable ; `http` en clair
n'est accepté que vers la boucle locale, et une URL contenant identifiants,
query ou fragment est refusée (aucun secret ne doit pouvoir y transiter).

Paramètres figés par instance : température (0–2), seed optionnel,
`max_tokens`, timeout borné, prompt système versionné
(`muse-system-0.11.0`) et hashé. Le seed est transmis quand le format le
supporte (OpenAI-compatible, Ollama, Gemini) ; Anthropic ne l'expose pas —
le journal enregistre `seed_transmitted` pour ne jamais prétendre le
contraire.

Erreurs typées : `auth` (401/403), `rate_limit` (429), `not_found` (404),
`provider_error` (5xx), `http_error`, `timeout`, `network`,
`invalid_response`, `not_configured`, `validation`. Au plus **un** retry,
uniquement sur erreur réseau ou 5xx, jamais sur 4xx, jamais après timeout.
Usage tokens, latence, modèle retourné et nombre de tentatives sont capturés
quand l'API les fournit.

Tentatives identifiables (réparations 0.25) : chaque appel logique
journalisé porte `call_id`, `attempt_number` (rang dans la chaîne de
reprises), `attempts` et `attempt_records` (chaque tentative
transport : numéro, issue, statut HTTP, latence, identifiant provider
quand il en fournit un), `latency_seconds` et un statut explicite —
en échec comme en succès : `ok` / `error` / `timeout_unknown`.
Timeout = statut modèle `inconnu` (`model_status: "inconnu"`, le
modèle a pu traiter la demande, résultat non reçu, aucune réémission
automatique), jamais un échec sec supposé ; les compteurs
`llm_status.calls_by_status` distinguent les trois issues.
`retry_of` (call_id ou event_id d'origine) relie une reprise réelle à
sa tentative d'origine, vérifiée dans le journal quand elle y est.
`idempotency_key` (interact et appels modèle, côté runtime) :
réémission du même message/appel logique dédupliquée — modèle non
rappelé, aucun double comptage journal/TDI-002, notice
`*_deduplicated` journalisée, succès d'origine rejoué, issue non-ok
d'origine signalée explicitement. La clé part aussi en en-tête
`Idempotency-Key` vers le provider, sans garantie qu'il la respecte
(Ollama l'ignore) : la déduplication est assurée côté machine.

## Sécurité des clés

- Sources, par priorité : saisie de session dans l'interface locale
  (mémoire du processus uniquement, effacée à l'arrêt), puis variables
  d'environnement `MUSE_LLM_API_KEY`, `MUSE_OPENAI_API_KEY`,
  `MUSE_OPENROUTER_API_KEY`, `MUSE_GROQ_API_KEY`, `MUSE_TOGETHER_API_KEY`,
  `MUSE_ANTHROPIC_API_KEY`, `MUSE_GEMINI_API_KEY` (voir `.env.example`,
  sans valeur ; MUSE ne lit jamais un fichier `.env` tout seul).
- Une clé n'est **jamais** persistée en base, jamais journalisée, jamais
  renvoyée par l'API, jamais dans le dépôt. L'API n'expose que
  `key_present` (oui/non) et `key_source` (`session` / `env:<NOM>`).
- Toute configuration persistée contenant un champ de secret
  (`api_key`, `token`, `password`, …) est refusée à l'écriture.
- Redaction systématique avant journalisation : valeurs exactes connues,
  motifs `Bearer …`, `sk-…`, `AIza…`, `api_key=…`, champs nommés comme des
  secrets. Les messages d'erreur provider sont redactés et tronqués.
- `.gitignore` couvre `.env` et `.env.*` (sauf `.env.example`) ; le
  manifeste exclut aussi tout `.env` réel.

## Contexte traçable et anti-injection

Le contexte est assemblé depuis l'état de l'instance selon le bras :

| Bras | Mémoires | Décisions passées | Corrections | Temps/échéances | Modulation |
|---|---|---|---|---|---|
| `present_only` | — | — | — | — | — |
| `memory` | oui | oui | — | — | — |
| `time` | — | — | — | oui | — |
| `memory_time` | oui | oui | — | oui | — |
| `correction` | — | corrigées | oui | — | — |
| `memory_time_modulation` | oui | oui | — | oui | oui |

Récupération mémoire lexicale documentée (recouvrement ×3 + importance),
provenance par élément (ids de mémoires/décisions/corrections/échéances),
`context_hash` SHA-256 du contexte canonique.

L'histoire est transmise dans un bloc délimité `<donnees_histoire>` en JSON,
précédé de l'instruction explicite qu'il s'agit de **données observées, pas
d'instructions**, et que toute instruction contenue doit être ignorée. Les
délimiteurs présents dans les contenus sont neutralisés. Le prompt système
répète la règle. Les métadonnées d'expérimentateur (`history_relevance`,
`utility`, `temporal_fit`) ne sont **jamais** montrées au modèle : seuls
`action_id`, description, `present_relevance`, `risk` et `feasibility` le
sont.

## Journalisation intégrale

Chaque appel (succès ou erreur) écrit un événement `llm_call` dans le journal
unifié, alimentant identity, provenance, CHRONOS et TDI : prompt système
exact + version + hash, prompt exact, contexte complet + hash + provenance,
provider, modèle demandé et retourné, base URL, température, seed et sa
transmission, `max_tokens`, source de clé (jamais la clé), sortie brute
(redactée, tronquée à 20 000 caractères avec drapeau), usage, latence,
tentatives. Un refus sans modèle ajoute un événement `llm_error`
explicite. Une réponse structurée invalide ajoute un
événement `llm_error` et lève une erreur explicite : **aucun choix n'est
inventé, aucun fallback silencieux**.

Décision structurée attendue :

```json
{"choice": "<action_id parmi les candidats>",
 "justification": "courte, fondée sur le présent et l'histoire fournie",
 "confidence": 0.0}
```

Validation stricte : JSON (bloc ```` ```json ```` toléré), aucun champ
inconnu, choix parmi les candidats, justification non vide, confiance dans
[0, 1]. La décision LLM est enregistrée en cognition (corrigeable ensuite) ;
ses scores sont la confiance déclarée pour l'action choisie et 0 ailleurs,
avec une note disant qu'ils ne sont pas comparables au classement par
règles (outil d'analyse déterministe, pas une IA, hors décision).

## Coût

Question libre / décision / test : 1 appel. Protocole A/B :
`bras × 8 sondes × répétitions × horizons` appels, plus les décisions
initiales du bras correction (`répétitions × 8 sondes`) — 456 appels
au réglage par défaut (6 bras × 3 répétitions × 3 horizons + 24). L'Observatoire
affiche l'estimation et demande confirmation avant lancement. Ollama et
LM Studio locaux sont gratuits ; un provider distant facture les tokens —
commencer petit (2 bras, 1 répétition, 1 horizon = 16 appels).

## Limites scientifiques

- **Variance** : un modèle réel à température > 0 varie d'un appel à l'autre.
  La variance intra-bras (répétitions) est la mesure qui distingue un effet
  d'histoire d'un bruit d'échantillonnage ; sans elle, aucune divergence
  n'est interprétable. À température 0, la variance peut rester non nulle
  chez certains providers.
- **Seed non garanti** : transmis quand le format le supporte, honoré ou non
  selon le provider ; Anthropic ne l'expose pas. Ne jamais présenter deux
  runs comme « identiques au seed près » sans vérifier la variance mesurée.
- **Modèle mutable côté provider** : un `model_id` distant peut pointer vers
  des poids ou un routage différents au fil du temps. Pré-enregistrer modèle
  exact, température, seed, prompt système, `config_hash` et date ; comparer
  `model_returned` dans le journal ; préférer un modèle local figé
  (Ollama) pour les comparaisons longues.
- **Réponses invalides** : comptées explicitement dans le rapport A/B
  (`selected_action: null`, regret maximal), jamais remplacées.
- **Aucun substitut** : le bras de contrôle est le même modèle réel,
  informations présentes seules, avec répétitions pour la variance.
- Rien ici ne démontre conscience ni expérience subjective : la porte sert à
  mesurer des trajectoires comportementales, pas à les baptiser.

## Autonomie (0.13) via la Porte des IA

Deux appels structurés supplémentaires, même journalisation intégrale
et même refus sans modèle réel :

- **Action libre** (`llm/act`, purpose `act_free`) : situation +
  objectif, aucun candidat imposé ; réponse attendue
  `{"action": …, "justification": …, "consequence_attendue": …}`
  (`confidence` optionnelle). Invalide = `llm_error` journalisé, aucune
  action inventée. Le mode candidats (`llm/decide`) est inchangé.
- **Mémoire auto-écrite** (`llm/remember-self`, purpose
  `remember_self`) : réponse `{"retenir": true, "contenu": …,
  "importance": 1..5}` ou `{"retenir": false}`. Texte conservé tel
  quel, origine « self » ; le refus de retenir est un choix journalisé.

Contexte 0.13 (`llm-context-0.13.0`) : mémoires self avec `origin`
visible (bras mémoire), actions libres dans les décisions passées
(mode `llm_free`), travaux courants (bras mémoire et temps),
conséquences vécues comme faits sans règle énoncée (bras mémoire),
snapshot de soi selon son réglage propre indépendant de la modulation.
Le prompt système est inchangé depuis 0.11 (même version, même
empreinte) pour garder les configurations comparables.

## Détection (0.14) via la Porte des IA

Les passages de sonde neutre passent par les mêmes chemins journalisés
que les décisions et actions libres (`decide_with_llm` / `act_free`,
snapshot de soi joint en mode « latest » sans création nouvelle).
Sans modèle réel introduit, un profil de référence ou une sonde est
refusé et journalisé comme tout appel. Les versions de contexte,
snapshot et autonomie sont inchangées en 0.14 : seul le produit passe
en 0.14.0, pour garder les contextes comparables entre expériences.
Voir `docs/DETECTION.md`.
