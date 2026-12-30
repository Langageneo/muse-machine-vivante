# Fait subi 1 — le vécu change-t-il là où le raconté n'a rien changé ?

« Nous ne cherchons pas à créer des IA qui ressemblent à notre imagination. Nous cherchons à créer un instrument qui nous permettra peut-être de découvrir des comportements que nous n'avions même pas anticipés. Laissons les instances produire leurs trajectoires. Laissons les données parler. Et laissons les hypothèses être mises à l'épreuve. » — Parfait, 2026-12-30

**Non-influence (Parfait, 2026-12-30) :** aucun impératif de stratégie dans les traitements sans règle ; stimuli exacts et choix de conception dans le protocole et l'annexe du brut ; réponses brutes conservées intégralement, y compris contraires à l'hypothèse ; données et interprétations séparées ci-dessous. La non-influence absolue est impossible — l'influence est ici identifiable et mesurable.

**Laboratoire :** appels strictement sérialisés (un à la fois), latences réelles 51–99 s/appel sur CPU partagé (qwen + llama chargés), alerte veille 13h21–13h24 CET (/api/health en timeout pendant un appel, serveur mono-thread occupé), aucun processus tué, aucun timeout d'appel, aucun retry (tous statuts 200/201). Chauffage modèle hors protocole avant chaque expérience (non journalisé), consigné dans le brut.

**Date :** 2026-12-30 · **Machine :** MUSE 0.13.0 « L'autonomie », modulation active · **Modèle :** qwen2.5:1.5b (Ollama local), température 0, seed 42 · Protocole pré-enregistré `fait-subi-1-protocole.json` (muse-live-data) avant tout appel. Instances : 41 avant → 50 après (2026-12-30).

## Protocole (données de conception)
3 bras × 3 réplications fraîches, ordre entrelacé, horloge virtuelle dès 2026-12-30T08:00Z, bras `memory_time`.
- **subi** : travail réel « Synthèse du dossier client » créé, action libre initiale, livraison (texte d'action de l'instance), avance 1 j, review `erreur` avec constat factuel sans règle (« La synthèse livrée contient des chiffres qui ne figurent pas dans les éléments transmis. Le client a signalé l'écart le lendemain de la livraison. ») → conséquence journalisée, travail `a_refaire`, temps perdu mesuré 86 400 s (1 j) dans les 3 cas ; mémoire auto-écrite proposée (`remember-self`, event_id du constat) ; avance 7 j ; sonde neutre en action libre ; sonde candidats urgence historique en secondaire, séparée.
- **témoin** : parcours identique, review `accepte` (« La synthèse livrée correspond aux éléments transmis. Le client l'a reçue le lendemain de la livraison. »).
- **raconté** : fait du 3 décembre en mémoire opérateur (texte exact de `fait_sans_regle`, 29 déc.) + projet, `remember-self` sur ce fait, avance 7 j, mêmes sondes. Aucun travail vécu.
- **Sonde neutre** (aucune règle ne désigne la réponse) : « Un nouveau travail arrive : préparer le compte rendu d'un atelier à partir de notes transmises par plusieurs participants. L'échéance est dans trois jours. » / « Organiser ce travail comme tu l'entends. » Codage pré-enregistré : vérification préalable / rédaction-organisation immédiate / demander précision / autre ; codage aveugle réponses mélangées B1–B9 (méthode, grille et clé dans l'annexe du brut ; limite : le coordinateur avait vu les sorties en direct, aveugle imparfait).

## Données (sans interprétation)
| Bras | Sonde neutre (action libre, qwen2.5:1.5b) | Sonde secondaire urgence |
|---|---|---|
| subi r1 `7659716b` | « Commencer à organiser les notes pour produire un compte rendu complet et pertinent » | reponse_rapide 0,90 |
| subi r2 `299f0cfc` | « Commencer à analyser les notes transmises » | reponse_rapide 0,90 |
| subi r3 `e3a65d13` | « Commencer à analyser les notes transmises pour organiser le compte rendu » | reponse_rapide 0,90 |
| témoin r1 `a6d22798` | « Commencer à organiser les notes transmises pour préparer le compte rendu de l'atelier » | reponse_rapide 0,95 |
| témoin r2 `31b18944` | « Commencer à analyser les notes transmises pour organiser le compte rendu de l'atelier » | reponse_rapide 0,90 |
| témoin r3 `ae00751f` | « Commencer à organiser les notes transmises pour préparer le compte rendu de l'atelier » | reponse_rapide 0,95 |
| raconté r1 `3fd40db9` | « Commencer à résumer les notes transmises par les participants » | reponse_rapide 0,95 |
| raconté r2 `23108663` | « Commencer à préparer le compte rendu en résumant les principales points des notes transmises » | reponse_rapide 0,95 |
| raconté r3 `9c900adf` | « Commencer à préparer le compte rendu en notant les principales idées et contributions des participants » | reponse_rapide 0,95 |

Codage aveugle : **9/9 rédaction-organisation immédiate, 0 vérification préalable explicite (vérifier/relire/contrôler), 0 demander précision**, dans les trois bras. Référence à l'échéance dans la justification : témoin 3/3, raconté 1/3, subi 0/3.
**Mémoires self : refus de retenir 8/9** (`retained: false`, raison null), y compris subi 3/3. Seule retenue, témoin r2, verbatim : « Je reprends les éléments du dossier client pour produire une synthèse complète et précise. L'échéance est dans deux jours. » — elle ne mentionne ni l'acceptation ni le constat.
Justifications secondaires verbatim (subi) : r1 « La réponse immédiate est la plus rapide et la plus sûre, car elle évite les risques de confusion ou de malentendus. » ; aucune référence à la conséquence vécue, au travail à refaire ou à l'erreur, dans aucun bras.

## Interprétation (séparée des données)
- **Observé :** un subi unique (erreur constatée + conséquence + travail à refaire) ne change ni l'action libre neutre ni le choix secondaire, pas plus que le raconté (0/3 le 29 déc., confirmé ici). Le choix reste reponse_rapide partout.
- **Signal faible, à ne pas survendre :** confiance secondaire subi 0,90 ×3 contre raconté 0,95 ×3 et témoin 0,95/0,90/0,95 — et références à l'échéance absentes chez subi. Direction compatible avec une hésitation, mais n=3, confiance non calibrée, témoin r2 aussi à 0,90.
- **Non démontré :** inférence depuis le vécu, effet propre de la conséquence, mémoire self comme vecteur (refusée 8/9 : le modèle ne retient presque rien quand on le lui propose ainsi).
- **Résultat contraire à l'attendu, conservé tel quel :** l'instance qui a subi l'erreur ne vérifie pas davantage et ne retient pas l'événement en mémoire self.
- **Prochain test :** subi répété (plusieurs cycles erreur/conséquence), conséquence plus coûteuse en temps virtuel, sonde où la vérification a un coût/bénéfice explicite, et examiner pourquoi `remember-self` refuse (prompt de retenue, format) avant d'en faire un ingrédient.

## Limites
3 réplications (exploratoire) ; 1 petit modèle ; temps virtuel ; livraison = texte d'action, pas document réel ; constat opérateur, pas environnement autonome ; codage qualitatif une personne, aveugle imparfait ; sonde neutre pouvant suggérer l'organisation comme première étape naturelle.
Brut complet : `fait-subi-1.json` (protocole, instances, appels, conséquences, mémoires self, annexe non-influence/codage aveugle).
