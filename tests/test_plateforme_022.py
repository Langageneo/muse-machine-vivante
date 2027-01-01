"""Plateforme MUSE : cubes 3D, graphiques, tableaux, identité Nuit lagune 0.23."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class Plateforme022Tests(unittest.TestCase):
    def test_static_spectaculaire(self):
        html = (ROOT / "app/static/index.html").read_text()
        js = (ROOT / "app/static/app.js").read_text()
        css = (ROOT / "app/static/styles.css").read_text()
        for needle in ("visual-hero-waiting", "visual-hero-confirmed",
                       "pf-countdown", "pf-treemap", "pf-stacked",
                       "pf-incoming", "pf-latest-blocks", "pf-latest-events"):
            self.assertIn(needle, html)
        for needle in ("pfCube", "pfTreemap", "pfStackedChart",
                       "pfIncomingChart", "pfRenderCountdown", "pf-cube-fresh"):
            self.assertIn(needle, js)
        for needle in (".pf-cube::before", ".pf-cube::after",
                       ".pf-hero-sep", "border-left:3px dashed"):
            self.assertIn(needle, css)
        self.assertNotIn("cdn", html.lower())
        # Identité propre MUSE 0.23, distincte de mempool.
        for needle in ("--muse-coral:#ff7a66", "--muse-emerald:#12b981",
                       "--muse-sand:#f0d9a7", "Nuit lagune"):
            self.assertIn(needle, css)
        for mempool_color in ("#7c3aed", "#d9a514", "#e7b91e"):
            self.assertNotIn(mempool_color, css)
            self.assertNotIn(mempool_color, js)

    def test_version_023(self):
        from app import __version__
        from app.visual import VISUAL_VERSION
        self.assertEqual(__version__, "0.25.1")
        self.assertEqual(VISUAL_VERSION, "plateforme-visuelle-0.25.1")

if __name__ == "__main__":
    unittest.main()
