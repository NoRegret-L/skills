# academic-paper-pptx V4.1.0-RC.1

**Status: candidate, not stable.** Windows desktop PowerPoint visual acceptance was not performed. Structural checks and LibreOffice rendering do not prove desktop compatibility. Do not treat this release as a stable or fully validated release.

## Changes

- **Converter:** switched to `dom-to-pptx@2.1.3` (npm, MIT; CLI `dom-to-pptx-exporter`). Input: local HTML or an http URL; selects `.slide`; `--width/--height` (inches) and `--bw/--bh` (viewport px). Local verification: 16:9 = 13.333333×7.5 in + 1920×1080 px. It emits no OfficeMath, no `.audited.html` and no measurement cache.
- **Formulas (scheme B):** native pipeline `latex2mathml==3.81.1` → MathML → `mathml2omml@0.5.0` → OMML, injected by `scripts/native_office_math.py`; ambiguous or unsupported cases fail closed with no silent image/text downgrade. `PPTX_MATHML2OMML` points at the mathml2omml node_module path.
- **HTML preview:** MathJax `4.1.3` (npm, Apache-2.0) for preview only; MathJax SVG/PNG is never exported as a formula. Formulas must be native OMML.
- **Local resources:** export uses a controlled loopback server and local relative resources only; every http(s)/external network resource is scanned and rejected. The approved HTML must not change during export; source-freeze verification remains mandatory.
- **Visuals:** CVPR×NeurIPS×TPAMI-inspired — white/light-gray paper, near-black ink, layered deep/tech blue, restrained orange accent. Sizes 15/18/21/36/58 pt. Chinese Microsoft YaHei / Latin and digits Arial / math Cambria Math. Original TYUT logo keeps its original appearance and aspect; layout is adaptive with no forced section order or fixed template.
- **Tables:** academic three-line style — thick top/bottom rules, thin header rule, no vertical rules, no shaded rows; best bold, second-best underlined.
- **Presentation defaults:** 15-minute doctoral depth, TYUT brand, 16:9, single-page preview, thumbnails, keyboard navigation, fullscreen, page numbers, no transitions/animation, structured speakernotes with adaptive duration, no per-page citation footer (references only on the final page).
- **Research integrity:** only user-provided material; original research figures kept verbatim (no redraw/recolor/crop/internal annotation); no invented data or citations.

## Pinned dependencies

| Package | Version | License | Role |
| --- | --- | --- | --- |
| dom-to-pptx (npm) | 2.1.3 | MIT | HTML/SVG-to-PPTX converter (`dom-to-pptx-exporter`) |
| mathjax (npm) | 4.1.3 | Apache-2.0 | HTML preview rendering only, never exported as formulas |
| latex2mathml (Python) | 3.81.1 | MIT | LaTeX → MathML |
| mathml2omml (npm) | 0.5.0 | LGPL-3.0-or-later | MathML → OMML (scheme B, ESM) |

`mathml2omml` is LGPL-3.0-or-later and is disclosed here as a dependency obligation.

## Local verification performed

- Fast unit suite (`tools` + `tests/academic-paper-pptx`): architecture check, source/freeze, OOXML structure, export gate, toolchain pins, direct-hash native table/figure binding, native speaker notes — all passed locally.
- Scheme B formula pipeline was executed end to end on the host with pinned `latex2mathml==3.81.1` and `mathml2omml@0.5.0`: `x^2+y` produced a single native `m:oMath` with `m:sSup` (no raster/text fallback); ambiguous/unsupported cases fail closed in tests.
- The pinned `dom-to-pptx@2.1.3` exporter CLI and `mathjax@4.1.3` `tex-svg.js` entrypoint were verified by installation and `--help`/file inspection. Real browser conversion and rendering were **not** run locally (no Chromium/PowerPoint on the host) and remain CI-only integration gates.

## Open gates

- **Full 12+12-page baseline conversion: open on the new converter.** `dom-to-pptx@2.1.3` screenshots/rasterizes some local images instead of embedding their exact bytes, so the strict `locate()` byte-binding used by `run_design_smoke.py` and `run_attention_baseline.py` reports `Expected a unique embedded original asset` / stale shape fingerprints. The converter smoke, native-browser integration and all fast/structural workflows pass. Deliberately **not** weakened with a looser positional fallback, because that would reduce the original-figure preservation gate; resolving this requires a source-order/z-order binding adapter that is independently verified against real converted output. See structural-debt SD-007.
- **Windows PowerPoint visual acceptance: not done.** No claim of desktop compatibility is made.
- **Private full TYUT branded HTML-to-PPTX conversion: not re-verified for this candidate.** Historical branded results belong to V4.0 and require a fresh run on the new pipeline.
- **mathml2omml LGPL-3.0-or-later:** disclosed; downstream packaging obligations apply.
- **CI passing is not visual acceptance.** CI confirms structure/policy only; every slide still needs manual render review.
- **CI run URL / source SHA:** pending — not recorded at candidate authoring time; do not infer or fabricate them.
