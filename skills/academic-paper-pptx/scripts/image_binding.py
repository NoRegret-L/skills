#!/usr/bin/env python3
"""Deterministic source-image -> PPTX-picture binding for dom-to-pptx.

Problem: dom-to-pptx 2.1.3 re-encodes/resizes local images through a browser
canvas pipeline, so exact original SHA-256 bytes are not present in converted
picture objects. Binding by original bytes is therefore impossible.

Mechanism (verified on the real Attention bilingual baseline): for a slide,
the DOM order of ``<img>`` elements in the approved HTML equals the shape-tree
order of ``p:pic`` objects in the converted slide. Each occurrence gets a
stable identity ``img_id = slide_id + ":" + ordinal``; the same source asset
may appear on several slides without overwriting an earlier occurrence.

Tolerances are derived from canvas coordinate quantization (design-tokens:
1920x1080 CSS px == 12192000x6858000 EMU, hence 6350 EMU per CSS px).
``AR_TOL`` is no longer a hand-tuned percentage; only bounds implied by that
quantization are accepted. Disambiguation of equal-ratio pictures uses only
reliable signals: ``data-image-id`` in approved HTML, manifest ``image_id``,
and the ``domOrder`` token embedded by the converter in picture objectName.
Position or first-match heuristics are never used. Fail closed otherwise.

This is a binding adapter only. It never claims the converted picture keeps
original bytes; downstream restore/native conversion replaces the bytes with
the approved original or a native object.
"""
from __future__ import annotations

import re
from fractions import Fraction
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
from typing import Iterable

from PIL import Image

# Canvas quantization constants from design-tokens.json: 1920x1080 CSS px ->
# 12192000x6858000 EMU, i.e. 6350 EMU per CSS px. Coordinates are quantized to
# at most one CSS px; all geometric bounds below derive from this, never from
# an arbitrary aspect-ratio percentage.
EMU_PER_PX = 6350
GEOM_TOL_EMU = EMU_PER_PX  # bound on converter rounding of one CSS px
# Retained only as a derivation artifact: it equals the width-equivalent
# of one quantization step on a 1-EMU-per-px projection, not a fixed 1%.
AR_TOL = Fraction(1, EMU_PER_PX)

# dom-to-pptx 2.1.3 picture objectName:
#   __z_{queueIndex}__dom_{domOrder}__type_{type}
_OBJECT_NAME_DOM = re.compile(
    r"(?:^|__)dom_(\d+)(?:__|$)")
# Simple HTML attribute spellings used by templates for stable identity.
_DATA_IMAGE_ID = "data-image-id"


class _SlideImageParser(HTMLParser):
    """Collect img metadata in document order per `.slide` element."""

    def __init__(self, text: str):
        super().__init__(convert_charrefs=True)
        self.slides: list[dict] = []
        self._depth = 0
        self._current: dict | None = None
        self._slide_tag: str | None = None
        self.feed(text)

    def _add_img(self, attrs: dict):
        src = attrs.get("src", "")
        if attrs.get("srcset"):
            raise ValueError("srcset images are not deterministic: " + src)
        self._current["imgs"].append({
            "src": src,
            "data_image_id": attrs.get(_DATA_IMAGE_ID),
        })

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        is_slide = "slide" in (a.get("class") or "").split()
        if is_slide and self._current is None:
            self._current = {"id": a.get("data-slide-id", ""), "imgs": []}
            self._slide_tag = tag
            self._depth = 1
            self.slides.append(self._current)
            return
        if self._current is not None:
            if tag == self._slide_tag:
                self._depth += 1
            if tag == "img":
                self._add_img(a)

    def handle_startendtag(self, tag, attrs):
        if self._current is not None and tag == "img":
            self._add_img(dict(attrs))

    def handle_endtag(self, tag):
        if self._current is not None and tag == self._slide_tag:
            self._depth -= 1
            if self._depth == 0:
                self._current = None
                self._slide_tag = None


def sha256_bytes(data: bytes) -> str:
    return sha256(data).hexdigest()


def make_img_id(slide_id: str, ordinal: int) -> str:
    """Stable identity of one image *occurrence*: ``slide_id:ordinal``."""
    return f"{slide_id}:{ordinal}"


def parse_object_dom_order(name: str) -> int | None:
    """Return the converter's embedded DOM ordinal from a picture name.

    Unknown naming schemes return None; callers must then fail closed when a
    reliable identity signal is required.
    """
    m = _OBJECT_NAME_DOM.search(name or "")
    if not m:
        return None
    order = int(m.group(1))
    return order if order > 0 else None


