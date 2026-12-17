import json
import sys
from pathlib import Path
import re
import tempfile
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills/academic-paper-pptx/scripts"))
import static_snapshot
from static_snapshot import build_snapshot, snapshot_audit, _is_loopback


SOURCE_HTML = """<!DOCTYPE html>
<html><head><link rel="stylesheet" href="css/deck.css"></head><body>
<script src="js/preview.js"></script>
<section class="slide" data-slide-id="s1">One<mjx-container><svg><path d=\"M0 0\"></path></svg></mjx-container></section>
<section class="slide preview-hidden" data-slide-id="s2" style="display:none" hidden aria-hidden="true" inert>Two</section>
<img src="assets/pic.png"><script>window.__preview = 1</script>
</body></html>"""


class FakeRoute:
    def __init__(self, url, recorder):
        self.request = type("Req", (), {"url": url, "resource_type": "image"})()
        self._recorder = recorder
        self.result = None

    def continue_(self):
        self.result = "continue"
        self._recorder.append(("allowed", self.request.url))

    def abort(self):
        self.result = "abort"
        self._recorder.append(("blocked", self.request.url))


class FakePage:
    def __init__(self, html, requests):
        self.html = html
        self.requests = requests
        self._route = None

    def route(self, pattern, handler):
        self._route = (pattern, handler)

    def goto(self, url, wait_until=None):
        self.loaded = url
        for req in self.requests:
            r = FakeRoute(req, [])
            self._route[1](r, r.request)

    def wait_for_function(self, expr, timeout=None):
        return None

    def evaluate(self, expr):
        # Emulate in-page serialization without a browser: apply the required
        # mutations to a string snapshot. Keeps the test independent of
        # Playwright while exercising the real export contract.
        text = self.html
        text = re.sub(r"<script\b[^>]*>.*?</script>|<script\b[^>]*/>", "", text, flags=re.I | re.S)
        text = re.sub(r"\son[a-z]+\s*=\s*(['\"]).*?\1", "", text, flags=re.I)
        text = text.replace('class="slide preview-hidden" style="display:none" hidden aria-hidden="true" inert',
                            'class="slide"')
        slides = len(re.findall(r'class="[^"]*\bslide\b', text))
        mjx = len(re.findall(r"<mjx-container\b", text))
        return {"html": text, "slide_count": slides, "mjx_count": mjx,
                "script_count": 0, "event_attrs": 0, "restored_slides": 1}


class FakeBrowser:
    def __init__(self, page):
        self._page = page
        self.closed = False

    def new_page(self):
        return self._page

    def close(self):
        self.closed = True


class StaticSnapshotTests(unittest.TestCase):
    def make_tree(self, root, html=SOURCE_HTML):
        source = root / "source"
        source.mkdir()
        (source / "deck.html").write_text(html, encoding="utf-8")
        (source / "css").mkdir()
        (source / "css" / "deck.css").write_text(".slide{}", encoding="utf-8")
        (source / "assets").mkdir()
        (source / "assets" / "pic.png").write_bytes(b"png")
        return source

    def factory(self, requests):
        page = FakePage(SOURCE_HTML, requests)
        self.browser = FakeBrowser(page)
        return lambda: self.browser

    def test_snapshot_removes_scripts_and_keeps_mjx_and_slides(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = self.make_tree(root)
            out = root / "static"
            result = build_snapshot(source, "deck.html", out,
                                    browser_factory=self.factory([str(source / "css/deck.css"), "assets/pic.png"]))
            text = result["html"]
            self.assertNotRegex(text, r"<script\b", re.I)
            self.assertIn("<mjx-container>", text)
            self.assertEqual(result["metrics"]["slide_count"], 2)
            self.assertEqual(result["metrics"]["restored_slides"], 1)
            self.assertTrue(self.browser.closed)
            self.assertIn("assets/pic.png", text)

    def test_external_request_is_blocked_and_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = self.make_tree(root)
            out = root / "static"
            with self.assertRaisesRegex(ValueError, "Blocked external requests"):
                build_snapshot(source, "deck.html", out,
                               browser_factory=self.factory(["https://cdn.example/x.js"]))
            # A failed build leaves no snapshot; audit an available entry to test
            # that blocked evidence surfaces verbatim in the JSON report.
            audit = snapshot_audit(source, source / "deck.html",
                                   {"blocked": [{"url": "https://cdn.example/x.js"}], "allowed": []})
            self.assertEqual(audit["blocked_external_count"], 1)
            self.assertEqual(audit["slide_count"], 2)

    def test_is_loopback_classification(self):
        self.assertTrue(_is_loopback("http://127.0.0.1:8080/x"))
        self.assertTrue(_is_loopback("assets/pic.png"))
        self.assertTrue(_is_loopback("data:image/png;base64,x"))
        self.assertFalse(_is_loopback("https://example.com/x"))
        self.assertFalse(_is_loopback("//cdn.example/x"))
        self.assertFalse(_is_loopback("http://example.com/x"))

    def test_snapshot_audit_fields(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = self.make_tree(root)
            out = root / "static"
            build_snapshot(source, "deck.html", out, browser_factory=self.factory([]))
            log = {"blocked": [], "allowed": [{"url": "assets/pic.png"}], "source": str(source)}
            audit = snapshot_audit(source, out / "deck.html", log)
            self.assertEqual(audit["slide_count"], 2)
            self.assertEqual(audit["blocked_external_count"], 0)
            self.assertEqual(audit["allowed_request_count"], 1)
            self.assertEqual(audit["mjx_count"], 1)
            self.assertEqual(audit["script_count"], 0)
            self.assertRegex(audit["entry_sha256"], r"^[0-9a-f]{64}$")
            json.dumps(audit)


if __name__ == "__main__":
    unittest.main()
