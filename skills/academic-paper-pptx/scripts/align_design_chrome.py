#!/usr/bin/env python3
"""Guarded alignment of approved, independently mapped new-deck chrome only."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile
import zipfile
from lxml import etree
from pptx import Presentation
from pptx.enum.text import MSO_ANCHOR,MSO_AUTO_SIZE,PP_ALIGN
from pptx.util import Pt
from qa_design import SLOTS,CANVAS,COMPONENT_ROLES,REQUIRED,pptx_check
from edit_shape import edit
from replace_equation import fingerprint
from shape_text import frame_text

def align(source,output,manifest):
    source,output=Path(source).resolve(strict=True),Path(output).resolve()
    if source==output or output.exists():raise FileExistsError("Use a separate new output")
    original=Presentation(str(source))
    if len(original.slides)!=len(manifest["slides"]):raise ValueError("Slide count mismatch")
    # All mappings and original fingerprints are checked before any mutation.
    for i,(slide,spec) in enumerate(zip(original.slides,manifest["slides"]),1):
        if spec["layout"]!="body":continue
        need=(REQUIRED-{"body"})|({"logo"} if spec["brand"]=="authorized" else set())
        components=spec["components"]
        if set(components)!=need or len(set(components.values()))!=len(need):raise ValueError("Incomplete or ambiguous chrome mapping")
        for slot,name in components.items():
            targets=[s for s in slide.shapes if s.name==name]
            if len(targets)!=1 or fingerprint(targets[0])!=spec["fingerprints"].get(name):raise ValueError("Stale mapping: "+name)
            if slot in COMPONENT_ROLES:
                sh=targets[0]
                if not sh.has_text_frame or frame_text(sh)!=spec["text"][slot]:raise ValueError("Chrome text mismatch: "+name)
    with tempfile.TemporaryDirectory() as td:
        work=Path(td);current=source;report=[]
        # Reuse the existing verified local geometry helper. Skip identical
        # transforms, preserving the writer's exact output wherever possible.
        for i,spec in enumerate(manifest["slides"],1):
            if spec["layout"]!="body":continue
            for slot,name in spec["components"].items():
                if slot=="logo":continue # Already verified by final gate, not a crop operation.
                deck=Presentation(str(current));sh=next(s for s in deck.slides[i-1].shapes if s.name==name)
                want=tuple(v*CANVAS["emu_per_px"] for v in SLOTS[slot])
                if (sh.left,sh.top,sh.width,sh.height)==want:continue
                candidate=work/f"geometry-{len(report):03}.pptx"
                # edit() uses Inches(value) with integer truncation; choose the
                # next representable float only when necessary to preserve EMU.
                import math
                def inches(v):
                    x=v/914400
                    while int(x*914400)<v:x=math.nextafter(x,math.inf)
                    return x
                r=edit(current,candidate,i,name,dict(zip(("x","y","width","height"),map(inches,want))))
                report.append(r);current=candidate
        deck=Presentation(str(current));patch={}
        for i,spec in enumerate(manifest["slides"],1):
            if spec["layout"]!="body":continue
            slide=deck.slides[i-1]
            for slot,name in spec["components"].items():
                if slot not in COMPONENT_ROLES:continue
                sh=next(s for s in slide.shapes if s.name==name)
                tf=sh.text_frame
                if frame_text(sh)!=spec["text"][slot]:raise ValueError("Unexpected chrome text")
                tf.auto_size=MSO_AUTO_SIZE.NONE
                tf.word_wrap=False
                tf.margin_left=tf.margin_right=tf.margin_top=tf.margin_bottom=Pt(0)
                tf.vertical_anchor=MSO_ANCHOR.MIDDLE
                for para in tf.paragraphs:
                    para.alignment=PP_ALIGN.CENTER if slot=="number" else PP_ALIGN.RIGHT if slot in ("section","page") else PP_ALIGN.LEFT
                    para.space_before=para.space_after=Pt(0)
                    para.line_spacing=1.0
                if frame_text(sh)!=spec["text"][slot]:raise ValueError("Changed chrome text")
            patch[str(slide.part.partname).lstrip("/")]=etree.tostring(slide._element,encoding="UTF-8",xml_declaration=True,standalone=True)
        candidate=work/"aligned.pptx"
        with zipfile.ZipFile(current) as a,zipfile.ZipFile(candidate,"w") as b:
            for member in a.infolist():b.writestr(member,patch.get(member.filename,a.read(member.filename)))
        r=pptx_check(candidate,manifest)
        if r["issues"]:raise ValueError("Aligned design failed: "+json.dumps(r,ensure_ascii=False))
        final=Presentation(str(candidate))
        for old,new,spec in zip(original.slides,final.slides,manifest["slides"]):
            allowed=set(spec.get("components",{}).values()) if spec["layout"]=="body" else set()
            if [s.name for s in old.shapes]!=[s.name for s in new.shapes]:raise ValueError("Shape identity/order changed")
            for a,b in zip(old.shapes,new.shapes):
                if a.name not in allowed and fingerprint(a)!=fingerprint(b):raise ValueError("Changed non-chrome shape: "+a.name)
        with zipfile.ZipFile(source) as a,zipfile.ZipFile(candidate) as b:
            if a.namelist()!=b.namelist() or b.testzip() or any(a.read(n)!=b.read(n) for n in a.namelist() if n not in patch):raise ValueError("Unexpected package changes")
        with output.open("xb") as dst,candidate.open("rb") as f:shutil.copyfileobj(f,dst)
    return {"status":"PASS_DESIGN_CONTRACT_ONLY","geometry_edits":report,"output":str(output)}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("input");p.add_argument("output");p.add_argument("--manifest",required=True);p.add_argument("--authorized-new-deck",action="store_true",required=True)
    a=p.parse_args();print(json.dumps(align(a.input,a.output,json.loads(Path(a.manifest).read_text(encoding="utf-8"))),ensure_ascii=False,indent=2))
