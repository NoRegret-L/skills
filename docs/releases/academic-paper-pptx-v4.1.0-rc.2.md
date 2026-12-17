# academic-paper-pptx V4.1.0-RC.2

**Status: candidate, not stable.** This is not a stable release. Windows desktop PowerPoint visual acceptance, full private TYUT branded conversion, isolated installation and independent model-trigger testing are still open. Structural checks and LibreOffice rendering never prove desktop compatibility or visual fidelity. CI passing is not visual acceptance. Do not promote to stable.

V4.1.0-RC.2 succeeds [V4.1.0-RC.1](academic-paper-pptx-v4.1.0-rc.1.md). All RC.1 verified capabilities are inherited unchanged.

## Changes

### P0 — CI coverage

- Added a unified test entrypoint `tests/academic-paper-pptx/run_fast_tests.py`: auto-discovers `test_*.py` in two non-overlapping layers (`fast` / `integration`). The quality and integration workflows now call it.
- Three previously omitted tests are now in the fast layer: `test_image_binding`, `test_restore_image`, `test_design_fingerprint`.
- Actual CI timings for this candidate: quality 20 s (was 17 s at RC.1), integration 1 m 26 s (was 1 m 7 s), converter 1 m 27 s (was 1 m 30 s), baseline 2 m 2 s (was 2 m 15 s). The wider fast-suite coverage adds ~3 s to quality; no acceptance gate was weakened to improve timings.

### P0 — three-line table semantics

- `replace_table.py` gains an optional `emphasis` manifest: `metric`, `direction=higher|lower`, and either `best_rows|second_rows` or `best_cells|second_cells`.
- Header is bold only; best is bold; second-best is underlined; ties are handled correctly. Without a reliable basis (`NO_RANKING_BASIS`) nothing is inferred and data rows carry no emphasis.
- OOXML-level acceptance via `test_table_semantics.py` (8 tests) plus `test_flat_and_table`; OfficeCLI and python-pptx paths produce identical styling.

### P1 — image binding hardening

- Stable per-occurrence ID (`img_id=slide_id:ordinal`); repeated figures across slides no longer overwrite each other.
- Aspect-ratio tolerance is derived from EMU-per-pixel quantization; the arbitrary 1% constant was removed.
- Equal aspect ratios are disambiguated only by reliable signals (`data-image-id` / `objectName` DOM order), otherwise fail closed. Unexpected images on figure-free pages fail closed.
- `verify_delivered_figures` checks exact identity and count per object (no `any()`-style loose matching). Added `test_image_binding_identity.py`.

### P1 — specification unification

- Removed the per-page `source` slot and per-page citation footer. All references are collected on exactly one final `references`-role page.
- Added a bidirectional HTML/native gate: body must contain no `source`; exactly one references page with non-empty reference text.
- Visual language is unchanged: 16:9, 15/18/21/36/58 pt, Microsoft YaHei / Arial / Cambria Math, CVPR×NeurIPS×TPAMI palette, original TYUT logo unchanged, adaptive layout.

### P1 — production path and loopback

- Final delivered deck contains exact original figure bytes and structured native notes (16:9 / 15-minute default), and passes final native-object acceptance.
- Export loopback gains runtime bounds: static scan rejects http(s)/external URLs and fails closed on `<script>`, `<iframe>`, inline event handlers, `javascript:`, `@import` and `expression`, blocking dynamic scripted `.fetch` bypass. Added `test_export_gate` cases.

### Inherited from RC.1

Converter `dom-to-pptx@2.1.3`; MathJax `4.1.3` preview only; scheme B native OMML (`latex2mathml==3.81.1` → `mathml2omml@0.5.0`); exact-original figure byte restoration; frozen-approval workflow; 删旧规新 quality gates.

## Final engineering convergence

This section records the closing engineering pass for the candidate. The candidate identity stays V4.1.0-RC.2; nothing here promotes it to stable.

