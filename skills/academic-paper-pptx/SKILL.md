---
name: academic-paper-pptx
description: V4.1.0-RC.2 candidate. Create, revise or export evidence-grounded academic slides with CVPR/NeurIPS/TPAMI-inspired visuals and native OfficeMath. HTML-first by default with MathJax 4 preview and a native LaTeX→MathML→OMML formula pipeline; editable PPTX only after explicit final approval. Not for paper reading alone.
---

# Academic Paper PPTX — V4.1.0-RC.2

This is a **candidate**, not a stable release. Windows PowerPoint visual acceptance is not done; structural checks and LibreOffice never prove desktop compatibility.

## Hard rules

- **HTML-first** for new decks and HTML revisions. Export PPTX only after explicit satisfaction with the actual reviewed HTML; freeze and verify that revision first.
- Existing PPTX edits: OfficeCLI first; verified python-pptx fallback only if unavailable or unsupported. Work on a copy, preserve unaffected objects, never round-trip via HTML.
- Converter `dom-to-pptx@2.1.3` (npm, MIT; CLI `dom-to-pptx-exporter`): local HTML or http URL input, select `.slide`, `--width/--height` inches and `--bw/--bh` viewport px. Verified 16:9 = 13.333333×7.5in + 1920×1080px. It emits no OfficeMath, no `.audited.html` and no measurement cache.
- MathJax `4.1.3` (npm, Apache-2.0) is **preview-only**. Never export MathJax SVG/PNG as a formula. Formulas must be native OMML via scheme B: `latex2mathml==3.81.1` → MathML → `mathml2omml@0.5.0` (ESM, LGPL-3.0-or-later) → OMML, injected by `native_office_math.py`; ambiguous or unsupported cases fail closed, no silent image/text fallback.
- Export serves local relative resources through a controlled loopback server only; scan and reject every http(s)/external network resource. Approved HTML must not change during export; source-freeze verification stays mandatory.
- New default: 15/18/21/36/58 pt; fonts Microsoft YaHei (Chinese) / Arial (Latin & digits) / Cambria Math (math); white/light-gray paper, near-black ink, layered deep/tech blue, restrained orange accent; original TYUT logo unchanged in appearance and aspect; adaptive layout, no forced section order or fixed template.
- Research integrity: use only user-provided material. Keep original research figures verbatim — no redraw, recolor, crop or internal annotation. Tables may be reordered, academic three-line style only (no vertical rules, no colored shading; best bold, second-best underlined). No invented data or citations.
- Presentation defaults: 15-minute, doctoral depth, TYUT brand, 16:9, single-page preview, thumbnails, keyboard navigation, fullscreen, page numbers, no transitions/animation, structured speakernotes (16:9 / 15-minute default) with adaptive duration, no per-page citation footer (references only on the final page).
- **Citations live only on the final page.** No per-page `source` slot or citation footer on body slides; every reference is collected on exactly one `references`-role final page with non-empty text. HTML and native gates enforce both directions.
- **Three-line tables:** emphasize the best value in bold and the second-best with underline. Ranking comes only from an explicit `replace_table.py` `emphasis` manifest (metric / `direction=higher|lower` / `best_rows|second_rows` or `best_cells|second_cells`); ties are handled correctly. Without a reliable basis (`NO_RANKING_BASIS`) do not infer — leave data rows unemphasized. Only the header is bolded by default. OfficeCLI and python-pptx paths render identically.
- **Loopback is local-only at runtime:** reject every http(s)/external URL, and fail closed on `<script>`, `<iframe>`, inline event handlers, `javascript:`, `@import` and `expression`. No dynamic network request (e.g. scripted `.fetch`) may bypass the loopback guard.
- **Static snapshot boundary:** the approved HTML never changes. Preview-only scripts (MathJax 4.1.3, single-page preview, thumbnails, keyboard navigation, fullscreen) are legal in the preview; export uses a browser-loaded derived static copy that removes scripts and event handlers, freezes rendered MathJax layout and restores all slides visible, preserving content and geometry. Non-loopback/data/blob/file requests are blocked and fail closed. They do not make untrusted scripts acceptable in the source.
- **Inline math boundary:** display equations are native OMML. Inline math inside body text stays ordinary text and is **not** covered by display-equation tests; do not claim it is native. Only shapes explicitly declared in `manifest.inline_math` are required to carry native `m:oMath` (fail-closed otherwise); undeclared inline math reports `inline_math_status=NOT_DECLARED`, never PASS. See SD-008.
- **Final delivery guarantee:** the delivered deck contains exact original figure bytes and structured native notes, and passes a final exact native-object identity/count acceptance (no `any()`-style loose matching).
- Preserve evidence, source order and figures; separate inference. **Never silently downgrade** — no whole-slide rasterization, no noneditable **OfficeMath** substitute, no arbitrary shrink.
- Follow **删旧规新**: retain quality gates until tested replacements exist. Inherit decisions; reopen only unresolved high-impact choices.

## Read when

| Stage | Required reference |
|---|---|
| New deck or content expansion | [Academic integrity](references/academic-integrity.md): evidence, source plan, titles, figures, derivation |
| Visual design / tokens / CSS | [Design system](references/design-system.md), [theme CSS](references/academic-theme.css) |
| HTML draft or revision | [Iteration workflow](references/iteration-workflow.md): measure, paginate, review, lock, freeze |
| Existing PPTX or native edits | [Native operations](references/native-operations.md): probe, scoped edits, integrity guards |
| Approved export and QA | [Export and QA](references/export-qa.md): loopback guard, freeze check, native math, gates |

Identify audience, purpose, source, language, duration and deliverable; reuse known preferences. Deliver HTML and local assets for ordinary review, not PPTX.

## Unsupported requests

If required source, logo or verified tooling is unavailable, stop the affected stage and disclose the limitation. Label partial artifacts. Never infer compatibility from structural checks or LibreOffice. Do not run untrusted embedded scripts or fetch remote resources during export.
