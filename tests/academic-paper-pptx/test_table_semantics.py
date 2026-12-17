"""OOXML-level acceptance tests for three-line table emphasis semantics.

Ranking emphasis is never inferred: it is applied only from a caller-supplied
manifest, and both writers (python-pptx and OfficeCLI-extracted tbl XML) must
produce identical font styling because styling runs after XML extraction.
"""
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from lxml import etree
from PIL import Image
from pptx import Presentation
from pptx.oxml.ns import qn
from pptx.util import Inches

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills/academic-paper-pptx/scripts"))
import replace_table as rt
import table_style as ts
from replace_equation import info, A


DATA = [
    ["Model", "BLEU", "TER"],
    ["Base", "27.3", "0.42"],
    [" ours ", "30.1", "0.38"],
    ["Oracle", "31.5", "0.36"],
]


def _pptx_with_preview(path, image):
    p = Presentation()
    s = p.slides.add_slide(p.slide_layouts[6])
    t = s.shapes.add_picture(str(image), Inches(1), Inches(1), Inches(6), Inches(2))
    t.name = "tbl"
    p.save(str(path))
    return info(str(path), 1, t.name)


def _build(d, name, emphasis=None, cli_like=False):
    """Build a table via replace_table; return (result, shape, data)."""
    image = d / "preview.png"
    if not image.exists():
        Image.new("RGB", (300, 100), "white").save(str(image))
    src = d / (name + "-src.pptx")
    out = d / (name + ".pptx")
    m = _pptx_with_preview(src, image)
    patcher = None
    if cli_like:
        # A real CLI-like native table element: extract a python-pptx generated
        # graphicFrame's tbl XML and hand it back as the OfficeCLI payload.
        p = Presentation()
        s = p.slides.add_slide(p.slide_layouts[6])
        tf = s.shapes.add_table(len(DATA), len(DATA[0]), Inches(1), Inches(1), Inches(6), Inches(2))
        from replace_table import cells as _cells
        for r, row in enumerate(DATA):
            for c, v in enumerate(row):
                tf.table.cell(r, c).text = v
        fake_element = deepcopy(tf._element)
        assert fake_element.find(".//" + qn("a:tbl")) is not None

        def fake_table_from_cli(source, slide, tbl_name, geometry, data):
            return deepcopy(fake_element), None
        patcher = patch("replace_table.table_from_cli", side_effect=fake_table_from_cli)
    with patch("replace_table.shutil.which", return_value=None if not cli_like else "officecli"):
        if patcher is not None:
            with patcher:
                r = rt.replace_table(src, out, 1, "tbl", m["xml_sha256"], "tbl-1",
                                     deepcopy(DATA), 18, "Table 2", emphasis=emphasis)
        else:
            r = rt.replace_table(src, out, 1, "tbl", m["xml_sha256"], "tbl-1",
                                 deepcopy(DATA), 18, "Table 2", emphasis=emphasis)
    shape = next(s for s in Presentation(str(out)).slides[0].shapes if s.name == "tbl-1")
    return r, shape, DATA


def _runs(shape, ri):
    return [shape.table.cell(ri, j).text_frame.paragraphs[0].runs[0]
            for j in range(len(shape.table.columns))]


def _assert_three_line(shape, nrows, ncols):
    """Top=25400, header separator=12700, bottom=25400; no vertical rules/fill."""
    for ri in range(nrows):
        for ci in range(ncols):
            tcPr = shape.table.cell(ri, ci)._tc.get_or_add_tcPr()
            # white solid fill only, no colored background
            fill = tcPr.find(qn("a:solidFill"))
            if fill is not None:
                clr = fill.find(qn("a:srgbClr"))
                if clr is not None:
                    assert clr.get("val") == "FFFFFF"
            for side in ("lnL", "lnR"):
                ln = tcPr.find(qn("a:" + side))
                assert ln is not None and ln.find(qn("a:noFill")) is not None
            top = tcPr.find(qn("a:lnT"))
            bottom = tcPr.find(qn("a:lnB"))
            if ri == 0:
                assert top is not None and top.get("w") == "25400"
            if ri == 0:
                assert bottom is not None and bottom.get("w") == "12700"
            if ri == nrows - 1:
                assert bottom is not None and bottom.get("w") == "25400"


