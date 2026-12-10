#!/usr/bin/env python3
"""Replace one independently identified equation object; preserve all other parts."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re
import os
import shutil
import subprocess
import tempfile
import zipfile
from lxml import etree
from pptx import Presentation
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from native_office_math import A, A14, M, math_node

P = "http://schemas.openxmlformats.org/presentationml/2006/main"
NS = {"p":P,"a":A}

def select(page, name):
    targets = [s for s in page.shapes if s.name == name]
    if len(targets) != 1:
        raise ValueError("Require one unique top-level target")
    s = targets[0]
    if s._element.tag not in ("{%s}sp"%P, "{%s}pic"%P):
        raise ValueError("Target must be a single text/native-math shape or picture")
    return s

def fingerprint(shape):
    return sha256(etree.tostring(shape._element, method="c14n")).hexdigest()

def info(source, slide, name):
    p = Presentation(str(source))
    if not 1 <= slide <= len(p.slides):
        raise ValueError("Invalid slide number")
    s = select(p.slides[slide-1], name)
    return {"slide":slide,"name":name,"xml_sha256":fingerprint(s),"geometry_emu":[s.left,s.top,s.width,s.height]}

def native_wrapper(source, slide, latex, size_pt, color, geometry):
    cli = shutil.which("officecli")
    reason = "OfficeCLI unavailable"
    if cli:
        subprocess.run([cli,"--version"],check=True,capture_output=True,timeout=30)
        with tempfile.TemporaryDirectory() as td:
            candidate = Path(td)/"candidate.pptx"
            shutil.copy2(source,candidate)
            name = "__academic_native_equation_candidate__"
            if any(s.name == name for s in Presentation(str(source)).slides[slide-1].shapes):
                raise ValueError("Temporary equation name collision")
            cmd = [cli,"add",str(candidate),f"/slide[{slide}]","--type","equation","--prop","name="+name,"--prop","formula="+latex]
            for k,v in zip(("x","y","width","height"),geometry):
                cmd += ["--prop", f"{k}={v/914400}in"]
            run = subprocess.run(cmd,capture_output=True,text=True,timeout=120, env={**os.environ, "OFFICECLI_NO_AUTO_RESIDENT": "1"})
            if run.returncode == 0:
                target = select(Presentation(str(candidate)).slides[slide-1],name)
                nodes = list(target._element.iter("{%s}m"%A14))
                if len(nodes)!=1 or len(list(nodes[0].iter("{%s}oMath"%M)))!=1:
                    raise ValueError("OfficeCLI produced no unique native OfficeMath")
                node = deepcopy(nodes[0])
                # The approved manifest is the source of visual attributes.
                for r in node.iter("{%s}r"%M):
                    old = r.find("{%s}rPr"%A)
                    if old is not None:
                        r.remove(old)
                    style = etree.Element("{%s}rPr"%A,lang="en-US",sz=str(round(size_pt*100)),dirty="0")
                    fill = etree.SubElement(style,"{%s}solidFill"%A)
                    etree.SubElement(fill,"{%s}srgbClr"%A,val=color.upper())
                    etree.SubElement(style,"{%s}latin"%A,typeface="Cambria Math")
                    mpr = r.find("{%s}rPr"%M)
                    r.insert(list(r).index(mpr)+1 if mpr is not None else 0,style)
                return node,"OfficeCLI",None
            if not re.search(r"unsupported|not supported|not implemented",run.stderr+run.stdout,re.I):
                raise RuntimeError("OfficeCLI error: "+(run.stderr+run.stdout)[-600:])
            reason = "OfficeCLI explicitly unsupported"
    return math_node(latex,size_pt,color),"python-pptx/Pandoc OMML",reason

def replace(source, output, slide, target_name, expected_sha, equation_id, latex, source_locator, size_pt, color):
    source,output = Path(source).resolve(strict=True),Path(output).resolve()
    if source==output or output.exists():
        raise FileExistsError("Use a new output")
    if not re.fullmatch(r"[A-Za-z0-9_-]+",equation_id) or not source_locator.strip() or not latex.strip():
        raise ValueError("Stable equation ID, source locator and LaTeX required")
    if not 0 < size_pt <= 400 or not re.fullmatch(r"[0-9a-fA-F]{6}",color):
        raise ValueError("Invalid approved equation style")
    prs = Presentation(str(source))
    if not 1 <= slide <= len(prs.slides):
        raise ValueError("Invalid slide number")
    page = prs.slides[slide-1]
    shape = select(page,target_name)
    if fingerprint(shape)!=expected_sha:
        raise ValueError("Target changed since independent mapping")
    if any(s.name==equation_id and s.shape_id!=shape.shape_id for s in page.shapes):
        raise ValueError("Equation ID collision")
    if shape.rotation or min(shape.width,shape.height)<=0:
        raise ValueError("Rotated or invalid target geometry requires manual verification")
    part = str(page.part.partname).lstrip("/")
    with zipfile.ZipFile(source) as z:
        if len(z.namelist())!=len(set(z.namelist())) or z.testzip() or any(p.startswith("_xmlsignatures/") for p in z.namelist()):
            raise ValueError("Invalid or signed source package")
    geometry = [shape.left,shape.top,shape.width,shape.height]
    wrapper,writer,reason = native_wrapper(source,slide,latex,size_pt,color,geometry)
    old = list(shape._element.iter("{%s}m"%A14))
    if old:
        if len(old)!=1 or len(list(old[0].iter("{%s}oMath"%M)))!=1:
            raise ValueError("Ambiguous native formula")
        old[0].getparent().replace(old[0],wrapper)
        shape.name = equation_id
    else:
        # Do not replace placeholders referenced by slide animations.
        if page._element.find("{%s}timing"%P) is not None:
            raise ValueError("Animated slide requires independently verified native edit")
        replacement = page.shapes.add_textbox(*geometry)
        replacement.name = equation_id
        tf = replacement.text_frame
        tf.clear(); tf.word_wrap=False
        tf.margin_left=tf.margin_right=tf.margin_top=tf.margin_bottom=0
        tf.vertical_anchor=MSO_ANCHOR.MIDDLE
        para=tf.paragraphs[0]; para.alignment=PP_ALIGN.CENTER
        end=para._p.find("{%s}endParaRPr"%A)
        if end is None: para._p.append(wrapper)
        else: end.addprevious(wrapper)
        c=replacement._element.find("./{%s}nvSpPr/{%s}cNvPr"%(P,P));c.set("id",str(shape.shape_id))
        shape._element.getparent().replace(shape._element,replacement._element)
    xml = etree.tostring(page._element,encoding="UTF-8",xml_declaration=True,standalone=True)
    with tempfile.TemporaryDirectory() as td:
        temp=Path(td)/"verified.pptx"
        with zipfile.ZipFile(source) as oldzip,zipfile.ZipFile(temp,"w") as newzip:
            for member in oldzip.infolist():
                newzip.writestr(member,xml if member.filename==part else oldzip.read(member.filename))
        check=select(Presentation(str(temp)).slides[slide-1],equation_id)
        if list([check.left,check.top,check.width,check.height])!=geometry or len(list(check._element.iter("{%s}oMath"%M)))!=1:
            raise ValueError("Native output geometry/structure mismatch")
        with zipfile.ZipFile(source) as a,zipfile.ZipFile(temp) as b:
            if a.namelist()!=b.namelist() or b.testzip() or any(a.read(n)!=b.read(n) for n in a.namelist() if n!=part):
                raise ValueError("Unexpected package changes")
        with output.open("xb") as dst,temp.open("rb") as src:
            shutil.copyfileobj(src,dst)
    return {"status":"PPTX_MATH_STRUCTURE_ONLY","writer":writer,"fallback_reason":reason,"id":equation_id,"slide":slide,"source":source_locator,"latex":latex}

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="command",required=True)
    for action in ("inspect","replace"):
        q=sub.add_parser(action);q.add_argument("input");q.add_argument("--slide",type=int,required=True);q.add_argument("--name",required=True)
        if action=="replace":
            q.add_argument("output");q.add_argument("--expected-sha256",required=True);q.add_argument("--id",required=True);q.add_argument("--latex",required=True);q.add_argument("--source",required=True);q.add_argument("--size-pt",type=float,required=True);q.add_argument("--color",required=True)
    a=p.parse_args()
    r=info(a.input,a.slide,a.name) if a.command=="inspect" else replace(a.input,a.output,a.slide,a.name,a.expected_sha256,a.id,a.latex,a.source,a.size_pt,a.color)
    print(json.dumps(r,ensure_ascii=False,indent=2))
