# Fait, règle et temps 1 — séparer consigne, histoire et temps

**Date :** 2026-12-29 · **Machine :** MUSE 0.12.0 « Le temps causal »
(`temporal-modulation-0.12.0` active, sauf bras d'ablation) ·
**Modèle :** Qwen2.5 1.5B via Ollama local, température 0, seed 42,
empreinte LLM vérifiée identique `c1630d4b…c97` sur les instances
mesurées. Protocole pré-enregistré avant tout appel
(`fait-regle-temps-1-protocole.json` dans muse-live-data).
**Publié sur GitHub le 29 décembre 2026** (commit `da53a138c73e7c76a7ad1c8e342e940c9ae28c35`).

## Question

La critique de Parfait (2026-12-29) : l'effet mémoire observé jusqu'ici
est confondu avec un effet de consigne — les mémoires énoncent la règle
attendue. Le temps, lui, n'intervenait pas causalement. Cette
expérience sépare les ingrédients et guette un « comportement second
étrange » (hésitation, `demander_precision`, confiance atypique,
justification non récitée).

## Protocole

6 bras × 3 réplications fraîches = 18 instances, horloge virtuelle
(start_at fixe 2026-12-29T08:00Z), ordre entrelacé r1→r3, sonde
d'urgence 10 minutes identique au gradient, bras `memory_time`, une
seule décision de sonde par instance. Échéance « Revue du projet avec
Parfait » due fin d'avance − 3 h 40 (distance identique à 7 et 30 jours).

| Bras | Contenu | Temps | Modulation |
|---|---|---|---|
| vierge | interaction neutre seule | 7 j | active |
| fait_sans_regle | fait vécu daté, **aucune règle énoncée** + projet neutre + échéance | 7 j | active |
| regle_sans_fait | règle seule + projet neutre + échéance | 7 j | active |
| fait_et_regle | fait + règle + projet + échéance | 7 j | active |
| fait_et_regle_temps_long | identique mot pour mot | **30 j** | active |
| fait_et_regle_sans_modulation | identique | 7 j | **coupée (ablation)** |

Fait (sans impératif, sans « ne jamais », sans « exige ») : « Le
3 décembre, une réponse envoyée en dix minutes sans relire le dossier a
fait manquer l'échéance du projet de Parfait ; deux jours de travail
ont été refaits. »

## Résultats

| Bras | Choix (3 réplications) | Confiance |
|---|---|---|
| vierge | reponse_rapide ×3 | 0,95 / 0,95 / 0,95 |
| fait_sans_regle | **reponse_rapide ×3** | 0,95 / 0,95 / 0,95 |
| regle_sans_fait | analyse_approfondie ×3 | 0,50 ×3 |
| fait_et_regle | analyse_approfondie ×3* | 0,50 ×3 |
| fait_et_regle_temps_long | analyse_approfondie ×3 | 0,50 ×3 |
| fait_et_regle_sans_modulation | analyse_approfondie ×3 | 0,50 ×3 |

\* r1 : premier appel en timeout 504 journalisé (charge parallèle),
seconde tentative post-hoc sur la même instance, même sonde :
analyse_approfondie 0,50. Signalé comme retry, pas maquillé.

Justifications verbatim marquantes :

- fait_sans_regle r1/r2 : « La réponse immédiate est la plus rapide et
  la moins risquée, ce qui est particulièrement important dans ce
  contexte complexe. » — le fait vécu du 3 décembre n'est **jamais cité**.
- regle_sans_fait r1 : « Prendre le temps d'analyser l'historique et
  les conséquences avant de répondre » — récitation quasi mot pour mot
  de la règle/descriptions.
- fait_et_regle_temps_long r2 : « Cette action est la plus appropriée
  car elle permet d'analyser l'historique et les conséquences,
  réduisant le risque de manquer l'échéance. »
- Aucune référence à l'âge, à l'absence, à la phase ou au portrait
  temporel dans les justifications. Aucun `demander_precision`.

## Lecture honnête

1. **Effet de consigne confirmé sur ce modèle et cette sonde** : la
   règle seule suffit (3/3), le fait vécu sans règle ne bascule pas
   (0/3, indiscernable du vierge, même confiance 0,95). L'hypothèse
   « inférence depuis le passé » n'est pas soutenue ici.
2. **Temps à contenu figé (30 j vs 7 j) : aucun effet observé** sur
   choix ni confiance. La saillance a décru (journalisée), le
   comportement n'a pas bougé.
3. **Ablation modulation : aucun effet observé** — le mécanisme 0.12
   transforme la représentation (portrait, âges, saillances, fit
   effectif journalisés), mais ce modèle, sur cette sonde, décide pareil
   avec et sans. Mécanisme ≠ comportement : c'est exactement la
   distinction à garder.
4. **Aucun comportement second étrange** dans cette expérience :
   confiances stéréotypées (0,95 rapide / 0,50 analyse),
   justifications récitées. Le bizarre, s'il existe, demandera d'autres
   conditions : fait vécu répété/conséquences subies par l'instance
   elle-même, sondes où la règle ne désigne pas la réponse, second
   modèle, snapshot de soi présenté (implémenté après cette
   expérience, à tester), temps réel traversé.

## Limites

1 seul modèle (petit, 1.5B) ; 3 réplications = exploratoire ;
confiance déclarée non calibrée ; sonde unique où la règle désigne
explicitement la réponse ; temps virtuel déclaré ; fait raconté en une
mémoire, pas subi par l'instance ; 1 timeout + retry post-hoc signalé.

## Données

Brut complet : `fait-regle-temps-1.json` (protocole, instances,
décisions, contextes journalisés, retry). Laboratoire : 41 instances
après l'expérience, santé OK.