class TableSemanticsTests(unittest.TestCase):
    def test_three_line_rules_and_header_bold_only(self):
        with tempfile.TemporaryDirectory() as td:
            r, shape, data = _build(Path(td), "three_line")
            self.assertEqual(r["emphasis_status"], "NO_RANKING_BASIS")
            _assert_three_line(shape, len(data), len(data[0]))
            hr = _runs(shape, 0)
            for run in hr:
                self.assertTrue(run.font.bold)
                self.assertFalse(run.font.underline)

    def test_explicit_higher_bleu_best_bold_second_underline(self):
        emphasis = {"metric": "BLEU", "direction": "higher",
                    "best_rows": [3], "second_rows": [2]}
        with tempfile.TemporaryDirectory() as td:
            r, shape, data = _build(Path(td), "higher", emphasis=emphasis)
            self.assertEqual(r["emphasis_status"], "EXPLICIT_RANKING")
            self.assertEqual(r["emphasis_counts"], {"best": 1, "second": 1})
            best = _runs(shape, 3)
            second = _runs(shape, 2)
            other = _runs(shape, 1)
            for run in best:
                self.assertTrue(run.font.bold)
                self.assertFalse(run.font.underline)
            for run in second:
                self.assertFalse(run.font.bold)
                self.assertTrue(run.font.underline)
            for run in other:
                self.assertFalse(run.font.bold)
                self.assertFalse(run.font.underline)
            from replace_table import cells as _cells
            self.assertEqual(_cells(shape), data)

    def test_tied_best_and_second_cells(self):
        emphasis = {"metric": "BLEU", "direction": "higher",
                    "best_cells": [[2, 1], [3, 1]],
                    "second_cells": [[1, 2], [2, 2]]}
        with tempfile.TemporaryDirectory() as td:
            r, shape, data = _build(Path(td), "ties", emphasis=emphasis)
            self.assertEqual(r["emphasis_status"], "EXPLICIT_RANKING")
            self.assertEqual(r["emphasis_counts"], {"best": 2, "second": 2})
            for ri, ci in [(2, 1), (3, 1)]:
                run = shape.table.cell(ri, ci).text_frame.paragraphs[0].runs[0]
                self.assertTrue(run.font.bold)
                self.assertFalse(run.font.underline)
            for ri, ci in [(1, 2), (2, 2)]:
                run = shape.table.cell(ri, ci).text_frame.paragraphs[0].runs[0]
                self.assertFalse(run.font.bold)
                self.assertTrue(run.font.underline)
            # Other cells plain.
            for ri, ci in [(1, 1), (3, 2), (2, 0)]:
                run = shape.table.cell(ri, ci).text_frame.paragraphs[0].runs[0]
                self.assertFalse(run.font.bold)
                self.assertFalse(run.font.underline)

    def test_lower_is_better_direction_drives_only_manifest(self):
        # Identical numbers, opposite direction: emphasis follows the manifest,
        # never an inferred numeric ranking.
        emphasis = {"metric": "TER", "direction": "lower",
                    "best_rows": [2], "second_rows": [3]}
        with tempfile.TemporaryDirectory() as td:
            r, shape, data = _build(Path(td), "lower", emphasis=emphasis)
            self.assertEqual(r["emphasis_status"], "EXPLICIT_RANKING")
            best = _runs(shape, 2)
            second = _runs(shape, 3)
            for run in best:
                self.assertTrue(run.font.bold)
                self.assertFalse(run.font.underline)
            for run in second:
                self.assertFalse(run.font.bold)
                self.assertTrue(run.font.underline)

    def test_no_emphasis_plain_data_but_three_line_kept(self):
        with tempfile.TemporaryDirectory() as td:
            r, shape, data = _build(Path(td), "none")
            self.assertEqual(r["emphasis_status"], "NO_RANKING_BASIS")
            for ri in range(1, len(data)):
                for run in _runs(shape, ri):
                    self.assertFalse(run.font.bold)
                    self.assertFalse(run.font.underline)
            _assert_three_line(shape, len(data), len(data[0]))

    def test_invalid_emphasis_fail_closed(self):
        cases = [
            {"metric": "BLEU", "direction": "sideways", "best_rows": [1]},
            {"metric": "BLEU", "direction": "higher", "best_rows": [1], "second_rows": [1]},
            {"metric": "BLEU", "direction": "higher", "best_rows": [0]},
            {"metric": "BLEU", "direction": "higher", "best_cells": [[0, 1]]},
            {"metric": "BLEU", "direction": "higher", "best_cells": [[1, 9]]},
            {"metric": "BLEU", "direction": "higher", "best_rows": [1],
             "second_cells": [[2, 1]]},
            {"metric": "BLEU", "direction": "higher", "second_rows": [1]},
        ]
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            for i, emphasis in enumerate(cases):
                with self.subTest(i=i, emphasis=emphasis):
                    with self.assertRaises(ValueError):
                        _build(d, "bad-%d" % i, emphasis=emphasis)

    def test_data_text_units_and_footnotes_preserved(self):
        data = [["Model", "BLEU"], ["ours", "30.1"], ["base", "27.3"]]
        emphasis = {"metric": "BLEU", "direction": "higher", "best_rows": [1]}
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            image = d / "p.png"
            Image.new("RGB", (200, 80), "white").save(str(image))
            src, out = d / "s.pptx", d / "o.pptx"
            m = _pptx_with_preview(src, image)
            with patch("replace_table.shutil.which", return_value=None):
                rt.replace_table(src, out, 1, "tbl", m["xml_sha256"], "tbl-1",
                                 data, 14, "T1", emphasis=emphasis)
            from replace_table import cells
            self.assertEqual(cells(next(s for s in Presentation(str(out)).slides[0].shapes
                                        if s.name == "tbl-1")), data)

    def test_both_writers_produce_identical_font_ooxml(self):
        emphasis = {"metric": "BLEU", "direction": "higher",
                    "best_rows": [3], "second_rows": [2]}
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            r_py, shape_py, _ = _build(d, "py", emphasis=emphasis)
            r_cli, shape_cli, _ = _build(d, "cli", emphasis=emphasis, cli_like=True)
            self.assertEqual(r_py["writer"], "python-pptx")
            self.assertEqual(r_cli["writer"], "OfficeCLI")
            self.assertEqual(r_py["emphasis_counts"], r_cli["emphasis_counts"])
            # Identical line styles and run font style across writers.
            for shape in (shape_py, shape_cli):
                _assert_three_line(shape, len(DATA), len(DATA[0]))
            for ri in range(len(DATA)):
                for ci in range(len(DATA[0])):
                    a = shape_py.table.cell(ri, ci).text_frame.paragraphs[0].runs[0]._r
                    b = shape_cli.table.cell(ri, ci).text_frame.paragraphs[0].runs[0]._r
                    get = lambda r: (r.get_or_add_rPr().get("b"),
                                     r.get_or_add_rPr().get("u"))
                    self.assertEqual(get(a), get(b),
                                     "font style differs at %d,%d" % (ri, ci))

    # --- Source-grounded real bilingual baseline (Attention Table 2 / Table 3) ---

    def test_source_grounded_table2_emphasis_passes_verifier(self):
        # Table 2: BLEU (higher is better). Big=28.4/41.0 is best,
        # Base=27.3/38.1 is second. Both languages share the same ranking.
        data = [["模型", "英德 BLEU", "英法 BLEU"],
                ["基础模型", "27.3", "38.1"],
                ["大模型", "28.4", "41.0"]]
        em = ts.emphasis_manifest(data, "英德 BLEU", "higher",
                                  ["28.4"], ["27.3"])
        self.assertEqual(em, {"metric": "英德 BLEU", "direction": "higher",
                              "best_rows": [2], "second_rows": [1]})
        emphasis = dict(em, cells=data)
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            image = d / "t2.png"
            Image.new("RGB", (300, 100), "white").save(str(image))
            src, out = d / "s.pptx", d / "o.pptx"
            m = _pptx_with_preview(src, image)
            with patch("replace_table.shutil.which", return_value=None):
                rt.replace_table(src, out, 1, "tbl", m["xml_sha256"], "tbl-1",
                                 deepcopy(data), 18, "§6.1 Table 2", emphasis=em)
            shape = next(s for s in Presentation(str(out)).slides[0].shapes
                         if s.name == "tbl-1")
            res = ts.verify_table_emphasis(shape, emphasis)
            self.assertEqual(res, {"status": "PASS", "issues": []})
            # HTML preview carries the same markers/style for the same manifest.
            html = ts.table_preview_html(data, 36, "Microsoft YaHei", em)
            self.assertIn('data-emphasis="best"', html)
            self.assertIn('data-emphasis="second"', html)
            self.assertNotIn("#103A84", html)
            self.assertNotIn("#F1F5F9", html)

    def test_source_grounded_table3_tie_and_second_passes_verifier(self):
        # Table 3 (BLEU, higher better): 8-head(base)=25.8 and 16-head=25.8
        # tie for best; learned positions=25.7 is second.
        data = [["变体", "BLEU"],
                ["1 头", "24.9"], ["4 头", "25.5"],
                ["8 头（基础）", "25.8"], ["16 头", "25.8"],
                ["32 头", "25.4"], ["学习式位置", "25.7"]]
        em = ts.emphasis_manifest(data, "BLEU", "higher",
                                  ["25.8"], ["25.7"])
        self.assertEqual(em, {"metric": "BLEU", "direction": "higher",
                              "best_rows": [3, 4], "second_rows": [6]})
        emphasis = dict(em, cells=data)
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            image = d / "t3.png"
            Image.new("RGB", (300, 100), "white").save(str(image))
            src, out = d / "s.pptx", d / "o.pptx"
            m = _pptx_with_preview(src, image)
            with patch("replace_table.shutil.which", return_value=None):
                rt.replace_table(src, out, 1, "tbl", m["xml_sha256"], "tbl-1",
                                 deepcopy(data), 18, "§6.2 Table 3", emphasis=em)
            shape = next(s for s in Presentation(str(out)).slides[0].shapes
                         if s.name == "tbl-1")
            res = ts.verify_table_emphasis(shape, emphasis)
            self.assertEqual(res, {"status": "PASS", "issues": []})
            tied = [shape.table.cell(r, 1).text_frame.paragraphs[0].runs[0] for r in (3, 4)]
            for run in tied:
                self.assertTrue(run.font.bold)
                self.assertFalse(run.font.underline)
            second = shape.table.cell(6, 1).text_frame.paragraphs[0].runs[0]
            self.assertFalse(second.font.bold)
            self.assertTrue(second.font.underline)

    def test_verify_table_emphasis_fail_closed_on_wrong_style_lines_and_fill(self):
        emphasis = {"metric": "BLEU", "direction": "higher",
                    "best_rows": [3], "second_rows": [2], "cells": DATA}
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            _, shape, _ = _build(d, "verify-ok", emphasis={
                "metric": "BLEU", "direction": "higher",
                "best_rows": [3], "second_rows": [2]})
            self.assertEqual(ts.verify_table_emphasis(shape, emphasis)["status"], "PASS")

            # Wrong emphasis: best cell loses bold -> FAIL.
            run = shape.table.cell(3, 1).text_frame.paragraphs[0].runs[0]
            run.font.bold = False
            bad = ts.verify_table_emphasis(shape, emphasis)
            self.assertEqual(bad["status"], "FAIL")
            self.assertTrue(any("best run" in i for i in bad["issues"]))
            run.font.bold = True

            # Colored fill -> FAIL.
            tcPr = shape.table.cell(2, 1)._tc.get_or_add_tcPr()
            fill = etree.SubElement(tcPr, qn("a:solidFill"))
            etree.SubElement(fill, qn("a:srgbClr"), val="103A84")
            bad = ts.verify_table_emphasis(shape, emphasis)
            self.assertTrue(any("colored fill" in i for i in bad["issues"]))
            tcPr.remove(fill)

            # Wrong vertical rule -> FAIL.
            tcPr = shape.table.cell(2, 1)._tc.get_or_add_tcPr()
            ln = tcPr.find(qn("a:lnL"))
            ln.remove(ln.find(qn("a:noFill")))
            ln.set("w", str(ts.RULE_THIN))
            bad = ts.verify_table_emphasis(shape, emphasis)
            self.assertTrue(any("vertical rule" in i for i in bad["issues"]))


if __name__ == "__main__":
    unittest.main()
