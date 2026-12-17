"""Unified test entrypoint for academic-paper-pptx.

Single source of truth for layer membership: auto-discover every ``test_*.py``
next to this script with ``unittest discover`` and split layers by a small
explicit exclusion set (tests that need a real browser / real converter /
real OfficeCLI or belong to the baseline integration suite).

Fast layer depends only on stdlib + python-pptx/lxml/pillow/latex2mathml.
New ``test_*.py`` files are included automatically in the fast layer unless
listed in INTEGRATION_ONLY.
"""
import argparse
import sys
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
DISCOVER_START = str(HERE)
REPO_ROOT = str(HERE.parent.parent)  # for local script imports

# Tests that require PPT_BROWSER_TEST / pandoc+OfficeCLI / real conversion,
# or belong to the baseline integration suite. Everything else is fast.
INTEGRATION_ONLY = {
    "test_edit_shape.py",           # browser geometry
    "test_html_integration.py",     # browser rendering (PPT_BROWSER_TEST)
    "test_design_system.py",        # browser design (PPT_BROWSER_TEST)
    "test_officecli_runtime.py",    # real OfficeCLI
    "test_replace_equation.py",     # real OMML/OfficeCLI
    "test_rendered_text.py",        # baseline rendered text
    "test_default_logo.py",         # baseline default-logo conversion
}


def discover_modules():
    """Return sorted module basenames for every test_*.py beside this script."""
    return sorted(p.name for p in HERE.glob("test_*.py") if p.is_file())


def choose_modules(layer):
    all_names = discover_modules()
    if layer == "fast":
        return [n for n in all_names if n not in INTEGRATION_ONLY]
    if layer == "integration":
        return [n for n in all_names if n in INTEGRATION_ONLY]
    return all_names


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--layer", choices=("fast", "integration", "all"), default="fast")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args(argv)

    sys.path.insert(0, REPO_ROOT)
    names = choose_modules(args.layer)
    if not names:
        print("No tests discovered for layer %s" % args.layer)
        return 0

    suite = unittest.TestSuite()
    loader = unittest.TestLoader()
    for name in names:
        suite.addTests(loader.discover(DISCOVER_START, pattern=name, top_level_dir=DISCOVER_START))

    count = suite.countTestCases()
    print("layer=%s modules=%d tests=%d" % (args.layer, len(names), count))
    print("modules: %s" % ", ".join(names))
    started = time.perf_counter()
    result = unittest.TextTestRunner(verbosity=2 if args.verbose else 1).run(suite)
    elapsed = time.perf_counter() - started

    print("-" * 60)
    print("layer=%s run=%d failures=%d errors=%d skipped=%d elapsed=%.3fs" % (
        args.layer, result.testsRun, len(result.failures), len(result.errors),
        len(result.skipped), elapsed))
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
