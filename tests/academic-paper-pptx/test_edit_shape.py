import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile
from pptx import Presentation
from pptx.util import Inches
sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"skills/academic-paper-pptx/scripts"))
from edit_shape import edit, guard

class NativeEditTests(unittest.TestCase):
    def test_geometry_and_package_preservation(self):
        with tempfile.TemporaryDirectory() as td:
            src, out = Path(td)/"source.pptx", Path(td)/"out.pptx"
            p = Presentation()
            s = p.slides.add_slide(p.slide_layouts[6])
            sh = s.shapes.add_textbox(Inches(1), Inches(1), Inches(3), Inches(1))
            sh.name = "target"; sh.text = "Evidence"
            other = s.shapes.add_textbox(Inches(4), Inches(1), Inches(3), Inches(1))
            other.text = "Unchanged"
            p.save(str(src))
            original = src.read_bytes()
            with patch("edit_shape.shutil.which", return_value=None):
                r = edit(src, out, 1, "target", {"x":2})
            self.assertEqual(r["writer"], "python-pptx")
            self.assertEqual(src.read_bytes(), original)
            q = Presentation(str(out))
            self.assertEqual(q.slides[0].shapes[0].left, Inches(2))
            self.assertEqual(q.slides[0].shapes[1].text, "Unchanged")
            with zipfile.ZipFile(src) as a, zipfile.ZipFile(out) as b:
                self.assertEqual([n for n in a.namelist() if a.read(n)!=b.read(n)],
                                 ["ppt/slides/slide1.xml"])
                with self.assertRaises(ValueError):
                    guard(a.read("ppt/slides/slide1.xml"),
                          b.read("ppt/slides/slide1.xml").replace(b"Unchanged", b"Modified"),
                          "target", {"x":2})
            with self.assertRaises(FileExistsError):
                edit(src, out, 1, "target", {"x":3})

if __name__ == "__main__":
    unittest.main()
