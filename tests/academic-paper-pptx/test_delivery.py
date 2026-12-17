"""Orchestration tests for the shared production/baseline delivery pipeline.

No real converter, browser, OfficeCLI or LibreOffice is used here: each stage
is injected as a spy so the test verifies the shared path, ordering and that
final gates target the delivered file, not intermediates.
"""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from pptx import Presentation

SCRIPTS = Path(__file__).resolve().parents[2] / "skills/academic-paper-pptx/scripts"
sys.path.insert(0, str(SCRIPTS))
import deliver_deck as dd


def _write_notes_spy(src, out, manifest):
    deck = Presentation(str(src))
    for slide in deck.slides:
        slide.notes_slide.notes_text_frame.text = "[建议时长 10 秒]\\n- x"
    deck.save(str(out))


def _export_spy(s, r, c, ws, browser_factory=None):
    Path(ws).mkdir(parents=True, exist_ok=True)
    cand = Path(ws) / "candidate.pptx"
    Presentation().save(str(cand))
    return {"candidate": str(cand), "export_audit": ""}


MINIMAL = {
    "entry": "deck.html",
    "equations": [], "tables": [], "figures": [],
    "slides": [{"text": ["Evidence"], "equations": []}, {"text": ["Fig"], "equations": []}],
}


SAMPLE = {
    "entry": "deck.html",
    "equations": [{"asset": "assets/e.png", "asset_sha256": "e", "slide": 1}],
    "tables": [{"asset": "assets/t.png", "asset_sha256": "t", "slide": 1,
                "id": "tbl-1", "cells": [["A", "B"], ["1", "2"]]}],
    "figures": [{"asset": "assets/f.png", "asset_sha256": "f", "slide": 2}],
    "slides": [{"text": ["Evidence"], "equations": []}, {"text": ["Fig"], "equations": []}],
}


class DeliveryPipelineTests(unittest.TestCase):
    def test_shared_pipeline_runs_stages_and_gates_delivered_file(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); src = root / "source"; src.mkdir()
            (root / "converter").mkdir(); (root / "c").mkdir()
            (src / "deck.html").write_text(
                '<section class="slide" data-slide-id="s1">Evidence</section>')
            receipt = root / "receipt.json"
            receipt.write_text(json.dumps({"approval": "ok", "snapshot": {}}), encoding="utf-8")
            calls = []

            def fake_verify(p, r):
                calls.append("freeze-verify"); return True

            def fake_export(s, r, c, ws, browser_factory=None):
                calls.append("export"); cand = Path(ws) / "candidate.pptx"; cand.parent.mkdir(parents=True, exist_ok=True)
                p = Presentation(); p.slides.add_slide(p.slide_layouts[6]); p.save(str(cand))
                return {"candidate": str(cand), "export_audit": str(cand.parent / "audit.json")}

            def fake_convert_math(pptx, m, sd, man, ws, measured=None):
                calls.append("math"); return Path(pptx), []

            def fake_convert_tables(pptx, m, sd, man, ws, measured=None):
                calls.append("tables")
                out = Path(ws) / "tables.pptx"; out.parent.parent.mkdir(parents=True, exist_ok=True)
                out.parent.mkdir(parents=True, exist_ok=True); Presentation(str(pptx)).save(str(out))
                return out, []

            def fake_restore(pptx, sd, man, slides, ws, measured=None):
                calls.append("figures"); return Path(pptx), []

            def fake_measured(p, executable=None):
                calls.append("measure"); return {}

            def fake_objects(path, manifest, flat_style=False):
                calls.append("objects"); return {"status": "PASS_STRUCTURAL_ONLY", "issues": []}

            with patch.object(dd, "verify", side_effect=fake_verify), \
                 patch.object(dd, "load", return_value={"approval": "ok"}), \
                 patch.object(dd, "html_layout_check", return_value={"issues": [], "slides": 2}), \
                 patch.object(dd, "measured_image_geometry", side_effect=fake_measured), \
                 patch.object(dd, "export", side_effect=fake_export), \
                 patch.object(dd, "convert_math", side_effect=fake_convert_math), \
                 patch.object(dd, "convert_tables", side_effect=fake_convert_tables), \
                 patch.object(dd, "normalize", side_effect=lambda a, b: (Presentation(str(a)).save(str(b)), {})[1]), \
                 patch.object(dd, "restore_figures", side_effect=fake_restore), \
                 patch.object(dd, "write_notes", side_effect=_write_notes_spy), \
                 patch.object(dd, "verify_delivered_figures", return_value={"mismatches": []}), \
                 patch.object(dd, "inspect_objects", side_effect=fake_objects), \
                 patch.object(dd, "inspect_rendered_text", return_value={"status": "PASS_RENDERED_TEXT_ONLY", "issues": []}), \
                 patch.object(dd, "check_rendered_math", return_value={"status": "PASS", "issues": [], "renderer": "none"}), \
                 patch("subprocess.run"), patch("fitz.open"):
                rep = dd.deliver(src, receipt, root / "converter", root / "out",
                                 MINIMAL, "fixture approval", measured_geometry=None, render=False)
            self.assertEqual(rep["status"], "PASS_DELIVERY_STRUCTURE_ONLY")
            for stage in ("freeze-verify", "export", "measure", "math", "tables", "figures", "objects"):
                self.assertIn(stage, calls)
            final = Path(rep["final"])
            self.assertTrue(final.is_file())
            self.assertEqual(final.name, "final.pptx")

    def test_final_gate_rejects_figure_mismatch(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); src = root / "source"; src.mkdir()
            (root / "converter").mkdir(); (root / "c").mkdir()
            (src / "deck.html").write_text('<section class="slide" data-slide-id="s1">x</section>')
            receipt = root / "r.json"; receipt.write_text("{}", encoding="utf-8")
            with patch.object(dd, "verify", return_value=True), \
                 patch.object(dd, "load", return_value={"approval": "ok"}), \
                 patch.object(dd, "html_layout_check", return_value={"issues": []}), \
                 patch.object(dd, "measured_image_geometry", return_value={}), \
                 patch.object(dd, "export", side_effect=_export_spy), \
                 patch.object(dd, "convert_math", side_effect=lambda *a, **k: (Path(a[0]), [])), \
                 patch.object(dd, "convert_tables", side_effect=lambda *a, **k: (Path(a[0]), [])), \
                 patch.object(dd, "normalize", side_effect=lambda a, b: Presentation(str(a)).save(str(b))), \
                 patch.object(dd, "restore_figures", side_effect=lambda *a, **k: (Path(a[0]), [])), \
                 patch.object(dd, "write_notes", side_effect=_write_notes_spy), \
                 patch.object(dd, "verify_delivered_figures", return_value={"mismatches": [{"asset": "f", "expected": 1, "actual": 0}]}), \
                 patch.object(dd.shutil, "copyfile"):
                with self.assertRaisesRegex(RuntimeError, "Final identity/notes gate failed"):
                    dd.deliver(src, receipt, root / "c", root / "o", SAMPLE, "approval",
                               measured_geometry={}, render=False)


if __name__ == "__main__":
    unittest.main()
