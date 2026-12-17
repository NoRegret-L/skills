#!/usr/bin/env python3
"""Inspect actual OOXML. Structural gate only, not a visual/semantic pass."""
import argparse
import json
from pathlib import Path, PurePosixPath
import posixpath
import zipfile
import xml.etree.ElementTree as ET

P="http://schemas.openxmlformats.org/presentationml/2006/main"
A="http://schemas.openxmlformats.org/drawingml/2006/main"
R="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PR="http://schemas.openxmlformats.org/package/2006/relationships"
M="http://schemas.openxmlformats.org/officeDocument/2006/math"
A14="http://schemas.microsoft.com/office/drawing/2010/main"
def q(ns,name): return "{"+ns+"}"+name

def _strip_cjk_linebreak_spaces(text):
    """Remove spaces inserted by converter soft line breaks inside CJK words.

    [根因] dom-to-pptx inserts `<a:br/>` for visual wrapping; native_text_blocks
    renders it as a space. In Chinese this splits a word (`前馈网 BR 络`), so a
    verified sentence appears broken even though its glyphs are all editable
    and present. In Latin text the same space is a real word boundary.
    [先验] A space is a line-break artifact only when both neighbours are CJK.
    [闭环] Delete only CJK-CJK spaces; keep all Latin word boundaries, so
    fabricated/missing English whitespace still fails the gate.
    """
    out = []
    for i, ch in enumerate(text):
        if ch != " ":
            out.append(ch)
            continue
        prev = out[-1] if out else ""
        nxt = text[i + 1] if i + 1 < len(text) else ""
        if _is_cjk(prev) and _is_cjk(nxt):
            continue
        out.append(ch)
    return "".join(out)


def _is_cjk(ch):
    return bool(ch) and ("\u4e00" <= ch <= "\u9fff" or
                         "\u3400" <= ch <= "\u4dbf" or
                         "\u3000" <= ch <= "\u303f" or
                         "\uff00" <= ch <= "\uffef")


def native_text_blocks(root):
    """Follow DrawingML paragraph/run boundaries; formatting is not whitespace.

    Match within a single text body (including individual table cells), not
    by concatenating independent shapes. Keep real run spaces and soft breaks.
    """
    blocks=[]
    for body in root.iter():
        if body.tag not in {q(P,"txBody"),q(A,"txBody")}:
            continue
        paras=[]
        for para in body.findall(q(A,"p")):
            pieces=[]
            for child in para:
                if child.tag in {q(A,"r"),q(A,"fld")}:
                    pieces.append("".join(t.text or "" for t in child.findall(q(A,"t"))))
                elif child.tag==q(A,"br"):
                    pieces.append(" ")
            paras.append("".join(pieces))
        blocks.append(" ".join(paras))
    return blocks

