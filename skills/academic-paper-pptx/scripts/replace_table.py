#!/usr/bin/env python3
"""Replace an independently mapped preview picture with an editable native table."""
from copy import deepcopy
import csv
from pathlib import Path
import re
import shutil
import subprocess
from officecli_runtime import direct_env, probe_version
import tempfile
import zipfile
from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Pt
from replace_equation import fingerprint,P,A

def cells(shape):
    return [[shape.table.cell(i,j).text for j in range(len(shape.table.columns))]
            for i in range(len(shape.table.rows))]

def table_from_cli(source,slide,name,geometry,data):
    cli=shutil.which("officecli")
    if not cli:return None,"OfficeCLI unavailable"
    probe_version(cli)
    with tempfile.TemporaryDirectory() as td:
        td=Path(td);candidate=td/"candidate.pptx";shutil.copy2(source,candidate)
        csvpath=td/"table.csv"
        with csvpath.open("w",encoding="utf-8",newline="") as f:csv.writer(f).writerows(data)
        cmd=[cli,"add",str(candidate),f"/slide[{slide}]","--type","table","--prop","name="+name,"--prop","data="+str(csvpath)]
        for k,v in zip(("x","y","width","height"),geometry):cmd+=["--prop",f"{k}={v}"]
        run=subprocess.run(cmd,capture_output=True,text=True,timeout=120, env=direct_env())
        if run.returncode:
            if re.search(r"unsupported|not supported|not implemented",run.stdout+run.stderr,re.I):
                return None,"OfficeCLI explicitly unsupported"
            raise RuntimeError("OfficeCLI table error: "+(run.stdout+run.stderr)[-500:])
        p=Presentation(str(candidate));matches=[s for s in p.slides[slide-1].shapes if s.name==name and s.has_table]
        if len(matches)!=1 or cells(matches[0])!=data:
            raise ValueError("OfficeCLI table data mismatch")
        return deepcopy(matches[0]._element),None

def _validate_emphasis(emphasis,data):
    """Validate a caller-supplied ranking manifest.

    Rankings must come from evidence or an explicit table-semantics manifest;
    this module never derives them from numbers, colours or positions.
    """
    if not isinstance(emphasis,dict):
        raise ValueError("emphasis must be a dict")
    direction=emphasis.get("direction")
    if direction not in ("higher","lower"):
        raise ValueError("emphasis.direction must be 'higher' or 'lower'")
    if not isinstance(emphasis.get("metric"),str) or not emphasis["metric"].strip():
        raise ValueError("emphasis.metric is required")
    nrows=len(data);ncols=len(data[0])
    def normalize(items,label):
        if items is None:
            return set()
        if not isinstance(items,list) or not items:
            raise ValueError("emphasis.%s must be a non-empty list when provided"%label)
        result=set()
        for item in items:
            if isinstance(item,bool) or not isinstance(item,int):
                raise ValueError("emphasis.%s entries must be integer row indices"%label)
            if not 1<=item<nrows:
                raise ValueError("emphasis.%s row index %d is not a data row"%(label,item))
            result.add(item)
        return result
    def normalize_cells(items,label):
        if items is None:
            return set()
        if not isinstance(items,list) or not items:
            raise ValueError("emphasis.%s must be a non-empty list when provided"%label)
        result=set()
        for item in items:
            if (not isinstance(item,(list,tuple)) or len(item)!=2
                    or any(isinstance(v,bool) or not isinstance(v,int) for v in item)):
                raise ValueError("emphasis.%s entries must be [row, col] pairs"%label)
            r,c=item
            if not 1<=r<nrows or not 0<=c<ncols:
                raise ValueError("emphasis.%s cell [%d, %d] is out of range"%(label,r,c))
            result.add((r,c))
        return result
    best_rows=normalize(emphasis.get("best_rows"),"best_rows")
    second_rows=normalize(emphasis.get("second_rows"),"second_rows")
    best_cells=normalize_cells(emphasis.get("best_cells"),"best_cells")
    second_cells=normalize_cells(emphasis.get("second_cells"),"second_cells")
    if not (best_rows or best_cells):
        raise ValueError("emphasis needs best_rows or best_cells")
    if best_rows & second_rows or best_cells & second_cells:
        raise ValueError("best and second ranking must not overlap")
    use_rows=bool(best_rows or second_rows)
    use_cells=bool(best_cells or second_cells)
    if use_rows and use_cells:
        raise ValueError("row and cell ranking must not be mixed")
    return {"direction":direction,"metric":emphasis["metric"],
            "best_rows":best_rows,"second_rows":second_rows,
            "best_cells":best_cells,"second_cells":second_cells}