1. **Static export copy.** The approved HTML is unchanged. Local/inline preview scripts (MathJax 4.1.3, single-page preview, thumbnails, keyboard navigation, fullscreen) remain legal in the preview. At export, a browser-loaded derived static copy removes scripts and event attributes, freezes MathJax's already-rendered layout, and restores every slide to visible; content and geometry are preserved. The browser runtime route rejects every non-loopback / non-data / non-blob / non-file request and logs it; a blocked request or a slide-count mismatch fails closed. Added `static_snapshot.py` and tests. The regex source scan still rejects external URLs, iframe, `javascript:`, `@import` and `expression` — untrusted scripts are not allowed.
2. **Image identity and geometry.** `qa_html` adds browser-measured `getBoundingClientRect` geometry (`IMAGE_MEASURE` / `measured_image_geometry`). `image_binding` verifies each image on every coordinate within one CSS px using measured geometry (`EMU_PER_PX=6350`), with a verifiable `data-image-id` ↔ manifest `image_id` ↔ PPTX `objectName` DOM-order mapping; it no longer accepts mere ID presence plus order. Anything uncertain fails closed. Original image bytes, shape identity, z-order and aspect ratio are unchanged. Added a negative case in `test_image_geometry.py`.
3. **Three-line table consistency.** `run_attention_baseline.py` drops the old blue-header and gray banding rules. New `table_style.py` is the single contract: HTML preview and PPTX use the same three-line style, best = bold, second = underline. Ranking comes only from an explicit BLEU (`higher`) manifest: Table 2 large models 28.4/41.0 best, base 27.3/38.1 second; Table 3 8-head/16-head 25.8 tied best, learned positional 25.7 second. The real bilingual baseline verifies emphasis on the delivered PPTX via `verify_table_emphasis`. OfficeCLI and python-pptx paths stay identical; unit tests distinguish patch simulation from a real run.
4. **Unified delivery entrypoint.** New `scripts/deliver_deck.py`. Production and baseline share the same sequence: freeze → static export copy → HTML QA → dom-to-pptx → native OMML → three-line tables → original-image restoration → native notes → final structure and render QA. The final gate targets the actually delivered `final.pptx` (exact image identity/count, notes, native tables/formulas/structure/flat). `run_attention_baseline.py` now only prepares inputs, calls deliver and asserts; it does not duplicate orchestration.
5. **Inline-math boundary.** Display equations are native OMML. Inline math variables in body text remain ordinary text and are not covered by display-equation tests. A shape declared in `manifest.inline_math` must carry native `m:oMath` or delivery fails closed; otherwise the report stays `inline_math_status=NOT_DECLARED` and no coverage is claimed. Recorded as structural debt SD-008.
6. **Two skips verified.** `test_omml_math.RealIntegrationTests` requires `PPTX_OMML_INTEGRATION=1` (it previously ran for real locally with `x^2+y` → `m:sSup` when dependencies are present); `test_toolchain_pins` MathJax version check requires `MATHJAX_DIR`. Both are environment gates, not defects.

## Pinned dependencies

| Package | Version | License | Role |
| --- | --- | --- | --- |
| dom-to-pptx (npm) | 2.1.3 | MIT | HTML/SVG-to-PPTX converter (`dom-to-pptx-exporter`) |
| mathjax (npm) | 4.1.3 | Apache-2.0 | HTML preview rendering only, never exported as formulas |
| latex2mathml (Python) | 3.81.1 | MIT | LaTeX → MathML |
| mathml2omml (npm) | 0.5.0 | LGPL-3.0-or-later | MathML → OMML (scheme B, ESM) |

`mathml2omml` is LGPL-3.0-or-later and is disclosed here as a dependency obligation. Dependencies are unchanged from RC.1.

## Verification status

- Source commit: `a3ccb43…` on `main` (account NoRegret-L); final convergence landed across commits `35623bd` → `a3ccb43`.
- All four workflows passed on the final commit, including real-browser static-snapshot conversion and measured-geometry image binding:
  - [Quality](https://github.com/NoRegret-L/skills/actions/runs/50036517690) — success (20 s)
  - [Converter](https://github.com/NoRegret-L/skills/actions/runs/50036517655) — success (1 m 51 s; real browser snapshot + render smoke)
  - [Integration](https://github.com/NoRegret-L/skills/actions/runs/50036517667) — success (1 m 10 s)
  - [Baseline](https://github.com/NoRegret-L/skills/actions/runs/50036517762) — success (2 m 49 s; design smoke, full English 12-page, full Chinese 12-page, OfficeCLI native, real measured image geometry, BLEU three-line emphasis on the delivered PPTX)
- Local fast suite: 128 tests, 0 failures (2 environment-gated skips), ~5 s.
- CI passing is structural/render evidence only, not Windows desktop or visual acceptance.

## Open gates

- **Windows desktop PowerPoint visual acceptance:** not done. No desktop compatibility claim.
- **Full private TYUT branded HTML-to-PPTX conversion:** not re-verified for RC.2 on the new pipeline.
- **Isolated installation:** smoke test pending.
- **Independent model-trigger routing:** not verified; report model/configuration and raw cases separately before claiming trigger validation.
- **mathml2omml LGPL-3.0-or-later:** disclosed; downstream packaging obligations apply.
- **Inline maths native OMML not covered by default:** see [structural debt](../structural-debt.md) SD-008; undeclared inline math is reported `NOT_DECLARED`, never PASS.
- **Static snapshot real-browser CI verification:** passed — converter and baseline workflows derived the static copy in a real headless Chromium with runtime request blocking; no blocked external request and slide counts matched.
- **CI passing is not visual acceptance:** every slide still requires manual render review.

See [structural debt](../structural-debt.md) SD-006 for the two release-blocking acceptance items.
