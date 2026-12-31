"""Plateforme spectaculaire 0.22 : cubes 3D, graphiques, tableaux, export."""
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

    def test_version_022(self):
        from app import __version__
        from app.visual import VISUAL_VERSION
        self.assertEqual(__version__, "0.22.0")
        self.assertEqual(VISUAL_VERSION, "plateforme-visuelle-0.22.0")

if __name__ == "__main__":
    unittest.main()