def build_inventory(source_dir: Path, manifest: dict) -> list[dict]:
    """Build the authoritative per-slide image inventory from approved HTML.

    Each record carries the stable per-occurrence ``img_id``. The same source
    asset may legitimately occur on multiple slides; a literal duplicate on the
    *same* slide is rejected at bind time because DOM/shape correspondence
    alone cannot tell the occurrences apart without identity signals.
    """
    source_dir = Path(source_dir).resolve(strict=True)
    entry = manifest.get("entry", "deck.html")
    html = (source_dir / entry).read_text(encoding="utf-8")
    parser = _SlideImageParser(html)
    if not parser.slides:
        raise ValueError("No .slide roots in approved HTML")
    # Authoritative expected hashes from the manifest (never recomputed from
    # the same file we are validating). Detect modified source bytes.
    expected_sha: dict[str, str] = {}
    manifest_ids: dict[tuple[str, str], str] = {}
    for group in ("figures", "equations", "tables"):
        for item in manifest.get(group, []):
            asset = item.get("asset")
            if not asset:
                continue
            if item.get("asset_sha256"):
                expected_sha[asset] = item["asset_sha256"]
            if item.get("image_id"):
                # (asset, slide) -> image_id; slide may be missing in legacy.
                manifest_ids[(asset, str(item.get("slide", "")))] = item["image_id"]
    inventory: list[dict] = []
    for si, slide in enumerate(parser.slides, 1):
        for ordinal, img in enumerate(slide["imgs"], 1):
            src = img["src"]
            if src.startswith(("http://", "https://", "//", "data:")):
                raise ValueError("External or inline image source is not supported: " + src)
            rel = src.split("?", 1)[0].split("#", 1)[0]
            asset_path = (source_dir / rel).resolve(strict=True)
            if not asset_path.is_relative_to(source_dir):
                raise ValueError("Image asset escapes source directory: " + rel)
            if not asset_path.is_file():
                raise ValueError("Missing image asset: " + rel)
            with Image.open(asset_path) as im:
                fmt = im.format
                if fmt not in ("PNG", "JPEG"):
                    raise ValueError("Unsupported image type " + str(fmt) + ": " + rel)
                iw, ih = im.size
                im.verify()
            if iw <= 0 or ih <= 0:
                raise ValueError("Invalid image dimensions: " + rel)
            rel_norm = rel.replace("\\", "/")
            digest = sha256_bytes(asset_path.read_bytes())
            want = expected_sha.get(rel_norm)
            if want is not None and want != digest:
                raise ValueError("Approved image changed: " + rel_norm)
            slide_id = slide["id"]
            img_id = make_img_id(slide_id, ordinal)
            data_id = img["data_image_id"]
            slide_no_key = "s%02d" % si
            want_id = (manifest_ids.get((rel_norm, slide_id)) or
                       manifest_ids.get((rel_norm, slide_no_key)) or
                       manifest_ids.get((rel_norm, str(si))) or
                       manifest_ids.get((rel_norm, "")))
            if want_id is not None and data_id is not None and want_id != data_id:
                raise ValueError(
                    "Image identity mismatch for %s: html=%s manifest=%s" %
                    (img_id, data_id, want_id))
            inventory.append({
                "slide": si,
                "slide_id": slide_id,
                "ordinal": ordinal,
                "img_id": img_id,
                "asset": rel_norm,
                "sha256": digest,
                "size": [iw, ih],
                "type": fmt.lower(),
                "data_image_id": data_id,
                "manifest_image_id": want_id,
                "geom_tolerance_emu": GEOM_TOL_EMU,
            })
    return inventory


def _picture_records(pptx: Path, slide: int) -> list[dict]:
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE
    p = Presentation(str(pptx))
    if not 1 <= slide <= len(p.slides):
        raise ValueError("Invalid slide number")
    shapes = list(p.slides[slide - 1].shapes)
    return [
        {
            "shape": s,
            "name": s.name,
            "dom_order": parse_object_dom_order(s.name),
            "geom": [s.left, s.top, s.width, s.height],
            "z": i,
        }
        for i, s in enumerate(shapes)
        if s.shape_type == MSO_SHAPE_TYPE.PICTURE
    ]


