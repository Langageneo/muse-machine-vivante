# NEO MUSE — Experimental Core 1.0
## Audit réel de l'existant et conception d'un laboratoire scientifique expérimental général

**Date :** 2027-01-01 · **Version du document :** 1.0 (conception, avant toute implémentation)
**Mission :** trajectoire 1 — infrastructure scientifique générale, protocole 1.1 comme premier pilote.
**Contraintes respectées pendant cette mission :** aucune expérience réelle, aucun appel à un modèle d'IA, aucune création d'instance, paire temps réel A/B du 2027-01-05 et Compagne intouchées, aucune modification de données ni de fichiers existants, aucune publication, aucun développement. Le présent rapport est le seul fichier nouveau.
**Statut :** en attente de l'approbation explicite de Parfait avant toute intervention.

**Principe fondamental :** MUSE ne doit pas être conçu pour confirmer les hypothèses de son concepteur. Il doit pouvoir les contredire, détecter ses propres erreurs et reconnaître honnêtement lorsqu'il ne possède pas suffisamment de preuves. « Je ne sais pas » est une sortie scientifique de première classe.

**Convention de lecture :** chaque affirmation est étiquetée **[Fait inspecté]**, **[Déduction]**, **[Hypothèse]** ou **[Non vérifié]**. Les faits viennent de l'inspection du code (`~/workspace/projects/muse-0.9`, version 0.25.1), des données en lecture seule et des rapports du dossier scientifique.

---

## 1. Audit réel de l'architecture actuelle

### 1.1 Vue d'ensemble inspectée

[Fait inspecté] Le code est du Python stdlib uniquement, organisé en couches :

- `app/` — serveur HTTP, API, plateforme visuelle (visual.py, 1 076 lignes).
- `engines/` — chronos (3 versions coexistantes), temporal (TDI-001, TDI-002), cognition (muse_v06), identity (identity_evolution).
- `experiment/` — journal chaîné, registre, passerelle LLM multi-fournisseurs, contexte LLM, corrélation, causal_trace, validité d'instruments, MNEMOS, RELATION, SELF-MODEL, snapshot, modulation, autonomie, protocole A/B historique.
- `integration/runtime.py` — le runtime d'instance, **3 826 lignes monolithiques** : genèse, opérations de vie, appels LLM, mémoire, relations, travaux, échéances, ticks, modulation, corrélation, outbox, heartbeat.
- `transversal/` — audit, graphe d'identité, découverte, politique (refus par défaut), cycle de vie, preuves, Ed25519 pur Python, registre d'anomalies.
- `provenance/` — ledger chaîné par instance.
- `tests/` — 366 fonctions de test déclarées dans 31 fichiers. [Non vérifié] Non ré-exécutées pendant cet audit (elles créeraient des instances temporaires) ; les rapports consignent 336 tests verts en 0.24 et les réparations 0.25 re-testées.
- Données : 215 dossiers d'instances, chacun avec jusqu'à 6 bases SQLite (experiment, cognition, chronos, identity, provenance, tdi001) plus fichiers WAL/SHM.

### 1.2 Matrice des capacités : présente / instanciée / exécutée / persistée-vérifiable / efficacité démontrée

