#!/usr/bin/env python3
"""Bind approved image assets to converted PPTX picture objects.

V4.1 (dom-to-pptx 2.1.3): converted pictures never retain the original bytes,
so byte matching is impossible. Binding uses the verified one-to-one DOM-order
/ shape-tree-order correspondence with aspect-ratio and hash verification
(see image_binding.py). Every replacement stage re-binds the current candidate
and excludes assets already converted in earlier stages.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from urllib.parse import unquote, urlparse
from urllib.request import url2pathname

from pptx import Presentation

from image_binding import bind, bind_one, verify_delivered_figures
from replace_equation import info, replace
from replace_table import replace_table

# Legacy only: the Hasasasa converter measurement cache; kept for fixture
# compatibility. V4.1 never produces it.


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def locate(pptx, measurement, source_dir, slide, asset, asset_sha, geometry=None):
    """Locate one asset on one slide, returning mapping info for replace().

    With a legacy measurement cache (Hasasasa converter), bind by the exact
    screenshot SHA-256. Without one (V4.1 dom-to-pptx), bind by the approved
    HTML inventory + DOM/shape-tree order + aspect ratio via image_binding.
    Both paths fail closed on ambiguity.
    """
    pptx = Path(pptx).resolve(strict=True)
    source_dir = Path(source_dir).resolve(strict=True)
    source = (source_dir / asset).resolve(strict=True)
    if not source.is_relative_to(source_dir) or digest(source) != asset_sha:
        raise ValueError("Approved asset missing or changed: " + asset)
    measurement_path = Path(measurement) if measurement else None
    page = Presentation(str(pptx)).slides[slide - 1]
    signature = None
    binding_kind = None
    if measurement_path is not None and measurement_path.is_file():
        data = json.loads(measurement_path.read_text(encoding="utf-8"))
        if len(data["slides"]) != len(Presentation(str(pptx)).slides):
            raise ValueError("Measured and converted slide count mismatch")
        records = []
        for rec in data["slides"][slide - 1]["records"]:
            u = urlparse(rec.get("src", ""))
            if (rec.get("kind") == "img" and u.scheme == "file" and
                    (not u.netloc or u.netloc == "localhost") and
                    Path(url2pathname(unquote(u.path))).resolve() == source):
                records.append(rec)
        if len(records) != 1:
            raise ValueError("Expected a unique measured asset: " + asset)
        signature = digest(records[0]["screenshot"])
    if signature is not None:
        matches = [s for s in page.shapes
                   if hasattr(s, "image") and sha256(s.image.blob).hexdigest() == signature]
        binding_kind = "legacy-measurement-sha256"
    else:
        matches = [s for s in page.shapes
                   if hasattr(s, "image") and sha256(s.image.blob).hexdigest() == asset_sha]
        binding_kind = "direct-original-bytes"
        if len(matches) != 1 and geometry:
            # Logo special case (dom-to-pptx object-fit:contain): the converter
            # emits the slot geometry, not the source aspect ratio. Bind the
            # unique contained picture in the caller-supplied approved slot.
            gx, gy, gw, gh = geometry
            candidates = [s for s in page.shapes
                          if hasattr(s, "image") and s.left >= gx and s.top >= gy
                          and s.left + s.width <= gx + gw and s.top + s.height <= gy + gh]
            if len(candidates) == 1:
                matches = candidates
                binding_kind = "approved-slot-geometry"
        if len(matches) != 1 and (source_dir / "deck.html").is_file():
            # Re-encoded but pixel-equivalent conversion: use the deterministic
            # inventory/order/aspect binder from the approved HTML.
            b = _locate_by_manifest(pptx, source_dir, asset, slide)
            matches = [s for s in page.shapes if s.name == b["name"]]
            binding_kind = b["binding"]
    if len(matches) != 1:
        raise ValueError("Expected a unique converted picture: " + asset)
    s = matches[0]
    result = info(str(pptx), slide, s.name)
    result.update({
        "asset": asset, "asset_sha256": asset_sha,
        "screenshot_sha256": sha256(s.image.blob).hexdigest(),
        "shape_id": s.shape_id,
        "binding": binding_kind,
    })
    return result


def _locate_by_manifest(pptx, source_dir, asset, slide):
    m = {"entry": "deck.html", "slides": []}
    b = bind_one(pptx, source_dir, m, asset, slide=slide)
    if b["slide"] != slide:
        raise ValueError("Wrong slide identity for " + asset)
    return b


def _load_manifest(source_dir):
    path = Path(source_dir) / "manifest.json"
    return json.loads(path.read_text(encoding="utf-8"))


def convert_math(pptx, measurement, source_dir, manifest, workspace, measured=None):
    workspace = Path(workspace)
    workspace.mkdir(parents=True, exist_ok=False)
    current = Path(pptx)
    report = []
    equations = manifest["equations"]
    for i, e in enumerate(equations, 1):
        b = bind_one(current, source_dir, manifest, e["asset"],
                     replaced=tuple(x["asset"] for x in equations[:i - 1]),
                     slide=e.get("slide"), image_id=e.get("image_id"), measured=measured)
        if b["slide"] != e["slide"]:
            raise ValueError("Equation slide mismatch: " + e["id"])
        mapped = info(str(current), e["slide"], b["name"])
        output = workspace / f"math-{i:02}.pptx"
        result = replace(current, output, e["slide"], b["name"], mapped["xml_sha256"],
                         e["id"], e["latex"], e["source"], e["size_pt"], e["color"])
        report.append({"mapping": {k: b[k] for k in
                      ("img_id", "slide", "name", "asset", "asset_sha256", "binding")},
                       "replacement": result})
        current = output
    return current, report


def convert_tables(pptx, measurement, source_dir, manifest, workspace, measured=None):
    workspace = Path(workspace)
    workspace.mkdir(parents=True, exist_ok=False)
    current = Path(pptx)
    report = []
    tables = manifest.get("tables", [])
    already = [x["asset"] for x in manifest["equations"]]
    for i, t in enumerate(tables, 1):
        b = bind_one(current, source_dir, manifest, t["asset"],
                     replaced=already + [x["asset"] for x in tables[:i - 1]],
                     slide=t.get("slide"), image_id=t.get("image_id"), measured=measured)
        if b["slide"] != t["slide"]:
            raise ValueError("Table slide mismatch: " + t["id"])
        mapped = info(str(current), t["slide"], b["name"])
        output = workspace / f"table-{i:02}.pptx"
        result = replace_table(current, output, t["slide"], b["name"], mapped["xml_sha256"],
                               t["id"], t["cells"], t["font_pt"], t["source"],
                               design_style=t.get("design_style", False),
                               emphasis=t.get("emphasis"))
        report.append({"mapping": {k: b[k] for k in
                      ("img_id", "slide", "name", "asset", "asset_sha256", "binding")},
                       "replacement": result})
        current = output
    return current, report


def locate_figure(pptx, source_dir, manifest, asset, slide):
    """Bind and restore an approved scientific figure; native picture kept."""
    from restore_image import restore_picture
    already = [x["asset"] for x in manifest["equations"]] + \
              [x["asset"] for x in manifest.get("tables", [])]
    b = bind_one(pptx, source_dir, manifest, asset, replaced=already,
                 slide=slide, image_id=next(
                     (f.get("image_id") for f in manifest["figures"]
                      if f["asset"] == asset and f.get("image_id")), None))
    if b["slide"] != slide:
        raise ValueError("Figure slide mismatch: " + asset)
    page = Presentation(str(pptx)).slides[slide - 1]
    target = [s for s in page.shapes if s.name == b["name"]]
    if len(target) != 1:
        raise ValueError("Ambiguous figure picture: " + asset)
    sh = target[0]
    result = info(str(pptx), slide, sh.name)
    if result["geometry_emu"] != list(sh.left, sh.top, sh.width, sh.height):
        raise ValueError("Figure geometry mismatch")
    return result


def restore_figures(pptx, source_dir, manifest, figure_slides, workspace, measured=None):
    """Rebind and restore exact original bytes for scientific figures.

    Each figure is a native picture: OPC relationship restoration swaps in
    the approved source bytes without touching geometry, z-order, shape
    identity or unrelated package parts.
    """
    from restore_image import restore_picture
    workspace = Path(workspace)
    workspace.mkdir(parents=True, exist_ok=False)
    current = Path(pptx)
    report = []
    already = [x["asset"] for x in manifest["equations"]] + \
              [x["asset"] for x in manifest.get("tables", [])]
    figures = manifest["figures"]
    for i, (slide, fig) in enumerate(zip(figure_slides, figures), 1):
        asset = fig["asset"]
        b = bind_one(current, source_dir, manifest, asset, replaced=already,
                     slide=slide, image_id=fig.get("image_id"), measured=measured)
        if b["slide"] != slide:
            raise ValueError("Figure slide mismatch: " + asset)
        mapped = info(str(current), slide, b["name"])
        output = workspace / f"figure-{i:02}.pptx"
        r = restore_picture(current, output, slide, b["name"],
                            mapped["xml_sha256"], str(Path(source_dir)/asset),
                            fig["asset_sha256"], target_geometry=None)
        report.append({"asset": asset, "img_id": b["img_id"],
                       "binding": b["binding"],
                       "slide": slide, "restore": r})
        current = output
    return current, report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("pptx")
    p.add_argument("--measurement")  # ignored: kept for CLI compatibility
    p.add_argument("--source-dir", required=True)
    p.add_argument("--manifest", required=True)
    p.add_argument("--workspace", required=True)
    a = p.parse_args()
    deck, report = convert_math(a.pptx, None, a.source_dir,
                                json.loads(Path(a.manifest).read_text()), a.workspace)
    print(json.dumps({"output": str(deck), "mapping": report}, ensure_ascii=False, indent=2))
