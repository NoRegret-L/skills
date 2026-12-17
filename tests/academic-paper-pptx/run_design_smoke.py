#!/usr/bin/env python3
"""Real converter regression for default chrome and flexible content."""
import argparse
from html import escape
from hashlib import sha256
from PIL import Image,ImageDraw
import json
from pathlib import Path
import sys
from pptx import Presentation
HERE=Path(__file__).resolve().parent
SKILL=HERE.parents[1]/"skills/academic-paper-pptx"
sys.path.insert(0,str(SKILL/"scripts"))
from qa_design import SLOTS,CHROME_FILL,COMPONENT_ROLES,CANVAS,html_check,pptx_check
from qa_html import check
from deck_state import capture,freeze,save_new
from export_deck import export
from replace_equation import fingerprint
from shape_text import frame_text
from map_converted_images import locate
from restore_design_logo import restore
from align_design_chrome import align
from normalize_flat import normalize
from qa_pptx_objects import inspect
from check_rendered_math import render_pdf
from qa_rendered_text import inspect as inspect_rendered

PAGES=[
    ({"title":"注意力连接远距离位置","section":"核心机制","source":"Vaswani et al., 2017 · §4","number":"01","page":"01"},
     [("body","自注意力缩短位置之间的交互路径。"),("secondary","全局注意力的计算量随序列长度呈二次增长。")]),
    ({"title":"Attention links distant tokens","section":"Method","source":"Vaswani et al., 2017 · §3","number":"02","page":"02"},
     [("body","The encoder uses self-attention."),("secondary","The decoder generates output autoregressively.")])
]

def make_source(path):
    path.mkdir()
    # Synthetic rectangular mark only: no private school artwork in public CI.
    mark=Image.new("RGB",(240,160),"white")
    draw=ImageDraw.Draw(mark);draw.rectangle((12,12,227,147),outline="#103A84",width=8)
    draw.polygon([(72,118),(120,34),(168,118)],fill="#103A84")
    mark.save(path/"fixture-logo.png")
    css=(SKILL/"references/academic-theme.css").read_text()
    html=['<!doctype html><html><meta charset="utf-8"><style>'+css+'</style><body>']
    for i,(labels,body) in enumerate(PAGES,1):
        html.append(f'<section class="slide academic-page" data-pptx-slide data-layout="body" data-brand="authorized" data-slide-id="s{i}">')
        for slot in SLOTS:
            if slot=="logo":
                html.append('<img data-component="logo" src="fixture-logo.png" alt="Synthetic authorized CI mark">');continue
            if slot in labels:
                klass=' class="slide-title"' if slot=="title" else ""
                html.append(f'<div data-component="{slot}" data-style-role="{COMPONENT_ROLES[slot]}"{klass}>{escape(labels[slot])}</div>')
            elif slot=="body":
                style="display:flex;flex-direction:column;justify-content:center;gap:40px" if i==1 else "display:grid;grid-template-columns:1fr 1fr;gap:60px;align-items:center"
                html.append(f'<div data-component="body" class="slide-body" style="{style}">')
                for role,txt in body:html.append(f'<p data-style-role="{role}" data-source-id="s{i}-{role}">{escape(txt)}</p>')
                html.append('</div>')
            else:html.append(f'<div data-component="{slot}"></div>')
        html.append('</section>')
    html.append('</body></html>')
    (path/"deck.html").write_text("\n".join(html),encoding="utf-8")

def overlap(sh,slot):
    x,y,w,h=[v*CANVAS["emu_per_px"] for v in SLOTS[slot]]
    return sh.left<x+w and sh.left+sh.width>x and sh.top<y+h and sh.top+sh.height>y

def fill(sh):
    try:return str(sh.fill.fore_color.rgb)
    except (AttributeError,ValueError,TypeError):return None

