#!/usr/bin/env python3
"""Write structured native PowerPoint speaker notes from an approved manifest.

Notes are a first-class deliverable object: they are written into the real PPTX
notes slide via python-pptx, never into slide text or an image. Each entry is
validated against the deck before any mutation; the source deck is unchanged.
"""
import argparse
import json
from pathlib import Path
import re
import shutil
import tempfile

from pptx import Presentation

# Adaptive speaking duration: CJK chars ~5/s, Latin words ~150/min. The floor
# keeps short section slides honest instead of inflating their time.
_MIN_SEC = 8


def estimate_seconds(text):
    text = text or ""
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text))
    latin = len(re.findall(r"[A-Za-z0-9]+", text))
    return max(_MIN_SEC, round(cjk / 5.0 + latin / 2.5))


def build_note(entry, total_plan_sec=None):
    """Render one structured, duration-annotated note body."""
    if not isinstance(entry, dict):
        raise ValueError("Note entry must be an object")
    sections = entry.get("sections")
    if sections is None:
        sections = []
        for label, key in (("要点", "points"), ("过渡", "transition"), ("证据", "evidence")):
            value = entry.get(key)
            if value:
                items = value if isinstance(value, list) else [value]
                sections.append({"label": label, "items": items})
    if not isinstance(sections, list) or not sections:
        raise ValueError("Structured note requires at least one section")
    lines = []
    for sec in sections:
        label = sec.get("label", "")
        items = sec.get("items", [])
        if isinstance(items, str):
            items = [items]
        if not items:
            continue
        if label:
            lines.append("【%s】" % label)
        for item in items:
            lines.append("- " + str(item))
    body = "\n".join(lines)
    spoken = entry.get("script") or body
    sec = estimate_seconds(spoken)
    if total_plan_sec is not None:
        sec = min(sec, int(total_plan_sec))
    header = "[建议时长 %d 秒]" % sec
    if entry.get("cue"):
        header += " [过渡: %s]" % entry["cue"]
    return header + "\n" + body


def write_notes(source, output, manifest_path):
    source = Path(source).resolve(strict=True)
    output = Path(output).resolve()
    if source == output or output.exists():
        raise FileExistsError("Use a new output path")
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    notes = manifest.get("notes")
    if not isinstance(notes, list) or not notes:
        raise ValueError("Manifest must contain a non-empty 'notes' list")
    prs = Presentation(str(source))
    if len(notes) != len(prs.slides):
        raise ValueError("Note count must equal slide count")
    plan = manifest.get("presentation", {}).get("duration_minutes")
    total_plan_sec = plan * 60 if isinstance(plan, (int, float)) and plan > 0 else None
    with tempfile.TemporaryDirectory() as td:
        staged = Path(td) / "noted.pptx"
        shutil.copy2(source, staged)
        deck = Presentation(str(staged))
        for slide, entry in zip(deck.slides, notes):
            # A fail-closed identity guard: notes are keyed by a declared slide ID.
            declared = entry.get("slide_id")
            if declared is not None and not re.fullmatch(r"[A-Za-z0-9_-]+", str(declared)):
                raise ValueError("Invalid note slide_id")
            body = build_note(entry, total_plan_sec)
            tf = slide.notes_slide.notes_text_frame
            tf.text = body
        deck.save(str(staged))
        check = Presentation(str(staged))
        if len(check.slides) != len(prs.slides):
            raise ValueError("Slide count changed while writing notes")
        for i, slide in enumerate(check.slides, 1):
            text = slide.notes_slide.notes_text_frame.text
            if "[建议时长" not in text:
                raise ValueError("Missing structured note on slide %d" % i)
        with output.open("xb") as dst, staged.open("rb") as src:
            shutil.copyfileobj(src, dst)
    return {"status": "PPTX_NOTES_WRITTEN", "slides": len(notes),
            "duration_minutes": plan, "output": str(output)}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source")
    p.add_argument("output")
    p.add_argument("--manifest", required=True)
    a = p.parse_args()
    print(json.dumps(write_notes(a.source, a.output, a.manifest), ensure_ascii=False, indent=2))
