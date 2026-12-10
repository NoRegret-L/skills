#!/usr/bin/env python3
"""Resolve the user's already-authorized original TYUT mark; never redraw it."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import zipfile

TYUT_SHA256 = "f1a2538e620e494c0af202be93e44e25054d0791161f77da407aeea8d4de7ec0"
BUNDLED = Path(__file__).resolve().parents[1]/"assets/tyut-logo.png"

def resolve(source=None):
    source = Path(source) if source is not None else BUNDLED
    if not source.is_file():
        raise FileNotFoundError("Default TYUT logo missing; use the original reference PPTX or extracted PNG, never omit it silently")
    if source.suffix.lower()==".pptx":
        with zipfile.ZipFile(source) as z:
            matches=[n for n in z.namelist() if n.startswith("ppt/media/") and n.lower().endswith(".png") and sha256(z.read(n)).hexdigest()==TYUT_SHA256]
            if not matches:raise ValueError("Approved original TYUT logo not found in presentation")
            blob=z.read(matches[0])
    else:
        blob=source.read_bytes()
    if sha256(blob).hexdigest()!=TYUT_SHA256:raise ValueError("Default TYUT logo hash mismatch; replacement requires explicit approval")
    return blob

def prepare(output,source=None):
    blob=resolve(source);output=Path(output)
    if output.suffix.lower()!=".png":raise ValueError("Use original PNG extension")
    output.parent.mkdir(parents=True,exist_ok=True)
    if output.exists():
        if output.read_bytes()!=blob:raise FileExistsError("Refusing to overwrite a different asset")
    else:
        with output.open("xb") as f:f.write(blob)
    return {"institution":"Taiyuan University of Technology","sha256":TYUT_SHA256,"output":str(output),"status":"PASS_APPROVED_ASSET_ONLY"}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",help="Original reference PPTX or extracted PNG; default installed private asset")
    p.add_argument("--output",required=True)
    a=p.parse_args()
    print(json.dumps(prepare(a.output,a.source),ensure_ascii=False,indent=2))
