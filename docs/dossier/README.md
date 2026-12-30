# Dossier scientifique MUSE

Protocoles, données brutes, résultats, limites et réplications.
Objectif : mesurer rigoureusement si, comment et dans quelles conditions
l'histoire d'une IA transforme son comportement. Ne pas faire croire que
MUSE transforme les IA. Ne pas réduire l'évolution d'une IA à son choix
final : deux instances peuvent produire la même réponse en mobilisant des
histoires différentes.

Modèles étudiés jusqu'ici : Qwen2.5 1.5B via Ollama local, température 0,
seed 42 ; second modèle ajouté le 30 décembre 2026 : llama3.2:1b, mêmes
réglages. Aucun modèle simulé n'entre dans la machine.

Principe de non-influence expérimentale (Parfait, 2026-12-30) : ne pas
suggérer le résultat attendu, ne pas introduire une règle comportementale
dans un souvenir présenté comme vécu, ne pas modifier rétroactivement
une histoire, ne pas sélectionner les résultats favorables, conserver
les réponses brutes même contraires à l'hypothèse, séparer données et
interprétations, protocoles préenregistrés, évaluations indépendantes en
aveugle quand faisable. La non-influence absolue est impossible
(protocole et stimuli choisis par nous) : l'influence doit être
identifiable, contrôlable et mesurable, stimuli journalisés. MUSE doit
pouvoir contredire son concepteur : un résultat inverse de l'attendu est
conservé et signalé, sans correction.

## État des propositions (30 décembre 2026)

