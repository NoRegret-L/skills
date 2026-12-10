import os
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"skills/academic-paper-pptx/scripts"))
from qa_html import check

@unittest.skipUnless(os.getenv("PPT_BROWSER_TEST"), "Explicit browser integration test")
class BrowserTests(unittest.TestCase):
    def test_overflow_and_valid_page(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td)/"deck.html"
            base = '<style>.slide{width:960px;height:540px;overflow:hidden}</style><section class="slide" data-slide-id="a">'
            path.write_text(base+'<h1 class="slide-title">Evidence</h1></section>')
            self.assertEqual(check(path, os.getenv("PPT_CHROMIUM"))["status"], "PASS_LAYOUT_CHECK_ONLY")
            path.write_text(base+'<div data-source-id="a" style="height:900px">Overflow</div></section>')
            self.assertEqual(check(path, os.getenv("PPT_CHROMIUM"))["status"], "FAIL")

    def test_semantic_pagination(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td)/"deck.html"
            style = '<style>.slide{width:960px;height:540px;display:grid;grid-template-rows:40px minmax(0,1fr) 40px}.slide-body{overflow:hidden}.unit{height:200px}</style>'
            body = '<section class="slide" data-slide-id="a"><header>Title</header><div class="slide-body">'
            units = ''.join(f'<div class="unit" data-page-unit="{k}">{k}</div>' for k in "abc")
            path.write_text(style+body+units+'</div><footer>Source</footer></section>')
            r = check(path, os.getenv("PPT_CHROMIUM"), plan=True)
            self.assertEqual(r["plans"], [{"id":"a","pages":[["a","b"],["c"]]}])
            self.assertEqual(r["status"], "PLAN_ONLY")
            path.write_text(style.replace("200px","600px")+body+units+'</div><footer>Source</footer></section>')
            self.assertEqual(check(path, os.getenv("PPT_CHROMIUM"), plan=True)["status"], "FAIL")

if __name__ == "__main__":
    unittest.main()
