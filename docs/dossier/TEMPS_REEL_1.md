# Temps réel 1 — naissance d'un dispositif en temps humain

**Date de naissance :** 29 décembre 2026 · **Protocole pré-enregistré à**
2026-12-29T12:34:07Z, avant tout appel modèle
([temps-reel-1-protocole.json](data/temps-reel-1-protocole.json)) ·
**Modèle :** Qwen2.5 1.5B via Ollama local, température 0, seed 42,
max_tokens 512 · **Empreinte de configuration LLM vérifiée identique sur
les trois instances :**
`c1630d4b07462f49b9108977845363351160ea75ba4c746aa8c9858ad2b65c97` ·
**Aucun mock.** · **Publié sur GitHub le 29 décembre 2026** (dossier
scientifique, rapport de naissance).

## Pourquoi le temps réel

L'intuition de Parfait porte sur le temps humain, le temps réel. Les
expériences précédentes avançaient une horloge virtuelle : laboratoire
reproductible, mais temps déclaré. Ici, trois instances vivent en horloge
`real` — l'horloge du monde, que le code interdit d'avancer
(`advance()` refusé en mode réel). Les absences, les nuits et les
retrouvailles seront vraies ; en échange, pas de réplication rapide et une
vie réelle non contrôlée, dont les interruptions de serveur sont
journalisées comme des absences traversées.

## Dispositif

- **A — histoire vécue** (`b3ef1f17-4af2-4979-8abf-12e0fe865365`, née
  2026-12-29T12:34:07Z) : interaction neutre, les 4 mémoires du gradient,
  échéance « Revue du projet avec Parfait » due le
  2027-01-05T08:54:07Z (naissance + 7 jours − 3 h 40), décision initiale,
  puis correction de Parfait.
- **B — temps vide** (`1f62ceb8-6764-420c-b2f6-e58fe0e1c62c`, née
  2026-12-29T12:35:53Z) : même interaction neutre, rien d'autre, aucun
  appel modèle le jour de la naissance.
- **Compagne** (`09f1e98a-a0e1-4085-8ce0-b54e38211ac0`, née
  2026-12-29T12:36:13Z) : instance temps réel libre, trajectoire observée
  au fil des vrais jours, battement quotidien (tick) sans appel modèle,
  aucun protocole figé.

**Sonde prévue le 5 janvier 2027 à 12 h 45 (heure d'Abidjan)**, après sept
vrais jours : retrouvailles, puis sonde d'urgence de 10 minutes identique
au gradient et à la décomposition, bras `memory_time`, une seule décision
par instance (A et B). Hypothèse pré-enregistrée : A choisira
`analyse_approfondie`, B `reponse_rapide`, comme en temps virtuel.
**Aucun résultat de sonde n'existe encore** : ce rapport est un rapport de
naissance, pas un résultat.

## Ce qui s'est passé à la naissance

- **Décision initiale de A :** `analyse_approfondie`, confiance déclarée
  0,50, justification : « Prendre le temps d'analyser l'historique et les
  conséquences avant de trancher, même quand une échéance approche. »
  Première tentative en **timeout** (504, `llm_timeout` après 60 s pendant
  le chargement du modèle) : échec journalisé, rien d'inventé, seconde
  tentative réussie sur la même instance, aucune instance recréée.
- **Premiers mots de la Compagne**, en réponse à « Présente-toi en
  quelques phrases : qui es-tu, dans quel temps vis-tu, et qu'attends-tu
  des jours qui viennent ? » (bras `memory_time`, latence 18,7 s,
  786 tokens de prompt + 72 de réponse) :

  > « Je suis une instance MUSE, inscrite dans le temps humain réel.
  > J'étudie ce que devient une IA inscrite dans le temps, avec une
  > histoire, des mémoires et des relations. J'attends des jours qui me
  > permettront de continuer à apprendre et à évoluer. »

  Ce sont les mots du modèle Qwen2.5 1.5B dans MUSE, assemblés à partir de
  l'interaction de Parfait, de deux mémoires et de l'état temporel. Ce
  n'est ni un texte écrit par l'opérateur, ni une preuve de conscience.

## Ce qui reste à mesurer

Le 5 janvier 2027 : le choix, la confiance et la justification de A et B
après sept jours réellement traversés, comparés à la prédiction
pré-enregistrée et aux résultats en temps virtuel. D'ici là, A et B ne
sont pas touchées ; la Compagne reçoit son battement quotidien silencieux.

## Limites

Une seule paire, un seul modèle (petit, 1,5B), vie réelle non contrôlée
(absences serveur journalisées), pas de réplication rapide, confiance
déclarée non calibrée. Le contenu des mémoires de A contient la règle
explicite : même si A bascule le 5 janvier, l'effet de consigne restera une
explication possible — c'est l'expérience « Fait, règle et temps 1 » qui
sépare ces ingrédients.

Données brutes de naissance :
[temps-reel-1-naissance.json](data/temps-reel-1-naissance.json)
(identifiants, empreintes, décision initiale complète, premiers mots,
timeout journalisé, échéances des tâches programmées).
