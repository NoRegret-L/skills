"""Contract tests for the shared three-line table style module.

The HTML preview and the editable PPTX must follow one semantic/style contract:
no colored backgrounds, no row banding, no vertical rules; ranking emphasis is
font-only (best=bold, second=underline). Ranking comes from explicit source
values plus the metric direction, never from array size or color inference.
"""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills/academic-paper-pptx/scripts"))
import table_style as ts


DATA3 = [["模型", "BLEU"], ["1头", "24.9"], ["4头", "25.5"],
         ["8头（基础）", "25.8"], ["16头", "25.8"],
         ["32头", "25.4"], ["学习式位置", "25.7"]]


class TablePreviewHtmlTests(unittest.TestCase):
    def test_no_colored_background_and_has_three_line_css(self):
        html = ts.table_preview_html(DATA3, 36, "Microsoft YaHei")
        lowered = html.lower()
        for banned in ("#103a84", "#f1f5f9", "nth-child"):
            self.assertNotIn(banned, lowered)
        # No th/td has a colored background; only the white page body does.
        self.assertIsNone(re.search(r"(th|td)[^{}]*\{[^}]*background", lowered))
        self.assertIn("border-collapse:collapse", html)
        self.assertIn("border-top:2px solid", html)
        self.assertIn("border-bottom:2px solid", html)
        self.assertIn("border-left:0", html)
        self.assertIn("border-right:0", html)
        self.assertIn("th{font-weight:700;border-bottom:1px solid", html)
        self.assertTrue(html.startswith("<!doctype html>"))
        self.assertIn("<table class=\"academic-table\">", html)

    def test_font_role_px_and_family_applied(self):
        html = ts.table_preview_html(DATA3, 36, "Arial")
        self.assertIn("font-size:36px", html)
        self.assertIn("font-family:Arial", html)
        # Caller asks for a non-approved px: still honored but documented via tokens.
        self.assertEqual(ts.APPROVED_FONT_PX["table"], 36)
        with self.assertRaises(ValueError):
            ts.table_preview_html(DATA3, 0, "Arial")
        with self.assertRaises(ValueError):
            ts.table_preview_html(DATA3, 36, "")

    def test_emphasis_markers_and_font_only_css(self):
        em = ts.emphasis_manifest(DATA3, "BLEU", "higher", ["25.8"], ["25.7"])
        html = ts.table_preview_html(DATA3, 36, "Arial", em)
        # Tied best rows 3 and 4 -> two cells each = 4; second row 6 -> 2 cells.
        self.assertEqual(len(re.findall(r'<td data-emphasis="best">', html)), 4)
        self.assertEqual(len(re.findall(r'<td data-emphasis="second">', html)), 2)
        self.assertIn('[data-emphasis="best"]{font-weight:700}', html)
        self.assertIn('[data-emphasis="second"]{text-decoration:underline}', html)
        # No color added by the emphasis rules.
        self.assertNotIn("data-emphasis=\"best\"{color", html)
        self.assertNotIn("data-emphasis=\"second\"{color", html)

    def test_html_escapes_cell_text(self):
        data = [["<h>", "x"], ["a&b", "1<2"]]
        html = ts.table_preview_html(data, 36, "Arial")
        self.assertIn("&lt;h&gt;", html)
        self.assertIn("a&amp;b", html)
        self.assertNotIn("<h>", html)


class EmphasisManifestTests(unittest.TestCase):
    def test_table2_higher_best_and_second(self):
        data = [["模型", "BLEU"], ["Base", "27.3"], ["Big", "28.4"]]
        self.assertEqual(ts.emphasis_manifest(data, "BLEU", "higher", ["28.4"], ["27.3"]),
                         {"metric": "BLEU", "direction": "higher",
                          "best_rows": [2], "second_rows": [1]})

    def test_tied_best_lists_all_rows(self):
        self.assertEqual(ts.emphasis_manifest(DATA3, "BLEU", "higher", ["25.8"], ["25.7"]),
                         {"metric": "BLEU", "direction": "higher",
                          "best_rows": [3, 4], "second_rows": [6]})

    def test_lower_direction(self):
        # TER-like data: smaller is better. No numeric inference: explicit values.
        data = [["模型", "TER"], ["A", "0.42"], ["B", "0.38"], ["C", "0.36"]]
        self.assertEqual(ts.emphasis_manifest(data, "TER", "lower", ["0.36"], ["0.38"]),
                         {"metric": "TER", "direction": "lower",
                          "best_rows": [3], "second_rows": [2]})

    def test_direction_fail_closed(self):
        for direction in ("", "sideways", "higher ", None, 1):
            with self.subTest(direction=direction):
                with self.assertRaises(ValueError):
                    ts.emphasis_manifest(DATA3, "BLEU", direction, ["25.8"], ["25.7"])

    def test_duplicate_metric_and_missing_value_fail_closed(self):
        data = [["m", "BLEU", "BLEU"], ["A", "25.8", "25.4"]]
        with self.assertRaises(ValueError):
            ts.emphasis_manifest(data, "BLEU", "higher", ["25.8"], ["25.4"])
        with self.assertRaises(ValueError):
            ts.emphasis_manifest(DATA3, "BLEU", "higher", ["99.9"], ["25.7"])
        with self.assertRaises(ValueError):
            ts.emphasis_manifest(DATA3, "BLEU", "higher", ["25.8"], ["25.8"])


if __name__ == "__main__":
    unittest.main()
