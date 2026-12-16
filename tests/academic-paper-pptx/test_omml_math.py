"""V4.1.0 方案B：原生公式管线单元测试（默认不依赖真实 node/npm）。"""
import os
import shutil
import sys
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills/academic-paper-pptx/scripts"))
import native_office_math as nom
from native_office_math import M

MATHML = "<math xmlns='http://www.w3.org/1998/Math/MathML'><msup><mi>x</mi><mn>2</mn></msup><mo>+</mo><mi>y</mi></math>"

VALID_OMML = (
    '<m:oMath xmlns:m="%s" xmlns:w="%s" w:val="x">'
    '<m:r><m:t>x^2+y</m:t></m:r>'
    "</m:oMath>"
) % (M, "http://schemas.openxmlformats.org/wordprocessingml/2006/main")


def _ok_run(stdout):
    return MagicMock(returncode=0, stdout=stdout, stderr="")


class NativeOmmlTests(unittest.TestCase):
    def setUp(self):
        self.module = str(Path(__file__).resolve().parents[2] / "mml2omml.mjs")
        self.node_js = str(Path(__file__).resolve().parents[2] / "node_modules/mathml2omml/dist/index.js")

    def _call(self, latex=r"x^2+y", node_module=None, run=None, convert=None):
        with patch("latex2mathml.converter.convert", return_value=(convert if convert is not None else MATHML)), \
             patch("native_office_math.shutil.which", return_value="/usr/bin/node"), \
             patch("native_office_math.subprocess.run", return_value=(run if run is not None else _ok_run(VALID_OMML))), \
             patch("native_office_math._resolve_node_module", return_value=self.node_js):
            return nom.latex_to_word_omml(latex, node_module)

    def test_latex_to_word_omml_clean(self):
        out = self._call()
        self.assertIsInstance(out, bytes)
        self.assertEqual(out.count(b"<m:oMath"), 1)
        self.assertNotIn(b"xmlns:w", out)
        self.assertIn(b"x^2+y", out)
        self.assertIn(b"<m:t", out)

    def test_math_node_formatting(self):
        with patch("native_office_math.latex_to_word_omml", return_value=VALID_OMML.encode("utf-8")):
            node = nom.math_node(r"x^2+y")
        xml = __import__("lxml.etree", fromlist=["tostring"]).tostring(node, encoding="unicode")
        self.assertIn('sz="2100"', xml)
        self.assertIn('val="20242B"', xml)
        self.assertIn("Cambria Math", xml)

    def test_empty_latex(self):
        for value in ("", "   ", None):
            with self.assertRaises(ValueError):
                self._call(latex=value)

    def test_convert_merror(self):
        with self.assertRaises(RuntimeError):
            self._call(convert="<math><merror>unsupported</merror></math>")

    def test_convert_empty(self):
        with self.assertRaises(RuntimeError):
            self._call(convert="")

    def test_convert_missing_math(self):
        with self.assertRaises(RuntimeError):
            self._call(convert="<html>not mathml</html>")

    def test_module_missing(self):
        with patch("latex2mathml.converter.convert", return_value=MATHML), \
             patch("native_office_math._resolve_node_module", return_value=None):
            with self.assertRaises(RuntimeError):
                nom.latex_to_word_omml(r"x^2+y")

    def test_node_nonzero_exit(self):
        bad = MagicMock(returncode=1, stdout="", stderr="boom")
        with self.assertRaises(RuntimeError) as ctx:
            self._call(run=bad)
        self.assertIn("boom", str(ctx.exception))

    def test_two_omath(self):
        two = (
            '<m:oMath xmlns:m="%s"><m:r><m:t>a</m:t></m:r></m:oMath>'
            '<m:oMath xmlns:m="%s"><m:r><m:t>b</m:t></m:r></m:oMath>'
        ) % (M, M)
        with self.assertRaises(RuntimeError):
            self._call(run=_ok_run(two))


@unittest.skipUnless(os.environ.get("PPTX_OMML_INTEGRATION") == "1", "Set PPTX_OMML_INTEGRATION=1")
class RealIntegrationTests(unittest.TestCase):
    def test_real_conversion(self):
        js = os.environ.get("PPTX_MATHML2OMML")
        if not shutil.which("node") or not js or not Path(js).is_file():
            self.skipTest("node / PPTX_MATHML2OMML not available")
        try:
            import latex2mathml  # noqa: F401
        except ImportError:
            self.skipTest("latex2mathml not installed")
        out = nom.latex_to_word_omml(r"x^2+y", node_module=js)
        self.assertEqual(out.count(b"<m:oMath"), 1)
        self.assertIn(b"<m:sSup", out)  # OMML uses m:sSup for a superscript


if __name__ == "__main__":
    unittest.main()
