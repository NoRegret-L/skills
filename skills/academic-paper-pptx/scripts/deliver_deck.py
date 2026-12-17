#!/usr/bin/env python3
"""Reusable production delivery pipeline for an approved academic HTML deck.

One orchestration path is shared by production and the real bilingual baselines.
Tests only prepare inputs and assert results; business logic lives here. Every
mandatory gate runs on the final delivered PPTX (never on an intermediate).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from deck_state import capture, freeze, load, outside, save_new, verify
from export_deck import export
from qa_html import check as html_layout_check, measured_image_geometry
from replace_equation import info
from image_binding import verify_delivered_figures
from map_converted_images import convert_math, convert_tables, restore_figures
from normalize_flat import normalize
from replace_table import cells
from speaker_notes import write_notes
from qa_pptx_objects import inspect as inspect_objects

# Render QA needs PyMuPDF. Import lazily when present so the fast pipeline and
# its orchestration tests stay importable in the dependency-light quality job.
try:
    from qa_rendered_text import inspect as inspect_rendered_text
except ImportError:
    inspect_rendered_text = None
try:
    from check_rendered_math import check_rendered_math
except ImportError:
    check_rendered_math = None

from pptx import Presentation

DEFAULT_DURATION_MINUTES = 15


def _jsonable(value):
    """Recursively turn tuple-keyed identity maps into stable string keys."""
    if isinstance(value, dict):
        return {("%s@%s" % k if isinstance(k, tuple) else k): _jsonable(v)
                for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    return value


def _write(path, obj):
    path.write_text(json.dumps(_jsonable(obj), ensure_ascii=False, indent=2,
                               default=str) + "\n", encoding="utf-8")


def _build_notes(manifest, duration_minutes=DEFAULT_DURATION_MINUTES):
    return {
        "presentation": {"duration_minutes": duration_minutes},
        "notes": [
            {"slide_id": s.get("slide_id", "s%02d" % i),
             "sections": [{"label": "要点", "items": s["text"][:3]}]}
            for i, s in enumerate(manifest["slides"], 1)
        ],
    }


def deliver(source, receipt, converter, output, manifest, approval, *,
            measured_geometry=None, align_fn=None, figure_slides=(),
            expected_equations=(), expected_tables=(), duration_minutes=15,
            render=True, extra_html_checks=()):
    """Run the full approved-deck -> final PPTX delivery and return a report.

    ``align_fn(deck, manifest, workspace) -> (deck_path, report)`` is optional
    style alignment (the design baseline injects its fixture-specific mapper).
    ``measured_geometry`` is the browser-measured image geometry from
    ``qa_html.measured_image_geometry`` and enables strict per-image identity.
    """
    source = Path(source).resolve(strict=True)
    receipt = Path(receipt).resolve(strict=True)
    converter = Path(converter).resolve(strict=True)
    output = Path(output).resolve()
    # The caller may have created it while preparing inputs; never reuse a
    # stale deliverable (individual stage outputs are created fresh below).
    output.mkdir(parents=True, exist_ok=True)

    # 1. Freeze: source must match the approved snapshot; receipt stays outside.
    if not verify(source, load(receipt)):
        raise ValueError("Source differs from approved revision")

    # 2. HTML QA (layout + any caller-supplied design/style checks).
    layout = html_layout_check(source / manifest.get("entry", "deck.html"))
    _write(output / "layout.json", layout)
    if layout["issues"]:
        raise RuntimeError("HTML layout failure: " + json.dumps(layout, ensure_ascii=False))
    design_reports = []
    for fn in extra_html_checks:
        r = fn(source / manifest.get("entry", "deck.html"))
        design_reports.append(r)
        if r.get("issues"):
            raise RuntimeError("HTML design failure: " + json.dumps(r, ensure_ascii=False))
    if design_reports:
        _write(output / "html-design.json", design_reports)

    # 3. Static snapshot + loopback + dom-to-pptx conversion (in export_deck).
    export_report = export(source, receipt, converter, output / "export")
    _write(output / "export-report.json", export_report)
    candidate = Path(export_report["candidate"])
    if not verify(source, load(receipt)):
        raise ValueError("Source changed during export")

    # If the caller did not supply measured geometry, measure it in the same
    # approved source so image identity is checked against real browser layout.
    measured = measured_geometry
    if measured is None:
        measured = measured_image_geometry(source / manifest.get("entry", "deck.html"))
    _write(output / "measured-images.json", measured)

    working = candidate.parent / "source"
    legacy = candidate.parent / "candidate_audit" / "_cache" / "measurements.json"
    measure = legacy if legacy.is_file() else None
    final, math_report = convert_math(candidate, measure, working, manifest,
                                      output / "math", measured=measured)
    final, table_report = convert_tables(final, measure, working, manifest,
                                         output / "tables", measured=measured)
    if align_fn is not None:
        final, alignment = align_fn(final, manifest, output)
        _write(output / "alignment.json", alignment)
    normalized = output / "final.pptx"
    flat_report = normalize(final, normalized)
    final = normalized
    final, figure_report = restore_figures(final, source, manifest,
                                           tuple(figure_slides),
                                           output / "figures", measured=measured)

    # 4. Native structured speaker notes, written on the delivered file.
    notes_manifest = _build_notes(manifest, duration_minutes)
    _notes_path = output / "delivery-notes.json"
    _write(_notes_path, notes_manifest)
    noted = output / "with-notes.pptx"
    write_notes(final, noted, _notes_path)
    shutil.copyfile(noted, final)

    # 5. Final gates target exactly the delivered file.
    expected = {(f["asset"], int(si)): 1
                for f, si in zip(manifest["figures"], figure_slides)}
    fig_check = verify_delivered_figures(final, source, manifest, expected)
    deck = Presentation(str(final))
    notes_ok = all("[建议时长" in s.notes_slide.notes_text_frame.text for s in deck.slides)
    _write(output / "identity-check.json", {"figures": fig_check, "notes": notes_ok})
    if fig_check["mismatches"] or not notes_ok:
        raise RuntimeError("Final identity/notes gate failed: " + json.dumps(
            _jsonable({"figures": fig_check, "notes": notes_ok}),
            ensure_ascii=False, default=str))
    result = inspect_objects(final, manifest)
    flat = inspect_objects(final, manifest, flat_style=True)
    if result["issues"] or flat["issues"]:
        raise RuntimeError("Final structure/style gate failed: " + json.dumps(
            {"structure": result, "flat": flat}, ensure_ascii=False))

    # Native table parity: cells and count must match the approved manifest.
    for entry in manifest.get("tables", []):
        found = [s for s in deck.slides[entry["slide"] - 1].shapes
                 if s.name == entry["id"] and s.has_table]
        if len(found) != 1 or cells(found[0]) != entry["cells"]:
            raise ValueError("Table parity failure: " + entry["id"])
    if expected_tables and sum(s.has_table for sl in deck.slides for s in sl.shapes) != len(expected_tables):
        raise ValueError("Unexpected native table count")
    from pptx.oxml.ns import qn
    if expected_equations:
        omml = sum(len(s._element.findall(".//" + qn("m:oMath")))
                   for sl in deck.slides for s in sl.shapes)
        if omml != len(expected_equations):
            raise ValueError("Unexpected native equation count: %d != %d" %
                             (omml, len(expected_equations)))
    # Inline maths are separate native OMML runs inside ordinary text, never
    # covered by the display-equation count above. A deck that declares them
    # must carry them; otherwise the status stays NOT_DECLARED, never PASS.
    inline = manifest.get("inline_math", [])
    inline_status = "NOT_DECLARED"
    if inline:
        required_ids = set(inline)
        found_ids = set()
        for sl in deck.slides:
            for s in sl.shapes:
                if s.name in required_ids and list(s._element.iter(qn("m:oMath"))):
                    found_ids.add(s.name)
        if found_ids != required_ids:
            raise ValueError("Inline maths lack native OMML: " + json.dumps(
                sorted(required_ids - found_ids)))
        inline_status = "PASS_NATIVE_INLINE_OMML"

    report = {
        "status": "PASS_DELIVERY_STRUCTURE_ONLY", "final": str(final),
        "export": export_report, "math": math_report, "tables": table_report,
        "flat_normalization": flat_report, "figures": figure_report,
        "figure_identity": fig_check, "notes": notes_ok,
        "structural": result, "flat_style": flat,
        "slides": len(deck.slides), "inline_math_status": inline_status,
    }
    _write(output / "report.json", report)

    # 6. Render QA: PDF page count, text coverage and native-formula visibility.
    if render:
        if inspect_rendered_text is None or check_rendered_math is None:
            raise RuntimeError("Render QA requires PyMuPDF and the rendered-text/math helpers")
        with tempfile.TemporaryDirectory() as td:
            subprocess.run(["libreoffice", "-env:UserInstallation=" + Path(td).as_uri(),
                            "--headless", "--convert-to", "pdf", "--outdir", str(output),
                            str(final)], check=True, timeout=300)
        pdf = output / (final.stem + ".pdf")
        import fitz
        with fitz.open(pdf) as doc:
            if len(doc) != len(manifest["slides"]):
                raise AssertionError("Rendered page count mismatch")
            for i, page in enumerate(doc, 1):
                page.get_pixmap(matrix=fitz.Matrix(1.2, 1.2)).save(output / ("render-%02d.png" % i))
        rendered = inspect_rendered_text(pdf, manifest)
        _write(output / "rendered-text.json", rendered)
        if rendered["issues"]:
            raise RuntimeError("Rendered text failure: " + json.dumps(rendered, ensure_ascii=False))
        visibility = check_rendered_math(final, pdf, manifest["equations"])
        _write(output / "formula-visibility.json", visibility)
        if visibility["issues"]:
            raise RuntimeError("Rendered native formula visibility failure: " +
                               json.dumps(visibility, ensure_ascii=False))
        report["rendered_text"] = rendered["status"]
        report["formula_visibility"] = visibility["status"]
        report["renderer"] = visibility.get("renderer")
        _write(output / "report.json", report)
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source")
    p.add_argument("--receipt", required=True)
    p.add_argument("--converter", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--manifest", required=True)
    p.add_argument("--approval", required=True)
    p.add_argument("--no-render", action="store_true")
    a = p.parse_args()
    r = deliver(a.source, a.receipt, a.converter, a.output,
                json.loads(Path(a.manifest).read_text(encoding="utf-8")), a.approval,
                render=not a.no_render)
    print(json.dumps(r, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    raise SystemExit(main())
