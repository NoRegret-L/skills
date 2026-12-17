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

- **Full 12+12-page baseline conversion: resolved and verified by CI.** `dom-to-pptx@2.1.3` can rasterize local images instead of embedding exact bytes. This is now handled deterministically rather than by weakening the byte gate: `scripts/image_binding.py` builds a unique image inventory from the approved HTML and binds it one-to-one by DOM order and PPTX shape-tree picture order, validating SHA-256, aspect ratio (1% tolerance) and exact counts while failing closed on duplicates, ambiguity, equal-aspect-ratio contention, wrong slides, remote `src` and unsupported types; `restore_image.py` performs generic OPC image-relationship replacement that restores exact original bytes and preserves shape identity, z-order, geometry and other parts (`restore_design_logo.py` delegates to it); `map_converted_images.py` uses deterministic binding for `convert_math`/`convert_tables`/`restore_figures`, with research figures restored to exact original bytes in `restore_figures`; `shape_text.py` plus `run_design_smoke`/`align_design_chrome` read text from pure XML to avoid `.text` side effects altering c14n fingerprints, with design-smoke fingerprint regression in `test_design_fingerprint.py`.
  - Local end-to-end verification against real CI artifact **49981094777** (`candidate.pptx` + source + manifest, scripts run end to end): initial inventory=8, initial bindings=8, math=4 (native `oMath`=4), tables=2 (native tables=2), figures=2 (2/2 restored to exact original bytes), pages=12 unchanged. New tests `test_image_binding.py` (13), `test_restore_image.py` (3), `test_design_fingerprint.py` (4) and `test_qa_objects.py` (9, including one new CJK soft-linebreak case) all pass; the full local fast suite is green.
  - Final CI verification: all four workflows passed on the final commit **14ab23485f50aa5d68a309643ca7badd8cf862e5** (main), push event: Quality run [50006057654](https://github.com/NoRegret-L/skills/actions/runs/50006057654) success, Converter run [50006057740](https://github.com/NoRegret-L/skills/actions/runs/50006057740) success, Integration run [50006057858](https://github.com/NoRegret-L/skills/actions/runs/50006057858) success, Baseline run [50006057738](https://github.com/NoRegret-L/skills/actions/runs/50006057738) success. In Baseline run 50006057738, job `full-attention` had every step success (Image binding regression, Real default design system conversion, Full academic baseline, Full Chinese academic baseline) and job `officecli-native` succeeded. The previous commit `0ed968b` also had baseline run [50004420066](https://github.com/NoRegret-L/skills/actions/runs/50004420066) 4/4 success including EN/ZH/OfficeCLI. Full baseline CI, including real browser conversion/rendering, is therefore **verified**, not pending. See structural-debt SD-006 for Windows PowerPoint visual acceptance, which remains open.
- **Windows PowerPoint visual acceptance: not done.** No claim of desktop compatibility is made.
- **Private full TYUT branded HTML-to-PPTX conversion: not re-verified for this candidate.** Historical branded results belong to V4.0 and require a fresh run on the new pipeline.
- **mathml2omml LGPL-3.0-or-later:** disclosed; downstream packaging obligations apply.
- **CI passing is not visual acceptance.** CI confirms structure/policy only; every slide still needs manual render review.
- **Final delivered artifact evidence** (Baseline run 50006057738, `attention-full-baseline` artifact, delivery deck `attention-final.pptx`): both research figures `assets/architecture.png` and `assets/attention.png` occur exactly once in the delivered PPTX as byte-for-byte exact matches (exact source SHA-256); native OMML=4, native tables=2, slides=12; `report.json` records every figure as `PASS_IMAGE_RESTORE_STRUCTURE_ONLY`. `run_attention_baseline.py` writes the restored deck back to `attention-final.pptx` and enforces a gate that every research figure is an exact byte match (SHA-256) in the delivered PPTX.
- **CI run URL / source SHA:** recorded above — final commit `14ab23485f50aa5d68a309643ca7badd8cf862e5` with runs 50006057654 / 50006057740 / 50006057858 / 50006057738, all success.

---

## V4.1.0-RC.2 (candidate)

V4.1.0-RC.2 succeeds RC.1. It remains a **candidate, not stable**. The RC.1 evidence above is retained verbatim and is not restated here; RC.2 changes and gates are recorded in the dedicated [V4.1.0-RC.2 release note](academic-paper-pptx-v4.1.0-rc.2.md). RC.1 verified capabilities remain inherited. No new CI run URL or source SHA is asserted for RC.2 (pending).
