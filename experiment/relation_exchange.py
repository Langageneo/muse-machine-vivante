"""Distinguer échange RELATION distinct et recopie (0.19).

Un message reçu entre dans le contexte de la destinataire ; sa
production ultérieure peut simplement recopier le message (reprise
de surface, mesurée massive en phase 1) ou produire un contenu
distinct qui l'utilise. Ce module mesure, avec des seuils déclarés
avant usage, le recouvrement lexical entre le message reçu et la
production de la destinataire :

- ``recopie`` : contenance >= 0,60 ou plus longue suite verbatim
  >= 8 mots ;
- ``distinct`` : contenance < 0,35 et suite verbatim < 5 mots ;
- ``ambigu`` : entre les deux — jamais forcé dans une case.

La contenance est |mots(sortie) ∩ mots(message)| / |mots(sortie)|
(mots de contenu, accents repliés, mots-outils retirés). C'est une
mesure de surface, pas une preuve d'inférence : un échange
« distinct » dit seulement que la sortie n'est pas une recopie
lexicale du message reçu.
"""
from __future__ import annotations

import re
import unicodedata

RELATION_EXCHANGE_VERSION = "relation-exchange-0.19.0"

STOPWORDS = {
    "le", "la", "les", "de", "des", "du", "un", "une", "et", "a",
    "au", "aux", "en", "dans", "sur", "pour", "par", "avec", "sans",
    "est", "sont", "je", "tu", "il", "elle", "nous", "vous", "ils",
    "ce", "cette", "ces", "que", "qui", "ne", "pas", "plus", "se",
    "son", "sa", "ses", "mon", "ma", "mes", "ton", "ta", "tes",
    "etre", "avoir", "faire", "comme", "mais", "ou", "si", "y",
}


def _fold(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in decomposed
                   if not unicodedata.combining(c))


def tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", _fold(text or ""))


def content_tokens(text: str) -> list[str]:
    return [t for t in tokens(text) if t not in STOPWORDS and len(t) > 2]


def _longest_verbatim_run(source: list[str], output: list[str]) -> int:
    """Plus longue suite de mots consécutifs commune (verbatim)."""
    if not source or not output:
        return 0
    positions: dict[str, list[int]] = {}
    for i, tok in enumerate(source):
        positions.setdefault(tok, []).append(i)
    best = 0
    # DP par diagonales : longueur de suite se terminant ici.
    prev: dict[int, int] = {}
    for tok in output:
        cur: dict[int, int] = {}
        for i in positions.get(tok, []):
            cur[i] = prev.get(i - 1, 0) + 1
            best = max(best, cur[i])
        prev = cur
    return best


def analyze_exchange(received_text: str, recipient_output: str) -> dict:
    """Classe la production de la destinataire vs message reçu."""
    source_content = set(content_tokens(received_text))
    output_content = content_tokens(recipient_output)
    output_set = set(output_content)
    containment = (len(output_set & source_content) / len(output_set)
                   if output_set else 0.0)
    run = _longest_verbatim_run(tokens(received_text),
                                tokens(recipient_output))
    novel = (len(output_set - source_content) / len(output_set)
             if output_set else 0.0)
    if containment >= 0.60 or run >= 8:
        classification = "recopie"
    elif containment < 0.35 and run < 5:
        classification = "distinct"
    else:
        classification = "ambigu"
    return {
        "version": RELATION_EXCHANGE_VERSION,
        "classification": classification,
        "containment": round(containment, 4),
        "longest_verbatim_run_words": run,
        "novel_content_ratio": round(novel, 4),
        "source_content_words": len(source_content),
        "output_content_words": len(output_set),
        "seuils": {"recopie": "contenance>=0.60 ou verbatim>=8 mots",
                   "distinct": "contenance<0.35 et verbatim<5 mots",
                   "ambigu": "entre les deux, jamais forcé"},
        "note": ("mesure de surface lexicale ; « distinct » ne prouve "
                 "pas une inférence, seulement l'absence de recopie"),
    }
