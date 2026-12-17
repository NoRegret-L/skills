"""Style-aware full Attention fixture; shares evidence, assets and native writers."""
from html import escape
from pathlib import Path
from pptx import Presentation
from qa_design import SLOTS,COMPONENT_ROLES,CHROME_FILL
from replace_equation import fingerprint
from shape_text import frame_text
from run_design_smoke import overlap,fill

# Short, evidence-equivalent titles preserve the claim at the fixed 36 pt.
EN_TITLES={3:"Recurrence limits parallelism",4:"Attention shortens paths",5:"Stacked encoder and decoder",
           6:"Scaling controls logit variance",7:"Heads use different subspaces",
           8:"Encoding supplies position",9:"Training vs. inference",
           10:"Translation gains at lower cost",11:"Ablations isolate model effects",
           12:"Short paths, quadratic cost"}

def render_design(source,theme,font,pages,formulas,tables,figures,language,emphasis):
    css=theme+"""
body{font-family:FONT,sans-serif}
.slide[data-layout="cover"],.slide[data-layout="contents"]{padding:90px 105px}
.cover-hero{margin:155px 0 0;padding:55px 30px;background:var(--brand-blue);color:white;text-align:center}
.cover-hero h1{margin:0;line-height:1.12;font-weight:700}
.cover-copy{margin:70px auto 0;text-align:center;max-width:1530px}
.cover-copy p{margin:0 0 36px;line-height:1.4}
.contents-title{margin:0 0 70px;text-align:center;color:#000}
.outline{max-width:1520px;margin:auto}
.outline p{margin:0 0 58px;line-height:1.4}
.chapter{color:var(--academic-blue);font-weight:700}

.fixture-body{display:flex!important;align-items:center;gap:48px}
.copy{flex:1;min-width:0;line-height:1.35}
.copy p{margin:0 0 30px}.copy p:last-child{margin-bottom:0}
.side .copy p,.formula-page .copy p{margin-bottom:20px}
.fig{width:700px;height:auto;max-width:46%;max-height:750px;object-fit:contain;flex:none}
.arch{width:auto;height:750px;max-width:46%;object-fit:contain}
.math{display:block;max-width:100%;height:auto;margin:16px auto}
""".replace("FONT",font)
    html=['<!doctype html><html lang="'+("zh-CN" if language=="zh" else "en")+'"><meta charset="utf-8"><style>'+css+'</style><body>']
    expectations=[];plans=[]
    for i,(original_title,section,locator,paras) in enumerate(pages,1):
        title=EN_TITLES.get(i,original_title) if language=="en" else original_title
        is_ref=(i==len(pages))
        layout="cover" if i==1 else "contents" if i==2 else "references" if is_ref else "body"
        kind="side" if i in (5,6,10,11) else "formula-page" if i in (7,8) else ""
        reference_text=" · ".join(["Vaswani et al., NeurIPS 2017 · Attention Is All You Need",title,*paras])
        labels={} if i<3 else ({"title":title} if is_ref else {"number":f"{i-2:02}","title":title,"section":section,"page":f"{i-2:02}"})
        plan={"layout":layout,"brand":"none","labels":labels,"text_roles":[]}
        def add_text(role,text):
            plan["text_roles"].append((role,text))
        html.append(f'<section class="slide {kind} {language}" data-pptx-slide data-layout="{layout}" data-brand="none" data-slide-id="s{i:02}">')
        if layout=="cover":
            html.append(f'<div class="cover-hero"><h1 data-style-role="cover">{escape(title)}</h1></div><div class="cover-copy">')
            add_text("cover",title)
        elif layout=="contents":
            html.append(f'<h1 class="contents-title" data-style-role="title">{escape(title)}</h1><div class="outline">')
            add_text("title",title)
        elif layout=="references":
            html.append(f'<h1 data-style-role="title">{escape(title)}</h1>')
        else:
            for slot in ("number_bg","number","title","section","header_rule"):
                if slot in labels:
                    html.append(f'<div data-component="{slot}" data-style-role="{COMPONENT_ROLES[slot]}">{escape(labels[slot])}</div>')
                else:html.append(f'<div data-component="{slot}"></div>')
            html.append('<div data-component="body" class="slide-body fixture-body"><div class="copy">')
        if layout!="references":
            for j,t in enumerate(paras,1):
                role="secondary" if i==1 and j==1 else "body"
                content=escape(t)
                if language=="zh":
                    for phrase,em in emphasis.items():
                        content=content.replace(escape(phrase),f'<span class="emphasis-{em}">{escape(phrase)}</span>')
                prefix=f'<span class="chapter">{j:02}　</span>' if i==2 else ""
                html.append(f'<p data-style-role="{role}" data-source-id="s{i:02}-p{j}">{prefix}{content}</p>')
                add_text(role,f"{j:02}　{t}" if i==2 else t)
            for e in formulas:
                if e["slide"]==i:
                    html.append(f'<img class="math" data-style-role="equation" style="width:{e["preview_width_px"]}px" data-equation-id="{e["id"]}" src="{e["asset"]}" alt="{escape(e["latex"],quote=True)}">')
            html.append('</div>')
            if i in (5,6):
                f=figures[i-5]
                html.append(f'<img class="fig {"arch" if i==5 else ""}" data-source-id="fig-{i}" src="{f["asset"]}" alt="{escape(f["source"])}">')
            for t in tables:
                if t["slide"]==i:
                    html.append(f'<img class="fig" data-style-role="table" data-source-id="{t["id"]}" src="{t["asset"]}" alt="{escape(t["source"])}" style="width:690px">')
        if layout=="body":
            html.append('</div><div data-component="footer_rule"></div>')
            html.append(f'<div data-component="page" data-style-role="page">{escape(labels["page"])}</div>')
        elif layout=="references":
            html.append(f'<p data-style-role="references">{escape(reference_text)}</p>')
            add_text("references",reference_text)
        else:
            pass
        html.append('</section>')
        expectations.append({"text":[title,*paras],"equations":[e["id"] for e in formulas if e["slide"]==i]})
        plan["equations"]=[e["id"] for e in formulas if e["slide"]==i]
        plan["tables"]=[t["id"] for t in tables if t["slide"]==i]
        plans.append(plan)
    html.append('</body></html>')
    (source/"deck.html").write_text("\n".join(html),encoding="utf-8")
    return expectations,plans

