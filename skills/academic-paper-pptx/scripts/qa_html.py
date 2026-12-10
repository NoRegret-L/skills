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

def check(path, executable=None):
    from playwright.sync_api import sync_playwright
    path = Path(path).resolve(strict=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=executable)
        try:
            page = browser.new_page()
            # Require reviewed, local source. Block external network requests.
            page.route("**/*", lambda route: route.continue_() if
                       route.request.url.startswith(("file:", "data:", "blob:")) else route.abort())
            page.goto(path.as_uri(), wait_until="load")
            page.evaluate("document.fonts.ready")
            result = page.evaluate(MEASURE)
            result["browser"] = browser.version
            result["status"] = "FAIL" if result["issues"] else "PASS_LAYOUT_CHECK_ONLY"
            return result
        finally:
            browser.close()

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("html"); p.add_argument("--chromium")
    a = p.parse_args()
    r = check(a.html, a.chromium)
    print(json.dumps(r, ensure_ascii=False, indent=2))
    raise SystemExit(2 if r["issues"] else 0)
