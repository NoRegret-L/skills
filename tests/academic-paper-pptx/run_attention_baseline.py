#!/usr/bin/env python3
"""Complete representative Attention narrative; real conversion + OMML mapping.
Not a claim of visual parity; inspect every rendered page before release.
"""
import argparse
from hashlib import sha256
from html import escape
from PIL import Image
from attention_zh import PAGES_ZH, TABLES_ZH, EMPHASIS_ZH
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import fitz
from playwright.sync_api import sync_playwright
from pptx import Presentation

HERE=Path(__file__).resolve().parent
SKILL=HERE.parents[1]/"skills/academic-paper-pptx"
sys.path.insert(0,str(SKILL/"scripts"))
from deck_state import capture, freeze, save_new
from export_deck import export
from qa_html import check, measured_image_geometry
from qa_design import html_check,pptx_check
from align_design_chrome import align
from attention_design import render_design,map_design
from map_converted_images import locate, locate_figure, convert_math, convert_tables, restore_figures
from table_style import table_preview_html, emphasis_manifest
from table_style import verify_table_emphasis
from replace_table import cells
from deliver_deck import deliver


def table_emphasis_for(tid, data):
    """Paper-grounded BLEU ranking from NeurIPS 2017 Tables 2 and 3.

    The metric definition (BLEU, higher is better) and the exact values come
    from the supplied Attention paper. No colour, threshold or position is
    used to infer a winner. Ties are listed explicitly.
    """
    # Explicit cell coordinates from the paper's BLEU tables (higher is better).
    # Cell-level avoids column ambiguity (Table 2 has two BLEU columns).
    if tid == "tbl-translation":
        best_cells, second_cells = [[2, 1], [2, 2]], [[1, 1], [1, 2]]
    elif tid == "tbl-ablation":
        best_cells, second_cells = [[3, 1], [4, 1]], [[6, 1]]
    else:
        return None
    return {"metric": "BLEU", "direction": "higher",
            "best_cells": best_cells, "second_cells": second_cells}

# Formal NeurIPS 2017 version, not revised arXiv. Coordinates normalized from
# the original page image, preserving diagram and labels; caption is separately cited.
FIGURES=[("architecture",2,(0.30,0.085,0.70,0.505),"Figure 1, p.3"),
         ("attention",3,(0.23,0.08,0.78,0.32),"Figure 2, p.4")]