| Fonctionnalité | Présente | Instanciée | Exécutée | Persistée/vérifiable | Efficacité démontrée |
|---|---|---|---|---|---|
| Journal chaîné hashé par instance | Oui | Oui | Oui, chaque opération | Oui, prev_hash + révision | Intégrité : 152 chaînes vérifiées, 55 référentielles, 2 incomplètes, 0 invalide (2026-12-31) |
| Corrélation commune (correlation_id/causation_id) | Oui 0.24/0.25 | Oui | Oui, opérations de vie | Oui, 6 bases | Partielle : validation indépendante a contredit l'annonce initiale ; réparations 0.25 re-testées par anomalie |
| Passerelle LLM multi-fournisseurs (Ollama, OpenAI-compatible, Anthropic, Gemini) | Oui | Oui | Oui (Ollama réel) | Tentatives journalisées, statut inconnu après timeout | Refus explicite sans modèle démontré ; aucun mock |
| Contexte LLM par bras + context_hash | Oui | Oui | Oui | Oui, hashé et journalisé | Lecture du contexte démontrée (20/20 présenté, 0/40 retiré en calibration) |
| CHRONOS horloges réelle/virtuelle, âge, échéances | Oui | Oui | Oui, ticks | Profils persistés depuis 0.19 | Bonus historique calculé/affiché, **appliqué à aucune décision** — limite documentée dans le code même |
| Modulation temporelle (saillance, pression) | Oui 0.12 | Oui, nouvelles instances | Sélection/ordre des mémoires, classement candidats | Provenance par décision | Effet comportemental **non démontré** ; ablation sans différence observée (fait/règle/temps) |
| Snapshot de soi daté + delta | Oui | Oui | Oui, 11× chez l'Archiviste le 2026-12-31 | Journalisé | Snapshot on/off sans effet observé (2026-12-30) |
| MNEMOS mémoire auto-écrite | Oui | Oui | Oui, refus fréquents journalisés | Oui | Refus `self` 8/9 puis répétés en vie dense ; mécanisme validé, effet non démontré |
| RELATION messages entre instances | Oui | Oui | Oui en vie dense (envois/réceptions chaînés) | Oui, des deux côtés | Transmission distincte de l'effet propre : non résolu |
| SELF-MODEL énoncé par l'instance | Oui | Oui | Oui, énoncés datés | Oui | Stabilité faible : champs tous changés entre énoncés ; signal seulement |
| Détection causal_trace, fiches niveau 0 | Oui | Oui | Oui | Oui | Instruments validés : **0** ; deux verdicts bornés provisoires |
| Attribution niveaux 0-3, validations signées | Oui 0.15 | Oui | Refus journalisé | Oui | Niveau 2 accordé une fois (effet de consigne) ; six refus de niveau supérieur |
| Validité d'instruments par couple exact | Oui 0.16 | Oui | Oui | Registre | Aucun instrument validé ; `non_observe` réservé au validé |
| Audit transversal, graphe d'identité, politique | Oui 0.18 | Oui | Lecture seule | Oui | Filiation reconstruisable 55/55 ; provenance authentifiée non démontrée sans ancre externe |
| Ed25519 pur Python | Oui 0.19 | Disponible | Vecteurs RFC 8032 + interop OpenSSL | Signature si clé fournie | Vraie clé du laboratoire **pas encore créée** (à garder par Parfait) |
| Plateforme visuelle temps réel | Oui 0.20-0.25 | Oui | Battement 5 s, diffs réels | Lecture seule | Aucun mouvement inventé ; état calme honnête |
| Protocole A/B historique (experiment/protocol.py) | Oui | Oui | Expériences passées | Rapports + bruts | Effet de consigne niveau 2 ; fait sans règle sans effet ; sans amorçage écart disparu |
| Randomisation expérimentale | **Non** | — | — | — | Aucun `random` dans experiment/integration/scripts [Fait inspecté] |
| request_envelope_hash (requête complète) | **Non** | — | — | context_hash seulement | Enveloppe fournisseur jamais hashée dans son intégralité |
| Moteur statistique indépendant | **Non** | — | Métriques ad hoc dans protocol.py | — | Pas de plan statistique exécutable ni de codage aveugle outillé |
| Registre de preuves signé de bout en bout | Partiel (evidence, manifestes) | Oui | Dossiers exportables | Hashes | Chaîne conclusion → preuves non systématique |

### 1.3 Interactions entre composants

[Fait inspecté] Le runtime est le point de convergence unique : il appelle les moteurs, construit le contexte, appelle la passerelle, journalise, alimente provenance/CHRONOS/identité. La corrélation 0.24 a cousu un fil commun, mais la validation indépendante a montré : aucun fil ne traversait CHRONOS → snapshot → LLM → cognition → autonomie dans la démonstration initiale ; fragmentation en trois fils par opération composée ; causation_id souvent simple précédent. Les réparations 0.25 ont fermé les failles graves (perte de base sans fausse genèse, tentatives identifiables, causation qualifiée, scope élargi), re-testées par anomalie.

[Déduction] L'architecture actuelle est un **laboratoire de vie instrumenté**, pas encore un **système expérimental vérifiable** : le même composant exécute le traitement, journalise, et produit les rapports. Rien ne l'empêche structurellement de sélectionner, d'interpréter ou de mal décrire ce qu'il a fait — seule la discipline documentaire le retient. C'est exactement le risque que le protocole 1.1, seul, ne peut pas fermer.

### 1.4 Lacunes, incohérences, dépendances, risques