def map_design(deck,plans):
    """Match approved text and fixed-region identities, never observed font sizes."""
    p=Presentation(str(deck));specs=[]
    if len(p.slides)!=len(plans):raise ValueError("Slide count mismatch")
    for i,(slide,plan) in enumerate(zip(p.slides,plans),1):
        spec={"layout":plan["layout"],"brand":plan["brand"],"roles":{},"components":{},"fingerprints":{},"text":plan["labels"]}
        used=set()
        def unique(candidates,role):
            if len(candidates)!=1:raise ValueError(f"Slide {i}: missing/ambiguous {role}: {[s.name for s in candidates]}")
            sh=candidates[0]
            if sh.name in used:raise ValueError("Duplicate mapping "+sh.name)
            used.add(sh.name)
            return sh
        def bind(slot,candidates):
            sh=unique(candidates,slot);spec["components"][slot]=sh.name;spec["fingerprints"][sh.name]=fingerprint(sh)
            if slot in COMPONENT_ROLES:spec["roles"][sh.name]=COMPONENT_ROLES[slot]
        for slot,txt in plan["labels"].items():
            bind(slot,[s for s in slide.shapes if frame_text(s)==txt and overlap(s,slot)])
        if plan["layout"]=="body":
            for slot,color in CHROME_FILL.items():
                bind(slot,[s for s in slide.shapes if fill(s)==color and overlap(s,slot) and not frame_text(s).strip()])
        def norm(t):return "".join(t.split())
        for role,txt in plan["text_roles"]:
            candidates=[s for s in slide.shapes if norm(frame_text(s))==norm(txt) and s.name not in used and (plan["layout"]!="body" or overlap(s,"body"))]
            sh=unique(candidates,role+" "+txt);spec["roles"][sh.name]=role
        for role,ids in (("equation",plan["equations"]),("table",plan["tables"])):
            for name in ids:
                sh=unique([s for s in slide.shapes if s.name==name],role+" "+name);spec["roles"][sh.name]=role
        specs.append(spec)
    return {"slides":specs}
