#!/usr/bin/env python3
"""Strict default academic design checks; never modifies source or PPTX."""
import argparse
import json
from pathlib import Path
from fractions import Fraction
from hashlib import sha256

TOKENS=json.loads((Path(__file__).resolve().parents[1]/"references/design-tokens.json").read_text(encoding="utf-8"))
ROLES=TOKENS["font_pt"]
SLOTS=TOKENS["slots"]
CANVAS=TOKENS["canvas"]
COMPONENT_ROLES={"number":"number","title":"title","section":"section","page":"page"}
REQUIRED=set(SLOTS)-{"logo"}
CHROME_FILL={"number_bg":"103A84","header_rule":"103A84","footer_rule":"D8DEE8"}
CHROME_TEXT={"number":"FFFFFF","title":"000000","section":"083F86","page":"687386"}
VALID_LAYOUTS=("body","cover","contents","divider","references")

HTML_CHECK="""(contract) => {
 const issues=[], slides=[...document.querySelectorAll('.slide')], brands=new Set();
 const roles=contract.font_pt, slots=contract.slots, labels={number:'number',title:'title',section:'section',page:'page'};
 let number=0, referenceSlides=0;
 if(!('references' in roles))issues.push('tokens: missing references role');
 const fail=(id,reason)=>issues.push(id+': '+reason);
 if(!slides.length)issues.push('No slides');
 for(const s of slides){
  const id=s.dataset.slideId||'(missing ID)',layout=s.dataset.layout,r=s.getBoundingClientRect();
  if(r.width!==contract.canvas.width_px||r.height!==contract.canvas.height_px)fail(id,'Wrong design canvas');
  if(!['body','cover','contents','divider','references'].includes(layout))fail(id,'Explicit layout required');
  const walker=document.createTreeWalker(s,NodeFilter.SHOW_TEXT);
  for(let t=walker.nextNode();t;t=walker.nextNode()){
   if(!t.textContent.trim())continue;
   const p=t.parentElement;
   if(p.closest('style,script,template'))continue;
   const role=p.closest('[data-style-role]');
   if(!role||!s.contains(role)||!(role.dataset.styleRole in roles)){fail(id,'Unclassified text: '+t.textContent.trim().slice(0,40));continue;}
   // MathJax 4's internal script sizes implement math typography. The explicitly
   // marked equation container still needs the approved base font size.
   const measured=role.dataset.styleRole==='equation'&&p.closest('.MathJax, mjx-container, mjx-container[jax="SVG"]')?role:p;
   if(parseFloat(getComputedStyle(measured).fontSize)!==2*roles[role.dataset.styleRole])fail(id,'Wrong size for '+role.dataset.styleRole+': '+t.textContent.trim().slice(0,40));
  }
  for(const n of s.querySelectorAll('[data-style-role]')){
   const role=n.dataset.styleRole;
   if(!(role in roles)||parseFloat(getComputedStyle(n).fontSize)!==2*roles[role])fail(id,'Wrong role base size: '+role);
  }
  if(layout==='references'){
   referenceSlides++;
   const refs=[...s.querySelectorAll('[data-style-role="references"]')];
   if(refs.length!==1)fail(id,'Expected exactly one references role');
   else{
    if(!refs[0].textContent.trim())fail(id,'Empty references text');
    if(parseFloat(getComputedStyle(refs[0]).fontSize)!==2*roles.references)fail(id,'Wrong references size');
   }
   if(s.querySelector('[data-component="source"],[data-style-role="source"]'))fail(id,'Legacy source component on references page');
   continue;
  }
  if(layout!=='body'){
   const role=layout==='cover'?'cover':'title';
   if(s.querySelectorAll('[data-style-role="'+role+'"]').length!==1)fail(id,'Expected one primary title');
   continue;
  }
  if(s.querySelector('[data-component="source"],[data-style-role="source"]'))fail(id,'Per-page source is forbidden on body slides');
  number++;const brand=s.dataset.brand;brands.add(brand);
  if(!['none','authorized'].includes(brand))fail(id,'Explicit brand authorization state required');
  const wanted=Object.keys(slots).filter(k=>k!=='logo'||brand==='authorized');
  for(const k of wanted){
   const matches=s.querySelectorAll(':scope > [data-component="'+k+'"]');
   if(matches.length!==1){fail(id,'Expected one component '+k);continue;}
   const n=matches[0],b=n.getBoundingClientRect(),v=[b.left-r.left,b.top-r.top,b.width,b.height];
   if(v.some((x,i)=>x!==slots[k][i]))fail(id,'Incorrect fixed slot '+k+': '+v.join(','));
   if(k in labels&&(n.dataset.styleRole!==labels[k]||!n.textContent.trim()))fail(id,'Incorrect component role/text '+k);
   const fill={number_bg:'brand',header_rule:'brand',footer_rule:'rule'}[k];
   const ink={number:'paper',title:'000000',section:'mechanism',page:'muted'}[k];
   const rgb=hex=>'rgb('+[1,3,5].map(i=>parseInt(hex.slice(i,i+2),16)).join(', ')+')';
   if(fill&&getComputedStyle(n).backgroundColor!==rgb(contract.colors[fill]))fail(id,'Wrong component fill '+k);
   if(ink&&getComputedStyle(n).color!==rgb(ink==='000000'?'#000000':contract.colors[ink]))fail(id,'Wrong component text color '+k);
   if(k==='number'||k==='page')if(n.textContent.trim()!==String(number).padStart(2,'0'))fail(id,'Incorrect page sequence '+k);
   if(k==='logo'&&(n.tagName!=='IMG'||!n.complete||!n.naturalWidth||getComputedStyle(n).objectFit!=='contain'||!n.currentSrc.startsWith('file:')))fail(id,'Logo must be a local, contained original image');
  }
  if(brand==='none'&&s.querySelector('[data-component="logo"]'))fail(id,'Unauthorized logo');
  for(const n of s.querySelectorAll('[data-component]'))if(n.parentElement!==s||!wanted.includes(n.dataset.component))fail(id,'Unexpected or nested fixed component');
 }
 if(brands.size>1)issues.push('Inconsistent brand mode');
 if(referenceSlides>1)issues.push('Expected at most one references page');
 return {issues,slides:slides.length};
}"""

