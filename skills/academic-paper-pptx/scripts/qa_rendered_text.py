#!/usr/bin/env python3
"""Check required text in the actual rendered PDF, not merely its PPTX XML."""
import argparse
import json
from pathlib import Path
import unicodedata
import fitz

def normalize(text):
    return "".join(unicodedata.normalize("NFKC",text).split())

def inspect(pdf,manifest):
    issues=[];pages=[]
    with fitz.open(pdf) as doc:
        if len(doc)!=len(manifest["slides"]):
            issues.append("Rendered slide count mismatch")
        for i,(page,sl) in enumerate(zip(doc,manifest["slides"]),1):
            text=normalize(page.get_text())
            missing=[s for s in sl["text"] if normalize(s) not in text]
            for t in manifest.get("tables",[]):
                if t["slide"]==i:
                    missing.extend(s for row in t["cells"] for s in row if s and normalize(s) not in text)
            if "\ufffd" in text:
                issues.append(f"Replacement character on page {i}")
            if missing:
                issues.append(f"Rendered text missing on page {i}: {missing}")
            pages.append({"slide":i,"missing":missing})
    return {"status":"FAIL" if issues else "PASS_RENDERED_TEXT_ONLY","pages":pages,"issues":issues}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf");p.add_argument("--manifest",required=True);a=p.parse_args()
    r=inspect(a.pdf,json.loads(Path(a.manifest).read_text(encoding="utf-8")))
    print(json.dumps(r,ensure_ascii=False,indent=2))
    raise SystemExit(2 if r["issues"] else 0)
