#!/usr/bin/env python3
"""Derive a script-free static HTML copy from an approved preview deck.

The approved HTML stays byte-for-byte unchanged. A real browser loads it from
loopback so MathJax and preview controls finish; then a serialization pass runs
in page context to remove scripts/event attributes, restore every hidden slide
and keep MathJax's rendered SVG. External network requests are aborted and
recorded; any such request fails the export closed.

Browser automation is injected through ``browser_factory`` in tests so the fast
suite never needs Playwright or a real browser.
"""
import hashlib
import json
from pathlib import Path
import re

# loopback, local files and in-page data/blob URLs are the only allowed schemes.
_EXTERNAL_URL = re.compile(r"^(?:https?|wss?|ftp):", re.I)
_PROTOCOL_RELATIVE = re.compile(r"^//")
_LOCAL_SOURCE = re.compile(r"^(?:file:|data:|blob:|about:)", re.I)
_LOOPBACK_HOST = re.compile(r"^(?:localhost|127\.0\.0\.1|\[::1\])(?::\d+)?$", re.I)

_SERIALIZE = r"""() => {
  const doc = document.cloneNode(true);
  // Preview runtime: executable nodes must never reach the converter.
  doc.querySelectorAll('script').forEach(n => n.remove());
  const eventAttrs = [];
  doc.querySelectorAll('*').forEach(el => {
    for (const attr of Array.from(el.attributes)) {
      if (/^on[a-z]+$/i.test(attr.name)) {
        eventAttrs.push(attr.name);
        el.removeAttribute(attr.name);
      }
    }
  });
  // Restore pages hidden by the single-page preview. Only preview-driven
  // visibility is changed; element geometry, content and assets are untouched.
  let restored = 0;
  doc.querySelectorAll('.slide').forEach(el => {
    const cls = el.getAttribute('class') || '';
    const previewHidden = /(?:^|\s)(?:preview-hidden|hidden-slide|inactive-slide|is-hidden)(?=\s|$)/i.test(cls);
    if (previewHidden || el.hasAttribute('hidden') ||
        el.getAttribute('aria-hidden') === 'true' || el.hasAttribute('inert')) {
      if (previewHidden) {
        el.setAttribute('class', cls.replace(/(?:^|\s)(?:preview-hidden|hidden-slide|inactive-slide|is-hidden)(?=\s|$)/ig, '').trim());
      }
      el.removeAttribute('hidden');
      el.removeAttribute('inert');
      el.removeAttribute('aria-hidden');
      if (/^(?:none|hidden)$/i.test(el.style.display)) el.style.display = '';
      if (el.style.visibility === 'hidden') el.style.visibility = '';
      restored += 1;
    }
  });
  const doctype = document.doctype ? '<!DOCTYPE ' + document.doctype.name + '>' : '';
  return {
    html: doctype + '\n' + doc.documentElement.outerHTML,
    slide_count: doc.querySelectorAll('.slide').length,
    mjx_count: doc.querySelectorAll('mjx-container').length,
    script_count: doc.querySelectorAll('script').length,
    event_attrs: eventAttrs.length,
    restored_slides: restored
  };
}"""


def _is_loopback(url):
    if not url:
        return True
    url = str(url)
    if _PROTOCOL_RELATIVE.match(url):
        return False
    if _LOCAL_SOURCE.match(url):
        return True
    match = re.match(r"^(?P<scheme>[A-Za-z][A-Za-z0-9+.-]*):(?://(?P<authority>[^/?#]*))?", url)
    if not match:
        # Relative asset URL: served from the loopback root.
        return True
    if match.group("authority") is None:
        return True
    scheme = match.group("scheme").lower()
    if scheme != "http":
        return False
    return bool(_LOOPBACK_HOST.match(match.group("authority")))


def _default_browser_factory():
    from playwright.sync_api import sync_playwright

    class _Browser:
        def __init__(self, playwright):
            self._playwright = playwright
            self.browser = playwright.chromium.launch(headless=True)

        def new_page(self):
            return self.browser.new_page()

        def close(self):
            self.browser.close()
            self._playwright.stop()

    return _Browser(sync_playwright().start())