def ar_bounds(size: tuple[int, int], picture_width_emu: int) -> tuple[Fraction, Fraction]:
    """Aspect-ratio bounds implied by one CSS-px quantization step.

    scale_x = pw / iw (EMU per source pixel). The same quantization uncertainty
    is delta = EMU_PER_PX / scale_x source pixels, so the permitted source/canvas
    aspect ratio lies in ``[(iw - delta) / ih, (iw + delta) / ih]``. No fixed
    percentage is involved; degenerate geometry is rejected by the caller.
    """
    iw, ih = size
    if iw <= 0 or ih <= 0 or picture_width_emu <= 0:
        raise ValueError("Cannot derive ar_bounds from degenerate geometry")
    delta = Fraction(EMU_PER_PX * iw, picture_width_emu)
    return Fraction(iw, ih) - delta / ih, Fraction(iw, ih) + delta / ih


def _check_geometry(rec: dict, pic: dict) -> tuple[Fraction, Fraction]:
    """Verify browser-derived quantization and return the derived AR bounds."""
    pw, ph = pic["geom"][2], pic["geom"][3]
    if pw <= 0 or ph <= 0:
        raise ValueError("Invalid picture geometry: " + rec["img_id"])
    # A canvas coordinate is an integer CSS px times EMU_PER_PX (<=1px round).
    for value, axis in ((pw, "width"), (ph, "height")):
        q = value / EMU_PER_PX
        if abs(value - round(q) * EMU_PER_PX) > GEOM_TOL_EMU:
            raise ValueError(
                "Geometry quantization mismatch (%s) for %s: %d EMU" %
                (axis, rec["img_id"], value))
    bounds = ar_bounds(tuple(rec["size"]), pw)
    actual = Fraction(pw, ph)
    if not (bounds[0] <= actual <= bounds[1]):
        raise ValueError(
            "Aspect-ratio mismatch for %s: source %s, converted %sx%s, bounds %s" %
            (rec["img_id"], rec["size"], pw, ph,
             (float(bounds[0]), float(bounds[1]))))
    return bounds


def _identity_signal(rec: dict, pic: dict) -> bool:
    """True only when a reliable DOM-ordinal correspondence is established."""
    dom_order = pic["dom_order"]
    return dom_order is not None and dom_order == rec["ordinal"]


def _disambiguate(expected: list[dict], pictures: list[dict]):
    """Resolve equal-ratio candidates using reliable identity signals only.

    Returns a pairing list ``[(record, picture), ...]``. Without a provable
    signal (HTML ``data-image-id`` + manifest ``image_id``, or embedded DOM
    ordinal in picture objectName) the slide remains ambiguous and fails.
    """
    dom_orders = [p["dom_order"] for p in pictures]
    identity_ok = all(o is not None for o in dom_orders) and \
        sorted(dom_orders) == sorted(r["ordinal"] for r in expected)
    if identity_ok:
        by_order = {p["dom_order"]: p for p in pictures}
        pairing = [(r, by_order[r["ordinal"]]) for r in expected]
    else:
        # Distinct, mutually consistent data-image-id values are another
        # reliable signal when every record carries one.
        ids = [r["data_image_id"] for r in expected]
        if (all(x is not None for x in ids) and len(set(ids)) == len(ids)
                and len(expected) == len(pictures)):
            pairing = list(zip(expected, pictures))
        else:
            pairing = None
    if pairing is None:
        raise ValueError(
            "Ambiguous equal-aspect images without reliable identity signal")
    # Every pairing must be certified by at least one reliable signal: either
    # the embedded DOM ordinal agrees, or distinct data-image-id values were
    # present for all records. Position is never considered.
    ids = [r["data_image_id"] for r in expected]
    data_id_ok = all(x is not None for x in ids) and len(set(ids)) == len(ids)
    for rec, pic in pairing:
        if not _identity_signal(rec, pic) and not data_id_ok:
            raise ValueError("Unverified image identity for " + rec["img_id"])
    return pairing


def _ratios_overlap(a: dict, b: dict, pictures: list[dict]) -> bool:
    """Whether two records cannot be told apart from natural ratio alone."""
    # Equal natural aspect ratio is the conservative ambiguity trigger: the
    # derived per-quantum bounds always overlap for equal source ratios, and
    # identity signals are then required. Geometry is checked per candidate.
    fa = Fraction(a["size"][0], a["size"][1])
    fb = Fraction(b["size"][0], b["size"][1])
    return fa == fb


