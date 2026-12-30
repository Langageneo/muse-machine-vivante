# NEO MUSE — Phase 4 : MUSE 0.16 « Validité d'instrument bornée »

**Construite le :** 30 décembre 2026 au soir (sauvegarde datée
`20261230T191340Z` avant code : code + bases causale/registre) ·
**Décision :** Parfait, déléguée (« agir, tout cohérent,
n'oublions rien ») · **Dimensionnée par :** calibration E1–E4
(phase 3), plan directeur §5–§7 · **Appels modèle : zéro** (tests
+ données de calibration existantes) · **Aucun push GitHub.**

## Mécanisme construit (≠ observé)

- Registre de validité append-only chaîné (`instrument_validity`),
  par couple exact (modèle, sonde, version, bras, codage), consulté
  mécaniquement par passages, fiches, estimations, comparaisons et
  demandes de niveau. Couple sans entrée = **non mesuré** avec
  conséquences (plafond niveau 1 étiqueté, niveau 2/3 refusés,
  `non_observe` interdit, `je_ne_sais_pas`).
- Trois verdicts A (choix/surface seul, **confiance retirée du
  critère**, codage-0.16.0) / B (brut et reprises) / C (stabilité
  inconnue par fiche, agrégat seulement). Vocabulaire
  concordance/discordance ponctuelle, stabilité mesurée, non
  mesurable ; `non_observe` réservé au validé (refus mécanique à
  l'émission, agrégat et rétro-fiche).
- Huit situations à conséquence formelle (plafond /
  `je_ne_sais_pas`), refus étendu : facteur concurrent sans
  artefact d'examen classé contrôle/examiné/impossible à exclure,
  différence sur la seule confiance, indépendance par
  identifiants, témoin non comparable au sens étendu (histoire de
  sondes, âge, contextes présentés).
- Couches d'analyse datées (`analysis_layers`) reliées par hash,
  sans réécrire l'historique ; comparaison des contextes présentés
  dans chaque fiche.
- Observatoire : registre, matrice des couples, trois verdicts,
  situations, refus par condition ; responsive iPhone, aucun CDN.

## Registre alimenté (verdicts réels, provisoires)

1. qwen2.5:1.5b × `neutre-dossier-candidats` × `memory_time` :
   **borné-directionnel**, plafond prudence (E1 10/10 examiner ;
   E2 rapidité 5/5, prudence indémontrable au plafond ; E3
   spécifique ; confiance 1,0 50/50 hors critère).
2. qwen2.5:1.5b × `neutre-atelier-libre` × `memory_time` :
   **borné-surface** (reprise d'identifiant 20/20 avec dossier
   présenté contre 0/40 sans ; E2 urgent 5/5, lent 0/5 ; E4 effet
   de lecture, pas persistant sur le critère, ordre non mesuré ;
   confiance absente 60/60).
Protocole hashé référencé (`d1b02ebd…aadd8e6`), brut référencé
(`e2653e4a…fe9bbb`). Revue, apprentissage, autre modèle, autre
bras : **non mesurés**. Validation scientifique humaine : **en
attente de Parfait** — les statuts peuvent être baissés.

## Compatibilité vérifiée

167 instances intactes (78 historiques/expériences + 89
étalonnage, compte daté 2026-12-30T19:19Z) ; aucune migration
destructive (deux tables ajoutées, deux lignes d'amorce) ; fiches
historiques inchangées (9 fiches, conclusions d'époque 6
`non_observe` / 2 indéterminé / 1 `je_ne_sais_pas`, décisions
1 accordée / 6 refusées, head hashes identiques avant/après) ;
A/B temps réel `b3ef1f17…` / `1f62ceb8…` et Compagne `09f1e98a…`
intouchées au hash près ; protocole sonde du 5 janvier 2027
préservé. Santé : MUSE 0.16.0 ok, chaînes valides, Ollama 0.40.26.
Interruption : redémarrage volontaire du serveur MUSE pour
déployer la 0.16, aucun appel en cours.

## Tests

286 tests verts (269 avant + 17 critères phase 4), MANIFEST
régénéré et conforme (87 fichiers).

## Limites

Le mécanisme connaît la validité de ses instruments ; il ne crée
aucune validité nouvelle et ne dit rien d'une transformation.
Aucune couche de relecture n'a été ajoutée aux fiches historiques
dans la base vivante (mécanisme testé hors ligne) : leur relecture
reste une décision. MNEMOS/RELATION toujours inexistants comme
moteurs, SELF-MODEL toujours calculé par règles. Publication
GitHub : préparation ultérieure, sur décision séparée.