def build_snapshot(source_dir, entry, out_dir, browser_factory=None):
    """Load the approved deck on loopback and return its static derived copy.

    ``source_dir`` root is copied logically: the snapshot and all local assets
    keep their relative references under ``out_dir``. Returns a dict with
    ``snapshot_dir``, ``entry``, ``html``, ``metrics`` and ``network_log``.
    """
    source = Path(source_dir).resolve(strict=True)
    source_entry = source / entry
    if not source_entry.is_file():
        raise ValueError("Entry not found in source: " + entry)
    target = Path(out_dir)
    target.mkdir(parents=True, exist_ok=True)
    if target.resolve() == source:
        raise ValueError("Snapshot output must differ from approved source")

    factory = browser_factory or _default_browser_factory
    browser = factory()
    log = {"allowed": [], "blocked": [], "source": str(source)}
    try:
        page = browser.new_page()

        def route_handler(route, request=None):
            url = getattr(request, "url", None) or getattr(route, "request").url
            origin = getattr(request, "resource_type", None) or "request"
            if _is_loopback(url):
                log["allowed"].append({"url": url, "type": origin})
                route.continue_()
            else:
                log["blocked"].append({"url": url, "type": origin})
                route.abort()

        page.route("**/*", route_handler)
        # Load the approved source directly: its relative assets resolve next
        # to it, and the derived copy is written only after serialization.
        base = source.resolve().as_uri()
        page.goto(base + "/" + entry, wait_until="domcontentloaded")
        # Let the preview engine finish before freezing the layout.
        try:
            page.wait_for_function(
                "() => window.MathJax && window.MathJax.typesetPromise", timeout=15000)
            page.evaluate("() => window.MathJax.typesetPromise()")
            page.wait_for_function(
                "() => !window.MathJax || !window.MathJax.typesetPromise", timeout=15000)
        except Exception:
            # MathJax is optional; mjx-container may already be pre-rendered.
            pass
        try:
            page.wait_for_function("() => document.fonts && document.fonts.status === 'loaded'", timeout=15000)
        except Exception:
            pass
        if hasattr(page, "evaluate_handle"):
            handle = page.evaluate_handle(_SERIALIZE)
            result = handle.json_value()
        else:
            result = page.evaluate(_SERIALIZE)
    finally:
        browser.close()

    if log["blocked"]:
        raise ValueError("Blocked external requests during snapshot: " +
                         json.dumps(log["blocked"], ensure_ascii=False))

    metrics = dict(result)
    html = metrics.pop("html")
    snapshot_entry = target / entry
    snapshot_entry.write_text(html, encoding="utf-8")
    # Local assets are referenced relatively; copy them verbatim into the copy.
    for path in sorted(source.rglob("*")):
        if not path.is_file() or path == source_entry:
            continue
        dest = target / path.relative_to(source)
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists() or path.read_bytes() != dest.read_bytes():
            dest.write_bytes(path.read_bytes())
    return {"snapshot_dir": str(target), "entry": entry,
            "html": html, "metrics": metrics, "network_log": log}


def snapshot_audit(source, snapshot_path, network_log):
    """Return a JSON-serializable audit for a derived static snapshot."""
    source = Path(source).resolve(strict=True)
    snapshot_path = Path(snapshot_path).resolve(strict=True)
    entry = snapshot_path.name
    if not snapshot_path.is_file():
        raise ValueError("Snapshot entry missing")
    html = snapshot_path.read_text(encoding="utf-8")
    blocked = list(network_log.get("blocked", []))
    return {
        "entry": entry,
        "entry_sha256": hashlib.sha256(snapshot_path.read_bytes()).hexdigest(),
        "source_dir": str(source),
        "blocked_external_count": len(blocked),
        "blocked_external": blocked,
        "allowed_request_count": len(network_log.get("allowed", [])),
        "slide_count": sum(
            1 for c in re.findall(r'class="([^"]*)"', html)
            if 'slide' in c.split()),
        "script_count": len(re.findall(r"<\s*script\b", html, re.I)),
        "mjx_count": len(re.findall(r"<mjx-container\b", html, re.I)),
        "network_log_source": network_log.get("source"),
    }


if __name__ == "__main__":
    raise SystemExit("static_snapshot is a library; call build_snapshot()")