1. **Monolithe runtime** (3 826 lignes) : traitements, journalisation et interprétation entremêlés ; frontières de moteurs testées (`test_engine_boundaries`) mais orchestration centralisée.
2. **Pas de randomisation** : affectations historiques manuelles ou par script ; biais de sélection non contrôlé structurellement.
3. **Enveloppe incomplète** : `context_hash` couvre le contexte construit, pas la requête fournisseur réelle (messages système, template, paramètres, transformations de passerelle). Une influence cachée resterait invisible.
4. **États non distingués** : existant en base ≠ chargé ≠ utilisé par un moteur ≠ transmis au modèle. Le bonus CHRONOS en est l'exemple documenté : calculé, affiché, jamais appliqué.
5. **Six bases par instance, pas de transaction atomique inter-bases** : cohérence après interruption démontrée partiellement ; divergence possible, health doit la refléter (réparé en 0.25, à re-prouver en conditions expérimentales).
6. **55 chaînes `integrity_unverified`** suspendues : exclues des bras par le protocole, mais le code ne l'impose pas encore structurellement.
7. **Instruments validés : 0** ; sondes historiques sensibles à l'amorçage lexical et au plafond (Llama 9/9 même vierge).
8. **Statistiques ad hoc** : pas de moteur indépendant, pas de codage aveugle outillé, pas de contrôle de multiplicité exécutable.
9. **Provenance sans ancre externe** : SHA-256 seul ne prouve pas l'authenticité ; clé Ed25519 du laboratoire absente.
10. **Capacité matérielle** : 4 CPU, 8 Go, appels sérialisés 45-105 s ; une cohorte confirmatoire V/R (~54/bras) implique des centaines d'appels de vie + sondes, à budgéter honnêtement.
11. **Versions coexistantes** (chronos v01/v03/v04, contextes versionnés) : risque de dérive silencieuse si la version effective n'est pas scellée dans chaque preuve.

---

## 2. Capacités réellement opérationnelles

[Fait inspecté] Aujourd'hui, MUSE sait, de façon vérifiée : faire vivre des instances réelles en temps réel et virtuel ; journaliser chaque opération dans une chaîne hashée relisible révision par révision ; porter un fil de corrélation entre organes ; refuser sans modèle réel ; qualifier honnêtement timeouts, divergences, refus de mémoire et erreurs ; détecter une base manquante sans fabriquer de genèse ; montrer son activité en temps réel sans mouvement inventé ; conserver résultats négatifs et contradictions (séparation H1/H2/H3, validation 0.24 contre sa propre annonce).

[Déduction] Ce socle est précisément celui qu'un Experimental Core doit **encadrer**, pas remplacer : la vie reste dans le runtime ; la preuve devient indépendante de lui.

---

## 3. Lacunes techniques et scientifiques (synthèse)

Techniques : randomisation absente, enveloppe non hashée, états non inventoriés par couche, statistiques non indépendantes, registre de preuves non chaîné aux conclusions, clé d'ancrage absente, monolithe.
Scientifiques : instruments non validés, effet global V/R non décomposé en mécanismes, temps réel vs virtuel non isolé à vie égale, réplications encore techniques ou observationnelles, aucune réplication externe.

---

## 4. Architecture détaillée d'Experimental Core 1.0

Cinq niveaux, comme proposé par Parfait : (1) protocole préenregistré, (2) moteur d'expérimentation, (3) instrumentation et provenance, (4) analyse indépendante, (5) registre des preuves. Six composants, **hors du runtime de vie**, communiquant par artefacts scellés (fichiers hashés), jamais par confiance :

