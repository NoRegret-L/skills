import json
from hashlib import sha256
from pathlib import Path
import sys
import tempfile
import unittest
from PIL import Image
from pptx import Presentation
from pptx.util import Inches
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"skills/academic-paper-pptx/scripts"))
from map_converted_images import locate

class MappingTest(unittest.TestCase):
    def test_exact_measurement_binding_and_ambiguity(self):
        with tempfile.TemporaryDirectory() as td:
            d=Path(td);asset=d/"source.png";shot=d/"shot.png";deck=d/"deck.pptx";m=d/"measure.json"
            Image.new("RGB",(40,20),"white").save(asset)
            Image.new("RGB",(80,40),"black").save(shot)
            h=sha256(asset.read_bytes()).hexdigest()
            p=Presentation();s=p.slides.add_slide(p.slide_layouts[6])
            pic=s.shapes.add_picture(str(shot),Inches(1),Inches(1))
            p.save(str(deck))
            m.write_text(json.dumps({"slides":[{"records":[{"kind":"img","src":asset.as_uri(),"screenshot":str(shot)}]}]}))
            self.assertEqual(locate(deck,m,d,1,"source.png",h)["name"],pic.name)
            with self.assertRaises(ValueError):
                locate(deck,m,d,1,"source.png","bad")
            s.shapes.add_picture(str(shot),Inches(2),Inches(2));p.save(str(deck))
            with self.assertRaises(ValueError):
                locate(deck,m,d,1,"source.png",h)
