#!/usr/bin/env python3
"""Check required text in the actual rendered PDF, not merely its PPTX XML."""
import argparse
import json
from pathlib import Path
import unicodedata
from collections import defaultdict
import fitz

def normalize(text):
    return "".join(unicodedata.normalize("NFKC",text).split())

def geometric_text_blocks(raw):
    """Recover LTR fragments on the same exact baseline within one PDF block.

    A fallback font can emit a superscript glyph as a separate line at the
    same baseline, after the main text stream. Order actual characters by x,
    not stream order. No guessed distance threshold or cross-block stitching.
    Other writing directions remain on the normal extraction path.
    """
    for block in raw["blocks"]:
        if block["type"]!=0:
            continue
        groups=defaultdict(list)
        if any(line["wmode"]!=0 or tuple(line["dir"])!=(1.0,0.0) for line in block["lines"]):
            continue
        for line in block["lines"]:
            for span in line["spans"]:
                for char in span["chars"]:
                    groups[char["origin"][1]].append(char)
        yield "\n".join("".join(c["c"] for c in sorted(chars,key=lambda c:c["origin"][0]))
                        for _,chars in sorted(groups.items()))

def inspect(pdf,manifest):
    issues=[];pages=[]
    with fitz.open(pdf) as doc:
        if len(doc)!=len(manifest["slides"]):
            issues.append("Rendered slide count mismatch")
        for i,(page,sl) in enumerate(zip(doc,manifest["slides"]),1):
            text=normalize(page.get_text())
            required=list(sl["text"])
            for t in manifest.get("tables",[]):
                if t["slide"]==i:
                    required.extend(s for row in t["cells"] for s in row if s)
            missing=[s for s in required if not normalize(s) or normalize(s) not in text]
            recovered=[]
            if missing:
                blocks=[normalize(b) for b in geometric_text_blocks(page.get_text("rawdict"))]
                recovered=[s for s in missing if normalize(s) and any(normalize(s) in b for b in blocks)]
                missing=[s for s in missing if s not in recovered]
            if "\ufffd" in text:
                issues.append(f"Replacement character on page {i}")
            if missing:
                issues.append(f"Rendered text missing on page {i}: {missing}")
            pages.append({"slide":i,"missing":missing,"geometric_recovery":recovered})
    return {"status":"FAIL" if issues else "PASS_RENDERED_TEXT_ONLY","pages":pages,"issues":issues}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf");p.add_argument("--manifest",required=True);a=p.parse_args()
    r=inspect(a.pdf,json.loads(Path(a.manifest).read_text(encoding="utf-8")))
    print(json.dumps(r,ensure_ascii=False,indent=2))
    raise SystemExit(2 if r["issues"] else 0)
