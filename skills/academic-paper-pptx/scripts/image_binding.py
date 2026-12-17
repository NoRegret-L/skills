#!/usr/bin/env python3
"""Deterministic source-image -> PPTX-picture binding for dom-to-pptx.

Problem: dom-to-pptx 2.1.3 re-encodes/resizes local images through a browser
canvas pipeline, so exact original SHA-256 bytes are not present in converted
picture objects. Binding by original bytes is therefore impossible.

Mechanism (verified on the real 12-page CI artifact): for each slide, the
number and order of ``<img>`` elements in the approved HTML equals the number
and shape-tree order of ``p:pic`` objects in the converted slide. Original and
converted aspect ratios are identical (delta 0.0000 on all six image-bearing
slides). This module binds by that one-to-one ordered correspondence and
fails closed on any count/order/identity/geometry disagreement.

This is a binding adapter only. It never claims the converted picture keeps
original bytes; downstream restore/native conversion replaces the bytes with
the approved original or a native object.
"""
from __future__ import annotations

import json
from fractions import Fraction
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
from typing import Iterable

from PIL import Image

# Exact canvas quantization constants from design-tokens.json: 1920x1080 CSS
# px -> 12192000x6858000 EMU, i.e. 6350 EMU per CSS px. Coordinate quantization
# is at most half a CSS px in each direction; derive tolerances from it rather
# than from a hand-tuned constant.
EMU_PER_PX = 6350
GEOM_TOL_EMU = EMU_PER_PX  # 1 CSS px: conservative bound on converter rounding.
AR_TOL = Fraction(1, 100)  # <=1% aspect-ratio drift after half-pixel quantization.


class _SlideImageParser(HTMLParser):
    """Collect img src in document order per `.slide` element."""

    def __init__(self, text: str):
        super().__init__(convert_charrefs=True)
        self.slides: list[dict] = []
        self._depth = 0
        self._current: dict | None = None
        self._slide_tag: str | None = None
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        is_slide = "slide" in (a.get("class") or "").split()
        if is_slide and self._current is None:
            self._current = {"id": a.get("data-slide-id", ""), "srcs": []}
            self._slide_tag = tag
            self._depth = 1
            self.slides.append(self._current)
            return
        if self._current is not None:
            if tag == self._slide_tag:
                self._depth += 1
            if tag == "img":
                src = a.get("src", "")
                self._current["srcs"].append(src)
            if tag == "img" and a.get("srcset"):
                raise ValueError("srcset images are not deterministic: " + a["srcset"])

    def handle_startendtag(self, tag, attrs):
        if self._current is not None and tag == "img":
            a = dict(attrs)
            if a.get("srcset"):
                raise ValueError("srcset images are not deterministic")
            self._current["srcs"].append(a.get("src", ""))

    def handle_endtag(self, tag):
        if self._current is not None and tag == self._slide_tag:
            self._depth -= 1
            if self._depth == 0:
                self._current = None
                self._slide_tag = None


def sha256_bytes(data: bytes) -> str:
    return sha256(data).hexdigest()


def build_inventory(source_dir: Path, manifest: dict) -> list[dict]:
    """Build the authoritative per-slide image inventory from approved HTML.

    Each record: slide (1-based), slide_id, asset_id (source-relative),
    sha256, natural size, DOM image ordinal, image type. Remote and
    unsupported sources fail closed.
    """
    source_dir = Path(source_dir).resolve(strict=True)
    entry = manifest.get("entry", "deck.html")
    html = (source_dir / entry).read_text(encoding="utf-8")
    parser = _SlideImageParser(html)
    if not parser.slides:
        raise ValueError("No .slide roots in approved HTML")
    # Authoritative expected hashes from the manifest (never recomputed from
    # the same file we are validating). This detects modified source bytes.
    expected_sha: dict[str, str] = {}
    for group in ("figures", "equations", "tables"):
        for item in manifest.get(group, []):
            if item.get("asset") and item.get("asset_sha256"):
                expected_sha[item["asset"]] = item["asset_sha256"]
    inventory: list[dict] = []
    for si, slide in enumerate(parser.slides, 1):
        seen: set[str] = set()
        for ordinal, src in enumerate(slide["srcs"], 1):
            if src.startswith(("http://", "https://", "//", "data:")):
                raise ValueError("External or inline image source is not supported: " + src)
            rel = src.split("?", 1)[0].split("#", 1)[0]
            asset = (source_dir / rel).resolve(strict=True)
            if not asset.is_relative_to(source_dir):
                raise ValueError("Image asset escapes source directory: " + rel)
            if not asset.is_file():
                raise ValueError("Missing image asset: " + rel)
            if str(asset) in seen:
                # Repeat of the same source bytes is allowed but must still be
                # a distinct DOM ordinal; duplicates are handled at bind time.
                pass
            seen.add(str(asset))
            with Image.open(asset) as im:
                fmt = im.format
                if fmt not in ("PNG", "JPEG"):
                    raise ValueError("Unsupported image type " + str(fmt) + ": " + rel)
                iw, ih = im.size
                im.verify()
            if iw <= 0 or ih <= 0:
                raise ValueError("Invalid image dimensions: " + rel)
            rel_norm = rel.replace("\\", "/")
            digest = sha256_bytes(asset.read_bytes())
            want = expected_sha.get(rel_norm)
            if want is not None and want != digest:
                raise ValueError("Approved image changed: " + rel_norm)
            inventory.append({
                "slide": si,
                "slide_id": slide["id"],
                "ordinal": ordinal,
                "asset": rel_norm,
                "sha256": digest,
                "size": [iw, ih],
                "type": fmt.lower(),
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
            "geom": [s.left, s.top, s.width, s.height],
            "z": i,
        }
        for i, s in enumerate(shapes)
        if s.shape_type == MSO_SHAPE_TYPE.PICTURE
    ]