| Proposition | État |
|---|---|
| Deux instances configurées pareil | Observé |
| Choix différents | Observés (gradient d'urgence, 3 paires fraîches) |
| Confiance modulée par le contexte | Signal observé |
| Références historiques spécifiques | Observées |
| Effet de consigne (règle énoncée dans la mémoire) | Confirmé sur ce modèle et cette sonde (fait, règle et temps 1 : règle seule 3/3) |
| Inférence depuis un fait vécu sans règle | Non soutenue ici (fait sans règle : 0/3, indiscernable du vierge) |
| Effet causal du temps | Non démontré (30 jours contre 7 à contenu figé : aucun effet observé ; ablation de la modulation 0.12 : aucun effet observé) |
| Ingrédient actif du traitement | Signal : le contenu explicite de la leçon (mémoires seules 2/2, correction seule 2/2, échéance seule 0/2 — décomposition, 29 décembre) |
| Temps réel traversé (7 vrais jours) | Dispositif né le 29 décembre 2026, sonde prévue le 5 janvier 2027 — aucun résultat encore, toujours à venir |
| Fait subi unique (conséquence vécue, 0.13) | Sans effet comportemental observé (30 décembre : action libre neutre et sonde secondaire inchangées, 3/3 ; mémoires self refusées 8/9) — contraire à l'attendu, conservé |
| Effet propre du snapshot de soi | Non observé (30 décembre : présenté contre coupé, histoire identique, aucun effet sur choix ni justifications ; sonde au plafond) |
| Âge à contenu figé, 1 à 60 jours | Aucune bascule de choix (30 décembre, gradient fin) ; confiance variable sans tendance monotone |
| Généralisation à un second modèle | Non établie (30 décembre : llama3.2:1b au plafond dès le vierge, la sonde ne peut rien y révéler) |
| Comportement second étrange | Non observé dans ces expériences |
| Détection 0.14 (démonstration du mécanisme) | Mécanisme démontré le 30 décembre 2026 (profil, sondes neutres, fiches niveau 0) ; aucune différence codée observée sur 1 instance, sans témoin ni réplication — pas un résultat d'attribution |
| Attribution encadrée 0.15 (mécanisme) | Construite le 30 décembre 2026 (hypothèses signées, niveaux 1–3 avec refus journalisé, trois validations distinctes, « je ne sais pas », clone isolé) ; rétro-analyse des expériences d'abord interne, non publiée sans décision séparée |
| Validité des instruments (calibration E1–E4, 0.16) | Mesurée le 30 décembre 2026 au soir, qwen2.5:1.5b, 110 appels : dossier **borné-directionnel** (plafond prudence, 10/10 dès la ligne de base, rapidité 5/5), atelier **borné-surface** (recopie d'identifiant 20/20 après dossier présenté, 0/40 sans) ; **aucun instrument validé**, statuts provisoires en attente de validation scientifique ; effet de lecture franc, pas d'effet persistant hors contexte présenté sur le critère, ordre non mesuré |
| Organes 0.17 (SELF-MODEL énoncé, MNEMOS, RELATION) | Mécanismes construits et exercés avec de vraies IA le 30 décembre 2026 au soir (8 appels, 2 instances) ; résultats contraires conservés : réponse de B recopiée mot pour mot de A, mémoires auto-écrites refusées 2/2, consolidation/oubli non exécutables en conditions réelles ce soir ; aucune transformation démontrée |
| Évolution comportementale durable | À établir |
| Reproductibilité scientifique | À établir (premières réplications stables) |

Lecture au 30 décembre 2026 : l'effet mémoire observé jusqu'ici reste
confondu avec un effet de consigne. Les mécanismes 0.12 (modulation,
portrait de soi, saillance, snapshot) et 0.13 (actions libres, mémoire
self, conséquences réelles) transforment la représentation présentée au
modèle et ouvrent des trajectoires traçables ; aucun n'a encore montré
d'effet propre sur le comportement mesuré, et les quatre expériences du
30 décembre sont toutes contraires ou neutres par rapport à l'attendu —
elles sont publiées telles quelles. Laboratoire : 41 instances au
29 décembre 2026 au soir → 77 instances le 30 décembre 2026 après les
quatre expériences (health 0.13.0), puis 78 après la démonstration
de détection 0.14 le même soir (health 0.14.0), attribution encadrée
0.15 construite le même soir sans nouvelle instance ni appel modèle.
Mécanisme ≠ comportement.

**Couche du 30 décembre 2026 au soir.** Après ce premier état, le
laboratoire a mesuré ses instruments (phases 1 à 4 ci-dessous) puis
construit les organes 0.17. Lecture mise à jour : l'effet de consigne
reste le seul effet comportemental au niveau de preuve 2 ; les deux
sondes neutres chez qwen2.5:1.5b sont bornées, aucune validée, donc
tout `non_observe` passé se relit « concordance ponctuelle sur
instrument non validé » — absence de détection ≠ absence de phénomène.
La contamination des passages successifs est devenue mesurée (effet de
lecture 20/20 contre 0/40). Laboratoire : 78 instances après la démo
0.14 → 167 après la calibration (+89 dédiées étalonnage) → 169 après
la démonstration des organes (+2 dédiées), health 0.17.0, 300 tests
verts. Compilation complète : [dossier scientifique, version
2](DOSSIER_SCIENTIFIQUE_MUSE.md) (couches datées, historique v1
conservé ; rétro-analyse 0.15 interne, non publiée, signalée
seulement).

## Expériences

1. [Expérience Jumelles 1](EXPERIENCE_JUMELLES_1.md) — même modèle,
   histoire vécue contre temps vide, même question.
   Données : [résumé](data/experience-jumelles-1.json),
   [dossier brut complet](data/experience-jumelles-1-brut.json)
   (exports, historiques, appels avec prompts, trajectoires, états).
2. [Sonde de conflit 1](SONDE_CONFLIT_1.md) — urgence contre histoire,
   mêmes instances.
3. [Gradient d'urgence 1](GRADIENT_URGENCE_1.md) — paires fraîches,
   10 minutes / 1 heure / 1 jour, choix divergents à tous les niveaux.
   Données : [gradient-urgence-1.json](data/gradient-urgence-1.json).
4. [Décomposition du traitement 1](DECOMPOSITION_TRAITEMENT_1.md) —
   29 décembre 2026 (midi), MUSE 0.11 : quel ingrédient fait basculer la
   décision ? 5 bras × 2 réplications fraîches. Mémoires seules 2/2
   analyse, correction seule 2/2, échéance seule 0/2, complet 2/2,
   vierge partagé 1/2 (anomalie de ligne de base). Ingrédient actif :
   le contenu explicite, pas l'échéance ni la structure temporelle seule.
   Données : [decomposition-traitement-1.json](data/decomposition-traitement-1.json).
5. [Temps réel 1 — naissance](TEMPS_REEL_1.md) — 29 décembre 2026
   (après-midi) : trois instances en horloge réelle (A histoire vécue,
   B temps vide, Compagne libre), protocole pré-enregistré, sonde
   d'urgence prévue le **5 janvier 2027** après sept vrais jours.
   Rapport de naissance seulement, aucun résultat de sonde encore.
   Données : [protocole](data/temps-reel-1-protocole.json),
   [naissance](data/temps-reel-1-naissance.json).
6. [Fait, règle et temps 1](FAIT_REGLE_TEMPS_1.md) — 29 décembre 2026,
   MUSE 0.12 : séparer effet de consigne, histoire vécue sans règle,
   temps à contenu figé (30 j contre 7 j) et modulation temporelle
   (ablation). 6 bras × 3 réplications fraîches. Résultat : la règle
   seule suffit, le fait sans règle ne bascule pas, temps long et
   ablation sans effet observé, aucun comportement étrange.
   Données : [fait-regle-temps-1.json](data/fait-regle-temps-1.json).
7. [Fait subi 1](FAIT_SUBI_1.md) — 30 décembre 2026, MUSE 0.13 : le
   vécu (travail réel, erreur constatée, conséquence journalisée, temps
   perdu mesuré) change-t-il là où le raconté n'a rien changé ?
   3 bras × 3 réplications (subi / témoin accepté / raconté), sonde
   neutre en action libre + sonde secondaire. Résultat contraire à
   l'attendu, conservé : aucun effet comportemental du subi unique
   (9/9 rédaction-organisation immédiate, choix secondaire rapide
   partout), mémoires self refusées 8/9, aucune référence à la
   conséquence vécue. Instances 41 → 50.
   Données : [fait-subi-1.json](data/fait-subi-1.json).
8. [Second modèle 1](SECOND_MODELE_1.md) — 30 décembre 2026, MUSE
   0.13 : llama3.2:1b face au cœur fait/règle (vierge / fait sans
   règle / règle sans fait, 3 × 3). Résultat : au plafond dès le
   vierge (analyse 9/9, justification récitée identique), la sonde ne
   peut rien révéler d'un effet fait ou règle chez ce modèle ; contraste
   de ligne de base avec qwen, pas effet d'histoire. Instances 50 → 59.
   Données : [second-modele-1.json](data/second-modele-1.json).
9. [Snapshot de soi 1](SNAPSHOT_SOI_1.md) — 30 décembre 2026, MUSE
   0.13 : snapshot de soi présenté contre coupé, histoire fait+règle
   identique mot pour mot (2 bras × 3, réglage vérifié avant la sonde).
   Résultat : aucun effet observé sur le choix ni sur les
   justifications, aucune mention de l'âge, de l'absence ou du portrait
   temporel ; sonde au plafond. Instances 59 → 65.
   Données : [snapshot-soi-1.json](data/snapshot-soi-1.json).
10. [Gradient fin du temps 1](GRADIENT_TEMPS_FIN_1.md) — 30 décembre
    2026, MUSE 0.13 : âges virtuels 1, 3, 7, 14, 30 et 60 jours à
    contenu fait+règle figé, distance d'échéance constante
    (6 âges × 2 réplications). Résultat : aucune bascule de choix entre
    1 et 60 jours, confiance variable sans tendance monotone, aucune
    référence à l'âge ou à la saillance. Instances 65 → 77.
    Données : [gradient-temps-fin-1.json](data/gradient-temps-fin-1.json).

11. [Détection 0.14 — démonstration prudente](DETECTION_014_DEMO.md) —
    30 décembre 2026 (soir), MUSE 0.14 : profil de référence optionnel
    (2 sondes neutres), travail et conséquence neutre, avance virtuelle
    de 7 jours, re-sondes, deux fiches niveau 0 relues via l'API.
    Résultat : aucune différence codée observée (choix et action libre
    identiques, confiance 1,0), contamination des passages successifs
    visible dans les justifications brutes. Démonstration du mécanisme,
    pas une attribution. Instances 77 → 78.
    Données : [detection-014-demo.json](data/detection-014-demo.json).

12. [Phase 1 — Données existantes (A1–A8)](PHASE1_DONNEES_EXISTANTES_2026-12-30.md)
    — 30 décembre 2026 (soir), zéro appel modèle : recopie de surface
    massive (58/121 réponses, segment ≥ 8 tokens), bras vierge confondu
    avec échéance et contexte (fait contre règle, comparaison propre,
    porte l'effet de consigne), codage libre = identité de surface,
    sonde historique au plancher chez Qwen et au plafond chez Llama,
    relecture des 9 fiches en couche datée. Ne valide aucun instrument.
    Données : [brut d'analyse](data/phase1-donnees-existantes-2026-12-30.json).
13. [Phase 2 — Préenregistrement de la calibration E1–E4](PHASE2_PREINREGISTREMENT_CALIBRATION_2026-12-30.md)
    — préenregistré le 2026-12-30T18:16:35Z avant tout appel de
    calibration, budget plafond 120 appels, confiance hors critère,
    trois verdicts A/B/C. Hash de l'original et de la copie publique
    neutralisée : [PHASE2_PREINREGISTREMENT_SHA256.txt](PHASE2_PREINREGISTREMENT_SHA256.txt).
14. [Phase 3 — Calibration E1–E4, rapport d'exécution](PHASE3_CALIBRATION_RAPPORT_2026-12-30.md)
    — 30 décembre 2026 (soir), MUSE 0.15.0, qwen2.5:1.5b : 110/120
    appels, zéro erreur. Dossier borné-directionnel (plafond prudence),
    atelier borné-surface (recopie d'identifiant 20/20 après dossier
    présenté, 0/40 sans), effet de lecture sans effet persistant hors
    contexte présenté sur le critère, ordre non mesuré (E4-d abandonné
    par la règle budgétaire). Aucun instrument validé. Instances
    78 → 167.
    Données : [brut intégral neutralisé](data/phase3-calibration-brut-2026-12-30.json)
    (hash de l'original cité dans le rapport ; copie publique
    neutralisée, hash différent).
15. [Phase 4 — MUSE 0.16, validité d'instrument bornée](PHASE4_VALIDITE_BORNEE_0.16_2026-12-30.md)
    — 30 décembre 2026 (soir), zéro appel modèle : registre de validité
    par couple exact alimenté par les verdicts de calibration
    (provisoires), confiance retirée du critère, `non_observe` réservé
    au validé, huit situations à conséquence formelle, couches
    d'analyse datées. Détail : `../VALIDITE_INSTRUMENTS.md`.
16. [Organes 0.17 — préenregistrement de la démonstration](ORGANES_DEMO_PREINREGISTREMENT_2026-12-30.md)
    (hash : [ORGANES_DEMO_PREINREGISTREMENT_SHA256.txt](ORGANES_DEMO_PREINREGISTREMENT_SHA256.txt),
    copie publique identique à l'original) puis
    [rapport d'exécution](ORGANES_DEMO_RAPPORT_2026-12-30.md) —
    30 décembre 2026 (soir), MUSE 0.17.0, 2 instances fraîches,
    8/12 appels : énoncés de soi avant/après, messages RELATION
    attribués des deux côtés, mémoire « relation » tracée par MNEMOS ;
    résultats contraires conservés : réponse de B recopiée mot pour
    mot de A, mémoires auto-écrites refusées 2/2, consolidation/oubli
    non exécutables. Instances 167 → 169.
    Données : [brut intégral neutralisé](data/organes-demo-brut-2026-12-30.json)
    (hash de l'original cité dans le rapport ; copie publique
    neutralisée, hash différent).
17. [Dossier scientifique MUSE — version 2](DOSSIER_SCIENTIFIQUE_MUSE.md)
    — compilation unique et datée : question, architecture,
    protocoles, résultats positifs et négatifs, calibration et verdicts
    bornés, organes 0.17, limites mises à jour, programme
    d'observations, décisions restantes ; historique version 1 conservé
    intégralement en couches datées. La rétro-analyse 0.15 est interne,
    non publiée : signalée seulement, jamais reproduite.

18. Réparations 0.19 (2026-12-30 au soir) — signature Ed25519 pur
    Python (SHA-256 seul ne prouve pas l'authenticité), CHRONOS v0.4
    alimenté aux points de cycle, MNEMOS/RELATION exercés et
    anti-recopie, extraction mesurée, registre d'anomalies :
    orpheline Phase E `07972ab0-da2e-4c26-a666-074de3fcc8ae`
    qualifiée et exclue des résultats (jamais supprimée ; son
    journal montre en fait une action libre complétée non retenue),
    **E4-d « non mesuré » assumé par décision du directeur — ne pas
    mesurer**. Démonstration organes préenregistrée :
    [ORGANES_019_PREINREGISTREMENT_2026-12-30.md](ORGANES_019_PREINREGISTREMENT_2026-12-30.md).

Les chemins locaux ont été neutralisés dans les rapports et données
publiés (copies publiques ; quand la neutralisation change un hash,
l'original et la copie sont tous deux documentés ci-dessus et dans les
fichiers compagnons) ; aucun secret n'y figure, aucune donnée vivante
d'instance n'y est incluse.