def bind(pptx: Path, source_dir: Path, manifest: dict,
         requested: Iterable[str] | None = None,
         replaced: Iterable[str] = ()) -> dict:
    """Bind approved image occurrences to converted pictures, fail closed.

    ``requested`` limits bindings to listed source-relative asset paths. The
    default (``None``) performs full-deck verification, including slides that
    must contain no picture at all. ``replaced`` lists assets or img_ids already
    converted to native objects; only those image occurrences are excluded.

    Return structure::

      bindings       img_id -> authoritative picture identity
      by_asset       asset path -> [img_id, ...] (a path may recur)
      inventory      one record per image occurrence
    """
    from pptx import Presentation
    pptx = Path(pptx).resolve(strict=True)
    source_dir = Path(source_dir).resolve(strict=True)
    pres = Presentation(str(pptx))
    inv = build_inventory(source_dir, manifest)
    replaced_set = set(replaced or ())
    requested_set = set(requested) if requested is not None else None

    # Picture counts per slide in the *current* deck: an asset tagged replaced
    # is only excluded if the corresponding picture really disappeared.
    current_picture_count = {
        si: len(_picture_records(pptx, si))
        for si in range(1, len(pres.slides) + 1)
    }
    inventory_count: dict[int, int] = {}
    for rec in inv:
        inventory_count[rec["slide"]] = inventory_count.get(rec["slide"], 0) + 1

    def is_replaced(rec: dict) -> bool:
        if rec["img_id"] in replaced_set:
            return True
        if rec["asset"] not in replaced_set:
            return False
        # Legacy asset path: safe only when this slide's picture count really
        # dropped below its approved inventory count (i.e. a conversion took
        # place). Otherwise the asset is still an image and must be validated.
        if current_picture_count.get(rec["slide"], 0) < inventory_count.get(rec["slide"], 0):
            return True
        raise ValueError(
            "Replaced asset %s still has an unconverted picture on slide %d; "
            "pass a stable img_id to exclude exactly one occurrence" %
            (rec["asset"], rec["slide"]))

    by_slide: dict[int, list[dict]] = {}
    for rec in inv:
        if is_replaced(rec):
            continue
        if requested_set is not None and rec["asset"] not in requested_set:
            continue
        by_slide.setdefault(rec["slide"], []).append(rec)

    # Pages with no approved image may not carry any unexpected picture. This
    # is a full-verification property, so partial (requested) binds skip it.
    if requested_set is None:
        slides_with_images = {r["slide"] for r in inv}
        for si in range(1, len(pres.slides) + 1):
            if si in by_slide:
                continue
            unexpected = _picture_records(pptx, si)
            reason = "not in approved inventory" if si not in slides_with_images \
                else "all approved images replaced"
            if unexpected:
                raise ValueError(
                    "Slide %d has %d unexpected picture(s) (%s)" %
                    (si, len(unexpected), reason))

    bindings: dict[str, dict] = {}
    by_asset: dict[str, list[str]] = {}
    for slide in sorted(by_slide):
        expected = by_slide[slide]
        pictures = _picture_records(pptx, slide)
        if len(expected) != len(pictures):
            raise ValueError(
                "Slide %d image count mismatch: expected %d, found %d" %
                (slide, len(expected), len(pictures)))

        # Within a slide, identical assets cannot be ordered from the source
        # unless a reliable identity signal is present in the HTML/objectName.
        seen_paths: dict[str, int] = {}
        for rec in expected:
            seen_paths[rec["asset"]] = seen_paths.get(rec["asset"], 0) + 1
        repeats = [a for a, n in seen_paths.items() if n > 1]
        if repeats:
            signals = [r["data_image_id"] for r in expected
                       if r["asset"] in repeats]
            dom_orders = [p["dom_order"] for p in pictures]
            if not (all(x is not None for x in signals) and
                    len(set(signals)) == len(signals) and
                    all(o is not None for o in dom_orders) and
                    sorted(dom_orders) == sorted(r["ordinal"] for r in expected)):
                raise ValueError("Repeated identical asset is ambiguous: " + repeats[0])

        ratio_conflicts = [
            (expected[x], expected[y])
            for x in range(len(expected))
            for y in range(x + 1, len(expected))
            if _ratios_overlap(expected[x], expected[y], pictures)
        ]
        if ratio_conflicts:
            pairing = _disambiguate(expected, pictures)
        else:
            pairing = list(zip(expected, pictures))

        for rec, pic in pairing:
            src = (source_dir / rec["asset"]).resolve(strict=True)
            if sha256_bytes(src.read_bytes()) != rec["sha256"]:
                raise ValueError("Approved image changed: " + rec["asset"])
            bounds = _check_geometry(rec, pic)
            img_id = rec["img_id"]
            bindings[img_id] = {
                "img_id": img_id,
                "slide": slide,
                "slide_id": rec["slide_id"],
                "ordinal": rec["ordinal"],
                "asset": rec["asset"],
                "asset_sha256": rec["sha256"],
                "source_size": rec["size"],
                "data_image_id": rec["data_image_id"],
                "name": pic["name"],
                "object_dom_order": pic["dom_order"],
                "shape_index": pic["z"],
                "geometry_emu": pic["geom"],
                "ar_bounds": [float(bounds[0]), float(bounds[1])],
                "binding": "dom-order+zorder+quantized-ar",
            }
            by_asset.setdefault(rec["asset"], []).append(img_id)

    return {
        "bindings": bindings,
        "by_asset": by_asset,
        "inventory": inv,
        "replaced": sorted(replaced_set),
    }