def inspect(path, manifest, flat_style=False):
    issues, pages, slide_parts = [], [], set()
    with zipfile.ZipFile(path) as z:
        names=set(z.namelist())
        if len(names)!=len(z.namelist()):
            raise ValueError("Duplicate OOXML part names")
        pres=ET.fromstring(z.read("ppt/presentation.xml"))
        rel=ET.fromstring(z.read("ppt/_rels/presentation.xml.rels"))
        rels={x.get("Id"):x for x in rel.findall(q(PR,"Relationship"))}
        slide_ids=pres.findall("./"+q(P,"sldIdLst")+"/"+q(P,"sldId"))
        if len(slide_ids)!=len(manifest["slides"]) or not slide_ids:
            issues.append("Slide count mismatch or empty deck")
        for i,sid in enumerate(slide_ids):
            r=rels[sid.get(q(R,"id"))]
            target=r.get("Target")
            if r.get("TargetMode")=="External" or not r.get("Type","").endswith("/slide"):
                raise ValueError("Invalid slide relationship")
            part=target.lstrip("/") if target.startswith("/") else posixpath.normpath("ppt/"+target)
            if not part.startswith("ppt/slides/") or ".." in PurePosixPath(part).parts:
                raise ValueError("Unexpected slide target")
            slide_parts.add(part)
            root=ET.fromstring(z.read(part))
            expected=manifest["slides"][i] if i<len(manifest["slides"]) else {}
            text_blocks=native_text_blocks(root)
            native_text=" ".join(text_blocks)
            normalized_blocks=[" ".join(block.split()) for block in text_blocks]
            formula_names=[]
            for shape in root.iter(q(P,"sp")):
                cn=shape.find(".//"+q(P,"cNvPr"))
                wrappers=list(shape.iter(q(A14,"m")))
                math=list(shape.iter(q(M,"oMath")))
                if wrappers or math:
                    name=cn.get("name","") if cn is not None else ""
                    if len(wrappers)!=1 or len(math)!=1 or len(list(wrappers[0].iter(q(M,"oMath"))))!=1 or not name:
                        issues.append("Malformed native math on slide "+str(i+1))
                    formula_names.append(name)
            want=expected.get("equations",[])
            if sorted(formula_names)!=sorted(want) or len(set(want))!=len(want):
                issues.append("Native formula identity/count mismatch on slide "+str(i+1))
            # Required text snippets must occur as actual DrawingML text, not OCR/images.
            for snippet in expected.get("text",[]):
                needle = " ".join(snippet.split())
                if not needle or not any(
                        needle in b or needle in _strip_cjk_linebreak_spaces(b)
                        for b in normalized_blocks):
                    issues.append("Missing editable text on slide "+str(i+1)+": "+snippet)
            if not expected.get("text") and not want:
                issues.append("No native content expectation on slide "+str(i+1))
            if not native_text.strip() and not formula_names:
                issues.append("No native text/math on slide "+str(i+1))
            pages.append({"slide":i+1,"native_equations":formula_names,"native_text_chars":len(native_text)})
        # Conservative policy: all explicit shadow/glow-style shadow elements in slides,
        # masters, layouts and themes are disallowed, even if a theme style is unused.
        for part in sorted(names):
            if not part.endswith(".xml") or not part.startswith("ppt/"):
                continue
            root=ET.fromstring(z.read(part))
            if any(x.tag in {q(A,"outerShdw"),q(A,"innerShdw"),q(A,"prstShdw")} for x in root.iter()):
                issues.append("Shadow declaration: "+part)
            if flat_style:
                if any(x.get("idx")!="0" for x in root.iter(q(A,"effectRef"))):
                    issues.append("Nonzero inherited effect reference: "+part)
                if any(x.get("name","").lower()=="gray-body-panel" for x in root.iter(q(P,"cNvPr"))):
                    issues.append("Gray body panel: "+part)
                if part.startswith(("ppt/slides/","ppt/slideMasters/","ppt/slideLayouts/")):
                    for x in root.iter():
                        if x.tag in {q(P,"spPr"),q(P,"grpSpPr"),q(A,"spPr")} and not any(c.tag in {q(A,"effectLst"),q(A,"effectDag")} for c in x):
                            issues.append("Unprotected shape effect inheritance: "+part)
                if part in slide_parts:
                    background=root.find("./"+q(P,"cSld")+"/"+q(P,"bg")+"/"+q(P,"bgPr")+"/"+q(A,"solidFill")+"/"+q(A,"srgbClr"))
                    if background is None or background.get("val","").upper()!="FFFFFF":
                        issues.append("No explicit white slide background: "+part)
    return {"status":"FAIL" if issues else "PASS_STRUCTURAL_ONLY","pages":pages,"issues":issues}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("pptx")
    p.add_argument("--manifest",required=True)
    p.add_argument("--flat-style",action="store_true",help="Strict V3.2 default white/no-inherited-effects gate")
    a=p.parse_args()
    try:
        result=inspect(a.pptx,json.loads(Path(a.manifest).read_text(encoding="utf-8")),a.flat_style)
    except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError, zipfile.BadZipFile, ET.ParseError) as e:
        result={"status":"FAIL","issues":[str(e)]}
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 0 if result["status"]=="PASS_STRUCTURAL_ONLY" else 2

if __name__=="__main__":
    raise SystemExit(main())