def replace_table(source,output,slide,name,expected_sha,table_id,data,font_pt=14,source_locator="",design_style=False,emphasis=None):
    source,output=Path(source).resolve(strict=True),Path(output).resolve()
    if source==output or output.exists():raise FileExistsError("Use a new output")
    if not re.fullmatch(r"[A-Za-z0-9_-]+",table_id) or not source_locator.strip():
        raise ValueError("Stable table ID and source locator required")
    if not isinstance(data,list) or len(data)<2 or not data[0] or any(not isinstance(r,list) or len(r)!=len(data[0]) or any(not isinstance(x,str) for x in r) for r in data):
        raise ValueError("Rectangular string data with header and body required")
    if not 0<font_pt<=400:raise ValueError("Invalid font size")
    ranking=_validate_emphasis(emphasis,data) if emphasis is not None else None
    p=Presentation(str(source))
    if not 1<=slide<=len(p.slides):raise ValueError("Invalid slide")
    page=p.slides[slide-1];matches=[s for s in page.shapes if s.name==name]
    if len(matches)!=1:raise ValueError("Ambiguous preview")
    target=matches[0]
    if target._element.tag!="{%s}pic"%P or fingerprint(target)!=expected_sha:
        raise ValueError("Expected unchanged picture preview")
    if target.rotation or min(target.width,target.height)<=0 or page._element.find("{%s}timing"%P) is not None:
        raise ValueError("Unsupported target geometry or animation")
    if any(s.name==table_id and s.shape_id!=target.shape_id for s in page.shapes):
        raise ValueError("Table ID collision")
    geometry=(target.left,target.top,target.width,target.height);part=str(page.part.partname).lstrip("/")
    with zipfile.ZipFile(source) as z:
        if len(z.namelist())!=len(set(z.namelist())) or z.testzip() or any(n.startswith("_xmlsignatures/") for n in z.namelist()):
            raise ValueError("Invalid or signed package")
    element,reason=table_from_cli(source,slide,table_id,geometry,data)
    g=page.shapes.add_table(len(data),len(data[0]),*geometry)
    writer="python-pptx"
    if element is not None:
        # Extract the independently verified native table payload; keep original
        # package geometry and local styling instead of the writer's other parts.
        tbl=element.find(".//{%s}tbl"%A)
        own=g._element.find(".//{%s}tbl"%A)
        own.getparent().replace(own,tbl)
        writer="OfficeCLI"
        g=next(s for s in page.shapes if s.shape_id==g.shape_id)
    g.name=table_id
    g.table.first_row=False;g.table.horz_banding=False
    # Academic three-line table: top/header/bottom rules only; no vertical
    # rules and no colored shading. Header bold marks table structure. Result
    # emphasis comes exclusively from a caller-supplied ranking manifest:
    # best = bold, second = underline. Without such evidence data runs stay
    # plain and the caller is told why via emphasis_status. Never infer a
    # ranking from colours, thresholds or cell positions.
    from pptx.oxml.ns import qn as _qn
    best_rows=ranking["best_rows"] if ranking else set()
    second_rows=ranking["second_rows"] if ranking else set()
    best_cells=ranking["best_cells"] if ranking else set()
    second_cells=ranking["second_cells"] if ranking else set()
    def set_line(tcPr, side, width):
        old=tcPr.find(_qn("a:"+side))
        if old is not None:tcPr.remove(old)
        el=etree.Element(_qn("a:"+side),nsmap={"a":A})
        if width is None:
            el.append(etree.SubElement(el,_qn("a:noFill")))
        else:
            el.set("w",str(width))
            fill=etree.SubElement(el,_qn("a:solidFill"))
            etree.SubElement(fill,_qn("a:srgbClr"),val="20242B")
        tcPr.append(el)
    tbl=g.table._tbl
    for ri,row in enumerate(data):
        for j,value in enumerate(row):
            c=g.table.cell(ri,j);c.text=value;c.fill.solid()
            c.fill.fore_color.rgb=RGBColor.from_string("FFFFFF")
            c.margin_left=c.margin_right=Pt(3);c.margin_top=c.margin_bottom=Pt(2)
            c.vertical_anchor=MSO_ANCHOR.MIDDLE
            para=c.text_frame.paragraphs[0];para.alignment=PP_ALIGN.LEFT if j==0 else PP_ALIGN.CENTER
            r=para.runs[0];r.font.name="Arial";r.font.size=Pt(font_pt)
            if ri==0:
                r.font.bold=True
                r.font.underline=False
            else:
                is_best=ri in best_rows or (ri,j) in best_cells
                is_second=ri in second_rows or (ri,j) in second_cells
                r.font.bold=is_best
                r.font.underline=is_second
            r.font.color.rgb=RGBColor.from_string("083F86" if ri==0 else "20242B")
            tcPr=c._tc.get_or_add_tcPr()
            for side in ("lnL","lnR"):
                set_line(tcPr,side,None)
            set_line(tcPr,"lnT",25400 if ri==0 else None)
            set_line(tcPr,"lnB",25400 if ri==len(data)-1 else 12700 if ri==0 else None)
    g._element.find("./{%s}nvGraphicFramePr/{%s}cNvPr"%(P,P)).set("id",str(target.shape_id))
    target_id=target.shape_id
    target._element.getparent().replace(target._element,g._element)
    xml=etree.tostring(page._element,encoding="UTF-8",xml_declaration=True,standalone=True)
    with tempfile.TemporaryDirectory() as td:
        temp=Path(td)/"verified.pptx"
        with zipfile.ZipFile(source) as a,zipfile.ZipFile(temp,"w") as b:
            for member in a.infolist():b.writestr(member,xml if member.filename==part else a.read(member.filename))
        m=[s for s in Presentation(str(temp)).slides[slide-1].shapes if s.name==table_id]
        if len(m)!=1 or m[0].shape_id!=target_id or not m[0].has_table or cells(m[0])!=data:
            raise ValueError("Native table verification failed")
        if (m[0].left,m[0].top,m[0].width,m[0].height)!=geometry:
            raise ValueError("Table geometry mismatch")
        with zipfile.ZipFile(source) as a,zipfile.ZipFile(temp) as b:
            if a.namelist()!=b.namelist() or b.testzip() or any(a.read(n)!=b.read(n) for n in a.namelist() if n!=part):
                raise ValueError("Unexpected package changes")
        with output.open("xb") as dst,temp.open("rb") as src:shutil.copyfileobj(src,dst)
    return {"id":table_id,"slide":slide,"source":source_locator,"writer":writer,"fallback_reason":reason,"cells":data,"status":"NATIVE_TABLE_STRUCTURE_ONLY",
            "emphasis_status":"EXPLICIT_RANKING" if ranking else "NO_RANKING_BASIS",
            "emphasis_counts":{"best":len(best_rows)+len(best_cells),
                               "second":len(second_rows)+len(second_cells)}}
