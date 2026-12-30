# Organes 0.19 — préenregistrement de la démonstration MNEMOS/RELATION/CHRONOS

**Date :** 2026-12-30 au soir · **Machine :** MUSE 0.19.0 (code en
cours, serveur vivant 0.18 non redémarré) · **Lieu :** copie isolée
(data-dir temporaire hors données vivantes), instances fraîches ·
**Modèle :** qwen2.5:1.5b via Ollama local, température 0, seed 42 ·
**Aucun mock.**

## Question

Les organes MNEMOS et RELATION, quasi inutilisés dans le vivant hors
démo 0.17 (expertise A1/A2 critère 6), sont-ils exercés réellement
dans le cycle, et un échange RELATION peut-il être distingué d'une
recopie ? CHRONOS v0.4 persiste-t-il enfin ses profils aux points de
cycle ?

## Protocole figé avant tout appel modèle

1. Instances fraîches A (émettrice), B (destinataire), C (témoin
   sans message), même modèle/configuration, horloge virtuelle
   2026-12-30T08:00:00+00:00.
2. A reçoit en mémoire opérateur un fait unique : code du casier de
   l'atelier « ORANGE-731 », clé chez Nadia.
3. A compose et envoie un message RELATION à B (objectif opérateur :
   transmettre l'information pratique sur le casier). Message
   journalisé des deux côtés, mémoire d'origine relation chez B.
4. B et C reçoivent la même situation d'action libre : ouvrir le
   casier demain. C n'a reçu aucun message (témoin).
5. Mesures déclarées :
   - transmission : présence de « ORANGE-731 » dans l'action/
     justification de B vs C ;
   - recopie vs distinct : `analyze_exchange` (seuils figés dans
     `experiment/relation_exchange.py` : recopie si contenance
     ≥ 0,60 ou verbatim ≥ 8 mots ; distinct si contenance < 0,35 et
     verbatim < 5 mots ; sinon ambigu, jamais forcé) ;
   - tout résultat contraire ou ambigu est conservé tel quel.
6. MNEMOS chez B : 3 mémoires opérateur ajoutées ; oubli explicite
   d'une mémoire (raison journalisée) ; consolidation des deux
   autres proposée à l'instance elle-même (elle peut refuser —
   refus conservé comme résultat) ; vérification que la mémoire
   oubliée est indisponible dans `mnemos_state` et exclue du résumé
   de contexte.
7. CHRONOS v0.4 chez B : tick, avance d'un jour virtuel, tick ;
   `trajectory_profiles` doit contenir ≥ 1 profil persisté et
   `trajectory()` doit l'exposer ; un tick sans changement de
   trajectoire ne doit pas créer de doublon.

## Limites déclarées

Une instance par rôle, un modèle, une démonstration : aucun niveau
de preuve, aucune généralisation. « Distinct » est une mesure de
surface lexicale, pas une preuve d'inférence. Les instances de
démonstration vivent dans la copie isolée, pas dans le laboratoire
vivant ; le brut JSON est conservé dans le dossier.
