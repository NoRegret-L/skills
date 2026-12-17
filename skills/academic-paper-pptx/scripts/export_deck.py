#!/usr/bin/env python3
"""Fail-closed V4.1 export adapter for pinned dom-to-pptx.

Approved HTML remains the single design source and is verified byte-for-byte
before and after conversion. Scripts are allowed in that approved source
because preview needs them (MathJax 4.1.3, single-slide navigation, thumbnails,
fullscreen). The converter never receives the approved source: a real browser
loads it on loopback with external requests aborted, then a derived static
snapshot (scripts removed, formulas frozen, all slides restored) is produced.
The converter reads only that static snapshot through a loop-only server.
"""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

from deck_state import capture, load, outside, verify
from static_snapshot import build_snapshot, snapshot_audit

PACKAGE = "dom-to-pptx"
PIN = "2.1.3"
SELECTOR = ".slide"
SLIDE_WIDTH_IN = "13.333333"
SLIDE_HEIGHT_IN = "7.5"
VIEWPORT_W = 1920
VIEWPORT_H = 1080

# External network URLs and runtime fetch/import hooks are rejected in the
# approved source. Local <script src> and inline <script> are allowed there:
# preview controls need them, and the derived static copy removes all scripts
# after typesetting before the converter ever sees the HTML.
_EXTERNAL = re.compile(r"(?:https?:)?//", re.I)
_REF_ATTR = re.compile(r"""(?:src|href|poster)\s*=\s*["']([^"']+)["']""", re.I)
_CSS_URL = re.compile(r"""url\(\s*["']?([^"')]+)["']?\s*\)""", re.I)
_UNSAFE_MARKUP = (
    ("iframe", re.compile(r"<\s*iframe\b", re.I)),
    ("js-url", re.compile(r"""(?:src|href)\s*=\s*["']\s*javascript:""", re.I)),
    ("css-import", re.compile(r"@import\b", re.I)),
    ("css-expression", re.compile(r"expression\s*\(", re.I)),
)


def declared_external_resources(source, entry):
    """Return resource references or markup that break isolation."""
    root = Path(source).resolve(strict=True)
    files = []
    for path in sorted(root.rglob("*")):
        if path.is_symlink() or not path.is_file():
            continue
        if path.suffix.lower() not in (".html", ".htm", ".css"):
            continue
        files.append(path)
    found = []
    for path in files:
        text = path.read_text(encoding="utf-8", errors="strict")
        for pattern in (_REF_ATTR, _CSS_URL):
            for value in pattern.findall(text):
                value = value.strip()
                if _EXTERNAL.match(value):
                    found.append({"file": path.relative_to(root).as_posix(), "resource": value})
        for label, pattern in _UNSAFE_MARKUP:
            if pattern.search(text):
                found.append({"file": path.relative_to(root).as_posix(),
                              "resource": label + " (runtime network/JS boundary)"})
    return found


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class LoopbackServer:
    """Loop-only static server rooted at a dedicated working copy."""

    def __init__(self, root):
        self.root = str(Path(root).resolve(strict=True))

        def factory(*args, **kwargs):
            return _QuietHandler(*args, directory=self.root, **kwargs)

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), factory)
        self.port = self.httpd.server_address[1]
        self.thread = Thread(target=self.httpd.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=10)
        return False


def verify_converter(converter):
    converter = Path(converter).resolve(strict=True)
    meta = converter / "package.json"
    if not meta.is_file():
        raise ValueError("Converter directory has no package.json")
    package = json.loads(meta.read_text(encoding="utf-8"))
    if package.get("name") != PACKAGE or package.get("version") != PIN:
        raise ValueError("Converter version is not pinned " + PACKAGE + "@" + PIN)
    cli = converter / "bin" / "cli-exporter.js"
    if not cli.is_file():
        raise ValueError("Converter CLI entrypoint missing: bin/cli-exporter.js")
    return str(cli)


