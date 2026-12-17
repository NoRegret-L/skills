import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from pptx import Presentation
from pptx.util import Pt
from pptx.dml.color import RGBColor
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"skills/academic-paper-pptx/scripts"))
from qa_design import TOKENS,ROLES,SLOTS,CHROME_FILL,CHROME_TEXT,html_check,pptx_check
from qa_html import check as layout_check

THEME=Path(__file__).resolve().parents[2]/"skills/academic-paper-pptx/references/academic-theme.css"
LABELS={"number":("number","01"),"title":("title","核心机制"),"section":("section","方法"),"page":("page","01")}

class NativeDesignTests(unittest.TestCase):
    def test_native_roles_and_fixed_geometry(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"sample.pptx"
            p=Presentation();p.slide_width=12192000;p.slide_height=6858000
            s=p.slides.add_slide(p.slide_layouts[6]);roles={};components={}
            for slot,rect in SLOTS.items():
                if slot in ("body","logo"):continue
                sh=s.shapes.add_textbox(*(v*6350 for v in rect));sh.name=slot;components[slot]=slot
                if slot in CHROME_FILL:
                    sh.fill.solid();sh.fill.fore_color.rgb=RGBColor.from_string(CHROME_FILL[slot])
                if slot in LABELS:
                    role,txt=LABELS[slot];sh.text=txt;run=sh.text_frame.paragraphs[0].runs[0];run.font.size=Pt(ROLES[role]);run.font.color.rgb=RGBColor.from_string(CHROME_TEXT[slot]);roles[slot]=role
            body=s.shapes.add_textbox(105*6350,156*6350,800*6350,300*6350);body.name="body";body.text="Adaptive";body.text_frame.paragraphs[0].runs[0].font.size=Pt(21);roles["body"]="body"
            # Explicit no-autofit: text must not shrink in PowerPoint.
            from pptx.enum.text import MSO_AUTO_SIZE
            for sh in s.shapes:sh.text_frame.auto_size=MSO_AUTO_SIZE.NONE
            m={"slides":[{"layout":"body","brand":"none","roles":roles,"components":components}]}
            p.save(path);self.assertEqual(pptx_check(path,m)["status"],"PASS_DESIGN_CONTRACT_ONLY")
            body.text_frame.paragraphs[0].runs[0].font.size=Pt(20);p.save(path)
            self.assertEqual(pptx_check(path,m)["status"],"FAIL")
            body.text_frame.paragraphs[0].runs[0].font.size=Pt(21);s.shapes[0].left+=6350;p.save(path)
            self.assertEqual(pptx_check(path,m)["status"],"FAIL")

    def test_references_page_gate_and_no_body_source(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"refs.pptx"
            p=Presentation();p.slide_width=12192000;p.slide_height=6858000
            body=p.slides.add_slide(p.slide_layouts[6])
            for slot,rect in SLOTS.items():
                if slot in ("body","logo"):continue
                sh=body.shapes.add_textbox(*(v*6350 for v in rect));sh.name=slot
                if slot in CHROME_FILL:
                    sh.fill.solid();sh.fill.fore_color.rgb=RGBColor.from_string(CHROME_FILL[slot])
                if slot in LABELS:
                    role,txt=LABELS[slot];sh.text=txt;run=sh.text_frame.paragraphs[0].runs[0]
                    run.font.size=Pt(ROLES[role]);run.font.color.rgb=RGBColor.from_string(CHROME_TEXT[slot])
            b=body.shapes.add_textbox(105*6350,156*6350,800*6350,300*6350);b.name="body";b.text="Adaptive"
            b.text_frame.paragraphs[0].runs[0].font.size=Pt(21)
            body_spec={"layout":"body","brand":"none","roles":{slot:LABELS[slot][0] for slot in LABELS},"components":{}}
            body_spec["components"]={slot:slot for slot in SLOTS if slot not in ("body","logo")}
            body_spec["roles"]["body"]="body"
            refs=p.slides.add_slide(p.slide_layouts[6])
            rt=refs.shapes.add_textbox(192*6350,36*6350,1308*6350,91*6350);rt.name="ref-title";rt.text="References"
            rt.text_frame.paragraphs[0].runs[0].font.size=Pt(ROLES["title"])
            rr=refs.shapes.add_textbox(105*6350,156*6350,1710*6350,850*6350);rr.name="refs";rr.text="Vaswani et al., NeurIPS 2017 · Attention Is All You Need"
            rr.text_frame.paragraphs[0].runs[0].font.size=Pt(ROLES["references"])
            from pptx.enum.text import MSO_AUTO_SIZE
            for sh in list(body.shapes)+list(refs.shapes):sh.text_frame.auto_size=MSO_AUTO_SIZE.NONE
            spec={"slides":[body_spec,{"layout":"references","roles":{"ref-title":"title","refs":"references"},"components":{}}]}
            p.save(path);self.assertEqual(pptx_check(path,spec)["status"],"PASS_DESIGN_CONTRACT_ONLY")
            rr.text="";p.save(path)
            self.assertEqual(pptx_check(path,spec)["status"],"FAIL")
            rr.text="Vaswani et al., NeurIPS 2017";p.save(path)
            legacy=body.shapes.add_textbox(105*6350,1030*6350,1635*6350,40*6350);legacy.name="legacy-source";legacy.text="Source §1"
            legacy.text_frame.paragraphs[0].runs[0].font.size=Pt(ROLES["references"]);legacy.text_frame.auto_size=MSO_AUTO_SIZE.NONE
            bad=json.loads(json.dumps(spec));bad["slides"][0]["roles"]["legacy-source"]="source"
            p.save(path);self.assertEqual(pptx_check(path,bad)["status"],"FAIL")

@unittest.skipUnless(os.getenv("PPT_BROWSER_TEST"),"Explicit browser integration")
class HtmlDesignTests(unittest.TestCase):
    def test_roles_and_chrome_with_flexible_body(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"deck.html"
            pieces=['<!doctype html><meta charset="utf-8"><style>'+THEME.read_text()+'</style><section class="slide" data-layout="body" data-brand="none" data-slide-id="s1">']
            for slot in SLOTS:
                if slot=="logo":continue
                if slot in LABELS:
                    role,txt=LABELS[slot];pieces.append(f'<div data-component="{slot}" data-style-role="{role}">{txt}</div>')
                elif slot=="body":
                    pieces.append('<div data-component="body" data-style-role="body"><p>机制 <span class="emphasis-mechanism">依赖</span></p><div style="display:grid;grid-template-columns:1fr 2fr"><div>文字</div><div data-style-role="secondary">说明</div></div></div>')
                else:pieces.append(f'<div data-component="{slot}"></div>')
            html="".join(pieces)+"</section>"
            path.write_text(html,encoding="utf-8")
            self.assertEqual(html_check(path,os.getenv("PPT_CHROMIUM"))["status"],"PASS_DESIGN_CONTRACT_ONLY")
            path.write_text(html.replace('class="emphasis-mechanism"','class="emphasis-mechanism" style="font-size:41px"'),encoding="utf-8")
            self.assertEqual(html_check(path,os.getenv("PPT_CHROMIUM"))["status"],"FAIL")
            path.write_text(html.replace('data-component="section"','data-component="section" style="left:1500px"'),encoding="utf-8")
            self.assertEqual(html_check(path,os.getenv("PPT_CHROMIUM"))["status"],"FAIL")
            # The style gate alone cannot certify text fit. Keep the real
            # clipping gate mandatory and refuse to shrink an overlong title.
            long_title=html.replace("核心机制","Attention supports direct interactions and preserves all distant token relationships").replace('data-component="title"','data-component="title" class="slide-title"')
            path.write_text(long_title,encoding="utf-8")
            self.assertEqual(layout_check(path,os.getenv("PPT_CHROMIUM"))["status"],"FAIL")
            path.write_text(html.replace('data-brand="none"','data-brand="authorized"'),encoding="utf-8")
            self.assertEqual(html_check(path,os.getenv("PPT_CHROMIUM"))["status"],"FAIL")

if __name__=="__main__":unittest.main()
