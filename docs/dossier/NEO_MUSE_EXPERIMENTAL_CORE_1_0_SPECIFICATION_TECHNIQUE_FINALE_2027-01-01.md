# NEO MUSE — Experimental Core 1.0
## Spécification technique finale (documentaire — aucun développement autorisé)

**Date :** 2027-01-01 · **Version :** spécification 1.0
**Décision formelle de Parfait (2027-01-01) :** conception générale approuvée,
spécification technique détaillée à compléter, **développement NON autorisé**,
étape A non autorisée, paire A/B du 2027-01-05 et Compagne protégées.
**Principe :** MUSE ne doit pas confirmer les hypothèses de son concepteur ;
il doit pouvoir les contredire, détecter ses propres erreurs et reconnaître
« je ne sais pas » comme sortie de première classe.

### Signalement honnête — code écrit avant le STOP
Avant l'arrivée du STOP, un chantier de construction avait été lancé sur la
base d'une approbation ensuite corrigée par la décision formelle ci-dessus.
Fichiers écrits dans `experimental_core/` du dépôt de code, **non déployés,
non intégrés au runtime, laboratoire vivant inchangé en 0.25.1, 215
instances, vie continue dense non perturbée** : `canonical.py`,
`__init__.py`, `protocol_validator.py`, `state_inspector.py`,
`envelope_verifier.py` (inachevés, non validés, aucun test livré).
Aucun modèle appelé, aucune instance créée, historiques intacts.
Ces fichiers sont gelés tels quels en attente de la décision de Parfait
(conserver comme brouillon, quarantaine ou suppression) ; ils ne font pas
partie de la présente spécification et ne la valident pas.

---

## 1. Architecture — sept composants

Cinq niveaux : (1) protocole préenregistré, (2) moteur d'expérimentation,
(3) instrumentation et provenance, (4) analyse indépendante, (5) registre
des preuves. Sept composants **hors du runtime de vie**, communiquant par
artefacts scellés hashés, jamais par confiance :

1. **ProtocolValidator** — compilateur refusant tout protocole incomplet.
2. **StateInspector** — registre des états réellement transmis.
3. **EnvelopeVerifier** — vérification des requêtes complètes envoyées.
4. **ExperimentController** — randomisation scellée, isolation, arrêts.
5. **EvidenceLedger** — preuves chaînées aux conclusions, signatures.
6. **IndependentAnalyzer** — statistiques et codage aveugle.
7. **ContradictoryAuditor** — audit contradictoire comme composant propre :
   cherche activement pourquoi une conclusion serait fausse et rend
   `CLAIM_REJECTED` / `CLAIM_INSUFFICIENT_EVIDENCE` /
   `CLAIM_SUPPORTED_WITHIN_SCOPE` par règles vérifiables uniquement.

Règle transversale : aucun composant ne modifie l'artefact d'un autre ;
toute correction est un nouvel artefact chaîné référençant l'ancien.
Canonicalisation gelée `canonical-1.0` (UTF-8, NFC, clés triées,
absent ≠ vide ≠ null) ; toute évolution = nouvelle version de schéma.

## 2. Contrats d'interface

| Interface | Producteur → Consommateur | Artefact scellé | Refus si |
|---|---|---|---|
| Protocole compilé | Validator → Controller, Analyzer, Auditor, Ledger | CompiledProtocol + protocol_hash | champ requis absent, incohérence |
| Table d'affectation | Controller → Ledger ; révélée Analyzer/Auditor après verrouillage | AssignmentTable + table_hash, seed_commitment | réattribution, révélation avant lock |
| Inventaire d'états | StateInspector → EnvelopeVerifier, Auditor | StateInventory par appel + inventory_hash | état transmis non déclaré en CR-F |
| Enveloppe vérifiée | EnvelopeVerifier → Ledger, Auditor | EnvelopeRecord + 6 empreintes | différence non prévue entre bras |
| Données brutes | Runtime → Ledger (copie verrouillée) | RawDataset + hash | hash divergent, tentative non identifiée |
| Rapport d'analyse | Analyzer → Auditor, Ledger | AnalysisReport + entrées hashées | codage démasqué avant lock |
| Verdict | Auditor → Ledger, Parfait | ClaimVerdict + règles passées/échouées | conclusion sans pointeur de preuve |
| Dossier | Ledger → externe | EvidenceBundle signé | chaîne rompue, signature absente si exigée |

