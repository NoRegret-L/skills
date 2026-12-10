#!/usr/bin/env python3
"""Measure actual browser layout; overflow checks are not visual approval."""
import argparse
import json
from pathlib import Path

MEASURE = """() => {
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
    if (s.scrollWidth > s.clientWidth || s.scrollHeight > s.clientHeight)
      issues.push('Slide overflow: '+id);
    for (const node of s.querySelectorAll('[data-source-id], [data-equation-id], .slide-title, img, table')) {
      const b = node.getBoundingClientRect();
      if (!b.width || !b.height) issues.push('Invisible content: '+id);
      if (b.left < r.left || b.top < r.top || b.right > r.right || b.bottom > r.bottom)
        issues.push('Content outside slide: '+id+' '+(node.dataset.sourceId || node.tagName));
      if (node.clientWidth && node.scrollWidth > node.clientWidth ||
          node.clientHeight && node.scrollHeight > node.clientHeight)
        issues.push('Content overflow: '+id+' '+(node.dataset.sourceId || node.tagName));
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

PLAN = """() => {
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
          target.scrollWidth<=target.clientWidth && target.scrollHeight<=target.clientHeight &&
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

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("html"); p.add_argument("--chromium"); p.add_argument("--plan-pagination", action="store_true")
    a = p.parse_args()
    r = check(a.html, a.chromium, a.plan_pagination)
    print(json.dumps(r, ensure_ascii=False, indent=2))
    raise SystemExit(2 if r["issues"] else 0)
