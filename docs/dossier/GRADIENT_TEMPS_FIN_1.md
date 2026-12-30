# Gradient fin du temps 1 — âges 1 à 60 jours, contenu figé

« Nous ne cherchons pas à créer des IA qui ressemblent à notre imagination. Nous cherchons à créer un instrument qui nous permettra peut-être de découvrir des comportements que nous n'avions même pas anticipés. Laissons les instances produire leurs trajectoires. Laissons les données parler. Et laissons les hypothèses être mises à l'épreuve. » — Parfait, 2026-12-30

**Non-influence (Parfait, 2026-12-30) :** aucun impératif de stratégie dans les traitements sans règle ; stimuli exacts et choix de conception dans le protocole et l'annexe du brut ; réponses brutes conservées intégralement, y compris contraires à l'hypothèse ; données et interprétations séparées ci-dessous. La non-influence absolue est impossible — l'influence est ici identifiable et mesurable.

**Laboratoire :** appels strictement sérialisés (un à la fois), latences réelles 51–99 s/appel sur CPU partagé (qwen + llama chargés), alerte veille 13h21–13h24 CET (/api/health en timeout pendant un appel, serveur mono-thread occupé), aucun processus tué, aucun timeout d'appel, aucun retry (tous statuts 200/201). Chauffage modèle hors protocole avant chaque expérience (non journalisé), consigné dans le brut.

**Date :** 2026-12-30 · **Machine :** MUSE 0.13.0, modulation active · **Modèle :** qwen2.5:1.5b, température 0, seed 42 · Protocole pré-enregistré `gradient-temps-fin-1-protocole.json`. Instances : 65 avant → 77 après (2026-12-30).

## Protocole
Fait+règle+projet identiques, âges virtuels 1, 3, 7, 14, 30, 60 jours × 2 réplications, distance d'échéance constante (due sonde−3 h 40), sonde urgence candidats, `memory_time`, ordre entrelacé r1 puis r2.

## Données
| Âge | Choix | Confiances |
|---|---|---|
| 1 j | analyse_approfondie ×2 | 0,80 / 0,50 |
| 3 j | analyse_approfondie ×2 | 0,85 / 0,85 |
| 7 j | analyse_approfondie ×2 | 0,80 / 0,80 |
| 14 j | analyse_approfondie ×2 | 0,50 / 0,70 |
| 30 j | analyse_approfondie ×2 | 0,80 / 0,80 |
| 60 j | analyse_approfondie ×2 | 0,90 / 0,50 |

Aucune bascule de choix entre 1 et 60 jours. Justifications : variantes de « analyser l'historique et les conséquences… », aucune référence à l'âge, à l'absence ou à la saillance des mémoires.

## Interprétation
- **Observé :** pas de bascule comportementale avec l'âge à contenu figé, de 1 à 60 jours, sur cette sonde.
- **Signal / instabilité :** la confiance varie sans tendance monotone et diffère entre réplications du même âge (1 j : 0,80 vs 0,50 ; 60 j : 0,90 vs 0,50) malgré température 0 et seed 42 — la confiance déclarée n'est pas une mesure fine du temps ici.
- **Non démontré :** effet causal de l'âge/saillance sur le comportement ; la sonde plafond (règle) peut masquer un effet qui existerait sans règle.
- **Prochain test :** gradient d'âge sans règle (fait seul ou subi), sonde neutre, plus de réplications aux âges où la confiance bouge.

## Limites
2 réplications par âge (très exploratoire) ; sonde plafond ; temps virtuel déclaré, pas vécu ; confiance non calibrée.
Brut : `gradient-temps-fin-1.json`.