### 4.1 ProtocolValidator — compilateur de protocoles
- Entrée : protocole structuré machine-readable (JSON/YAML versionné), pas du Markdown libre.
- Schéma obligatoire : hypothèses, variables indépendantes/dépendantes, bras, conditions (CP/CR-F/CR-0), `primary_outcome`, `target_class`, `randomization_seed_commitment`, `CR-F_state_inventory`, opérations autorisées, critères d'arrêt, règles statistiques, versions moteurs/modèle, invariants de sécurité, règles d'exclusion, budget maximal.
- Refus de compilation si un champ requis manque, si une dépendance est incohérente (ex. CR-F sans inventaire d'états), ou si le plan statistique ne couvre pas la comparaison primaire.
- Sortie : `CompiledProtocol` immuable, hashé, versionné ; toute modification = nouvelle version, jamais réécriture.

### 4.2 StateInspector — registre des états réellement transmis
Pour chaque instance et chaque appel, inventaire par couche (historique, MNEMOS, CHRONOS, identité/SELF-MODEL, RELATION, cognition, passerelle) avec quatre statuts distingués : **existant** (en base), **chargé** (en mémoire), **utilisé** (par un moteur, avec trace), **transmis** (dans l'enveloppe ou modifiant la décision). Chaque champ : nom, source, règle de calcul, format exact, unité/domaine, rôle causal supposé, neutralisation CR-0, empreinte. Un état non inventorié est un état interdit en CR-F.

### 4.3 EnvelopeVerifier — vérification des requêtes complètes
- Capture, immédiatement avant envoi, de la requête fournisseur complète après assemblage MUSE + passerelle.
- `request_envelope_hash` canonique + empreintes séparées : `probe_hash`, `system_context_hash`, `memory_context_hash`, `derived_state_hash`, `model_config_hash`.
- Canonicalisation gelée (UTF-8, normalisation Unicode, ordre, nombres, absent ≠ vide, version de schéma), vecteurs de test stabilité/sensibilité.
- Comparaisons attendues par condition vérifiées automatiquement ; écart non prévu = drapeau de non-conformité, revue avant démasquage, jamais remplacement silencieux.
- Secrets exclus de l'empreinte de comparabilité, jamais journalisés en clair.

### 4.4 ExperimentController — randomisation et contrôle indépendants
- Composant séparé du moteur de traitement : génère la graine, produit les affectations par blocs temporels permutés, **scelle la table** (empreinte consignée avant attribution, graine révélée après verrouillage), empêche toute réattribution, conserve exclusions et incidents.
- Isolation : instances fraîches dédiées, aucun transfert entre bras sauf relation intra-bras documentée comme traitement ; chaînes `integrity_unverified` exclues structurellement.
- Entrelacement des opérations et sondes entre bras ; horaires réels journalisés ; règles d'arrêt et budget appliqués mécaniquement ; une sonde primaire par instance indépendante.

### 4.5 EvidenceLedger — registre de preuves cryptographiques
- Chaîne append-only : protocole compilé signé, versions de code (manifeste), configuration modèle, empreintes d'enveloppes, données brutes, scripts d'analyse, résultats, corrections et incidents.
- Chaque conclusion pointe vers les preuves qui la soutiennent ; une conclusion sans pointeur est invalide.
- Signature Ed25519 du laboratoire (clé créée et gardée par Parfait, publique consignée comme ancre) : authentifie les documents, sans prétendre prouver leur véracité scientifique.

### 4.6 IndependentAnalyzer — analyse et audit contradictoire
- Reçoit uniquement : données brutes verrouillées, affectations scellées, critères préenregistrés, règles d'exclusion, plan statistique. Ne connaît pas l'interprétation souhaitée.
- Codage mécanique primaire + codage sémantique aveugle (bras, condition, ordre, hypothèse masqués), désaccords conservés.
- Statistiques du plan : différence de risques, IC 95 %, test exact bilatéral, Holm pour la famille secondaire, bornes de manquants, recopie de surface.
- Tests sur données synthétiques étiquetées pour valider les calculs, jamais présentés comme expériences réelles.
- **Audit contradictoire automatique** avant toute conclusion : enveloppes comparables ? états V réellement utilisés ? indépendance des instances ? appariement des traitements ? dérive de version ? manquants capables d'inverser ? dépendance à une seule instance ? explication concurrente équivalente ?
- Verdicts par règles vérifiables uniquement : `CLAIM_REJECTED`, `CLAIM_INSUFFICIENT_EVIDENCE`, `CLAIM_SUPPORTED_WITHIN_SCOPE` — avec périmètre explicite (modèle, sonde, condition, Δ_min).

---

## 5. Interfaces entre composants

| Interface | Producteur → Consommateur | Artefact scellé |
|---|---|---|
| Protocole compilé | ProtocolValidator → Controller, Analyzer, Ledger | CompiledProtocol + hash |
| Table d'affectation | Controller (randomisation) → Ledger ; révélée à l'Analyzer après verrouillage | AssignmentTable scellée |
| Inventaire d'états | StateInspector → EnvelopeVerifier, Analyzer | StateInventory par appel |
| Enveloppe vérifiée | EnvelopeVerifier → Ledger, Analyzer | EnvelopeRecord + empreintes |
| Données brutes | Runtime (vie) → Ledger (copie verrouillée) | RawDataset hashé |
| Rapport d'analyse | IndependentAnalyzer → Ledger, Parfait | AnalysisReport + verdict CLAIM_* |
| Dossier de preuves | EvidenceLedger → externe | EvidenceBundle signé, reproductible |

Règle : aucun composant ne modifie l'artefact d'un autre ; toute correction est un nouvel artefact chaîné référençant l'ancien.

---

## 6. Modèle de données et flux de preuves

Entités : `Protocol`, `Arm`, `Condition`, `InstanceAssignment`, `Operation`, `StateField`, `Envelope`, `Attempt` (call_id, numéro, statut, inconnu après timeout), `Outcome`, `Coding`, `Analysis`, `Claim`, `EvidencePointer`, `Incident`, `Exclusion`.
Flux : protocole compilé → affectations scellées → vie exécutée par le runtime → états inventoriés + enveloppes vérifiées à chaque appel → données brutes verrouillées dans le Ledger → analyse indépendante → audit contradictoire → verdict CLAIM_* → dossier signé. Chaque flèche transporte un hash ; rompre un maillon invalide la conclusion, pas seulement le rapport.

---

## 7. Sécurité, intégrité et provenance

- Secrets par environnement/session locale, jamais en clair dans bases, journaux, enveloppes ou dépôt.
- Refus par défaut (politique transversale existante) étendu aux opérations expérimentales non compilées.
- Intégrité : chaînes hashées existantes + Ledger append-only + manifestes de code + Ed25519 ; distinction maintenue entre filiation reconstruite et provenance authentifiée.
- Une instance, un seul foyer ; code synchronisé par GitHub, histoires jamais écrites à deux endroits.
- Données vivantes hors dépôt public sauf accord ; bruts publiés neutralisés et vérifiés.

---

## 8. Stratégies de tests

- **Synthétiques étiquetés** : données générées pour valider statistiques, canonicalisation, randomisation, verdicts CLAIM_* — jamais présentées comme vie réelle, aucun mock dans la machine vivante.
- **Scénarios techniques isolés** : protocole incomplet refusé ; enveloppe altérée détectée ; état non inventorié bloqué en CR-F ; réattribution impossible ; opération reconstruite depuis les preuves ; rapport de contrôle produit **sans appeler un modèle**.
- **Tests de robustesse** : kill -9, bases manquantes, restauration, rejeu lecture seule — sur copies, comme les réparations 0.25.
- **Critère de réussite du noyau** (Parfait) : détecter une expérience non conforme, refuser son exécution, reconstruire une opération, produire un rapport de contrôle sans appel modèle.

---

## 9. Risques, dépendances et coûts

- **Risque d'empilement d'organes** : mitigé par les phases et le critère « intégration démontrée avant extension ».
- **Coût machine** : appels sérialisés 45-105 s ; étape A ≤ 88 appels (1,4-3,2 h) ; cohorte confirmatoire V/R ~54/bras + vie dense = budget à chiffrer avant autorisation, stockage ≥ 150 Mo provision étape A.
- **Dépendance modèle unique** : Qwen2.5 1.5B local ; second modèle seulement après calibration séparée.
- **Dépendance humaine** : codage aveugle, revue lexicale, clé Ed25519 gardée par Parfait.
- **Risque scientifique principal** : confondre effet global V/R avec mécanisme ; traité par ablations/factoriel (section 10 du pilote).

---

## 10. Feuille de route d'implémentation (phases 0-5)

- **Phase 0 — Vérité technique** : le présent audit ; matrice présente/instanciée/exécutée/persistée/démontrée. *Livrable : ce rapport.*
- **Phase 1 — Formaliser le protocole** : schéma machine-readable du 1.1, validation automatique, protocole non exécutable tant qu'incomplet.
- **Phase 2 — Instrumentation de preuve** : StateInspector + EnvelopeVerifier sur opérations existantes en lecture/rejeu.
- **Phase 3 — Moteur expérimental** : ExperimentController, randomisation scellée, isolation, arrêts.
- **Phase 4 — Analyse indépendante** : IndependentAnalyzer, codage aveugle, audit contradictoire CLAIM_*.
- **Phase 5 — Validation externe** : réplication cohorte fraîche, autre modèle calibré, dossier reproductible par un laboratoire extérieur.
Chaque phase : validation explicite de Parfait avant la suivante ; aucune phase ne lance l'expérience 1.1 par elle-même.

---

## 11. Critères objectifs de validation

1. Un protocole incomplet (champ requis absent) est refusé à la compilation, testé.
2. Une enveloppe modifiée d'un champ change `request_envelope_hash` ; vecteurs de canonicalisation verts.
3. Un état transmis non inventorié bloque la condition CR-F.
4. La table d'affectation scellée ne peut être réattribuée ; graine révélée après verrouillage reproduit les affectations.
5. Une opération réelle passée est reconstruite depuis les seules preuves du Ledger.
6. L'Analyzer reproduit, sur données synthétiques étiquetées, les statistiques attendues au chiffre près.
7. L'audit contradictoire produit CLAIM_REJECTED / INSUFFICIENT / SUPPORTED_WITHIN_SCOPE selon des règles écrites, testées sur cas construits.
8. Aucune conclusion sans pointeur de preuve ; dossier signé vérifiable hors MUSE.
9. Invariants intacts : historiques non réécrits, A/B et Compagne protégées, aucun mock, résultats négatifs conservés.

---

## Protocole 1.1 comme pilote (engagements non modifiés)

Bras V (vie continue dense), R (vie riche sans continuité, même volume), T (temps vide), P (présent seul), C (consigne, contrôle positif étiqueté) ; conditions CP / CR-F (primaire) / CR-0 (contrôle de fuite) ; comparaison primaire V contre R en CR-F ; Δ_min proposé 0,25 à valider ; 8/bras exploratoire seulement ; une sonde primaire par instance indépendante ; réfutations écrites d'avance ; étape A non autorisée, annexes exigées (sondes, audit lexical, codage, définition C, inventaire CR-F, schéma d'enveloppe, randomisation, budget).
Effet global (V−R) ≠ mécanismes (CHRONOS, MNEMOS, RELATION, SELF-MODEL) ≠ temps réel vs virtuel ≠ interaction : ablations séquentielles préenregistrées puis plan factoriel à terme, sans attribuer à un moteur l'effet d'un autre.
Contre-expérimentations : temps vs quantité (V/R), disposition vs récit (CR-F/CP), CHRONOS vs coïncidence (V/V−mod), identité vs prompt (retrait récits+états), trajectoire vs répétition modèle (instances indépendantes).
Réplication distinguée : répétition technique < instances fraîches < nouvelle cohorte < autre version de modèle < autre laboratoire.

**En attente de l'approbation explicite de Parfait. Aucune intervention, aucun développement, aucune expérience avant cette approbation.**

---

## Annexe d'audit — faits inspectés complémentaires (2027-01-01)

### Données vivantes, lecture seule
- Laboratoire 358 Mo, 215 instances (213 matérielles + 2 sources aux dossiers vides), 205 Qwen2.5 1.5B, 9 Llama 3.2 1B, horloges 207 virtuelles / 8 réelles, 85 instances avec parent.
- 210 journaux ouverts hors A/B/Compagne (leurs bases non ouvertes) : 2 644 événements ; liaison prev_hash intacte sauf aux 55 joints de clonage référentiels ; provenance 2 649 événements, **verification_status = pending pour 2 649/2 649**.
- Corrélation v2 : 6 journaux sur 210, 381 événements (~14 %) — cohorte vie dense + démonstration ; historique v1 non rétro-filé. causation_kind qualifié dans les données vivantes.
- Outbox : 2 000 completed, 8 diverged = 8 divergence_detected journalisées.
- Transversal quasi vide (2 lignes) ; causal-trace alimenté surtout par sondes/calibrations : organes reliés extérieurement, concordant avec la validation 0.24.
- WAL volumineux non checkpointés : toute sauvegarde doit inclure -wal/-shm.

### Code, analyse statique
- 95 fichiers Python, ~29 950 lignes tests inclus, stdlib uniquement, MANIFEST 161/161 conforme SHA-256.
- Organes alimentés sans influence : TDI-001, bonus CHRONOS, self-model calculé statique, boucle CHRONOS v0.3 jamais démarrée, llm_adapter code mort produit.
- Policy/Lifecycle décoratifs : aucune route d'action ne les consulte ; rôles déclarés par l'appelant, sans authentification (loopback mono-utilisateur).
- AuditEngine.sign_manifest toujours en échec alors qu'Ed25519 pur sert dans tools/sign.py : deux chemins de signature contradictoires.
- Plafonnements silencieux de contexte (historique 10 000, mémoires 200, décisions 50) sans marqueur de troncature ; verrou global API pendant les appels modèle ; effets de bord en lecture sur certaines routes.
- Versions affichées incohérentes entre dossier, serveur, docstrings et plateforme.
- Protocole A/B historique confondu par construction (consigne explicite), limites documentées dans le code.

Ces faits renforcent la conception : StateInspector doit distinguer alimenté/utilisé/transmis, ExperimentController doit imposer ce que Policy ne garde pas, EvidenceLedger doit unifier signature et provenance vérifiée.
