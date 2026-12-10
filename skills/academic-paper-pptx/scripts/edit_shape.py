#!/usr/bin/env python3
"""Guarded one-shape geometry edit. Does not certify visual quality."""
import argparse
import json
import math
from pathlib import Path
import re
import os
import shutil
import subprocess
import tempfile
import zipfile
from lxml import etree
from pptx import Presentation
from pptx.util import Inches

P = "http://schemas.openxmlformats.org/presentationml/2006/main"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
NS = {"p": P, "a": A}
PROPS = {"x": ("off", "x", "left"), "y": ("off", "y", "top"),
         "width": ("ext", "cx", "width"), "height": ("ext", "cy", "height")}

def locate(xml, name):
    root = etree.fromstring(xml)
    shapes = [s for s in root.xpath("./p:cSld/p:spTree/*", namespaces=NS)
              if s.xpath("./*/p:cNvPr[@name=$name]", namespaces=NS, name=name)]
    if len(shapes) != 1:
        raise ValueError("Expected one uniquely named top-level shape")
    nodes = shapes[0].xpath("./p:spPr/a:xfrm | ./p:xfrm", namespaces=NS)
    if len(nodes) != 1:
        raise ValueError("Unsupported shape transform")
    return root, nodes[0]

def guard(original, candidate, name, props):
    a, x = locate(original, name)
    b, y = locate(candidate, name)
    for key, value in props.items():
        node, attr, _ = PROPS[key]
        before = x.find("{%s}%s" % (A, node))
        after = y.find("{%s}%s" % (A, node))
        if before is None or after is None or attr not in before.attrib:
            raise ValueError("Missing explicit geometry")
        if int(after.get(attr, "-1")) != int(Inches(value)):
            raise ValueError("Unexpected geometry: " + key)
        after.set(attr, before.get(attr))
    if etree.tostring(a, method="c14n") != etree.tostring(b, method="c14n"):
        raise ValueError("Candidate contains unauthorized slide changes")
    # Apply verified requested changes to original XML, not the writer's package.
    for key, value in props.items():
        node, attr, _ = PROPS[key]
        x.find("{%s}%s" % (A, node)).set(attr, str(int(Inches(value))))
    return etree.tostring(a, xml_declaration=True, encoding="UTF-8", standalone=True)

def edit(source, output, slide, name, props):
    source, output = Path(source).resolve(), Path(output).resolve()
    if output == source or output.exists():
        raise FileExistsError("Use a new output file")
    if not props or any(k not in PROPS or not math.isfinite(v) or
                        (k in ("width", "height") and v <= 0) for k, v in props.items()):
        raise ValueError("Invalid geometry")
    deck = Presentation(str(source))
    if not 1 <= slide <= len(deck.slides):
        raise ValueError("Invalid slide number")
    page = deck.slides[slide-1]
    targets = [s for s in page.shapes if s.name == name]
    if len(targets) != 1:
        raise ValueError("Ambiguous or missing shape")
    part = str(page.part.partname).lstrip("/")
    with zipfile.ZipFile(source) as z:
        if len(z.namelist()) != len(set(z.namelist())) or z.testzip():
            raise ValueError("Invalid source package")
        if any(p.startswith("_xmlsignatures/") for p in z.namelist()):
            raise ValueError("Signed packages require separate handling")
        original = z.read(part)
    locate(original, name)
    with tempfile.TemporaryDirectory() as td:
        candidate = Path(td)/"candidate.pptx"
        cli = shutil.which("officecli")
        writer, reason = "python-pptx", "OfficeCLI unavailable"
        if cli:
            subprocess.run([cli, "--version"], check=True, timeout=30, capture_output=True)
            if not re.fullmatch(r"[\w .-]+", name):
                raise ValueError("Unsafe OfficeCLI selector; use a verified manual edit")
            shutil.copy2(source, candidate)
            cmd = [cli, "set", str(candidate), f"/slide[{slide}]/shape[@name={name}]"]
            for k, v in props.items():
                cmd += ["--prop", f"{k}={v}in"]
            run = subprocess.run(cmd, capture_output=True, text=True, timeout=120, env={**os.environ, "OFFICECLI_NO_AUTO_RESIDENT": "1"})
            if not run.returncode:
                writer, reason = "OfficeCLI", None
            elif re.search(r"unsupported|not supported|not implemented", run.stderr+run.stdout, re.I):
                reason = "OfficeCLI explicitly unsupported: " + (run.stderr+run.stdout)[-500:]
            else:
                raise RuntimeError("OfficeCLI error: " + (run.stderr+run.stdout)[-500:])
        if writer == "python-pptx":
            for k, v in props.items():
                setattr(targets[0], PROPS[k][2], Inches(v))
            deck.save(str(candidate))
        with zipfile.ZipFile(candidate) as z:
            replacement = guard(original, z.read(part), name, props)
        result = Path(td)/"verified.pptx"
        with zipfile.ZipFile(source) as old, zipfile.ZipFile(result, "w") as new:
            for info in old.infolist():
                new.writestr(info, replacement if info.filename == part else old.read(info.filename))
        Presentation(str(result))
        with zipfile.ZipFile(source) as old, zipfile.ZipFile(result) as new:
            if old.namelist() != new.namelist() or new.testzip():
                raise ValueError("Package integrity failure")
            if any(old.read(p) != new.read(p) for p in old.namelist() if p != part):
                raise ValueError("Unauthorized package change")
        with output.open("xb") as dst, result.open("rb") as src:
            shutil.copyfileobj(src, dst)
    return {"writer": writer, "fallback_reason": reason, "slide": slide, "shape": name,
            "changed_part": part, "status": "PASS_LOCAL_STRUCTURE_ONLY"}

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input"); p.add_argument("output")
    p.add_argument("--slide", type=int, required=True); p.add_argument("--name", required=True)
    for key in PROPS:
        p.add_argument("--"+key, type=float)
    a = p.parse_args()
    print(json.dumps(edit(a.input, a.output, a.slide, a.name,
                          {k:getattr(a,k) for k in PROPS if getattr(a,k) is not None}), ensure_ascii=False))
