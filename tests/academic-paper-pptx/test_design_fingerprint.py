import sys
import tempfile
import unittest
from pathlib import Path

from pptx import Presentation
from pptx.util import Inches

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills/academic-paper-pptx/scripts"))
from replace_equation import fingerprint
from shape_text import frame_text, is_empty
from align_design_chrome import align


class DesignFingerprintTests(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.src = Path(self.td.name) / "deck.pptx"
        p = Presentation()
        slide = p.slides.add_slide(p.slide_layouts[6])
        empty = slide.shapes.add_textbox(Inches(1), Inches(1), Inches(3), Inches(1))
        empty.name = "empty"
        filled = slide.shapes.add_textbox(Inches(1), Inches(2), Inches(3), Inches(1))
        filled.name = "filled"
        filled.text = "Evidence"
        for idx, slot in enumerate(["number", "title", "section", "page",
                                     "number_bg", "header_rule", "footer_rule"]):
            extra = slide.shapes.add_textbox(Inches(1), Inches(3 + idx), Inches(3), Inches(0.4))
            extra.name = "chrome-" + slot
        second = p.slides.add_slide(p.slide_layouts[6])
        second.shapes.add_textbox(Inches(1), Inches(1), Inches(3), Inches(1)).name = "second-empty"
        p.save(str(self.src))

    def tearDown(self):
        self.td.cleanup()

    def shapes(self, slide_no=1):
        return {s.name: s for s in Presentation(str(self.src)).slides[slide_no - 1].shapes}

    def test_frame_text_empty_stable(self):
        s = self.shapes()["empty"]
        before = fingerprint(s)
        self.assertEqual(frame_text(s), "")
        self.assertTrue(is_empty(s))
        self.assertEqual(fingerprint(s), before)

    def test_frame_text_filled_stable(self):
        s = self.shapes()["filled"]
        before = fingerprint(s)
        self.assertEqual(frame_text(s), "Evidence")
        self.assertFalse(is_empty(s))
        self.assertEqual(fingerprint(s), before)

    def test_map_actual_order_is_stable(self):
        s = self.shapes()["filled"]
        before = fingerprint(s)
        frame_text(s)
        self.assertEqual(fingerprint(s), before)
        # 对照：若改用 .text，CI 环境会改变 XML；本机可能不变，故只断言 helper 稳定。

    def test_stale_mapping_detected(self):
        slots = ["number", "title", "section", "page",
                 "number_bg", "header_rule", "footer_rule"]
        components = {slot: "chrome-" + slot for slot in slots}
        body = {
            "layout": "body", "brand": "none",
            "components": components,
            "fingerprints": {name: "deadbeef" for name in components.values()},
            "text": {},
        }
        manifest = {"slides": [body, {"layout": "cover", "components": {}, "fingerprints": {}, "text": {}}]}
        out = Path(self.td.name) / "aligned.pptx"
        with self.assertRaises(ValueError) as ctx:
            align(self.src, out, manifest)
        self.assertIn("Stale mapping", str(ctx.exception))

    def test_references_gate_and_fingerprint_not_mutated_by_reads(self):
        refs = Path(self.td.name) / "refs.pptx"
        p = Presentation()
        p.slide_width = 12192000; p.slide_height = 6858000
        slide = p.slides.add_slide(p.slide_layouts[6])
        sh = slide.shapes.add_textbox(Inches(1), Inches(1), Inches(3), Inches(1))
        from pptx.util import Pt
        sh.name = "refs"; sh.text = "Vaswani et al., NeurIPS 2017"
        sh.text_frame.paragraphs[0].runs[0].font.size = Pt(15)
        before = fingerprint(sh)
        frame_text(sh); fingerprint(sh); frame_text(sh)
        self.assertEqual(fingerprint(sh), before)
        p.save(str(refs))
        from qa_design import pptx_check
        manifest = {"slides": [{"layout": "references", "components": {},
                                 "roles": {"refs": "references"}, "text": {}}]}
        self.assertEqual(pptx_check(refs, manifest)["status"], "PASS_DESIGN_CONTRACT_ONLY")
        manifest["slides"][0]["roles"] = {}
        self.assertEqual(pptx_check(refs, manifest)["status"], "FAIL")


if __name__ == "__main__":
    unittest.main()
