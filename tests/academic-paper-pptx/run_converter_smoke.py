#!/usr/bin/env python3
"""Real pinned converter smoke. Fixture approval is synthetic and not user approval."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"skills/academic-paper-pptx/scripts"))
from deck_state import capture,freeze,save_new
from export_deck import export
from qa_html import check
from pptx import Presentation

def run(converter, output):
    output=Path(output).resolve()
    output.mkdir(parents=True,exist_ok=False)
    source=output/"source"
    shutil.copytree(HERE/"fixtures/attention-smoke",source)
    layout=check(source/"deck.html")
    if layout["issues"]:
        raise RuntimeError("HTML smoke layout failure: "+json.dumps(layout))
    receipt=output/"fixture-receipt.json"
    save_new(receipt,freeze(source,capture(source),"CI fixture approval only; not user authorization"))
    r=export(source,receipt,converter,output/"export")
    candidate=Path(r["candidate"])
    p=Presentation(str(candidate))
    expected=[["Attention Is All You Need","Transformer replaces recurrence and convolution with attention."],
              ["Scaled dot-product attention","The dot products are scaled by the square root of the key dimension."]]
    if len(p.slides)!=len(expected):
        raise AssertionError("Slide count mismatch")
    for slide,want in zip(p.slides,expected):
        text=" ".join(s.text for s in slide.shapes if s.has_text_frame)
        for item in want:
            if " ".join(item.split()) not in " ".join(text.split()):
                raise AssertionError("Missing native text: "+item)
    with TemporaryDirectory() as profile:
        subprocess.run(["libreoffice","-env:UserInstallation="+Path(profile).as_uri(),
                        "--headless","--convert-to","pdf","--outdir",str(output),str(candidate)],check=True,timeout=120)
    pdf=output/"candidate.pdf"
    if not pdf.is_file():
        raise AssertionError("No actual rendered PDF")
    info=subprocess.check_output(["pdfinfo",str(pdf)],text=True)
    pages=int(next(line.split(":",1)[1] for line in info.splitlines() if line.startswith("Pages:")))
    if pages!=len(expected):
        raise AssertionError("Rendered page count mismatch")
    print(json.dumps({"status":"PASS_CONVERTER_SMOKE_ONLY","slides":pages,"candidate":str(candidate),"render":str(pdf)}))

if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("--converter",required=True);a.add_argument("--output",required=True)
    args=a.parse_args();run(args.converter,args.output)
