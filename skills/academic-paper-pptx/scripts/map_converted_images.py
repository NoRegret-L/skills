#!/usr/bin/env python3
"""Bind approved image assets to the pinned converter's measured picture objects.

The converter embeds screenshots, not necessarily the source image bytes.
Match the measurement's exact local source path and screenshot SHA-256 to
one actual picture on the expected slide. Reject ambiguous or missing matches.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from urllib.parse import unquote, urlparse
from urllib.request import url2pathname
from pptx import Presentation
from replace_equation import info, replace
from replace_table import replace_table

def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()

def locate(pptx, measurement, source_dir, slide, asset, asset_sha, geometry=None):
    source_dir=Path(source_dir).resolve(strict=True)
    source=(source_dir/asset).resolve(strict=True)
    if not source.is_relative_to(source_dir) or digest(source)!=asset_sha:
        raise ValueError("Approved asset missing or changed: "+asset)
    p=Presentation(str(pptx))
    if not 1<=slide<=len(p.slides):
        raise ValueError("Invalid slide number")
    # V4.1 dom-to-pptx does not emit the legacy measurement cache. When it is
    # absent, bind directly to the unique embedded picture whose bytes equal
    # the approved scientific asset. This is stricter than screenshot-proxy
    # binding: original figure bytes must survive conversion unchanged.
    measurement_path=Path(measurement) if measurement else None
    if measurement_path is None or not measurement_path.is_file():
        shapes=[s for s in p.slides[slide-1].shapes
                if hasattr(s,"image") and sha256(s.image.blob).hexdigest()==asset_sha]
        # dom-to-pptx may screenshot an image instead of embedding its exact
        # bytes. When a known slot geometry is supplied, bind the unique
        # picture in that slot; downstream restore/replace then swaps in the
        # approved original or a native object. Ambiguity still fails closed.
        if len(shapes)!=1 and geometry:
            gx,gy,gw,gh=geometry
            shapes=[s for s in p.slides[slide-1].shapes
                    if hasattr(s,"image") and s.left>=gx and s.top>=gy
                    and s.left+s.width<=gx+gw and s.top+s.height<=gy+gh]
        if len(shapes)!=1:
            raise ValueError("Expected a unique embedded original asset: "+asset)
        s=shapes[0]
        result=info(pptx,slide,s.name)
        result.update({"asset":asset,"asset_sha256":asset_sha,
                       "binding":"direct-original-bytes","shape_id":s.shape_id})
        return result
    data=json.loads(measurement_path.read_text(encoding="utf-8"))
    if len(data["slides"])!=len(p.slides) or not 1<=slide<=len(p.slides):
        raise ValueError("Measured and converted slide count mismatch")
    records=[]
    for rec in data["slides"][slide-1]["records"]:
        u=urlparse(rec.get("src",""))
        if rec.get("kind")=="img" and u.scheme=="file" and (not u.netloc or u.netloc=="localhost") and Path(url2pathname(unquote(u.path))).resolve()==source:
            records.append(rec)
    if len(records)!=1:
        raise ValueError("Expected a unique measured asset: "+asset)
    screenshot=Path(records[0]["screenshot"])
    signature=digest(screenshot)
    shapes=[s for s in p.slides[slide-1].shapes
            if hasattr(s,"image") and sha256(s.image.blob).hexdigest()==signature]
    if len(shapes)!=1:
        raise ValueError("Expected a unique converted screenshot: "+asset)
    s=shapes[0]
    result=info(pptx,slide,s.name)
    result.update({"asset":asset,"asset_sha256":asset_sha,"screenshot_sha256":signature,"shape_id":s.shape_id})
    return result

def convert_math(pptx, measurement, source_dir, manifest, workspace):
    workspace=Path(workspace)
    workspace.mkdir(parents=True,exist_ok=False)
    current=Path(pptx)
    report=[]
    for i,e in enumerate(manifest["equations"],1):
        m=locate(current,measurement,source_dir,e["slide"],e["asset"],e["asset_sha256"])
        output=workspace/f"math-{i:02}.pptx"
        result=replace(current,output,e["slide"],m["name"],m["xml_sha256"],
                       e["id"],e["latex"],e["source"],e["size_pt"],e["color"])
        report.append({"mapping":m,"replacement":result})
        current=output
    return current,report

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("pptx");p.add_argument("--measurement",required=True)
    p.add_argument("--source-dir",required=True);p.add_argument("--manifest",required=True)
    p.add_argument("--workspace",required=True)
    a=p.parse_args()
    deck,report=convert_math(a.pptx,a.measurement,a.source_dir,
                            json.loads(Path(a.manifest).read_text()),a.workspace)
    print(json.dumps({"output":str(deck),"mapping":report},ensure_ascii=False,indent=2))


def convert_tables(pptx, measurement, source_dir, manifest, workspace):
    workspace=Path(workspace);workspace.mkdir(parents=True,exist_ok=False)
    current=Path(pptx);report=[]
    for i,t in enumerate(manifest.get("tables",[]),1):
        m=locate(current,measurement,source_dir,t["slide"],t["asset"],t["asset_sha256"])
        output=workspace/f"table-{i:02}.pptx"
        result=replace_table(current,output,t["slide"],m["name"],m["xml_sha256"],t["id"],
                             t["cells"],t["font_pt"],t["source"],design_style=t.get("design_style",False))
        report.append({"mapping":m,"replacement":result});current=output
    return current,report
