import importlib.util
from pathlib import Path
import tempfile
import unittest
import zipfile

SCRIPT=Path(__file__).resolve().parents[2]/"skills/academic-paper-pptx/scripts/qa_pptx_objects.py"
spec=importlib.util.spec_from_file_location("qa",SCRIPT)
qa=importlib.util.module_from_spec(spec)
spec.loader.exec_module(qa)

class ObjectTests(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.path=Path(td.name)/"deck.pptx"
        self.manifest={"slides":[{"text":["Evidence A"],"equations":["eq-01"]}]}

    def fixture(self, text=True, math=True, shadow=False):
        p,a,r,m,a14=qa.P,qa.A,qa.R,qa.M,qa.A14
        header=f'<p:sld xmlns:p="{p}" xmlns:a="{a}" xmlns:m="{m}" xmlns:a14="{a14}">'
        shape='<p:sp><p:nvSpPr><p:cNvPr id="1" name="eq-01"/></p:nvSpPr><p:txBody><a:p>'
        content=('<a:r><a:t>Evidence A</a:t></a:r>' if text else '')+('<a14:m><m:oMath><m:r><m:t>x</m:t></m:r></m:oMath></a14:m>' if math else '<a:r><a:t>formula image</a:t></a:r>')
        with zipfile.ZipFile(self.path,"w") as z:
            z.writestr("ppt/presentation.xml",f'<p:presentation xmlns:p="{p}" xmlns:r="{r}"><p:sldIdLst><p:sldId id="256" r:id="rId1"/></p:sldIdLst></p:presentation>')
            z.writestr("ppt/_rels/presentation.xml.rels",f'<Relationships xmlns="{qa.PR}"><Relationship Id="rId1" Type="{r}/slide" Target="slides/slide1.xml"/></Relationships>')
            z.writestr("ppt/slides/slide1.xml",header+'<p:cSld><p:spTree>'+shape+content+'</a:p></p:txBody></p:sp></p:spTree></p:cSld></p:sld>')
            if shadow:
                z.writestr("ppt/theme/theme1.xml",f'<a:theme xmlns:a="{a}"><a:outerShdw/></a:theme>')

    def test_native_text_and_equation(self):
        self.fixture()
        self.assertEqual(qa.inspect(self.path,self.manifest)["status"],"PASS_STRUCTURAL_ONLY")

    def test_formatted_runs_preserve_real_word_boundaries(self):
        self.fixture()
        with zipfile.ZipFile(self.path) as z:
            parts={n:z.read(n) for n in z.namelist()}
        part="ppt/slides/slide1.xml"
        before=b'<a:r><a:t>Evidence A</a:t></a:r>'
        runs='<a:r><a:t>根因：</a:t></a:r><a:r><a:rPr b="1"/><a:t>注意力</a:t></a:r><a:r><a:t>机制。</a:t></a:r><a:br/><a:r><a:t>Evidence</a:t></a:r><a:r><a:t> A</a:t></a:r>'.encode()
        parts[part]=parts[part].replace(before,runs)
        def write():
            with zipfile.ZipFile(self.path,"w") as z:
                for n,data in parts.items():z.writestr(n,data)
        write()
        self.manifest["slides"][0]["text"]=["根因：注意力机制。","Evidence A"]
        self.assertEqual(qa.inspect(self.path,self.manifest)["status"],"PASS_STRUCTURAL_ONLY")
        self.manifest["slides"][0]["text"]=["EvidenceA"]
        self.assertEqual(qa.inspect(self.path,self.manifest)["status"],"FAIL")
        self.manifest["slides"][0]["text"]=["根因：注意力模型。"]
        self.assertEqual(qa.inspect(self.path,self.manifest)["status"],"FAIL")

    def test_cjk_soft_linebreak_space_is_not_a_missing_snippet(self):
        # Converter visual wrap: `<a:br/>` between two CJK characters is a soft
        # line break, not a word boundary. The full editable sentence must pass.
        self.assertEqual(
            qa._strip_cjk_linebreak_spaces("编码器逐位置前馈网 络保持残差连接。"),
            "编码器逐位置前馈网络保持残差连接。")
        # Real CJK glyph substitution is never hidden by the helper.
        self.assertNotIn(
            "编码器逐位置前馈网络保持残差断开。",
            qa._strip_cjk_linebreak_spaces("编码器逐位置前馈网 络保持残差连接。"))
        # Latin word boundaries stay intact (fabricated whitespace must fail).
        self.assertEqual(qa._strip_cjk_linebreak_spaces("Evidence A"), "Evidence A")

    def test_unrelated_text_shapes_do_not_create_a_match(self):
        self.fixture()
        with zipfile.ZipFile(self.path) as z:
            parts={n:z.read(n) for n in z.namelist()}
        part="ppt/slides/slide1.xml"
        parts[part]=parts[part].replace(b"Evidence A",b"Evidence").replace(
            b"</p:spTree>",b"<p:sp><p:txBody><a:p><a:r><a:t>A</a:t></a:r></a:p></p:txBody></p:sp></p:spTree>")
        with zipfile.ZipFile(self.path,"w") as z:
            for n,data in parts.items():z.writestr(n,data)
        self.assertEqual(qa.inspect(self.path,self.manifest)["status"],"FAIL")

    def test_fake_equation_fails(self):
        self.fixture(math=False)
        self.assertEqual(qa.inspect(self.path,self.manifest)["status"],"FAIL")

    def test_missing_text_fails(self):
        self.fixture(text=False)
        self.assertEqual(qa.inspect(self.path,self.manifest)["status"],"FAIL")

    def test_theme_shadow_fails(self):
        self.fixture(shadow=True)
        self.assertEqual(qa.inspect(self.path,self.manifest)["status"],"FAIL")

    def test_slide_count_mismatch_fails(self):
        self.fixture()
        self.manifest["slides"]*=2
        self.assertEqual(qa.inspect(self.path,self.manifest)["status"],"FAIL")

    def test_flat_style_requires_explicit_white_and_protected_effects(self):
        self.fixture()
        self.assertEqual(qa.inspect(self.path,self.manifest,flat_style=True)["status"],"FAIL")
        with zipfile.ZipFile(self.path) as z:
            parts={n:z.read(n) for n in z.namelist()}
        part="ppt/slides/slide1.xml"
        parts[part]=parts[part].replace(b"<p:cSld>",b'<p:cSld><p:bg><p:bgPr><a:solidFill><a:srgbClr val="FFFFFF"/></a:solidFill><a:effectLst/></p:bgPr></p:bg>').replace(b"</p:nvSpPr>",b"</p:nvSpPr><p:spPr><a:effectLst/></p:spPr>")
        with zipfile.ZipFile(self.path,"w") as z:
            for n,data in parts.items(): z.writestr(n,data)
        self.assertEqual(qa.inspect(self.path,self.manifest,flat_style=True)["status"],"PASS_STRUCTURAL_ONLY")
        parts[part]=parts[part].replace(b"</p:spPr>",b'</p:spPr><p:style><a:effectRef idx="1"/></p:style>')
        with zipfile.ZipFile(self.path,"w") as z:
            for n,data in parts.items(): z.writestr(n,data)
        self.assertEqual(qa.inspect(self.path,self.manifest,flat_style=True)["status"],"FAIL")

if __name__=="__main__":
    unittest.main()
