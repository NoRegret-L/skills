"""Per-occurrence image identity binding: regression and negative tests."""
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


def _deck_html(slides):
    """slides: list of list of (src, data_image_id or None)."""
    def img(spec):
        src, data_id = spec
        attr = " data-image-id=\"%s\"" % data_id if data_id else ""
        return "<img src=\"%s\"%s>" % (src, attr)
    return "<html><body>" + "".join(
        '<section class="slide" data-slide-id="s%02d">%s</section>' %
        (i, "".join(img(s) for s in imgs))
        for i, imgs in enumerate(slides, 1)) + "</body></html>"


class IdentityTests(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.d = Path(td.name)
        (self.d / "assets").mkdir()

    def make_asset(self, name, size=(100, 50), color="blue"):
        Image.new("RGB", size, color).save(self.d / "assets" / name)
        return "assets/" + name

    def setup_case(self, slides, sizes=None):
        (self.d / "deck.html").write_text(_deck_html(slides), encoding="utf-8")
        sizes = sizes or {}
        for imgs in slides:
            for src, _ in imgs:
                if (self.d / src).exists():
                    continue
                w, h = sizes.get(src, (100, 50))
                self.make_asset(Path(src).name, (w, h))
        return {"entry": "deck.html", "slides": [{"text": ["x"]} for _ in slides]}

    def add_pictures(self, prs, image_map, geometry=None, names=None):
        """image_map: list per slide of asset paths. names: optional object names."""
        geometry = geometry or {}
        names = names or {}
        for i, imgs in enumerate(image_map, 1):
            slide = prs.slides.add_slide(prs.slide_layouts[6])
            for j, asset in enumerate(imgs):
                with Image.open(self.d / asset) as im:
                    w, h = im.size
                g = geometry.get((i, j + 1), (100000 + 300000 * j, 100000,
                                              w * ib.EMU_PER_PX, h * ib.EMU_PER_PX))
                pic = slide.shapes.add_picture(
                    str(self.d / asset), Emu(g[0]), Emu(g[1]), Emu(g[2]), Emu(g[3]))
                if (i, j + 1) in names:
                    pic.name = names[(i, j + 1)]
        return prs

    def save_deck(self, prs, name="deck.pptx"):
        path = self.d / name
        prs.save(str(path))
        return path

    def test_same_bytes_across_slides_are_distinct_img_ids(self):
        a = self.make_asset("shared.png", (100, 50))
        slides = [[(a, None)], [(a, None)]]
        m = self.setup_case(slides)
        deck = self.save_deck(self.add_pictures(Presentation(), [[a], [a]]))
        rep = ib.bind(deck, self.d, m)
        ids = rep["by_asset"][a]
        self.assertEqual(len(ids), 2)
        self.assertEqual(len({rep["bindings"][i]["img_id"] for i in ids}), 2)
        self.assertEqual([rep["bindings"][i]["slide"] for i in ids], [1, 2])
        self.assertEqual([i.split(":")[0] for i in ids], ["s01", "s02"])

    def test_same_slide_duplicate_with_identity_signals_binds(self):
        a = self.make_asset("a.png", (100, 50))
        b = self.make_asset("b.png", (100, 50))
        slides = [[(a, "fig-a"), (b, "fig-b")]]
        m = self.setup_case(slides)
        m["figures"] = [
            {"asset": a, "asset_sha256": ib.sha256_bytes((self.d / a).read_bytes()),
             "image_id": "fig-a", "slide": 1},
            {"asset": b, "asset_sha256": ib.sha256_bytes((self.d / b).read_bytes()),
             "image_id": "fig-b", "slide": 1},
        ]
        names = {(1, 1): "__z_0__dom_1__type_image",
                 (1, 2): "__z_0__dom_2__type_image"}
        deck = self.save_deck(self.add_pictures(Presentation(), [[a, b]], names=names))
        rep = ib.bind(deck, self.d, m)
        self.assertEqual(len(rep["bindings"]), 2)
        self.assertEqual(rep["bindings"]["s01:1"]["asset"], a)
        self.assertEqual(rep["bindings"]["s01:2"]["asset"], b)

    def test_same_aspect_disambiguated_by_object_dom_order(self):
        a = self.make_asset("a.png", (100, 50))
        b = self.make_asset("b.png", (100, 50))
        slides = [[(a, None), (b, None)]]
        m = self.setup_case(slides)
        # Pictures placed in reverse shape order, but objectName declares DOM
        # ordinals matching the HTML: reliable signal resolves the ambiguity.
        names = {(1, 1): "__z_0__dom_2__type_image",
                 (1, 2): "__z_0__dom_1__type_image"}
        imgs = [[b, a]]
        deck = self.save_deck(self.add_pictures(Presentation(), imgs, names=names))
        rep = ib.bind(deck, self.d, m)
        self.assertEqual(rep["bindings"]["s01:1"]["asset"], a)
        self.assertEqual(rep["bindings"]["s01:2"]["asset"], b)

    def test_object_dom_order_conflict_fails_closed(self):
        a = self.make_asset("a.png", (100, 50))
        b = self.make_asset("b.png", (100, 50))
        slides = [[(a, None), (b, None)]]
        m = self.setup_case(slides)
        # Both pictures claim dom_1: contradictory reliable signal.
        names = {(1, 1): "__z_0__dom_1__type_image",
                 (1, 2): "__z_0__dom_1__type_image"}
        deck = self.save_deck(self.add_pictures(Presentation(), [[a, b]], names=names))
        with self.assertRaises(ValueError):
            ib.bind(deck, self.d, m)

    def test_image_id_conflict_with_manifest_fails_closed(self):
        a = self.make_asset("a.png", (100, 50))
        slides = [[(a, "html-id")]]
        m = self.setup_case(slides)
        m["figures"] = [{
            "asset": a, "asset_sha256": ib.sha256_bytes((self.d / a).read_bytes()),
            "image_id": "manifest-id", "slide": 1,
        }]
        with self.assertRaisesRegex(ValueError, "Image identity mismatch"):
            ib.build_inventory(self.d, m)

    def test_slide_without_images_must_have_zero_pictures(self):
        a = self.make_asset("a.png", (100, 50), "green")
        slides = [[(a, None)], []]
        m = self.setup_case(slides)
        prs = self.add_pictures(Presentation(), [[a], [a]])
        deck = self.save_deck(prs)
        with self.assertRaisesRegex(ValueError, "unexpected picture"):
            ib.bind(deck, self.d, m)

    def test_empty_slide_passes_with_no_picture(self):
        a = self.make_asset("a.png", (100, 50))
        slides = [[(a, None)], []]
        m = self.setup_case(slides)
        deck = self.save_deck(self.add_pictures(Presentation(), [[a], []]))
        rep = ib.bind(deck, self.d, m)
        self.assertEqual(len(rep["bindings"]), 1)

    def test_geometry_and_source_byte_mismatch_fail(self):
        a = self.make_asset("a.png", (100, 50))
        b = self.make_asset("b.png", (80, 60))
        slides = [[(a, None)], [(b, None)]]
        m = self.setup_case(slides)
        # A picture with incompatible ratio on slide 1 cannot satisfy a.
        deck = self.save_deck(self.add_pictures(Presentation(), [[a], [b]], geometry={
            (1, 1): (100000, 100000, 300000, 300000),
        }))
        with self.assertRaisesRegex(ValueError, "Aspect-ratio mismatch"):
            ib.bind(deck, self.d, m)
        # Source bytes modified after approval -> build_inventory fails against
        # the frozen manifest hash.
        m["figures"] = [
            {"asset": a, "asset_sha256": ib.sha256_bytes((self.d / a).read_bytes())},
        ]
        good = self.save_deck(self.add_pictures(Presentation(), [[a], [b]]))
        rep = ib.bind(good, self.d, m)
        self.assertEqual(len(rep["bindings"]), 2)
        Image.new("RGB", (100, 50), "red").save(self.d / a)
        with self.assertRaisesRegex(ValueError, "Approved image changed"):
            ib.bind(good, self.d, m)

    def test_bind_one_verifies_full_slide_and_rejects_wrong_page(self):
        a = self.make_asset("a.png", (100, 50))
        b = self.make_asset("b.png", (80, 60))
        slides = [[(a, None)], [(b, None)]]
        m = self.setup_case(slides)
        deck = self.save_deck(self.add_pictures(Presentation(), [[a], [b]]))
        self.assertEqual(ib.bind_one(deck, self.d, m, a, slide=1)["asset"], a)
        with self.assertRaises(ValueError):
            ib.bind_one(deck, self.d, m, a, slide=2)

    def test_legacy_quantized_geometry_still_binds(self):
        a = self.make_asset("a.png", (100, 50))
        slides = [[(a, None)]]
        m = self.setup_case(slides)
        # Not exact EMU multiples, but within one CSS px quantization.
        deck = self.save_deck(self.add_pictures(Presentation(), [[a]], geometry={
            (1, 1): (100000, 100000, 600000, 300000),
        }))
        rep = ib.bind(deck, self.d, m)
        self.assertEqual(len(rep["bindings"]), 1)

    def test_replaced_asset_must_really_be_gone_and_img_id_is_precise(self):
        a = self.make_asset("shared.png", (100, 50))
        b = self.make_asset("b.png", (100, 50))
        slides = [[(a, None)], [(a, None)]]
        m = self.setup_case(slides)
        # Both copies still present: an asset-path "replaced" tag must not
        # silently drop an image that is still in the picture tree.
        deck_both = self.save_deck(self.add_pictures(Presentation(), [[a], [a]]))
        with self.assertRaisesRegex(ValueError, "still has an unconverted picture"):
            ib.bind(deck_both, self.d, m, replaced=[a])
        # Exactly one copy removed: stable img_id excludes only that copy.
        deck_one = self.save_deck(self.add_pictures(Presentation(), [[], [a]]))
        rep = ib.bind(deck_one, self.d, m, replaced=["s01:1"])
        self.assertEqual(len(rep["bindings"]), 1)
        self.assertEqual(next(iter(rep["bindings"].values()))["slide"], 2)

    def test_verify_delivered_figures_counts_exact_occurrences(self):
        a = self.make_asset("a.png", (100, 50))
        slides = [[(a, None)], [(a, None)], [(a, None)]]
        m = self.setup_case(slides)
        m["figures"] = [
            {"asset": a, "asset_sha256": ib.sha256_bytes((self.d / a).read_bytes())},
        ]
        deck = self.save_deck(self.add_pictures(Presentation(), [[a], [a], [a]]))
        all_expected = {(a, 1): 1, (a, 2): 1, (a, 3): 1}
        report = ib.verify_delivered_figures(deck, self.d, m, all_expected)
        self.assertTrue(report["matching"])
        self.assertEqual(report["occurrences"], all_expected)
        # Omitting the third page's expected copy yields a precise mismatch,
        # not a silent pass from any() short-circuiting.
        missing = ib.verify_delivered_figures(
            deck, self.d, m, {(a, 1): 1, (a, 2): 1})
        self.assertFalse(missing["matching"])
        self.assertEqual(missing["mismatches"],
                         [{"asset": a, "slide": 3, "expected": 0, "actual": 1}])
        # Excess expected copies are reported the same way.
        extra = ib.verify_delivered_figures(
            deck, self.d, m, {(a, 1): 2, (a, 2): 1, (a, 3): 1})
        self.assertFalse(extra["matching"])
        self.assertEqual(extra["mismatches"],
                         [{"asset": a, "slide": 1, "expected": 2, "actual": 1}])


if __name__ == "__main__":
    unittest.main()
