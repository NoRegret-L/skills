import sys
import tempfile
import unittest
import zipfile
from hashlib import sha256
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.util import Inches

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"skills/academic-paper-pptx/scripts"))
from restore_image import restore_picture
from restore_design_logo import restore,geometry
from replace_equation import fingerprint


def _make_asset(path,size,color):
    Image.new("RGB",size,color).save(path)
    return path.read_bytes()


class RestoreImageTests(unittest.TestCase):
    def _build(self,root,fig_size,target_size,preview_size=(120,90)):
        root=Path(root);src=root/"source.pptx";preview=root/"preview.png";asset=root/"figure.png"
        _make_asset(preview,preview_size,"white")
        blob=_make_asset(asset,fig_size,"navy")
        p=Presentation();p.slide_width=12192000;p.slide_height=6858000
        s=p.slides.add_slide(p.slide_layouts[6])
        fig=s.shapes.add_picture(str(preview),Inches(1),Inches(1),Inches(target_size[0]),Inches(target_size[1]))
        fig.name="figure"
        caption=s.shapes.add_textbox(Inches(5),Inches(5),Inches(2),Inches(1));caption.name="caption"
        caption.text_frame.text="unchanged"
        other=s.shapes.add_picture(str(preview),Inches(8),Inches(2),Inches(1),Inches(1));other.name="other"
        p.save(src)
        return src,asset,blob,fig,caption,other

    def test_generic_path_preserves_geometry_and_package(self):
        with tempfile.TemporaryDirectory() as td:
            src,asset,blob,fig,caption,other=self._build(td,(200,100),(2,1))
            out=Path(td)/"out.pptx";original=src.read_bytes()
            f=fingerprint(fig);digest=sha256(blob).hexdigest()
            result=restore_picture(src,out,1,"figure",f,asset,digest)
            self.assertEqual(result["status"],"PASS_IMAGE_RESTORE_STRUCTURE_ONLY")
            self.assertEqual(result["slide"],1);self.assertEqual(result["name"],"figure")
            self.assertEqual(result["asset_sha256"],digest)
            self.assertEqual(tuple(result["geometry_emu"]),(fig.left,fig.top,fig.width,fig.height))
            q=Presentation(out).slides[0].shapes
            self.assertEqual([s.shape_id for s in q],[fig.shape_id,caption.shape_id,other.shape_id])
            self.assertEqual(sha256(q[0].image.blob).hexdigest(),digest)
            self.assertEqual((q[0].left,q[0].top,q[0].width,q[0].height),(fig.left,fig.top,fig.width,fig.height))
            self.assertEqual(fingerprint(q[1]),fingerprint(caption))
            self.assertEqual(fingerprint(q[2]),fingerprint(other))
            self.assertEqual(q[2].image.blob,(Path(td)/"preview.png").read_bytes())
            self.assertEqual(src.read_bytes(),original)
            with zipfile.ZipFile(src) as a,zipfile.ZipFile(out) as b:
                changed=set(result["changed_parts"])|set(result["added_parts"])
                self.assertTrue(all(a.read(n)==b.read(n) for n in a.namelist() if n not in changed))

    def test_fail_closed_cases(self):
        with tempfile.TemporaryDirectory() as td:
            d=Path(td)
            src,asset,blob,fig,caption,other=self._build(d,(200,100),(2,1))
            out=d/"out.pptx";f=fingerprint(fig);digest=sha256(blob).hexdigest()
            with self.assertRaises(ValueError):restore_picture(src,out,1,"figure","stale",asset,digest)
            with self.assertRaises(ValueError):restore_picture(src,out,1,"figure",f,asset,"wrong")
            with self.assertRaises(ValueError):restore_picture(src,out,1,"missing",f,asset,digest)
            # Mismatched aspect ratio must be rejected on the generic path.
            sub=d/"sub";sub.mkdir()
            src2,asset2,blob2,fig2,_,_=self._build(sub,(200,100),(3,1))
            out2=sub/"out.pptx"
            with self.assertRaises(ValueError):restore_picture(src2,out2,1,"figure",fingerprint(fig2),asset2,sha256(blob2).hexdigest())
            # Duplicate names must be rejected as ambiguous.
            dup=d/"dup";dup.mkdir()
            src3,asset3,blob3,fig3,_,_=self._build(dup,(200,100),(2,1))
            q=Presentation(src3);ms=q.slides[0].shapes
            clone=ms.add_picture(str(dup/"preview.png"),Inches(3),Inches(3),Inches(1),Inches(1))
            clone.name=fig3.name;q.save(src3)
            out3=dup/"out.pptx"
            with self.assertRaises(ValueError):restore_picture(src3,out3,1,fig3.name,fingerprint(fig3),asset3,sha256(blob3).hexdigest())

    def test_logo_snapshot_smoke(self):
        with tempfile.TemporaryDirectory() as td:
            d=Path(td);src=d/"source.pptx";out=d/"out.pptx"
            preview=d/"preview.png";asset=d/"authorized.png"
            _make_asset(preview,(200,200),"white")
            blob=_make_asset(asset,(240,160),"navy")
            p=Presentation();p.slide_width=12192000;p.slide_height=6858000
            s=p.slides.add_slide(p.slide_layouts[6])
            logo=s.shapes.add_picture(str(preview),Inches(11.98),Inches(.194),Inches(.73),Inches(.724));logo.name="logo"
            other=s.shapes.add_picture(str(preview),Inches(1),Inches(2),Inches(2),Inches(2));other.name="other"
            p.save(src);f=fingerprint(logo);digest=sha256(blob).hexdigest()
            result=restore(src,out,1,"logo",f,asset,digest)
            self.assertEqual(result["status"],"PASS_LOGO_STRUCTURE_ONLY")
            self.assertEqual(tuple(result["geometry_emu"]),geometry(240,160))
            q=Presentation(out).slides[0].shapes
            self.assertEqual(q[0].image.blob,blob)
            self.assertEqual(fingerprint(q[1]),fingerprint(other))

if __name__=="__main__":unittest.main()
