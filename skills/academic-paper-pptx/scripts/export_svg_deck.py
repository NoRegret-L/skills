#!/usr/bin/env python3
"""SVG-first candidate export using an explicitly selected ppt-master checkout.

This is a migration adapter, not final delivery acceptance.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

from deck_state import outside, load, save_new

SVG = "{http://www.w3.org/2000/svg}"

def capture(root):
    root = Path(root).resolve(strict=True)
    files = {}
    for p in sorted(root.rglob("*")):
        if p.is_symlink():
            raise ValueError("Symlink in source")
        if p.is_file():
            files[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    pages = sorted((root / "svg_output").glob("*.svg"))
    if not pages:
        raise ValueError("No SVG pages")
    for page in pages:
        raw = page.read_bytes()
        if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
            raise ValueError("DTD/entity forbidden")
        node = ET.fromstring(raw)
        if node.tag != SVG + "svg" or node.get("viewBox", "").split() != ["0", "0", "1920", "1080"]:
            raise ValueError("Expected 1920x1080 SVG canvas")
        for el in node.iter():
            if el.tag.split("}")[-1] in ("script", "foreignObject", "style"):
                raise ValueError("Unsupported active SVG element")
            for key, value in el.attrib.items():
                name = key.split("}")[-1].lower()
                if name.startswith("on") or "url(" in value.lower() or name == "style":
                    raise ValueError("Unsupported active or indirect SVG attribute")
                if name == "href" and not value.startswith("#"):
                    asset = (page.parent / value).resolve()
                    if ":" in value or not asset.is_relative_to(root) or not asset.is_file():
                        raise ValueError("Nonlocal SVG resource")
    return {"files": files, "order": [p.stem for p in pages]}

def freeze(root, reviewed, approval):
    current = capture(root)
    if not approval.strip() or current != reviewed:
        raise ValueError("Explicit approval of unchanged reviewed SVG required")
    return {"approval": approval, "snapshot": current}

def export(root, receipt, converter, workspace):
    root = Path(root).resolve(strict=True)
    workspace = outside(root, workspace)
    approved = load(outside(root, receipt))
    if not approved.get("approval", "").strip() or capture(root) != approved["snapshot"]:
        raise ValueError("Unapproved or changed SVG source")
    converter = Path(converter).resolve(strict=True)
    workspace.mkdir()
    project = workspace / "project"
    shutil.copytree(root, project)
    if capture(project) != approved["snapshot"]:
        raise ValueError("Copy differs from approval")
    checker = converter.with_name("svg_quality_checker.py")
    if not checker.is_file():
        raise ValueError("Missing upstream SVG quality checker")
    subprocess.run([sys.executable, str(checker), str(project),
                    "--quick-generate", "--canonical-authoring", "--stage", "final", "--json"],
                   check=True, timeout=900)
    subprocess.run([sys.executable, str(converter), str(project),
                    "--quick-generate", "--no-image-optimize",
                    "--native-charts-and-tables", "-t", "none"],
                   check=True, timeout=900)
    candidates = list((project / "exports").glob("*.pptx"))
    if len(candidates) != 1 or capture(root) != approved["snapshot"]:
        raise ValueError("Ambiguous export or changed approved source")
    from pptx import Presentation
    deck = Presentation(str(candidates[0]))
    if len(deck.slides) != len(approved["snapshot"]["order"]):
        raise ValueError("Slide count mismatch")
    return {"status": "SVG_CANDIDATE_REQUIRES_QA", "candidate": str(candidates[0])}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=["capture", "freeze", "export"])
    p.add_argument("root")
    p.add_argument("--receipt")
    p.add_argument("--out")
    p.add_argument("--approval", default="")
    p.add_argument("--converter")
    p.add_argument("--workspace")
    a = p.parse_args()
    if a.command == "capture":
        result = capture(a.root)
    elif a.command == "freeze":
        result = freeze(a.root, load(outside(a.root, a.receipt)), a.approval)
    else:
        result = export(a.root, a.receipt, a.converter, a.workspace)
    if a.out:
        save_new(outside(a.root, a.out), result)
    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()
