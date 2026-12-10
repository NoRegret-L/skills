"""PDF extraction regression: fallback-font superscript in a later stream."""
import importlib.util
from pathlib import Path
import unittest
SCRIPT=Path(__file__).resolve().parents[2]/"skills/academic-paper-pptx/scripts/qa_rendered_text.py"
spec=importlib.util.spec_from_file_location("renderqa",SCRIPT)
qa=importlib.util.module_from_spec(spec)
spec.loader.exec_module(qa)

def line(text,xs,y=10):
    return {"dir":(1.0,0.0),"wmode":0,"spans":[{"chars":[{"c":c,"origin":(x,y)} for c,x in zip(text,xs)]}]}

class RenderTextTests(unittest.TestCase):
    def test_fallback_font_is_reordered_on_exact_baseline(self):
        raw={"blocks":[{"type":0,"lines":[line("10¹ FLOPs", [0,1,2,4,5,6,7,8,9]),line("⁹",[3])]}]}
        self.assertEqual(list(qa.geometric_text_blocks(raw)),["10¹⁹ FLOPs"])
        self.assertNotIn(qa.normalize("10¹⁸ FLOPs"),qa.normalize(list(qa.geometric_text_blocks(raw))[0]))
    def test_separate_blocks_are_not_stitched(self):
        raw={"blocks":[{"type":0,"lines":[line("10¹",[0,1,2])]},
                       {"type":0,"lines":[line("⁹",[3])]}]}
        self.assertEqual(list(qa.geometric_text_blocks(raw)),["10¹","⁹"])

if __name__=="__main__":unittest.main()
