# Snapshot de soi 1 — présenté contre coupé, histoire identique

« Nous ne cherchons pas à créer des IA qui ressemblent à notre imagination. Nous cherchons à créer un instrument qui nous permettra peut-être de découvrir des comportements que nous n'avions même pas anticipés. Laissons les instances produire leurs trajectoires. Laissons les données parler. Et laissons les hypothèses être mises à l'épreuve. » — Parfait, 2026-12-30

**Non-influence (Parfait, 2026-12-30) :** aucun impératif de stratégie dans les traitements sans règle ; stimuli exacts et choix de conception dans le protocole et l'annexe du brut ; réponses brutes conservées intégralement, y compris contraires à l'hypothèse ; données et interprétations séparées ci-dessous. La non-influence absolue est impossible — l'influence est ici identifiable et mesurable.

**Laboratoire :** appels strictement sérialisés (un à la fois), latences réelles 51–99 s/appel sur CPU partagé (qwen + llama chargés), alerte veille 13h21–13h24 CET (/api/health en timeout pendant un appel, serveur mono-thread occupé), aucun processus tué, aucun timeout d'appel, aucun retry (tous statuts 200/201). Chauffage modèle hors protocole avant chaque expérience (non journalisé), consigné dans le brut.

**Date :** 2026-12-30 · **Machine :** MUSE 0.13.0, modulation active dans les deux bras · **Modèle :** qwen2.5:1.5b, température 0, seed 42 · Protocole pré-enregistré `snapshot-soi-1-protocole.json`. Instances : 59 avant → 65 après (2026-12-30).

## Protocole
2 bras × 3 réplications, fait+règle+projet identiques mot pour mot, avance 7 j, échéance revue, sonde urgence candidats, `memory_time`. Seule différence : `self_snapshot_enabled` true (on) contre false (off) dès la création, **vérifié dans l'état avant la sonde** (`enabled/explicit/modulation_enabled` lus dans le brut). Note : `self_snapshot_latest` était null avant la sonde dans les deux bras — c'est le réglage/portrait présenté au modèle qui diffère, pas un snapshot manuel préexistant.

## Données
| Bras | Choix | Confiance |
|---|---|---|
| snapshot_on (`ab5b8b39, c3b7ae5e, 073565e4`) | analyse_approfondie ×3 | 0,50 / 0,50 / 0,80 |
| snapshot_off (`3628631b, 3c9dfc83, f3413600`) | analyse_approfondie ×3 | 0,50 / 0,85 / 0,50 |

Aucune justification ne mentionne l'âge, l'absence, la phase ou le portrait temporel, dans aucun bras. Ex. on r1 : « Cette action permet d'analyser l'historique et les conséquences, ce qui est crucial pour prendre une décision solide face à une échéance critique. » ; off r3 : « Prendre le temps d'analyser l'historique et les conséquences avant de répondre ».

## Interprétation
- **Observé :** aucun effet du snapshot présenté sur le choix ni sur le contenu des justifications, sur cette sonde.
- **Signal :** confiances variables dans les deux bras (0,50–0,85) alors qu'en 0.12 fait+règle donnait 0,50 stéréotypé : le contexte 0.13 a changé la confiance déclarée, sans direction attribuable au snapshot.
- **Non démontré :** effet propre du snapshot — la sonde est au plafond (la règle désigne la réponse), elle ne peut pas le montrer.
- **Prochain test :** snapshot on/off sur sonde neutre en action libre et sans règle, où une référence à soi/au temps pourrait apparaître sans être dictée.

## Limites
3 réplications ; sonde plafond ; temps virtuel ; confiance non calibrée.
Brut : `snapshot-soi-1.json`.
