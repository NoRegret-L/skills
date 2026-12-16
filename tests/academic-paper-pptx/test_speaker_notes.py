import json
from pathlib import Path
import tempfile
import unittest

from pptx import Presentation

import sys
SCRIPTS = Path(__file__).resolve().parents[2] / "skills/academic-paper-pptx/scripts"
sys.path.insert(0, str(SCRIPTS))
from speaker_notes import build_note, estimate_seconds, write_notes


class SpeakerNotesTests(unittest.TestCase):
    def test_structured_note_and_adaptive_duration(self):
        entry = {"sections": [{"label": "要点", "items": ["注意力连接远距离位置"]},
                              {"label": "过渡", "items": ["先看编码器"]}]}
        text = build_note(entry)
        self.assertIn("【要点】", text)
        self.assertIn("【过渡】", text)
        self.assertIn("[建议时长", text)
        self.assertGreaterEqual(estimate_seconds("注意力"), 8)

    def test_writes_native_notes_without_touching_source(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            p = Presentation()
            for i in range(2):
                s = p.slides.add_slide(p.slide_layouts[6])
                s.shapes.add_textbox(1, 1, 100, 50).text = "Slide %d" % (i + 1)
            src = d / "deck.pptx"; p.save(str(src))
            original = src.read_bytes()
            manifest = {"presentation": {"duration_minutes": 15},
                        "notes": [
                            {"slide_id": "s01", "sections": [{"label": "要点", "items": ["背景与问题"]}]},
                            {"slide_id": "s02", "sections": [{"label": "要点", "items": ["方法与结论"]}]},
                        ]}
            mf = d / "notes.json"; mf.write_text(json.dumps(manifest), encoding="utf-8")
            result = write_notes(src, d / "out.pptx", mf)
            self.assertEqual(result["slides"], 2)
            self.assertEqual(src.read_bytes(), original)
            out = Presentation(str(d / "out.pptx"))
            self.assertEqual(len(out.slides), 2)
            for slide in out.slides:
                self.assertIn("[建议时长", slide.notes_slide.notes_text_frame.text)
                self.assertEqual(len([s for s in slide.shapes if s.has_text_frame and s.text == "Slide 1" or s.has_text_frame and s.text == "Slide 2"]), 1)

    def test_count_mismatch_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            p = Presentation(); p.slides.add_slide(p.slide_layouts[6])
            src = d / "deck.pptx"; p.save(str(src))
            mf = d / "notes.json"
            mf.write_text(json.dumps({"notes": [{"sections": [{"label": "x", "items": ["a"]}]},
                                                {"sections": [{"label": "y", "items": ["b"]}]}]}), encoding="utf-8")
            with self.assertRaises(ValueError):
                write_notes(src, d / "out.pptx", mf)


if __name__ == "__main__":
    unittest.main()
