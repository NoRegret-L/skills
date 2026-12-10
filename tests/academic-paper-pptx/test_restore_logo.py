import sys
from pathlib import Path
import tempfile
import unittest
from hashlib import sha256
import zipfile
from PIL import Image
from pptx import Presentation
from pptx.util import Inches
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"skills/academic-paper-pptx/scripts"))
from restore_design_logo import restore,geometry
from replace_equation import fingerprint

class RestoreLogoTests(unittest.TestCase):
    def test_shared_screenshot_preserved_and_logo_hash(self):
        with tempfile.TemporaryDirectory() as td:
            d=Path(td);src=d/"source.pptx";out=d/"out.pptx"
            preview=d/"preview.png";asset=d/"authorized.png"
            Image.new("RGB",(200,200),"white").save(preview)
            Image.new("RGB",(240,160),"navy").save(asset)
            p=Presentation();p.slide_width=12192000;p.slide_height=6858000
            s=p.slides.add_slide(p.slide_layouts[6])
            logo=s.shapes.add_picture(str(preview),Inches(11.98),Inches(.194),Inches(.73),Inches(.724));logo.name="logo"
            other=s.shapes.add_picture(str(preview),Inches(1),Inches(2),Inches(2),Inches(2));other.name="other"
            p.save(src);original=src.read_bytes()
            f=fingerprint(logo);digest=sha256(asset.read_bytes()).hexdigest()
            with self.assertRaises(ValueError):restore(src,out,1,"logo",f,asset,"wrong")
            with self.assertRaises(ValueError):restore(src,out,1,"logo","stale",asset,digest)
            restore(src,out,1,"logo",f,asset,digest)
            q=Presentation(out).slides[0].shapes
            self.assertEqual(q[0].shape_id,logo.shape_id)
            self.assertEqual(q[0].image.blob,asset.read_bytes())
            self.assertEqual((q[0].left,q[0].top,q[0].width,q[0].height),geometry(240,160))
            self.assertEqual(q[1].image.blob,preview.read_bytes())
            self.assertEqual(fingerprint(q[1]),fingerprint(other))
            self.assertEqual(src.read_bytes(),original)
            with zipfile.ZipFile(src) as a,zipfile.ZipFile(out) as b:
                self.assertTrue(all(a.read(n)==b.read(n) for n in a.namelist() if n not in ("ppt/slides/slide1.xml","ppt/slides/_rels/slide1.xml.rels","[Content_Types].xml")))

if __name__=="__main__":unittest.main()