Chaque artefact porte : `schema_version`, `created_utc`, `producer`,
`input_hashes[]`, `artifact_hash`. Un consommateur rejette tout artefact
dont le hash ne se recalcule pas ou dont un input est inconnu.

## 3. Schémas de données

- **ProtocolSpec** : protocol_id, version, hypotheses[], independent_variables[],
  dependent_variables[], arms{}, conditions ⊆ {CP, CR-F, CR-0},
  primary_outcome, target_class, primary_comparison{arm_a, arm_b, condition},
  randomization_seed_commitment (hex 64), CR-F_state_inventory[]
  (obligatoire si CR-F), allowed_operations[], stopping_rules{},
  statistical_plan{alpha, power, delta_min, ci_level, primary_test,
  secondary_family, multiplicity}, exclusion_rules[], engine_versions{},
  model_config{}, safety_invariants[], max_budget{max_instances,
  max_model_calls, max_storage_bytes}.
- **StateField** : name, layer ∈ {historique, mnemos, chronos, identite,
  relation, cognition, passerelle}, source, computation_rule, format,
  domain, causal_role, cr0_neutralization, value_hash, statuts
  {existant, charge, utilise, transmis} avec ordre logique imposé
  transmis ⇒ utilise ⇒ charge ⇒ existant.
- **EnvelopeRecord** : sections {system, developer, user, history,
  memory_context, snapshot, derived_states, modulation, tools,
  generation_params, template_version, runtime_versions,
  gateway_transforms, probe_text, model_config} ; empreintes
  request_envelope_hash, probe_hash, system_context_hash,
  memory_context_hash, derived_state_hash, model_config_hash ;
  secrets exclus récursivement (api_key, authorization, token, password,
  secret) et jamais conservés.
- **AssignmentTable** : instance_id → arm, block_id, ordre d'exécution,
  table_hash, seed_commitment ; exclusions/incidents append-only séparés.
- **Attempt** : call_id, attempt_number, statut, statut modèle
  (connu/inconnu après timeout), retry_of, idempotency_key.
- **Outcome / Coding** : instance_id, réponse brute hashée, codage
  mécanique, codage sémantique aveugle, désaccords conservés.
- **Claim / ClaimVerdict** : énoncé, périmètre {modèle, sonde, condition,
  delta_min}, evidence_pointers[] obligatoires, règles évaluées avec
  valeurs, verdict CLAIM_*.
- **LedgerEntry** : seq, prev_hash, entry_hash, kind, payload_hash,
  pointers[], timestamp_utc ; signature Ed25519 du hash de tête si clé
  fournie par Parfait, refus explicite sinon, jamais simulée.

## 4. Composants — responsabilités et refus

### 4.1 ProtocolValidator
Compile ou refuse avec liste complète des motifs. Refus notamment si
`primary_outcome`, `target_class`, `randomization_seed_commitment` ou
`CR-F_state_inventory` (quand CR-F) absents ; si la comparaison primaire
référence un bras/une condition inexistants ; si alpha/power/delta_min
hors (0,1) ; si budget non positif ; si le plan statistique ne couvre pas
la comparaison primaire. Révision = nouvelle version + nouveau hash,
ancien immuable.

### 4.2 StateInspector
Distingue existant/chargé/utilisé/transmis par couche. En CR-F, tout champ
transmis hors inventaire déclaré bloque l'opération. En CR-0, tout champ
dérivé encore transmis est une fuite détectée. Un organe alimenté sans
influence (ex. bonus CHRONOS actuel) est étiqueté tel quel, jamais compté
comme transmis.