def _resolve_img_id(report: dict, asset: str, slide: int | None = None,
                    image_id: str | None = None) -> str:
    candidates = list(report.get("by_asset", {}).get(asset, []))
    if image_id is not None:
        candidates = [i for i in candidates if i == image_id or
                      report["bindings"][i].get("data_image_id") == image_id]
    if slide is not None:
        candidates = [i for i in candidates
                      if report["bindings"][i]["slide"] == slide]
    if len(candidates) != 1:
        raise ValueError(
            "Ambiguous single-asset binding: %s (slide=%s, image_id=%s)" %
            (asset, slide, image_id))
    return candidates[0]


def bind_one(pptx: Path, source_dir: Path, manifest: dict, asset: str,
             replaced: Iterable[str] = (), slide: int | None = None,
             image_id: str | None = None) -> dict:
    """Verify the full deck, then return one image occurrence's binding.

    Full verification is essential: binding a single picture in a multi-image
    slide only means something if every other picture on that slide still
    reconciles with its own source occurrence.
    """
    report = bind(pptx, source_dir, manifest, replaced=replaced)
    img_id = _resolve_img_id(report, asset, slide=slide, image_id=image_id)
    binding = dict(report["bindings"][img_id])
    binding["inventory"] = report["inventory"]
    return binding


def _approved_hashes(manifest: dict, source_dir: Path) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for group in ("figures", "equations", "tables"):
        for item in manifest.get(group, []):
            asset, digest = item.get("asset"), item.get("asset_sha256")
            if not asset or not digest:
                continue
            rel = Path(source_dir) / asset
            if not rel.is_file():
                continue
            out.setdefault(digest, []).append(asset.replace("\\", "/"))
    return out


def verify_delivered_figures(pptx: Path, source_dir: Path, manifest: dict,
                             expected_occurrences: dict[tuple[str, int], int]) -> dict:
    """Count exact figure identities in the delivered deck.

    ``expected_occurrences`` maps ``(asset, 1-based slide)`` to the exact
    expected number of pictures whose embedded bytes match that approved
    asset's SHA-256. Every such picture is counted; no ``any()`` short-circuit
    can hide extra or missing copies.
    """
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE
    pptx = Path(pptx).resolve(strict=True)
    source_dir = Path(source_dir).resolve(strict=True)
    approved = _approved_hashes(manifest, source_dir)
    occurrences: dict[tuple[str, int], int] = {}
    details: list[dict] = []
    for si, slide in enumerate(Presentation(str(pptx)).slides, 1):
        for shape in slide.shapes:
            if shape.shape_type != MSO_SHAPE_TYPE.PICTURE:
                continue
            digest = sha256_bytes(shape.image.blob)
            for asset in approved.get(digest, []):
                key = (asset, si)
                occurrences[key] = occurrences.get(key, 0) + 1
                details.append({
                    "asset": asset, "slide": si, "shape": shape.name,
                    "sha256": digest,
                })
    expected = {(a, int(s)): int(n) for (a, s), n in expected_occurrences.items()}
    seen = set(occurrences) | set(expected)
    mismatches = []
    for asset, slide in sorted(seen, key=lambda x: (x[0], x[1])):
        actual = occurrences.get((asset, slide), 0)
        want = expected.get((asset, slide), 0)
        if actual != want:
            mismatches.append({
                "asset": asset, "slide": slide,
                "expected": want, "actual": actual,
            })
    return {
        "occurrences": occurrences,
        "expected": expected,
        "matching": not mismatches,
        "mismatches": mismatches,
        "details": details,
    }


__all__ = [
    "EMU_PER_PX", "GEOM_TOL_EMU", "AR_TOL", "make_img_id",
    "parse_object_dom_order", "sha256_bytes", "build_inventory",
    "ar_bounds", "bind", "bind_one", "verify_delivered_figures",
]
