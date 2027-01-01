# Corrélation commune MUSE 0.24 — rapport

## Correction 2026-12-31 (addendum, texte original inchangé dessous)

Suite à la validation indépendante du 2026-12-31
(`VALIDATION_CORRELATION_024_2026-12-31.md`), quatre affirmations
du texte original ci-dessous dépassent ce que le brut de
démonstration (`CORRELATION_024_DEMO_BRUT_2026-12-31.json`)
établit. Elles sont corrigées ici, sans réécriture silencieuse :
le texte original reste lisible tel qu'il a été livré.

1. **Timeouts 504 — « 3 timeouts 504 journalisés » : non établi
   ainsi.** Le rapport annonce 3 timeouts journalisés ; la note du
   brut en dit 2 (« 2 timeouts 504 journalisés avant reprise ») ;
   le brut ne préserve qu'**une seule** réponse 504, sans numéro
   de tentative, `call_id`, `event_id` ni `correlation_id` —
   donc non rattachable à un fil. Trois échecs sont inférables
   par succession des révisions, ils ne sont pas journalisés
   comme tels. Chiffres à retenir : **3 annoncés / 2 notés dans
   le brut / 1 préservé et non rattachable**.
2. **Triplet snapshot → appel → action sous un seul fil : non
   démontré par la démonstration.** Dans le brut (17 événements,
   13 fils), aucun fil ne traverse la trajectoire complète
   CHRONOS → snapshot → LLM → cognition → autonomie : CHRONOS
   seul, mémoire seule, snapshot+appel (rév. 12-13, échoué),
   appel+action (rév. 16-17, sans snapshot, bras present_only).
   L'affirmation « snapshot → appel modèle → action libre = un
   seul fil » décrivait le mécanisme de scope existant pour
   ask/decide/act_free, pas un triplet effectivement observé
   dans cette démonstration. La trajectoire n'y existe que comme
   succession de révisions.
3. **« Tick final : fil porté et vérifié dans les 6 bases » :
   absent du brut.** Le brut préservé ne contient pas ce tick ni
   la vérification dans les six bases (journal, CHRONOS,
   provenance, identity, TDI-001, cognition/TDI-002) ; le
   chiffrage « intégré par le fil (6 bases vérifiées sur le
   tick) » n'est donc pas vérifiable sur la pièce livrée. Ce qui
   est établi : fil hashé dans le journal et recopié en payload
   dans plusieurs organes ; absent des lignes propres de
   cognition, des ticks/profils CHRONOS, de Causal Trace et du
   transversal.
4. **`organs_fed` est déclaré, pas constaté.** La liste
   `payload.correlation.organs_fed` est une liste statique
   déclarée par le code, pas une preuve d'alimentation de chaque
   organe ; la couverture fraîche mesurée par la validation est
   inférieure au déclaré (interact → TDI-002 : 0 occurrence ;
   advance → chronos 2/3 ; genèse → identity 0). Lire
   `organs_fed` comme une déclaration d'intention du mécanisme,
   pas comme un constat par événement.

Statuts (grille 1 réparé et validé / 2 limite prouvée et
documentée / 3 non résolu), au 2026-12-31 : points 1 à 4
ci-dessus, **2 — limites démontrées et documentées par cette
correction** ; les réparations correspondantes (identifiabilité
des tentatives, scope des opérations composées, `organs_fed`
constaté) relèvent des chantiers 0.25 et ne sont pas revendiquées
ici. Aucune causalité scientifique n'est démontrée ni revendiquée
par ce rapport ni par cette correction : traçabilité technique
seulement.

---

Question de Parfait : suivre un même événement de CHRONOS jusqu'à la
décision cognitive et à l'action, sans confondre succession et
causalité ; organes intégrés ou côte à côte ?

## Construit

- `correlation_id` né à chaque opération de vie (`_begin`), hérité
  par les opérations imbriquées et composées (snapshot → appel
  modèle → action libre = un seul fil), partagé émettrice/
  destinataire en RELATION.
- Propagé à journal (colonnes + hash schéma v2), identity,
  provenance, CHRONOS, TDI-001, TDI-002 conditionnel, intention
  outbox. Bloc `payload.correlation` avec organes alimentés.
- `causation_id` : production mécanique intra-opération, distinct
  de la succession révision/prev_hash. Aucune causalité inférée.
- Historiques antérieurs : hash v1 inchangé, `correlation_id=null`,
  aucune reconstruction rétroactive.
- Lecture : `GET /api/visual/correlation?id=…`, recherche
  plateforme par correlation_id, fil cliquable dans le détail
  d'événement (succession ≠ causation, distinguées visuellement).

## Démonstration réelle (modèle réel, instance fraîche)

Instance `c8122f99-f201-434b-a894-161b22dee714`
« CORRELATION-024 — démonstration fil commun », Qwen2.5 1.5B Ollama.
Vie : genèse, interaction, mémoire, avance 2 jours (3 événements,
un fil, causation chaînée), travail créé, 3 timeouts 504
journalisés (snapshot+appel unifiés dès la reprise), livraison,
revue erreur → conséquence, action libre réussie
`ab601f68-ce66-4ed4-b761-9f0c7e0612ae` : llm_call → free_action,
causation explicite. Tick final : fil porté et vérifié dans les
6 bases (journal, CHRONOS, provenance, identity, TDI-001,
cognition/TDI-002). Brut :
`CORRELATION_024_DEMO_BRUT_2026-12-31.json`.

## Intégré ou côte à côte — chiffré

Intégré par le fil (6 bases vérifiées sur le tick) : journal,
identity, provenance, CHRONOS, TDI-001, cognition/TDI-002.
Encore côte à côte : lignes internes cognition (mémoires du
store), profil CHRONOS v0.4, base Causal Trace, transversal —
reliés par l'événement journalisé, fil non porté en interne.

## Vérification

336 tests verts, MANIFEST 151 fichiers conforme, health 0.24.0,
210 instances (208+2, +1 démonstration), publication préparée
`muse-0.24-paths.bin` (152 chemins, 0 secret/chemin local), non
poussée. Paire A/B et Compagne non touchées.