def html_check(path, executable=None):
    from playwright.sync_api import sync_playwright
    path=Path(path).resolve(strict=True)
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=executable)
        try:
            page=browser.new_page(service_workers="block")
            page.route("**/*",lambda r:r.continue_() if r.request.url.startswith(("file:","data:","blob:")) else r.abort())
            page.goto(path.as_uri(),wait_until="load")
            page.evaluate("document.fonts.ready")
            result=page.evaluate(HTML_CHECK,TOKENS)
            result["browser"]=browser.version
        finally:
            browser.close()
    result["status"]="FAIL" if result["issues"] else "PASS_DESIGN_CONTRACT_ONLY"
    return result

def pptx_check(path,manifest):
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE
    from pptx.oxml.ns import qn
    p=Presentation(str(path))
    issues=[];brands=set();number=0
    if (p.slide_width,p.slide_height)!=(CANVAS["width_emu"],CANVAS["height_emu"]):issues.append("Wrong slide canvas")
    expected=manifest["slides"]
    if len(p.slides)!=len(expected) or not expected:issues.append("Slide count mismatch")
    for i,(slide,spec) in enumerate(zip(p.slides,expected),1):
        def fail(message):issues.append(f"Slide {i}: {message}")
        roles=spec.get("roles",{});layout=spec.get("layout")
        if layout not in VALID_LAYOUTS:fail("Missing explicit layout")
        shapes={}
        for sh in slide.shapes:
            if sh.name in shapes:fail("Ambiguous shape name "+sh.name)
            shapes[sh.name]=sh
            if sh.shape_type==MSO_SHAPE_TYPE.GROUP:fail("Grouped authored objects need verified role mapping; ungroup or explicitly audit")
        for name,role in roles.items():
            if name not in shapes or role not in ROLES:fail("Invalid role mapping "+name)
        for name,sh in shapes.items():
            el=sh._element
            frames=[]
            if sh.has_text_frame:frames.append(sh.text_frame)
            if sh.has_table:frames.extend(cell.text_frame for cell in sh.table.iter_cells())
            runs=[r for f in frames for para in f.paragraphs for r in para.runs if r.text.strip()]
            math=el.xpath(".//m:oMath")
            if not runs and not math:continue
            role=roles.get(name)
            if role not in ROLES:fail("Unmapped authored text/math "+name);continue
            want=ROLES[role]
            for frame in frames:
                # Reject automatic font shrinking even if a run declares the right size.
                if frame._txBody.xpath("./a:bodyPr/a:normAutofit"):fail("Auto-fit shrink "+name)
            if sh.has_table and role!="table":fail("Native table must have table role "+name)
            if math and role!="equation":fail("Native math must have equation role "+name)
            for run in runs:
                if run.font.size is None or run.font.size.pt!=want:fail("Incorrect or inherited font size "+name)
            for node in math:
                for mr in node.iter(qn("m:r")):
                    rp=mr.find(qn("a:rPr"))
                    if rp is None or rp.get("sz")!=str(want*100):fail("Incorrect or inherited math base size "+name)
        if layout=="references":
            ref_names=[name for name,role in roles.items() if role=="references"]
            if len(ref_names)!=1:fail("Expected exactly one references role")
            else:
                text=" ".join(shapes[ref_names[0]].text.split()) if ref_names[0] in shapes and shapes[ref_names[0]].has_text_frame else ""
                if not text:fail("Empty native references text")
            continue
        if layout!="body":
            primary="cover" if layout=="cover" else "title"
            if list(roles.values()).count(primary)!=1:fail("Expected one primary title")
            continue
        legacy=[name for name,role in roles.items() if role=="source"]
        if legacy:fail("Legacy source role on body slide "+",".join(legacy))
        number+=1;brand=spec.get("brand");brands.add(brand)
        if brand not in ("none","authorized"):fail("Missing brand mode")
        components=spec.get("components",{})
        required=(REQUIRED-{"body"})|({"logo"} if brand=="authorized" else set())
        if set(components)!=required:fail("Incorrect fixed component mapping")
        if len(set(components.values()))!=len(components):fail("Repeated component object")
        for slot,name in components.items():
            if slot not in required or name not in shapes:fail("Invalid fixed object "+slot);continue
            sh=shapes[name];x,y,w,h=(v*CANVAS["emu_per_px"] for v in SLOTS[slot])
            actual=(sh.left,sh.top,sh.width,sh.height)
            if slot=="logo":
                if sh.shape_type!=MSO_SHAPE_TYPE.PICTURE:fail("Logo is not a picture");continue
                if sh.crop_left or sh.crop_right or sh.crop_top or sh.crop_bottom:fail("Logo is cropped")
                if sha256(sh.image.blob).hexdigest()!=spec.get("logo_sha256"):fail("Logo source hash mismatch")
                # Exact integer EMU geometry from the intrinsic aspect ratio.
                iw,ih=sh.image.size
                scale=min(Fraction(w,iw),Fraction(h,ih))
                pw,ph=round(iw*scale),round(ih*scale)
                want=(x+(w-pw)//2,y+(h-ph)//2,pw,ph)
                if actual!=want:fail("Logo fit/geometry mismatch")
            elif actual!=(x,y,w,h):fail("Fixed geometry mismatch "+slot)
            if slot in CHROME_FILL:
                try: color=str(sh.fill.fore_color.rgb)
                except (AttributeError,TypeError,ValueError):color=None
                if color!=CHROME_FILL[slot]:fail("Fixed fill mismatch "+slot)
            if slot in CHROME_TEXT and sh.has_text_frame:
                for para in sh.text_frame.paragraphs:
                    for run in para.runs:
                        if run.text.strip():
                            try: color=str(run.font.color.rgb)
                            except (AttributeError,TypeError,ValueError):color=None
                            if color!=CHROME_TEXT[slot]:fail("Fixed text color mismatch "+slot)
            if slot in COMPONENT_ROLES and roles.get(name)!=COMPONENT_ROLES[slot]:fail("Component semantic mismatch "+slot)
            if slot in ("number","page") and (not sh.has_text_frame or sh.text.strip()!=f"{number:02}"):fail("Page sequence mismatch "+slot)
    if len(brands)>1:issues.append("Inconsistent brand mode")
    return {"status":"FAIL" if issues else "PASS_DESIGN_CONTRACT_ONLY","slides":len(p.slides),"issues":issues}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="kind",required=True)
    h=sub.add_parser("html");h.add_argument("input");h.add_argument("--chromium")
    x=sub.add_parser("pptx");x.add_argument("input");x.add_argument("--manifest",required=True)
    a=p.parse_args()
    r=html_check(a.input,a.chromium) if a.kind=="html" else pptx_check(a.input,json.loads(Path(a.manifest).read_text(encoding="utf-8")))
    print(json.dumps(r,ensure_ascii=False,indent=2))
    return 2 if r["issues"] else 0

if __name__=="__main__":raise SystemExit(main())
