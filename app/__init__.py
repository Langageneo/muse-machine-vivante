"""MUSE 0.10 — serveur local et Observatoire (chantier C).

Transport HTTP : app.server. Logique de routage/validation testable
sans socket : app.api. Aucune dépendance externe (stdlib uniquement).
"""

__all__ = ["api", "server"]
__version__ = "0.10.0"