EQUATIONS=[
 (6,"eq-attention",r"\operatorname{Attention}(Q,K,V)=\operatorname{softmax}\left(\frac{QK^\top}{\sqrt{d_k}}\right)V","§3.2.1 Eq. (1)"),
 (7,"eq-multihead",r"\operatorname{MultiHead}(Q,K,V)=\operatorname{Concat}(\operatorname{head}_1,\ldots,\operatorname{head}_h)W^O","§3.2.2, unnumbered"),
 (8,"eq-sine",r"PE_{(pos,2i)}=\sin\left(\frac{pos}{10000^{2i/d_{\mathrm{model}}}}\right)","§3.5, unnumbered"),
 (8,"eq-cosine",r"PE_{(pos,2i+1)}=\cos\left(\frac{pos}{10000^{2i/d_{\mathrm{model}}}}\right)","§3.5, unnumbered"),
]
TABLES=[
 (10,"tbl-translation","§6.1 Table 2, selected Transformer rows",
  [["Model","EN–DE","EN–FR"],["Base","27.3","38.1"],["Big","28.4","41.0"]]),
 (11,"tbl-ablation","§6.2 Table 3, selected head and position rows (dev BLEU)",
  [["Variant","BLEU"],["1 head","24.9"],["4 heads","25.5"],["8 heads (base)","25.8"],["16 heads","25.8"],["32 heads","25.4"],["Learned positions","25.7"]]),
]
PAGES=[
 ("Attention Is All You Need","Overview","Abstract, NeurIPS 2017",["Vaswani et al. | Neural Information Processing Systems 2017","Research question: can attention replace sequence-aligned recurrence and convolution?"]),
 ("Presentation outline","Overview","Sections 1–6",["Motivation and architectural hypothesis","Encoder–decoder architecture and attention mechanisms","Position representation, training and evaluation","Results, ablation and limitations"]),
 ("Recurrence constrains parallel computation","Motivation","§1–2",["A recurrent state depends on the preceding state, restricting training parallelism across positions.","Convolutional paths between distant tokens grow with distance or depth.","The proposed alternative uses attention for direct interactions among positions."]),
 ("Attention connects distant positions directly","Method","§3, §4 and Table 1",["The encoder computes representations in parallel; the decoder predicts output tokens autoregressively.","Self-attention needs one sequential operation per layer and a constant maximum path length.","Full self-attention has quadratic dependence on sequence length; this is a cost, not a universal speedup."]),
 ("The encoder and decoder use stacked attention","Method","§3.1, Figure 1",["Both stacks contain six layers in the base configuration.","Encoder layers combine self-attention and position-wise feed-forward networks.","Decoder layers add masked self-attention and attention over encoder outputs."]),
 ("Scaling prevents large dot-product logits","Mechanism","§3.2.1, Figure 2 and Eq. (1)",["Queries and keys produce similarity logits; softmax creates weights for the values.","Under the paper's independent unit-variance assumption, dot-product variance grows with key dimension.","Dividing by the square root of key dimension counteracts that growth."]),
 ("Multiple heads attend in different subspaces","Mechanism","§3.2.2–3.2.3",["Learned projections form separate query, key and value representations.","Eight heads operate in parallel in the base model; each uses 64-dimensional keys and values.","Concatenation and output projection combine the heads."]),
 ("Sinusoidal encoding supplies order information","Mechanism","§3.3–3.5",["Attention alone lacks sequence-order information; the position signal is added to embeddings.","Different sinusoidal frequencies describe positions, with fixed offsets expressible as linear transformations.","The feed-forward network is applied independently at each position."]),
 ("Training and inference have different dependencies","Training","§5.1–5.4, §6.1",["Training uses shifted target tokens and causal masking; the model cannot use future target tokens.","Base model: 100,000 steps on eight P100 GPUs; big model: 300,000 steps.","Inference generates successive tokens with beam search; it is not fully parallel across output positions."]),
 ("Translation improves at lower reported training cost","Results","§6.1, Table 2",["The big model reaches 28.4 BLEU on EN–DE and 41.0 on EN–FR in the conference version.","For EN–DE, reported cost is 2.3 × 10¹⁹ FLOPs for the big Transformer.","The comparison is specific to the paper's benchmark and training-cost estimates."]),
 ("Ablations distinguish heads and positional encoding","Results","§6.2, Table 3",["The authors report that a single head is 0.9 BLEU below the best head setting.","Too many heads also reduce performance in the tested configuration.","Learned and sinusoidal positions give nearly identical results in this evaluation."]),
 ("Direct interactions trade path length for quadratic cost","Conclusion","§4, §7 and Appendix",["Evidence supports attention-based sequence transduction on the tested translation tasks.","The paper proposes restricted attention for very long sequences as future work.","Interpretation: short interaction paths do not remove the autoregressive decoding dependency."]),
]
def sha(p): return sha256(Path(p).read_bytes()).hexdigest()