def export(source, receipt_path, converter, workspace, browser_factory=None):
    source = Path(source).resolve(strict=True)
    receipt_path = outside(source, receipt_path)
    receipt = load(receipt_path)
    workspace = outside(source, workspace)
    if workspace.exists():
        raise FileExistsError("Export workspace must be new")
    # The source must still be the explicitly approved frozen revision.
    if not verify(source, receipt):
        raise ValueError("Source differs from approved revision")
    cli = verify_converter(converter)

    entry = receipt["snapshot"]["entry"]
    expected_slides = len(receipt["snapshot"]["order"])
    external = declared_external_resources(source, entry)
    if external:
        raise ValueError("External network resources rejected: " + json.dumps(external))

    workspace.mkdir(parents=True, exist_ok=False)
    working = workspace / "source"
    shutil.copytree(source, working)
    if not verify(working, receipt):
        raise ValueError("Export copy differs from approved revision")

    # Derive the converter input from the approved copy through a real browser
    # on loopback; external requests are aborted and recorded as runtime
    # evidence (not merely a regex over markup).
    static_dir = workspace / "static"
    snapshot = build_snapshot(source, entry, static_dir, browser_factory=browser_factory)
    network_log = snapshot["network_log"]
    if network_log.get("blocked"):
        raise ValueError("Blocked external requests during snapshot: " +
                         json.dumps(network_log["blocked"], ensure_ascii=False))
    snap_audit = snapshot_audit(source, Path(snapshot["snapshot_dir"]) / entry, network_log)
    if snap_audit["slide_count"] != expected_slides:
        raise ValueError("Static snapshot slide count differs from approved source")
    if metrics_slide_count(snapshot) not in (None, expected_slides):
        raise ValueError("Static snapshot slide count differs from approved source")

    candidate = workspace / "candidate.pptx"
    with LoopbackServer(static_dir) as server:
        url = "http://127.0.0.1:%d/%s" % (server.port, entry)
        cmd = ["node", cli, url, "--output", str(candidate), "--selector", SELECTOR,
               "--width", SLIDE_WIDTH_IN, "--height", SLIDE_HEIGHT_IN,
               "--browser-width", str(VIEWPORT_W), "--browser-height", str(VIEWPORT_H),
               "--lang", "zh-CN"]
        subprocess.run(cmd, check=True, cwd=str(static_dir), timeout=900)

    # Equivalent-or-stronger replacement for the old audited-HTML check:
    # every approved byte in both the original and the working copy must be
    # unchanged after conversion, and the candidate must be a real deck.
    if not verify(source, receipt):
        raise ValueError("Source changed during export; reject candidate")
    if not verify(working, receipt):
        raise ValueError("Export working copy changed during conversion; reject candidate")
    if not candidate.is_file():
        raise ValueError("Converter did not produce PPTX")

    audit = {
        "converter": PACKAGE,
        "converter_version": PIN,
        "entry": entry,
        "loopback": "127.0.0.1",
        "external_resources_rejected": external,
        "files": receipt["snapshot"]["files"],
        "preview_engine": "MathJax 4.1.3 (browser preview only; never exported as image formulas)",
        "static_snapshot": snap_audit,
        "network_log": network_log,
        "source_unchanged": True,
        "snapshot_slide_count": snap_audit["slide_count"],
    }
    (workspace / "export_audit.json").write_text(
        json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"status": "PPTX_CANDIDATE_REQUIRES_QA", "candidate": str(candidate),
            "source_approval": receipt["approval"], "converter_version": PIN,
            "export_audit": str(workspace / "export_audit.json")}


def metrics_slide_count(snapshot):
    metrics = snapshot.get("metrics") or {}
    value = metrics.get("slide_count")
    return value if isinstance(value, int) else None


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source")
    p.add_argument("--receipt", required=True)
    p.add_argument("--converter", required=True)
    p.add_argument("--workspace", required=True)
    a = p.parse_args()
    print(json.dumps(export(a.source, a.receipt, a.converter, a.workspace), ensure_ascii=False, indent=2))
