#!/usr/bin/env python3
"""Measure actual browser layout; overflow checks are not visual approval."""
import argparse
import json
from pathlib import Path

GEOMETRY = """function geometry(root) {
  const issues = [];
  const bounds = new Map();
  const style = new Map();
  function css(n) {
    if (!style.has(n)) style.set(n,getComputedStyle(n));
    return style.get(n);
  }
  function clip(n) {
    if (!bounds.has(n)) {
      const r=n.getBoundingClientRect(), c=css(n);
      const x=n===root || c.overflowX!=='visible';
      const y=n===root || c.overflowY!=='visible';
      bounds.set(n,{x,y,left:r.left+parseFloat(c.borderLeftWidth),right:r.right-parseFloat(c.borderRightWidth),top:r.top+parseFloat(c.borderTopWidth),bottom:r.bottom-parseFloat(c.borderBottomWidth)});
    }
    return bounds.get(n);
  }
  function label(n) {
    const marked=n.closest('[data-source-id],[data-equation-id],[data-page-unit]');
    return marked ? marked.dataset.sourceId||marked.dataset.equationId||marked.dataset.pageUnit : n.tagName;
  }
  function check(rect,n,start) {
    if(!rect.width||!rect.height)return;
    for(let a=start;a&&root.contains(a);a=a.parentElement){
      const b=clip(a);
      if((b.x&&(rect.left<b.left||rect.right>b.right))||(b.y&&(rect.top<b.top||rect.bottom>b.bottom))){
        issues.push('Content outside clipping boundary: '+label(n)+' in '+label(a));
        return;
      }
    }
  }
  for(const n of root.querySelectorAll('*')){
    if(n.ownerSVGElement||css(n).visibility==='hidden'||css(n).visibility==='collapse')continue;
    // An unconstrained paragraph's line box is not a paint clipping boundary.
    if(css(n).display!=='contents')for(const rect of n.getClientRects())check(rect,n,n.parentElement);
  }
  const walker=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);
  for(let t=walker.nextNode();t;t=walker.nextNode()){
    const n=t.parentElement;
    if(!t.textContent.trim()||!n||n.ownerSVGElement||n.closest('script,style,svg')||css(n).visibility!=='visible')continue;
    const range=document.createRange();range.selectNodeContents(t);
    for(const rect of range.getClientRects()){
      check(rect,n,n);
      // Text must fit the allocated marked block horizontally, even when
      // visible overflow would allow it to paint into an adjacent column.
      const marked=n.closest('[data-source-id],.slide-title,[data-page-unit]');
      if(marked&&root.contains(marked)&&css(marked).display!=='inline'){
        const r=marked.getBoundingClientRect();
        if(rect.width&&rect.height&&(rect.left<r.left||rect.right>r.right))issues.push('Text outside allocated width: '+label(marked));
      }
    }
  }
  // Rounded CSSOM scroll dimensions remain conservative diagnostics for
  // actual clipping containers (including pseudo-content and scrollbars),
  // not for normal visible text flow.
  for(const n of [root,...root.querySelectorAll('*')]){
    if(n.ownerSVGElement)continue;
    const b=clip(n);
    if((b.x&&n.clientWidth&&n.scrollWidth>n.clientWidth)||(b.y&&n.clientHeight&&n.scrollHeight>n.clientHeight))issues.push('Clipping container scroll overflow: '+label(n));
  }
  return [...new Set(issues)];
}"""

MEASURE = """() => {
""" + GEOMETRY + """
  const slides = [...document.querySelectorAll('.slide')];
  const ids = new Set(), issues = [], pages = [];
  if (!slides.length) issues.push('No slide roots');
  for (const s of slides) {
    const id = s.dataset.slideId;
    if (!id || ids.has(id)) issues.push('Missing or duplicate slide ID: '+id);
    ids.add(id);
    if (s.parentElement.closest('.slide')) issues.push('Nested slide: '+id);
    const r = s.getBoundingClientRect();
    if (!r.width || !r.height) issues.push('Hidden or zero-size slide: '+id);
    for (const issue of geometry(s)) issues.push(id+': '+issue);
    for (const node of s.querySelectorAll('[data-source-id], [data-equation-id], .slide-title, img, table')) {
      const b = node.getBoundingClientRect();
      if (!b.width || !b.height) issues.push('Invisible content: '+id);
      if (b.left < r.left || b.top < r.top || b.right > r.right || b.bottom > r.bottom)
        issues.push('Content outside slide: '+id+' '+(node.dataset.sourceId || node.tagName));
      if (getComputedStyle(node).visibility !== 'visible')
        issues.push('Hidden content: '+id);
      if (node.tagName === 'IMG' && (!node.complete || !node.naturalWidth))
        issues.push('Broken image: '+id);
      if (node.classList.contains('slide-title')) {
        const range = document.createRange(); range.selectNodeContents(node);
        const boxes = [...range.getClientRects()].filter(b => b.width && b.height);
        if (boxes.length && Math.max(...boxes.map(b=>b.top)) >= Math.min(...boxes.map(b=>b.bottom)))
          issues.push('Title wraps: '+id);
      }
    }
    pages.push({id,width:r.width,height:r.height,font:getComputedStyle(s).fontFamily});
  }
  return {issues,pages};
}"""