def mathjax_preview(engine_dir, latex, font_px, dest):
    """Render LaTeX to a local preview PNG with the pinned MathJax 4 engine.

    MathJax is a preview-only dependency. The canonical LaTeX stays in the
    equation manifest and is exported to native OfficeMath separately, so no
    raster formula can become a delivery artifact.
    """
    engine_dir = Path(engine_dir).resolve(strict=True)
    script = engine_dir / "tex-svg.js"
    if not script.is_file():
        raise ValueError("MathJax 4 tex-svg.js missing under preview engine")
    config = r"window.MathJax={tex:{inlineMath:[['\(','\)']]},svg:{fontCache:'local'}};"
    body = r'\[' + latex.replace('<', '&lt;') + r'\]'
    temp = dest.with_suffix('.html')
    temp.write_text('<!doctype html><meta charset="utf-8"><style>body{margin:0;background:white}#math{display:inline-block;font-size:' + str(font_px) + 'px;padding:12px;color:#000}</style><script>' + config + '</script><script src="' + script.as_uri() + '"></script><div id="math">' + body + '</div>', encoding='utf-8')
    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            page = browser.new_page(device_scale_factor=2)
            page.goto(temp.as_uri())
            page.wait_for_function("document.querySelector('#math mjx-container')!==null", timeout=60000)
            page.evaluate("document.fonts.ready")
            page.locator('#math').screenshot(path=str(dest))
        finally:
            browser.close()
    temp.unlink()


