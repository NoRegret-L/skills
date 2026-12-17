import tempfile
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
import zipfile
from PIL import Image
from pptx import Presentation
from pptx.util import Inches
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"skills/academic-paper-pptx/scripts"))
from replace_table import replace_table,cells
from replace_equation import info
from normalize_flat import normalize
from qa_pptx_objects import inspect

class FlatTableTests(unittest.TestCase):
    def test_table_preservation_and_flat_idempotence(self):
        with tempfile.TemporaryDirectory() as td:
            d=Path(td);a,b,c,e=[d/(k+".pptx") for k in "abce"]
            image=d/"preview.png";Image.new("RGB",(500,200),"white").save(image)
            p=Presentation();s=p.slides.add_slide(p.slide_layouts[6])
            s.shapes.add_textbox(Inches(1),Inches(1),Inches(6),Inches(.5)).text="Evidence"
            target=s.shapes.add_picture(str(image),Inches(1),Inches(2),Inches(6),Inches(2));target.name="table-preview"
            p.save(a);original=a.read_bytes()
            data=[["Model","EN-DE","EN-FR"],["Transformer","28.4","41.0"]]
            m=info(a,1,target.name)
            with patch("replace_table.shutil.which",return_value=None):
                with self.assertRaises(ValueError):replace_table(a,b,1,target.name,"bad","tbl-1",data,14,"Table 2")
                r=replace_table(a,b,1,target.name,m["xml_sha256"],"tbl-1",data,14,"Table 2")
            self.assertEqual(r["writer"],"python-pptx")
            self.assertEqual(r["emphasis_status"],"NO_RANKING_BASIS")
            self.assertEqual(r["emphasis_counts"],{"best":0,"second":0})
            self.assertEqual(a.read_bytes(),original)
            self.assertEqual(cells(Presentation(b).slides[0].shapes[1]),data)
            with zipfile.ZipFile(a) as z,zipfile.ZipFile(b) as w:
                self.assertEqual([n for n in z.namelist() if z.read(n)!=w.read(n)],["ppt/slides/slide1.xml"])
            normalize(b,c);r=normalize(c,e)
            self.assertEqual(r["changed_parts"],[])
            self.assertEqual(inspect(c,{"slides":[{"text":["Evidence","28.4"],"equations":[]}]},flat_style=True)["status"],"PASS_STRUCTURAL_ONLY")
            self.assertEqual(cells(Presentation(c).slides[0].shapes[1]),data)

    def test_three_line_table_has_no_vertical_rules_or_colored_fill(self):
        with tempfile.TemporaryDirectory() as td:
            d=Path(td);b=d/"b.pptx"
            image=d/"preview.png";Image.new("RGB",(300,100),"white").save(image)
            p=Presentation();s=p.slides.add_slide(p.slide_layouts[6])
            t=s.shapes.add_picture(str(image),Inches(1),Inches(1),Inches(6),Inches(2));t.name="tbl"
            p.save(d/"a.pptx")
            m=info(d/"a.pptx",1,t.name)
            data=[["Model","BLEU"],["Base","27.3"]]
            with patch("replace_table.shutil.which",return_value=None):
                replace_table(d/"a.pptx",b,1,t.name,m["xml_sha256"],"tbl-1",data,18,"Table 2",design_style=True)
            sh=[x for x in Presentation(b).slides[0].shapes if x.name=="tbl-1"][0]
            import zipfile as _zf
            from lxml import etree as _et
            from pptx.oxml.ns import qn as _q
            xml=sh._element
            # Every cell: white fill only, explicit no-fill vertical rules.
            for tc in xml.iter(_q("a:tc")):
                tcPr=tc.find(_q("a:tcPr"))
                self.assertIsNotNone(tcPr.find(_q("a:solidFill")))
                srgb=tcPr.find(".//"+_q("a:srgbClr"))
                self.assertEqual(srgb.get("val"),"FFFFFF")
                for side in ("lnL","lnR"):
                    self.assertIsNotNone(tcPr.find(_q("a:"+side)+"/"+_q("a:noFill")))
            # Header run is bold (structural emphasis only), never underlined.
            first=sh.table.cell(0,0).text_frame.paragraphs[0].runs[0]
            self.assertTrue(first.font.bold)
            self.assertFalse(first.font.underline)