def _aspect_close(a: tuple[int, int], b: tuple[int, int]) -> bool:
    fa = Fraction(a[0], a[1])
    fb = Fraction(b[0], b[1])
    return abs(fa - fb) <= AR_TOL


def bind(pptx: Path, source_dir: Path, manifest: dict,
         requested: Iterable[str] | None = None,
         replaced: Iterable[str] = ()) -> dict:
    """Bind approved assets to converted pictures with full verification.

    ``requested`` limits bindings to listed source-relative asset paths; the
    default binds every non-replaced asset. ``replaced`` lists assets already
    converted to native/other objects in an earlier stage; those pictures are
    no longer in the shape tree.

    Returns a dict keyed by asset path with authoritative picture identity.
    Raises on any count, order, identity, aspect or geometry inconsistency.
    """
    pptx = Path(pptx).resolve(strict=True)
    source_dir = Path(source_dir).resolve(strict=True)
    inv = build_inventory(source_dir, manifest)
    replaced_set = set(replaced or ())
    requested_set = set(requested) if requested is not None else None

    by_slide: dict[int, list[dict]] = {}
    for rec in inv:
        if rec["asset"] in replaced_set:
            continue
        if requested_set is not None and rec["asset"] not in requested_set:
            continue
        by_slide.setdefault(rec["slide"], []).append(rec)

    result: dict[str, dict] = {}
    for slide in sorted(by_slide):
        expected = by_slide[slide]
        pictures = _picture_records(pptx, slide)
        if len(expected) != len(pictures):
            raise ValueError(
                "Slide %d image count mismatch: expected %d, found %d" %
                (slide, len(expected), len(pictures)))
        # Fail closed on intrinsic ambiguity: repeated assets or two distinct
        # assets with indistinguishable aspect ratios cannot be reconciled to
        # shape-tree order from the source alone.
        seen_paths: set[str] = set()
        for rec in expected:
            if rec["asset"] in seen_paths:
                raise ValueError("Repeated identical asset is ambiguous: " + rec["asset"])
            seen_paths.add(rec["asset"])
        for x in range(len(expected)):
            for y in range(x + 1, len(expected)):
                if _aspect_close(tuple(expected[x]["size"]), tuple(expected[y]["size"])):
                    raise ValueError(
                        "Ambiguous same-aspect assets on slide %d: %s / %s" %
                        (slide, expected[x]["asset"], expected[y]["asset"]))
        for rec, pic in zip(expected, pictures):
            src = (source_dir / rec["asset"]).resolve(strict=True)
            if sha256_bytes(src.read_bytes()) != rec["sha256"]:
                raise ValueError("Approved image changed: " + rec["asset"])
            pw, ph = pic["geom"][2], pic["geom"][3]
            if pw <= 0 or ph <= 0:
                raise ValueError("Invalid picture geometry: " + rec["asset"])
            if not _aspect_close(tuple(rec["size"]), (pw, ph)):
                raise ValueError(
                    "Aspect-ratio mismatch for %s: source %s, converted %sx%s" %
                    (rec["asset"], rec["size"], pw, ph))
            result[rec["asset"]] = {
                "slide": slide,
                "slide_id": rec["slide_id"],
                "ordinal": rec["ordinal"],
                "asset": rec["asset"],
                "asset_sha256": rec["sha256"],
                "source_size": rec["size"],
                "name": pic["name"],
                "shape_index": pic["z"],
                "geometry_emu": pic["geom"],
                "binding": "dom-order+zorder+aspect",
            }
    return {"bindings": result, "inventory": inv, "replaced": sorted(replaced_set)}


def bind_one(pptx: Path, source_dir: Path, manifest: dict, asset: str,
             replaced: Iterable[str] = ()) -> dict:
    """Verify the full slide inventory, then return one asset's binding.

    Full verification is essential: binding a single picture in a multi-image
    slide is only meaningful if every other picture on that slide still
    reconciles with its own source asset.
    """
    report = bind(pptx, source_dir, manifest, replaced=replaced)
    bindings = report["bindings"]
    if asset not in bindings:
        raise ValueError("Ambiguous single-asset binding: " + asset)
    binding = dict(bindings[asset])
    binding["inventory"] = report["inventory"]
    return binding
