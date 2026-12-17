"""Browser-measured image geometry binding tests (no real browser required).

A real converter records the source image rect with getBoundingClientRect;
these tests inject the same measurement shape and use real python-pptx decks.
"""
from pathlib import Path
import sys
import tempfile
import unittest

from PIL import Image
from pptx import Presentation
from pptx.util import Emu

SCRIPTS = Path(__file__).resolve().parents[2] / "skills/academic-paper-pptx/scripts"
sys.path.insert(0, str(SCRIPTS))
import image_binding as ib
import qa_html as qh

EMU = ib.EMU_PER_PX


def deck_html(slides):
    """slides: list of (slide_id, [(src, data_image_id_or_None), ...])."""
    def img(spec):
        src, image_id = spec
        attr = ' data-image-id="%s"' % image_id if image_id else ""
        return '<img src="%s"%s>' % (src, attr)
    return "<html><body>" + "".join(
        '<section class="slide" data-slide-id="%s">%s</section>' % (sid, "".join(img(s) for s in imgs))
        for sid, imgs in slides) + "</body></html>"


class MeasurementGeometryTests(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.d = Path(td.name)
        (self.d / "assets").mkdir()

    def asset(self, name, size=(100, 50), color="blue"):
        Image.new("RGB", size, color).save(self.d / "assets" / name)
        rel = "assets/" + name
        return rel, ib.sha256_bytes((self.d / rel).read_bytes())

    def case(self, slides, figures=None):
        """Set up HTML, manifest and assets; return manifest."""
        (self.d / "deck.html").write_text(deck_html(slides), encoding="utf-8")
        manifest = {"entry": "deck.html",
                    "slides": [{"text": ["x"], "equations": []} for _ in slides]}
        if figures:
            manifest["figures"] = figures
        return manifest

    def measured(self, slides):
        """Build the injected browser report from slide specs and rects.

        slides: [(slide_id, [(src, data_id, rect_ltrb_css_px, natural_wh), ...])]
        """
        images = []
        for sid, imgs in slides:
            for ordinal, (src, data_id, rect, natural) in enumerate(imgs, 1):
                images.append({
                    "slide_id": sid, "ordinal": ordinal, "src": src,
                    "data_image_id": data_id, "rect_ltrb_css_px": list(rect),
                    "natural_w_h": list(natural),
                })
        return {"images": images, "issues": [], "browser": "injected-test"}

    def deck(self, pictures, name="deck.pptx"):
        """pictures: list per slide of (asset, rect_ltrb_css_px, object_name|None)."""
        prs = Presentation()
        for imgs in pictures:
            slide = prs.slides.add_slide(prs.slide_layouts[6])
            for asset, rect, obj_name in imgs:
                x, y, r, b = rect
                pic = slide.shapes.add_picture(
                    str(self.d / asset), Emu(int(x * EMU)), Emu(int(y * EMU)),
                    Emu(int((r - x) * EMU)), Emu(int((b - y) * EMU)))
                if obj_name:
                    pic.name = obj_name
        path = self.d / name
        prs.save(str(path))
        return path

    @staticmethod
    def zorder_name(order):
        return "__z_0__dom_%d__type_image" % order

    # 1) Happy path: measured identity and geometry evidence in each binding.
    def test_measured_geometry_happy_path_with_evidence(self):
        a, ha = self.asset("a.png", (100, 50))
        b, hb = self.asset("b.png", (80, 60))
        spec = [("s01", [(a, "fig-a", (100, 100, 600, 350), [100, 50]),
                         (b, "fig-b", (700, 120, 830, 210), [80, 60])])]
        m = self.case([(sid, [(s, i) for s, i, _, _ in imgs]) for sid, imgs in spec],
                      figures=[{"asset": a, "asset_sha256": ha, "image_id": "fig-a", "slide": "s01"},
                               {"asset": b, "asset_sha256": hb, "image_id": "fig-b", "slide": "s01"}])
        measured = self.measured(spec)
        deck = self.deck([[(a, (100, 100, 600, 350), self.zorder_name(1)),
                           (b, (700, 120, 830, 210), self.zorder_name(2))]])
        rep = ib.bind(deck, self.d, m, measured=measured)
        self.assertEqual(set(rep["bindings"]), {"s01:1", "s01:2"})
        first = rep["bindings"]["s01:1"]
        self.assertEqual(first["image_id"], "fig-a")
        self.assertEqual(first["measured_geometry_emu"],
                         [100 * EMU, 100 * EMU, 500 * EMU, 250 * EMU])
        self.assertEqual(first["actual_geometry_emu"], list(first["geometry_emu"]))
        self.assertEqual(first["object_name_dom_order"], 1)
        self.assertEqual(rep["bindings"]["s01:2"]["image_id"], "fig-b")
        self.assertIn("measured-geometry", first["binding"])

    # 2) Wrong geometry > 1 px must fail, including each coordinate axis.
    def test_wrong_geometry_over_one_px_fails(self):
        for shift in ((2, 0, 0, 0), (0, 2, 0, 0), (0, 0, 2, 0), (0, 0, 0, 2)):
            with self.subTest(shift=shift):
                a, ha = self.asset("a-%s.png" % "".join(map(str, shift)), (100, 50))
                spec = [("s01", [(a, "fig-a", (100, 100, 600, 350), [100, 50])])]
                m = self.case([(sid, [(s, i) for s, i, _, _ in imgs]) for sid, imgs in spec],
                              figures=[{"asset": a, "asset_sha256": ha,
                                        "image_id": "fig-a", "slide": "s01"}])
                dx, dy, dr, db = shift
                bad_rect = (100, 100, 600 + dr - dx, 350 + db - dy)
                if dx:
                    bad_rect = (100 + dx, 100, 600 + dx, 350)
                if dy:
                    bad_rect = (100, 100 + dy, 600, 350 + dy)
                deck = self.deck([[(a, (100, 100, 600, 350), self.zorder_name(1))]],
                                 name="deck-%s.pptx" % "".join(map(str, shift)))
                bad_measured = self.measured(
                    [("s01", [(a, "fig-a", bad_rect, [100, 50])])])
                with self.assertRaisesRegex(ValueError, "Measured geometry mismatch"):
                    ib.bind(deck, self.d, m, measured=bad_measured)

    # 3a) data-image-id conflict with the manifest fails at inventory build.
    def test_data_image_id_conflict_fails(self):
        a, ha = self.asset("a.png", (100, 50))
        spec = [("s01", [(a, "html-id", (100, 100, 600, 350), [100, 50])])]
        m = self.case([(sid, [(s, i) for s, i, _, _ in imgs]) for sid, imgs in spec],
                      figures=[{"asset": a, "asset_sha256": ha,
                                "image_id": "manifest-id", "slide": "s01"}])
        with self.assertRaisesRegex(ValueError, "Image identity mismatch"):
            ib.build_inventory(self.d, m, measured=self.measured(spec))

    # 3b) The browser-reported identity must match the HTML attribute.
    def test_browser_data_image_id_conflict_fails(self):
        a, ha = self.asset("a.png", (100, 50))
        spec = [("s01", [(a, "html-id", (100, 100, 600, 350), [100, 50])])]
        m = self.case([(sid, [(s, i) for s, i, _, _ in imgs]) for sid, imgs in spec],
                      figures=[{"asset": a, "asset_sha256": ha,
                                "image_id": "html-id", "slide": "s01"}])
        bad = self.measured([("s01", [(a, "other-id", (100, 100, 600, 350), [100, 50])])])
        with self.assertRaisesRegex(ValueError, "Measured image identity mismatch"):
            ib.build_inventory(self.d, m, measured=bad)

    # 3c) objectName domOrder must match DOM ordinal when a data-image-id exists.
    def test_object_dom_order_conflict_fails(self):
        a, ha = self.asset("a.png", (100, 50))
        spec = [("s01", [(a, "fig-a", (100, 100, 600, 350), [100, 50])])]
        m = self.case([(sid, [(s, i) for s, i, _, _ in imgs]) for sid, imgs in spec],
                      figures=[{"asset": a, "asset_sha256": ha,
                                "image_id": "fig-a", "slide": "s01"}])
        deck = self.deck([[(a, (100, 100, 600, 350), self.zorder_name(2))]])
        with self.assertRaisesRegex(ValueError, "Unverified image identity"):
            ib.bind(deck, self.d, m, measured=self.measured(spec))
        # Legacy names allowed only explicitly by the test.
        rep = ib.bind(deck, self.d, m, measured=self.measured(spec), allow_legacy_names=True)
        self.assertEqual(rep["bindings"]["s01:1"]["object_name_dom_order"], 2)

    # 4) Repeated identical asset on one page: with distinct ids it binds;
    #    without a reliable signal it fails closed.
    def test_repeated_asset_with_ids_binds(self):
        a, ha = self.asset("a.png", (100, 50))
        spec = [("s01", [(a, "fig-a1", (100, 100, 600, 350), [100, 50]),
                         (a, "fig-a2", (700, 100, 1200, 350), [100, 50])])]
        # The legacy manifest model keys image_id by (asset, slide), so distinct
        # occurrences of one asset keep their identity in the HTML data-image-id.
        m = self.case([(sid, [(s, i) for s, i, _, _ in imgs]) for sid, imgs in spec],
                      figures=[{"asset": a, "asset_sha256": ha}])
        deck = self.deck([[(a, (100, 100, 600, 350), self.zorder_name(1)),
                           (a, (700, 100, 1200, 350), self.zorder_name(2))]])
        rep = ib.bind(deck, self.d, m, measured=self.measured(spec))
        self.assertEqual([rep["bindings"][k]["image_id"]
                          for k in sorted(rep["bindings"])], ["fig-a1", "fig-a2"])

    def test_repeated_asset_without_signal_fails(self):
        a, ha = self.asset("a.png", (100, 50))
        spec = [("s01", [(a, None, (100, 100, 600, 350), [100, 50]),
                         (a, None, (700, 100, 1200, 350), [100, 50])])]
        m = self.case([(sid, [(s, i) for s, i, _, _ in imgs]) for sid, imgs in spec],
                      figures=[{"asset": a, "asset_sha256": ha}])
        # Both pictures report the same unparsable objectName -> no reliable id.
        deck = self.deck([[(a, (100, 100, 600, 350), "Picture 1"),
                           (a, (700, 100, 1200, 350), "Picture 2")]])
        with self.assertRaisesRegex(ValueError, "ambiguous under measurement"):
            ib.bind(deck, self.d, m, measured=self.measured(spec))

    # 5) Equal aspect ratio disambiguated by real browser geometry alone.
    def test_same_aspect_disambiguated_by_measured_geometry(self):
        a, ha = self.asset("a.png", (100, 50))
        b, hb = self.asset("b.png", (100, 50))
        spec = [("s01", [(a, None, (700, 120, 1200, 370), [100, 50]),
                         (b, None, (100, 120, 600, 370), [100, 50])])]
        m = self.case([(sid, [(s, i) for s, i, _, _ in imgs]) for sid, imgs in spec],
                      figures=[{"asset": a, "asset_sha256": ha},
                               {"asset": b, "asset_sha256": hb}])
        # Reverse shape order; no objectName domOrder. Geometry resolves identity.
        deck = self.deck([[(a, (700, 120, 1200, 370), None),
                           (b, (100, 120, 600, 370), None)]])
        rep = ib.bind(deck, self.d, m, measured=self.measured(spec))
        self.assertEqual(rep["bindings"]["s01:1"]["asset"], a)
        self.assertEqual(rep["bindings"]["s01:2"]["asset"], b)

    # 6) A page with no HTML image may not carry a picture.
    def test_unexpected_picture_on_empty_page_fails(self):
        a, ha = self.asset("a.png", (100, 50))
        spec = [("s01", [(a, None, (100, 100, 600, 350), [100, 50])]), ("s02", [])]
        m = self.case([(sid, [(s, i) for s, i, _, _ in imgs]) for sid, imgs in spec],
                      figures=[{"asset": a, "asset_sha256": ha}])
        deck = self.deck([[(a, (100, 100, 600, 350), self.zorder_name(1))],
                          [(a, (100, 100, 600, 350), self.zorder_name(1))]])
        with self.assertRaisesRegex(ValueError, "unexpected picture"):
            ib.bind(deck, self.d, m, measured=self.measured(spec))

    # 6b) Missing browser measurement is fail-closed.
    def test_missing_measurement_fails(self):
        a, ha = self.asset("a.png", (100, 50))
        spec = [("s01", [(a, None, (100, 100, 600, 350), [100, 50])])]
        m = self.case([(sid, [(s, i) for s, i, _, _ in imgs]) for sid, imgs in spec],
                      figures=[{"asset": a, "asset_sha256": ha}])
        with self.assertRaisesRegex(ValueError, "Missing browser measurement"):
            ib.build_inventory(self.d, m, measured={"images": [], "issues": []})

    # 7) Legacy path (no measured) is unchanged.
    def test_legacy_without_measurements_is_unchanged(self):
        a, ha = self.asset("a.png", (100, 50))
        b, hb = self.asset("b.png", (80, 60))
        spec = [("s01", [(a, None, (100, 100, 600, 350), [100, 50]),
                         (b, None, (700, 100, 780, 160), [80, 60])])]
        m = self.case([(sid, [(s, i) for s, i, _, _ in imgs]) for sid, imgs in spec],
                      figures=[{"asset": a, "asset_sha256": ha},
                               {"asset": b, "asset_sha256": hb}])
        deck = self.deck([[(a, (100, 100, 600, 350), self.zorder_name(1)),
                           (b, (700, 100, 780, 160), self.zorder_name(2))]])
        rep = ib.bind(deck, self.d, m)
        self.assertEqual(len(rep["bindings"]), 2)
        for binding in rep["bindings"].values():
            self.assertNotIn("measured_geometry_emu", binding)

    # 8) The exported browser JS really measures images in CSS px.
    def test_image_measure_js_contract(self):
        js = qh.IMAGE_MEASURE
        for token in ("getBoundingClientRect", "data-image-id", "naturalWidth",
                      "rect_ltrb_css_px", "querySelectorAll('.slide')", "slide_id", "ordinal"):
            self.assertIn(token, js)


if __name__ == "__main__":
    unittest.main()
