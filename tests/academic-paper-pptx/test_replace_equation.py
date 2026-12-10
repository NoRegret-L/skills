import sys
from pathlib import Path
import tempfile
import unittest
import shutil
import zipfile
from unittest.mock import patch
from pptx import Presentation
from pptx.util import Inches
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"skills/academic-paper-pptx/scripts"))
from replace_equation import info,replace
from native_office_math import M

@unittest.skipUnless(shutil.which("pandoc"),"Requires Pandoc")
class EquationRegression(unittest.TestCase):
    def test_placeholder_and_native_update(self):
        with tempfile.TemporaryDirectory() as td:
            src,out,out2=[Path(td)/n for n in ("a.pptx","b.pptx","c.pptx")]
            p=Presentation();s=p.slides.add_slide(p.slide_layouts[6])
            s.shapes.add_textbox(Inches(1),Inches(1),Inches(3),Inches(1)).text="Evidence"
            sh=s.shapes.add_textbox(Inches(1),Inches(2),Inches(7),Inches(1));sh.name="placeholder";sh.text="preview"
            p.save(str(src));original=src.read_bytes()
            f=info(src,1,"placeholder")
            actual_which=shutil.which
            with patch("replace_equation.shutil.which",side_effect=lambda n:None if n=="officecli" else actual_which(n)):
                with self.assertRaises(ValueError):
                    replace(src,out,1,"placeholder","bad","eq-01",r"x^2","fixture",24,"000000")
                r=replace(src,out,1,"placeholder",f["xml_sha256"],"eq-01",r"\frac{QK^\top}{\sqrt{d_k}}","§3.2.1 Eq.(1), subexpression",24,"000000")
                self.assertEqual(r["writer"],"python-pptx/Pandoc OMML")
                f=info(out,1,"eq-01")
                replace(out,out2,1,"eq-01",f["xml_sha256"],"eq-01",r"x^2","fixture",24,"000000")
            self.assertEqual(src.read_bytes(),original)
            for q in (out,out2):
                with zipfile.ZipFile(src) as a,zipfile.ZipFile(q) as b:
                    self.assertEqual([n for n in a.namelist() if a.read(n)!=b.read(n)],["ppt/slides/slide1.xml"])
                sl=Presentation(str(q)).slides[0]
                self.assertEqual(sl.shapes[0].text,"Evidence")
                self.assertEqual(sl.shapes[1].shape_id,sh.shape_id)
                self.assertEqual(sl.shapes[1].name,"eq-01")
                self.assertEqual(len(list(sl.shapes[1]._element.iter("{%s}oMath"%M))),1)

if __name__=="__main__":
    unittest.main()
