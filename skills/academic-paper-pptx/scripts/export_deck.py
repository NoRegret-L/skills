#!/usr/bin/env python3
"""Fail-closed export adapter. Conversion creates a candidate, not final QA."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys

from deck_state import capture, load, outside, verify

PIN = "17c1dbb76e958543dc2741a7d50ca374354f33b7"

def export(source, receipt_path, converter, workspace):
    source = Path(source).resolve(strict=True)
    receipt_path = outside(source, receipt_path)
    receipt = load(receipt_path)
    workspace = outside(source, workspace)
    converter = Path(converter).resolve(strict=True)
    if workspace.exists():
        raise FileExistsError("Export workspace must be new")
    if not verify(source, receipt):
        raise ValueError("Source differs from approved revision")
    commit = subprocess.check_output(["git", "-C", str(converter), "rev-parse", "HEAD"], text=True).strip()
    if commit != PIN:
        raise ValueError("Converter checkout differs from pinned revision")
    if subprocess.check_output(["git", "-C", str(converter), "status", "--porcelain", "--untracked-files=no"], text=True).strip():
        raise ValueError("Converter tracked source has changes")
    entry = receipt["snapshot"]["entry"]
    workspace.mkdir(parents=True, exist_ok=False)
    working = workspace/"source"
    shutil.copytree(source, working)
    if not verify(working, receipt):
        raise ValueError("Export copy differs from approved revision")
    candidate = workspace/"candidate.pptx"
    subprocess.run([sys.executable, str(converter/"convert.py"), str(working/entry),
                    "--out", str(candidate)], check=True)
    # Upstream creates an audited copy and cache artifacts. Verify all approved
    # files plus the effective audited HTML, ignoring only newly created files.
    if not verify(source, receipt):
        raise ValueError("Original source changed during export; reject candidate")
    for name, digest in receipt["snapshot"]["files"].items():
        from hashlib import sha256
        f = working/name
        if not f.is_file() or sha256(f.read_bytes()).hexdigest() != digest:
            raise ValueError("Export copy changed: "+name)
    approved = working/entry
    audited = approved.with_name(approved.stem+".audited.html")
    if not audited.is_file() or audited.read_bytes() != approved.read_bytes():
        raise ValueError("Effective audited HTML differs or missing; review and obtain approval again")
    if not candidate.is_file():
        raise ValueError("Converter did not produce PPTX")
    return {"status":"PPTX_CANDIDATE_REQUIRES_QA","candidate":str(candidate),
            "source_approval":receipt["approval"],"converter_commit":commit}

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source"); p.add_argument("--receipt", required=True)
    p.add_argument("--converter", required=True); p.add_argument("--workspace", required=True)
    a = p.parse_args()
    print(json.dumps(export(a.source,a.receipt,a.converter,a.workspace),ensure_ascii=False,indent=2))