IMAGE_MEASURE = """() => {
  const slides = [...document.querySelectorAll('.slide')];
  const images = [], issues = [];
  const seen = new Set();
  for (const slide of slides) {
    const slide_id = slide.dataset.slideId;
    if (!slide_id || seen.has(slide_id)) { issues.push('Missing or duplicate slide ID: '+slide_id); continue; }
    seen.add(slide_id);
    const sr = slide.getBoundingClientRect();
    let ordinal = 0;
    for (const img of slide.querySelectorAll('img')) {
      ordinal += 1;
      const r = img.getBoundingClientRect();
      if (!img.complete || !img.naturalWidth) issues.push('Broken image: '+slide_id+':'+ordinal);
      if (r.width <= 0 || r.height <= 0) issues.push('Invisible image: '+slide_id+':'+ordinal);
      images.push({
        slide_id: slide_id,
        ordinal: ordinal,
        src: img.getAttribute('src') || '',
        data_image_id: img.getAttribute('data-image-id'),
        rect_ltrb_css_px: [r.left - sr.left, r.top - sr.top, r.right - sr.left, r.bottom - sr.top],
        natural_w_h: [img.naturalWidth, img.naturalHeight]
      });
    }
  }
  return {images, issues};
}"""

PLAN = """() => {
""" + GEOMETRY + """
  const plans = [], issues = [];
  for (const slide of document.querySelectorAll('.slide')) {
    const id = slide.dataset.slideId;
    const body = slide.querySelector(':scope > .slide-body');
    if (!body) { issues.push('Missing direct slide-body: '+id); continue; }
    const units = [...body.children], keys = units.map(u=>u.dataset.pageUnit);
    if (!keys.length || keys.some(k=>!k) || new Set(keys).size!==keys.length || [...body.childNodes].some(n=>n.nodeType===3 && n.textContent.trim())) {
      issues.push('Body must contain uniquely identified semantic units: '+id); continue;
    }
    const clone = slide.cloneNode(true);
    const target = clone.querySelector(':scope > .slide-body');
    target.replaceChildren();
    slide.after(clone);
    try {
      const capacity = target.getBoundingClientRect();
      const pages = []; let current = [];
      function fits() {
        const b = target.getBoundingClientRect(), s = clone.getBoundingClientRect();
        return b.width===capacity.width && b.height===capacity.height && b.width>0 && b.height>0 &&
          b.left>=s.left && b.top>=s.top && b.right<=s.right && b.bottom<=s.bottom &&
          geometry(target).length===0 &&
          [...target.children].every(u=>{const r=u.getBoundingClientRect();return r.left>=b.left && r.top>=b.top && r.right<=b.right && r.bottom<=b.bottom;});
      }
      if (!fits()) { issues.push('Body must have constrained space: '+id); continue; }
      for (const unit of units) {
        let node = unit.cloneNode(true); target.append(node);
        if (!fits()) {
          node.remove();
          if (current.length) pages.push(current);
          current = []; target.replaceChildren(); node = unit.cloneNode(true); target.append(node);
          if (!fits()) { issues.push('Unit needs source-aware subdivision: '+id+'/'+unit.dataset.pageUnit); target.replaceChildren(); continue; }
        }
        current.push(unit.dataset.pageUnit);
      }
      if (current.length) pages.push(current);
      plans.push({id,pages});
    } finally { clone.remove(); }
  }
  return {plans,issues};
}"""


def check(path, executable=None, plan=False):
    from playwright.sync_api import sync_playwright
    path = Path(path).resolve(strict=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=executable)
        try:
            page = browser.new_page(service_workers="block")
            # Require reviewed, local source. Block external network requests.
            page.route("**/*", lambda route: route.continue_() if
                       route.request.url.startswith(("file:", "data:", "blob:")) else route.abort())
            page.goto(path.as_uri(), wait_until="load")
            page.evaluate("document.fonts.ready")
            result = page.evaluate(PLAN if plan else MEASURE)
            result["browser"] = browser.version
            result["status"] = "FAIL" if result["issues"] else ("PLAN_ONLY" if plan else "PASS_LAYOUT_CHECK_ONLY")
            return result
        finally:
            browser.close()

def measured_image_geometry(html_path, executable=None):
    """Return browser-measured image geometry for each image in each slide.

    Every result carries ``slide_id``, ``ordinal`` (1-based DOM order within the
    slide), ``src``, ``data_image_id``, ``rect_ltrb_css_px`` relative to the
    slide's top-left corner in fractional CSS px, and ``natural_w_h``. Local
    file/data/blob sources only; external network access is blocked.
    """
    from playwright.sync_api import sync_playwright
    path = Path(html_path).resolve(strict=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=executable)
        try:
            page = browser.new_page(service_workers="block")
            page.route("**/*", lambda route: route.continue_() if
                       route.request.url.startswith(("file:", "data:")) else route.abort())
            page.goto(path.as_uri(), wait_until="load")
            page.evaluate("document.fonts.ready")
            result = page.evaluate(IMAGE_MEASURE)
            result["browser"] = browser.version
            result["status"] = "FAIL" if result["issues"] else "PASS_LAYOUT_CHECK_ONLY"
            return result
        finally:
            browser.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("html"); p.add_argument("--chromium"); p.add_argument("--plan-pagination", action="store_true")
    a = p.parse_args()
    r = check(a.html, a.chromium, a.plan_pagination)
    print(json.dumps(r, ensure_ascii=False, indent=2))
    raise SystemExit(2 if r["issues"] else 0)