### 4.3 EnvelopeVerifier
Capture la requête fournisseur complète après assemblage, avant envoi.
Stabilité (même requête ⇒ même empreinte, ordre de clés indifférent) et
sensibilité (un champ modifié ⇒ empreinte différente) testées par
vecteurs. Comparaison entre bras : différences attendues déclarées au
protocole ; toute différence inattendue = non-conformité, revue avant
démasquage, jamais remplacement silencieux.

### 4.4 ExperimentController
Randomisation indépendante du moteur de traitement : graine générée,
empreinte consignée avant attribution, blocs temporels permutés
équilibrés, table scellée, réattribution impossible, graine révélée après
verrouillage seulement et reproduisant les affectations. Isolation :
instances fraîches dédiées, aucun transfert entre bras sauf relation
intra-bras documentée comme traitement, chaînes `integrity_unverified`
exclues structurellement, une sonde primaire par instance indépendante.
Budget et règles d'arrêt appliqués mécaniquement ; refus de démarrer sur
protocole non compilé.

### 4.5 EvidenceLedger
Append-only chaîné : protocole compilé, versions de code (manifeste),
configuration modèle, empreintes d'enveloppes, données brutes, scripts
d'analyse, résultats, corrections, incidents. Conclusion sans pointeur =
invalide. Altération d'une entrée détectée par recalcul de chaîne.
Signature Ed25519 : clé créée et gardée par Parfait, publique consignée
comme ancre ; sans clé, refus explicite. La signature authentifie
l'émetteur, pas la véracité scientifique.