def map_actual(deck,logo_names,logo_sha):
    p=Presentation(str(deck));specs=[];expected=[]
    if len(p.slides)!=len(PAGES):raise ValueError("Unexpected number of slides")
    for i,(slide,(labels,body)) in enumerate(zip(p.slides,PAGES),1):
        spec={"layout":"body","brand":"authorized","logo_sha256":logo_sha,"roles":{},"components":{},"fingerprints":{},"text":labels}
        def bind(slot,candidates):
            if len(candidates)!=1:raise ValueError(f"Ambiguous or missing {slot}: {[s.name for s in candidates]}")
            sh=candidates[0];spec["components"][slot]=sh.name;spec["fingerprints"][sh.name]=fingerprint(sh)
            if slot in COMPONENT_ROLES:spec["roles"][sh.name]=COMPONENT_ROLES[slot]
        bind("logo",[s for s in slide.shapes if s.name==logo_names[i]])
        for slot,txt in labels.items():
            bind(slot,[s for s in slide.shapes if s.has_text_frame and frame_text(s)==txt and overlap(s,slot)])
        for slot,color in CHROME_FILL.items():
            bind(slot,[s for s in slide.shapes if fill(s)==color and overlap(s,slot) and not(s.has_text_frame and frame_text(s).strip())])
        for role,txt in body:
            candidates=[s for s in slide.shapes if s.has_text_frame and " ".join(frame_text(s).split())==" ".join(txt.split()) and overlap(s,"body")]
            if len(candidates)!=1:raise ValueError("Missing/ambiguous authored body: "+txt)
            spec["roles"][candidates[0].name]=role
        specs.append(spec)
        expected.append({"text":list(labels.values())+[txt for _,txt in body],"equations":[]})
    return {"slides":specs},{"slides":expected}

def run(converter,output):
    output=Path(output).resolve();output.mkdir(parents=True,exist_ok=False)
    source=output/"source";make_source(source)
    design_html=html_check(source/"deck.html")
    layout_html=check(source/"deck.html")
    (output/"html-design.json").write_text(json.dumps(design_html,ensure_ascii=False,indent=2))
    (output/"html-layout.json").write_text(json.dumps(layout_html,ensure_ascii=False,indent=2))
    for report in (design_html,layout_html):
        if report["issues"]:raise ValueError(json.dumps(report,ensure_ascii=False))
    receipt=output/"receipt.json";save_new(receipt,freeze(source,capture(source),"CI fixture only"))
    candidate=Path(export(source,receipt,converter,output/"export")["candidate"])
    measure=candidate.parent/"candidate_audit"/"_cache"/"measurements.json"
    if not measure.is_file(): measure=None
    working=candidate.parent/"source";asset=source/"fixture-logo.png"
    digest=sha256(asset.read_bytes()).hexdigest()
    logo_names={};logo_report=[];current=candidate
    lx,ly,lw,lh=[v*CANVAS["emu_per_px"] for v in SLOTS["logo"]]
    for i in range(1,len(PAGES)+1):
        m=locate(current,measure,working,i,"fixture-logo.png",digest,geometry=(lx,ly,lw,lh))
        out=output/f"logo-{i}.pptx"
        logo_report.append(restore(current,out,i,m["name"],m["xml_sha256"],asset,digest))
        logo_names[i]=m["name"];current=out
    candidate=current
    manifest,expected=map_actual(candidate,logo_names,digest)
    (output/"style.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
    aligned=output/"aligned.pptx";a=align(candidate,aligned,manifest)
    final=output/"final.pptx";normalize(aligned,final)
    design=pptx_check(final,manifest);native=inspect(final,expected,flat_style=True)
    pdf=render_pdf(final,output)
    rendered=inspect_rendered(pdf,expected)
    result={"logo_restoration":logo_report,"alignment":a,"design":design,"native":native,"rendered":rendered}
    (output/"report.json").write_text(json.dumps(result,ensure_ascii=False,indent=2))
    if any(r["issues"] for r in (design,native,rendered)):raise RuntimeError("Real design smoke failed: "+json.dumps(result,ensure_ascii=False))
    print(json.dumps({"status":"PASS_REAL_DESIGN_SMOKE_ONLY","slides":len(PAGES),"visual_review":"PENDING"}))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--converter",required=True);p.add_argument("--output",required=True)
    a=p.parse_args();run(a.converter,a.output)