def prepare(source,paper,preview_engine,language='en',design_system=False):
    pages,tables_spec=(PAGES_ZH,TABLES_ZH) if language=='zh' else (PAGES,TABLES)
    font='Noto Sans CJK SC' if language=='zh' else 'Arial'
    source.mkdir();assets=source/"assets";assets.mkdir()
    figures=[]
    with fitz.open(paper) as doc:
        if len(doc)!=11 or "Attention Is All You Need" not in doc[0].get_text():
            raise ValueError("Unexpected conference PDF")
        for name,page,bounds,locator in FIGURES:
            p=doc[page];w,h=p.rect.width,p.rect.height
            clip=fitz.Rect(bounds[0]*w,bounds[1]*h,bounds[2]*w,bounds[3]*h)
            dest=assets/(name+".png");p.get_pixmap(matrix=fitz.Matrix(3,3),clip=clip,alpha=False).save(dest)
            figures.append({"asset":"assets/"+dest.name,"asset_sha256":sha(dest),"source":locator,
                            "paper_sha256":sha(paper),"clip_pdf_points":list(clip),"page":page+1})
    # MathJax 4 produces only a local static preview; canonical LaTeX stays in
    # the equation manifest and is exported to native OfficeMath separately.
    # Each preview is one source image for the converter's exact screenshot binding.
    formulas=[]
    for slide,eid,latex,locator in EQUATIONS:
        dest=assets/(eid+".png")
        mathjax_preview(preview_engine,latex,42 if design_system else 48,dest)
        formulas.append({"preview_width_px":Image.open(dest).width/2,"slide":slide,"id":eid,"latex":latex,"source":locator,"asset":"assets/"+dest.name,"asset_sha256":sha(dest),"size_pt":21 if design_system else 24,"color":"000000"})
    tables=[]
    for slide,tid,locator,data in tables_spec:
        # One SSOT: HTML preview and native PPTX share the three-line style and
        # the explicit, paper-grounded BLEU ranking (higher is better). No
        # blue header / grey banding leftovers.
        emphasis = table_emphasis_for(tid, data)
        markup = table_preview_html(data, 36 if design_system else 28, font, emphasis)
        temp=assets/(tid+".html");dest=assets/(tid+".png")
        temp.write_text(markup, encoding="utf-8")
        with sync_playwright() as p:
            browser=p.chromium.launch();page=browser.new_page(device_scale_factor=2)
            page.goto(temp.as_uri());page.evaluate("document.fonts.ready");page.locator("table").screenshot(path=str(dest));browser.close()
        tables.append({"slide":slide,"id":tid,"source":locator,"cells":data,"asset":"assets/"+dest.name,"asset_sha256":sha(dest),"semantic_html":"assets/"+temp.name,"font_pt":18 if design_system else 19,"design_style":design_system,"emphasis":emphasis})
    theme=(SKILL/"references/academic-theme.css").read_text()
    if design_system:
        expectations,plans=render_design(source,theme,font,pages,formulas,tables,figures,language,EMPHASIS_ZH)
        manifest={"language":language,"paper_url":"https://proceedings.neurips.cc/paper_files/paper/2017/file/3f5ee243547dee91fbd053c1c4a845aa-Paper.pdf","paper_sha256":sha(paper),"figures":figures,"equations":formulas,"tables":tables,"slides":expectations,"design_plans":plans}
        (source/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
        return manifest
    css=theme+"""
body{margin:0;font-family:FONT,sans-serif}
.slide{width:1920px;height:1080px;padding:66px 90px;display:flex;flex-direction:column}
.head{height:92px;display:flex;align-items:center;border-bottom:3px solid #083f86;gap:25px;flex:none}
.slide-number{font-size:42px}.slide-title{font-size:54px;margin:0}
.section{margin-left:auto;font-size:28px;color:#083f86}
.body{display:flex;gap:48px;align-items:center;padding:35px 0;flex:1;min-height:0}
.copy{flex:1;min-width:0;font-size:48px;line-height:1.4}
p{margin:0 0 36px}p:last-child{margin-bottom:0}
.fig{width:700px;height:auto;max-width:46%;max-height:730px;object-fit:contain;flex:none}
.arch{width:auto;height:730px;max-width:46%;object-fit:contain}
.math{display:block;max-width:100%;height:auto;margin:20px auto}
.footer{border-top:2px solid #d8dee8;padding-top:15px;display:flex;justify-content:space-between;font-size:28px;color:#687386;flex:none}
.cover .head{height:auto;display:block;margin-top:145px;background:#083f86;border:0;padding:64px 45px;text-align:center}
.cover .slide-title{color:#fff;font-size:85px}
.cover .body{align-items:center;text-align:center;padding:35px 60px}
.cover .copy{font-size:52px}
.contents .head{justify-content:center;height:145px}
.contents .slide-title{font-size:76px}
.contents .body{padding:55px 100px}
.contents .copy{font-size:54px}
.contents p{margin:0 0 64px}
.contents .chapter{color:#083f86;font-weight:bold}
.side .copy{font-size:40px;line-height:1.37}
.side p{margin-bottom:28px}
.formula-page .copy{font-size:40px;line-height:1.35}
.formula-page p{margin-bottom:22px}
.zh .copy{font-size:46px}
.zh.side .copy,.zh.formula-page .copy{font-size:38px}
.zh.contents .copy{font-size:54px}
""".replace("FONT",font)
    html=['<!doctype html><html lang="'+('zh-CN' if language=='zh' else 'en')+'"><meta charset="utf-8"><style>'+css+'</style><body>']
    expectations=[]
    for i,(title,section,locator,paras) in enumerate(pages,1):
        h=escape
        kind="cover" if i==1 else "contents" if i==2 else "side" if i in (5,6,10,11) else "formula-page" if i in (7,8) else ""
        html.append(f'<section class="slide {kind} {language}" data-pptx-slide data-slide-id="s{i:02}"><header class="head">')
        if i in (1,2):
            html.append(f'<h1 class="slide-title">{h(title)}</h1>')
        else:
            html.append(f'<span class="slide-number">{i:02}</span><h1 class="slide-title">{h(title)}</h1><span class="section">{h(section)}</span>')
        html.append('</header><div class="body"><div class="copy">')
        for j,t in enumerate(paras,1):
            prefix=f'<span class="chapter">{j:02}　</span>' if i==2 else ""
            content=h(t)
            if language=="zh":
                for phrase,role in EMPHASIS_ZH.items():
                    content=content.replace(h(phrase),f'<span class="emphasis-{role}">{h(phrase)}</span>')
            html.append(f'<p data-source-id="s{i:02}-p{j}">{prefix}{content}</p>')
        equations=[e for e in formulas if e["slide"]==i]
        for e in equations:
            html.append(f'<img class="math" style="width:{e["preview_width_px"]}px" data-equation-id="{e["id"]}" src="{e["asset"]}" alt="{h(e["latex"],quote=True)}">')
        html.append('</div>')
        if i in (5,6):
            f=figures[i-5]
            html.append(f'<img class="fig {"arch" if i==5 else ""}" data-source-id="fig-{i}" src="{f["asset"]}" alt="{h(f["source"])}">')
        for t in tables:
            if t["slide"]==i:
                html.append(f'<img class="fig" data-source-id="{t["id"]}" src="{t["asset"]}" alt="{h(t["source"])}" style="width:690px">')
        html.append(f'</div><footer class="footer"><span>{h(locator)}</span><span>{i:02}</span></footer></section>')
        expectations.append({"text":[title,*paras],"equations":[e["id"] for e in equations]})
    html.append('</body></html>')
    (source/"deck.html").write_text("\n".join(html),encoding="utf-8")
    manifest={"language":language,"paper_url":"https://proceedings.neurips.cc/paper_files/paper/2017/file/3f5ee243547dee91fbd053c1c4a845aa-Paper.pdf","paper_sha256":sha(paper),"figures":figures,"equations":formulas,"tables":tables,"slides":expectations}
    (source/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    return manifest

def run(converter,paper,preview_engine,output,language='en',design_system=False):
    output=Path(output).resolve()  # deliver() owns creation of the output directory
    source=output/"source";manifest=prepare(source,paper,preview_engine,language,design_system)
    receipt=output/"fixture-receipt.json"
    save_new(receipt,freeze(source,capture(source),"CI fixture only; not user approval"))
    # Browser-measured source geometry makes per-image identity a real check.
    measured=measured_image_geometry(source/"deck.html")
    def align_fn(deck,m,ws):
        style=map_design(deck,m["design_plans"])
        aligned=ws/"aligned.pptx";r=align(deck,aligned,style)
        return aligned,{"style":style,"alignment":r}
    report=deliver(source,receipt,converter,output,manifest,"CI fixture approval",
                   measured_geometry=measured,
                   align_fn=align_fn if design_system else None,
                   figure_slides=(5,6),
                   expected_equations=manifest["equations"],
                   expected_tables=manifest["tables"],
                   extra_html_checks=((lambda p: html_check(p)) if design_system else ()))
    # Real-baseline assertions on the delivered file, not on intermediates.
    final=Path(report["final"]);deck=Presentation(str(final))
    for t in manifest["tables"]:
        sh=[s for s in deck.slides[t["slide"]-1].shapes if s.name==t["id"] and s.has_table]
        if len(sh)!=1:raise ValueError("Native table missing: "+t["id"])
        if t.get("emphasis"):
            v=verify_table_emphasis(sh[0],dict(t["emphasis"],cells=t["cells"]))
            if v["status"]!="PASS":raise ValueError("Table emphasis mismatch: "+json.dumps(v))
    print(json.dumps({"status":"PASS_BASELINE_STRUCTURAL_AND_RENDER_ONLY","language":language,
        "design_system":design_system,"pages":report["slides"],
        "equations":len(manifest["equations"]),"original_figures":len(manifest["figures"]),
        "rendered_text":report.get("rendered_text"),"formula_visibility":report.get("formula_visibility"),
        "renderer":report.get("renderer"),"visual_review":"PENDING",
        "native_tables":len(manifest["tables"]),"table_parity":"STRUCTURAL_COUNT_CONTENT_AND_EMPHASIS"},
        ensure_ascii=False))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("converter","paper","output"):p.add_argument("--"+k,required=True)
    p.add_argument("--preview-engine",dest="preview_engine")
    p.add_argument("--katex",dest="legacy_katex",help="Deprecated KaTeX path; MathJax is the V4.1 preview engine")
    p.add_argument("--language",choices=("en","zh"),default="en")
    p.add_argument("--design-system",action="store_true",help="Exercise strict five-size design with full fixture")
    a=p.parse_args()
    engine=a.preview_engine or a.legacy_katex
    if not engine:p.error("--preview-engine <mathjax dir> is required")
    run(a.converter,a.paper,engine,a.output,a.language,a.design_system)