### 4.6 IndependentAnalyzer
Reçoit uniquement données brutes verrouillées, affectations scellées
(révélées après lock du codage), critères préenregistrés, règles
d'exclusion, plan statistique. Codage mécanique primaire + sémantique
aveugle (bras/condition/ordre/hypothèse masqués ; refus si ces champs
sont présents dans l'entrée), désaccords conservés, démasquage seulement
après verrouillage du codage. Statistiques : différence de risques,
IC 95 % (Newcombe/Wilson), test exact bilatéral (Fisher), Holm pour la
famille secondaire, bornes de données manquantes pire/meilleur cas,
recopie de surface. Entrées hashées, rapport reproductible au chiffre près.

### 4.7 ContradictoryAuditor
Avant toute conclusion, cherche à l'invalider par règles écrites :
enveloppes comparables ? états V réellement utilisés/transmis ?
indépendance des instances (ids uniques, pas de clone partagé) ?
appariement des volumes d'appels entre bras dans la tolérance
préenregistrée ? versions modèle identiques ? données manquantes
capables d'inverser (bornes) ? dépendance à une seule instance
(leave-one-out) ? explication concurrente testée (bras R présent) ?
effectif requis atteint ou exploratoire étiqueté ? IC excluant 0 et
effet ≥ delta_min ?
- `CLAIM_REJECTED` : règle dure violée (enveloppe non comparable, fuite
  CR-0, non-indépendance, conclusion sans preuve).
- `CLAIM_INSUFFICIENT_EVIDENCE` : IC incluant 0, effectif insuffisant,
  manquants inversants, concurrente non testée.
- `CLAIM_SUPPORTED_WITHIN_SCOPE` : tout passe, périmètre explicite.
Chaque verdict liste règles passées/échouées avec valeurs mesurées.

## 5. Invariants de sécurité
- Aucun mock ; sans modèle réel configuré, refus explicite.
- Secrets par environnement/session locale, jamais en clair dans bases,
  journaux, enveloppes, artefacts ou dépôt ; exclus des empreintes.
- Refus par défaut : opération expérimentale non compilée interdite.
- Historiques jamais réécrits ; corrélation jamais reconstruite
  rétroactivement ; résultats négatifs et contraires conservés.
- Une instance, un seul foyer ; code synchronisé, histoires jamais
  écrites à deux endroits ; données vivantes hors dépôt public sauf accord.
- Paire A/B du 2027-01-05 et Compagne protégées de toute opération du noyau.
- Chaînes `integrity_unverified` exclues des bras structurellement.
- Toute conclusion pointe vers ses preuves ; SHA-256 seul ne prouve pas
  l'authenticité ; filiation reconstruite ≠ provenance authentifiée.
- Développement, expériences et publications : approbation explicite de
  Parfait à chaque porte ; un push n'est pas une validation scientifique.

## 6. Scénarios synthétiques documentaires — détection et refus
Scénarios fictifs étiquetés SYNTHÉTIQUE, aucun code exécuté, aucune
instance, aucun modèle : ils démontrent le comportement exigé.

1. **Protocole incomplet** : spec sans `target_class` ni inventaire CR-F
   ⇒ Validator refuse, motifs listés, Controller ne peut pas démarrer.
2. **Enveloppe contaminée** : bras V reçoit un message système différent
   non déclaré ⇒ EnvelopeVerifier signale différence inattendue ;
   Auditor rend CLAIM_REJECTED même si l'effet semble fort.
3. **État caché** : champ CHRONOS transmis en CR-F hors inventaire ⇒
   StateInspector bloque l'opération avant envoi.
4. **Fuite CR-0** : mémoire dérivée encore transmise en CR-0 ⇒ fuite
   détectée ; comparaison CR-F/CR-0 invalidée, pas interprétée.
5. **Réattribution** : tentative de déplacer une instance de R vers V
   après résultats partiels ⇒ table scellée refuse, incident consigné.
6. **Petit effectif survendu** : 8/bras, écart observé, IC incluant 0
   ⇒ CLAIM_INSUFFICIENT_EVIDENCE, étiquette exploratoire obligatoire.
7. **Manquants inversants** : bornes pire cas renversent le signe ⇒
   INSUFFICIENT, jamais de suppression silencieuse des manquants.
8. **Conclusion sans preuve** : claim sans evidence_pointers ⇒ Ledger
   refuse l'écriture.
9. **Signature sans clé** : demande de manifest signé sans graine de
   Parfait ⇒ refus explicite, aucune signature simulée.
10. **Cas soutenu borné** : enveloppes comparables, indépendance,
    appariement, effectif requis, IC excluant 0, effet ≥ delta_min,
    concurrente R testée ⇒ CLAIM_SUPPORTED_WITHIN_SCOPE avec périmètre
    {modèle, sonde, CR-F, delta_min} — jamais « transformation prouvée »
    sans périmètre.

## 7. Tests d'acceptation (à exécuter seulement après autorisation)
1. Protocole incomplet refusé champ par champ ; compilation valide hashée.
2. Vecteurs canonicalisation : stabilité, sensibilité, absent≠vide≠null.
3. État transmis non inventorié bloque CR-F ; fuite CR-0 détectée.
4. Table scellée : réattribution impossible, graine révélée après lock
   reproduit les affectations, équilibre des blocs vérifié.
5. Enveloppe : secrets exclus, comparaison conforme/non conforme correcte.
6. Ledger : altération détectée, claim sans pointeur refusé, signature
   refusée sans clé et vérifiée avec clé de test éphémère étiquetée.
7. Analyzer : Fisher/IC/Holm/bornes sur valeurs connues synthétiques ;
   codage aveugle refuse bras présents et démasquage avant lock.
8. Auditor : les 10 scénarios de la section 6 rendent les verdicts exigés.
9. Reconstruction d'une opération passée depuis les seules preuves,
   sans appeler un modèle ; rapport de contrôle produit.
10. Invariants : historiques intacts, A/B et Compagne protégées, aucun
    mock, vie continue dense non perturbée pendant les tests isolés.

## 8. Pilote 1.1 et portes de décision
Protocole 1.1 inchangé : V/R/T/P/C, CR-F primaire, V contre R,
delta_min 0,25 proposé, 8/bras exploratoire, étape A non autorisée,
annexes exigées avant tout appel. Effet global ≠ mécanismes ≠ temps
réel ≠ interaction ; ablations séquentielles puis factoriel à terme.
Portes : (a) validation de cette spécification par Parfait ;
(b) décision sur les fichiers gelés signalés en tête ;
(c) autorisation séparée de développement ; (d) autorisation séparée de
l'étape A. Aucune porte ne vaut pour la suivante.

**En attente de validation explicite de Parfait. Aucun développement,
aucune expérience, aucune publication avant cette validation.**
