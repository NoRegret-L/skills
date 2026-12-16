import json
import os
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "skills/academic-paper-pptx/scripts"
sys.path.insert(0, str(SCRIPTS))
from export_deck import PACKAGE, PIN, SLIDE_WIDTH_IN, SLIDE_HEIGHT_IN, VIEWPORT_W, VIEWPORT_H


class ToolchainPinsTest(unittest.TestCase):
    def test_dom_to_pptx_pin_is_v2_1_3(self):
        self.assertEqual(PACKAGE, "dom-to-pptx")
        self.assertEqual(PIN, "2.1.3")
        npm = (ROOT / "requirements-npm.txt").read_text(encoding="utf-8")
        self.assertIn("dom-to-pptx@2.1.3", npm)

    def test_mathjax_4_1_3_pin_is_preview_only(self):
        npm = (ROOT / "requirements-npm.txt").read_text(encoding="utf-8")
        self.assertIn("mathjax@4.1.3", npm)
        skill = (ROOT / "skills/academic-paper-pptx/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("MathJax", skill)
        self.assertIn("preview", skill.lower())

    def test_omml_pipeline_pins_and_license_disclosure(self):
        req = (ROOT / "requirements-ppt-integration.txt").read_text(encoding="utf-8")
        self.assertIn("latex2mathml==3.81.1", req)
        npm = (ROOT / "requirements-npm.txt").read_text(encoding="utf-8")
        self.assertIn("mathml2omml@0.5.0", npm)
        self.assertIn("LGPL", npm.upper())

    def test_canvas_matches_16_9_tokens(self):
        tokens = json.loads((ROOT / "skills/academic-paper-pptx/references/design-tokens.json").read_text(encoding="utf-8"))
        self.assertEqual(tokens["canvas"]["width_px"], VIEWPORT_W)
        self.assertEqual(tokens["canvas"]["height_px"], VIEWPORT_H)
        self.assertEqual(tokens["canvas"]["emu_per_px"] * VIEWPORT_W, tokens["canvas"]["width_emu"])
        self.assertEqual(tokens["canvas"]["emu_per_px"] * VIEWPORT_H, tokens["canvas"]["height_emu"])
        self.assertAlmostEqual(float(SLIDE_WIDTH_IN) / float(SLIDE_HEIGHT_IN), 16.0 / 9.0, places=4)

    def test_approved_font_sizes_only(self):
        tokens = json.loads((ROOT / "skills/academic-paper-pptx/references/design-tokens.json").read_text(encoding="utf-8"))
        self.assertEqual(set(tokens["font_pt"].values()), {15, 18, 21, 36, 58})
        self.assertEqual(tokens["fonts"]["chinese"], "Microsoft YaHei")
        self.assertEqual(tokens["fonts"]["latin"], "Arial")
        self.assertEqual(tokens["fonts"]["math"], "Cambria Math")

    def test_mathjax_installed_version_if_available(self):
        # CI and the local probe install MathJax at MATHJAX_DIR. When present,
        # verify the actual installed package version, not only the pin text.
        root = os.environ.get("MATHJAX_DIR")
        if not root:
            self.skipTest("MATHJAX_DIR not set")
        pkg = Path(root) / "mathjax" / "package.json"
        if not pkg.is_file():
            pkg = Path(root) / "package.json"
        if not pkg.is_file():
            self.skipTest("MathJax package.json not found")
        self.assertEqual(json.loads(pkg.read_text(encoding="utf-8"))["version"], "4.1.3")

    def test_no_external_mathjax_raster_export_path(self):
        # Native formula pipeline must not depend on an image fallback writer.
        code = (SCRIPTS / "native_office_math.py").read_text(encoding="utf-8")
        self.assertIn("latex2mathml", code)
        self.assertIn("mathml2omml", code)
        self.assertIn("oMath", code)


if __name__ == "__main__":
    unittest.main()
