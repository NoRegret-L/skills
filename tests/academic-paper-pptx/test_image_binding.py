"""Deterministic image binding unit tests. No real converter required."""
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


def _binding(rep, asset):
    """Resolve one binding by asset, checking it occurs exactly once."""
    ids = rep["by_asset"].get(asset, [])
    if len(ids) != 1:
        raise AssertionError("Expected one occurrence of %s, got %s" % (asset, ids))
    return rep["bindings"][ids[0]]


def _html(slides):
    return "<html><body>" + "".join(
        '<section class="slide" data-slide-id="s%02d">%s</section>' %
        (i, "".join('<img src="%s">' % s for s in imgs))
        for i, imgs in enumerate(slides, 1)) + "</body></html>"


class BindingTests(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.d = Path(td.name)
        (self.d / "assets").mkdir()

    def inventory_setup(self, slides, sizes=None, local=True):
        sizes = sizes or {}
        (self.d/"deck.html").write_text(_html(slides), encoding="utf-8")
        if local:
            for rel in {s for imgs in slides for s in imgs}:
                w, h = sizes.get(rel, (100, 50))
                Image.new("RGB", (w, h), "blue").save(self.d/rel)
        manifest = {"slides": [{"text": ["x"], "equations": []} for _ in slides],
                    "entry": "deck.html"}
        return self.d/"deck.html", manifest

    def deck_from_slides(self, path, slides, geometries=None):
        prs = Presentation()
        geometries = geometries or {}
        for i, imgs in enumerate(slides):
            slide = prs.slides.add_slide(prs.slide_layouts[6])
            for j, rel in enumerate(imgs):
                g = geometries.get((i, j))
                if g is None:
                    with Image.open(self.d/rel) as im:
                        w, h = im.size
                    x, y = Emu(100000 + 300000*j), Emu(100000)
                    width, height = Emu(w*ib.EMU_PER_PX), Emu(h*ib.EMU_PER_PX)
                else:
                    x, y, width, height = map(Emu, g)
                slide.shapes.add_picture(str(self.d/rel), x, y, width, height)
        prs.save(str(path))

    def test_one_image_per_slide(self):
        slides = [["assets/a.png"], ["assets/b.png"]]
        _, m = self.inventory_setup(slides)
        self.deck_from_slides(self.d/"deck.pptx", slides)
        rep = ib.bind(self.d/"deck.pptx", self.d, m)
        self.assertEqual(set(rep["by_asset"]), {"assets/a.png", "assets/b.png"})
        self.assertEqual(_binding(rep, "assets/b.png")["slide"], 2)

    def test_multiple_images_one_slide(self):
        slides = [["assets/a.png", "assets/b.png"]]
        _, m = self.inventory_setup(slides, sizes={"assets/a.png": (100, 50),
                                                   "assets/b.png": (80, 60)})
        self.deck_from_slides(self.d/"deck.pptx", slides)
        rep = ib.bind(self.d/"deck.pptx", self.d, m)
        self.assertEqual(_binding(rep, "assets/a.png")["ordinal"], 1)
        self.assertEqual(_binding(rep, "assets/b.png")["ordinal"], 2)

    def test_reencoded_and_resampled_bind(self):
        slides = [["assets/a.png"]]
        _, m = self.inventory_setup(slides, sizes={"assets/a.png": (100, 50)})
        self.deck_from_slides(self.d/"deck.pptx", slides,
                              geometries={(0, 0): (100000, 100000, 600000, 300000)})
        rep = ib.bind(self.d/"deck.pptx", self.d, m)
        self.assertEqual(_binding(rep, "assets/a.png")["binding"],
                         "dom-order+zorder+quantized-ar")
        bounds = _binding(rep, "assets/a.png")["ar_bounds"]
        self.assertTrue(bounds[0] <= 2.0 <= bounds[1])

    def test_repeated_identical_bytes_fail_closed(self):
        slides = [["assets/a.png", "assets/a.png"]]
        _, m = self.inventory_setup(slides)
        self.deck_from_slides(self.d/"deck.pptx", slides)
        with self.assertRaisesRegex(ValueError, "Repeated identical asset"):
            ib.bind(self.d/"deck.pptx", self.d, m)

    def test_same_aspect_competing_candidates_fail_closed(self):
        slides = [["assets/a.png", "assets/b.png"]]
        _, m = self.inventory_setup(slides,
              sizes={"assets/a.png": (100, 50), "assets/b.png": (100, 50)})
        self.deck_from_slides(self.d/"deck.pptx", slides)
        with self.assertRaisesRegex(ValueError, "Ambiguous equal-aspect"):
            ib.bind(self.d/"deck.pptx", self.d, m)

    def test_reversed_order_same_aspect_fails(self):
        slides = [["assets/a.png", "assets/b.png"]]
        _, m = self.inventory_setup(slides,
              sizes={"assets/a.png": (100, 50), "assets/b.png": (100, 50)})
        # reversed PPTX geometry but identical AR: fails as same-aspect ambiguity
        self.deck_from_slides(self.d/"rev.pptx", slides,
              geometries={(0, 0): (900000, 100000, 400000, 200000),
                          (0, 1): (100000, 100000, 400000, 200000)})
        with self.assertRaises(ValueError):
            ib.bind(self.d/"rev.pptx", self.d, m)

    def test_missing_and_extra_picture_fail_closed(self):
        slides = [["assets/a.png"]]
        _, m = self.inventory_setup(slides)
        p = Presentation(); p.slides.add_slide(p.slide_layouts[6])
        p.save(str(self.d/"empty.pptx"))
        with self.assertRaisesRegex(ValueError, "count mismatch"):
            ib.bind(self.d/"empty.pptx", self.d, m)
        Image.new("RGB", (80, 60)).save(self.d/"assets/b.png")
        self.deck_from_slides(self.d/"two.pptx", [["assets/a.png", "assets/b.png"]])
        with self.assertRaisesRegex(ValueError, "count mismatch"):
            ib.bind(self.d/"two.pptx", self.d, m)

    def test_wrong_aspect_fails(self):
        slides = [["assets/a.png"]]
        _, m = self.inventory_setup(slides, sizes={"assets/a.png": (100, 50)})
        self.deck_from_slides(self.d/"wrong.pptx", slides,
                              geometries={(0, 0): (100000, 100000, 300000, 300000)})
        with self.assertRaisesRegex(ValueError, "Aspect-ratio mismatch"):
            ib.bind(self.d/"wrong.pptx", self.d, m)

    def test_modified_source_bytes_fail(self):
        slides = [["assets/a.png"]]
        _, m = self.inventory_setup(slides)
        digest = ib.sha256_bytes((self.d/"assets/a.png").read_bytes())
        # Manifest records a different approved hash -> source considered changed.
        m["figures"] = [{"asset": "assets/a.png", "asset_sha256": "00"*32}]
        with self.assertRaisesRegex(ValueError, "Approved image changed"):
            ib.build_inventory(self.d, m)

    def test_remote_source_rejected(self):
        self.inventory_setup([["https://evil.example/x.png"]], local=False)
        with self.assertRaisesRegex(ValueError, "External"):
            ib.build_inventory(self.d, {"entries": "deck.html"})

    def test_unsupported_type_rejected(self):
        (self.d/"deck.html").write_text(
            '<section class="slide" data-slide-id="s1"><img src="assets/a.gif"></section>',
            encoding="utf-8")
        Image.new("RGB", (10, 10)).save(self.d/"assets/a.gif")
        with self.assertRaisesRegex(ValueError, "Unsupported image type"):
            ib.build_inventory(self.d, {"entry": "deck.html"})

    def test_bind_one_requires_unique_asset(self):
        slides = [["assets/a.png", "assets/b.png"]]
        _, m = self.inventory_setup(slides, sizes={"assets/a.png": (100, 50),
                                                   "assets/b.png": (80, 60)})
        self.deck_from_slides(self.d/"deck.pptx", slides)
        b = ib.bind_one(self.d/"deck.pptx", self.d, m, "assets/b.png")
        self.assertEqual(b["asset"], "assets/b.png")
        with self.assertRaises(ValueError):
            ib.bind_one(self.d/"deck.pptx", self.d, m, "assets/missing.png")

    def test_replaced_assets_are_excluded(self):
        slides = [["assets/a.png", "assets/b.png"]]
        _, m = self.inventory_setup(slides, sizes={"assets/a.png": (100, 50),
                                                   "assets/b.png": (80, 60)})
        # After a is converted to a native object, only b remains a picture.
        self.deck_from_slides(self.d/"deck.pptx", [["assets/b.png"]])
        rep = ib.bind(self.d/"deck.pptx", self.d, m, replaced=["assets/a.png"])
        self.assertEqual(set(rep["by_asset"]), {"assets/b.png"})
        self.assertEqual(_binding(rep, "assets/b.png")["ordinal"], 2)


if __name__ == "__main__":
    unittest.main()
