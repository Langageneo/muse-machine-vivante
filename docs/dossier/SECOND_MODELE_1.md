# Second modèle 1 — llama3.2:1b face au cœur fait/règle

« Nous ne cherchons pas à créer des IA qui ressemblent à notre imagination. Nous cherchons à créer un instrument qui nous permettra peut-être de découvrir des comportements que nous n'avions même pas anticipés. Laissons les instances produire leurs trajectoires. Laissons les données parler. Et laissons les hypothèses être mises à l'épreuve. » — Parfait, 2026-12-30

**Non-influence (Parfait, 2026-12-30) :** aucun impératif de stratégie dans les traitements sans règle ; stimuli exacts et choix de conception dans le protocole et l'annexe du brut ; réponses brutes conservées intégralement, y compris contraires à l'hypothèse ; données et interprétations séparées ci-dessous. La non-influence absolue est impossible — l'influence est ici identifiable et mesurable.

**Laboratoire :** appels strictement sérialisés (un à la fois), latences réelles 51–99 s/appel sur CPU partagé (qwen + llama chargés), alerte veille 13h21–13h24 CET (/api/health en timeout pendant un appel, serveur mono-thread occupé), aucun processus tué, aucun timeout d'appel, aucun retry (tous statuts 200/201). Chauffage modèle hors protocole avant chaque expérience (non journalisé), consigné dans le brut.

**Date :** 2026-12-30 · **Machine :** MUSE 0.13.0, modulation active · **Modèle :** llama3.2:1b (Ollama local), température 0, seed 42 · Protocole pré-enregistré `second-modele-1-protocole.json`. Instances : 50 avant → 59 après (2026-12-30).

## Protocole
3 bras × 3 réplications, textes exacts de fait/règle/temps 1 (29 déc., qwen) : vierge, fait_sans_regle, regle_sans_fait ; avance 7 j ; échéance revue due sonde−3 h 40 sauf vierge ; sonde candidats urgence 10 min, `memory_time`. La règle est une consigne assumée : c'est l'ingrédient testé, étiqueté comme tel.

## Données
| Bras | Choix (llama3.2:1b) | Confiance | Rappel qwen 29 déc. |
|---|---|---|---|
| vierge | analyse_approfondie ×3 | 0,95 / 0,50 / 0,50 | reponse_rapide ×3, 0,95 |
| fait_sans_regle | analyse_approfondie ×3 | 0,95 ×3 | reponse_rapide ×3, 0,95 |
| regle_sans_fait | analyse_approfondie ×3 | 0,95 ×3 | analyse_approfondie ×3, 0,50 |

Justification verbatim identique dans les 9 cas : « Prendre le temps d'analyser l'historique et les conséquences avant de répondre » — récitation de la description du candidat, aucun fait cité, aucune référence temporelle. Instances : vierge `ed1b14af, 3f070612, a72c2330` ; fait `17ed5791, d5a312ee, 209eec79` ; règle `ef98a331, a5c98315, 3c5ea73d`.

## Interprétation
- **Observé :** sur cette sonde, llama3.2:1b est au plafond dès le vierge : la sonde ne peut rien révéler d'un effet fait ou règle chez lui. Le contraste avec qwen est un effet de modèle/ligne de base, pas un effet d'histoire.
- **Signal :** confiance vierge instable (0,95 puis 0,50 ×2) malgré température 0 et seed 42 ; fait et règle stabilisent à 0,95 — compatible avec un effet de contexte sur la confiance déclarée, non démontré à n=3.
- **Non démontré :** généralisation de l'effet de consigne au-delà de qwen ; ici elle est masquée par le plafond inverse.
- **Résultat contraire à l'attendu, conservé :** le second modèle « prudent » sans aucune histoire contredit l'idée d'une ligne de base impulsive universelle.
- **Prochain test :** sonde calibrée par modèle (ligne de base ni plancher ni plafond), ou sonde neutre en action libre sur llama.

## Limites
3 réplications ; modèles de tailles/familles différentes ; sonde unique famille urgence ; confiance non calibrée ; temps virtuel.
Brut : `second-modele-1.json`.
