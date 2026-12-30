"""MUSE 0.15 « Attribution encadrée » — serveur local et Observatoire.

Transport HTTP : app.server. Logique de routage/validation testable
sans socket : app.api. Aucune dépendance externe (stdlib uniquement).
"""

__all__ = ["api", "server"]
__version__ = "0.15.0"
