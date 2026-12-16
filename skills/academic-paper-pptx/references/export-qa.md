# Export and staged acceptance

Entry condition: an explicitly approved HTML revision and valid freeze receipt from [iteration workflow](iteration-workflow.md).

## Export

Run scripts/deck_state.py verify against the frozen receipt immediately before conversion. Use a clean export copy. The pinned converter is `dom-to-pptx@2.1.3` (npm, MIT; CLI `dom-to-pptx-exporter`): local HTML or http URL input, select `.slide`, `--width/--height` (inches) and `--bw/--bh` (viewport px); verified 16:9 = 13.333333×7.5in + 1920×1080px. Pass the unpacked npm package directory containing package.json version 2.1.3 as `--converter`:

```bash
python scripts/export_deck.py <source> --receipt <frozen.json> --converter <dom-to-pptx package dir with package.json v2.1.3> --workspace <new-export>
```

Install the pinned npm package per its documentation. The wrapper verifies the frozen source and converter version. `dom-to-pptx` does not emit OfficeMath, `.audited.html` or a measurement cache; because there is no audited HTML, source approval is verified by the freeze receipt plus a fresh `deck_state.py verify` and by checking the exported pages against the approved source manually. The resulting candidate is not a delivery until QA passes. Preserve the workspace.

Local resources are served only through a controlled loopback server: export uses local relative resources exclusively; the wrapper scans and rejects any http(s) or external network resource. The approved HTML must not be modified during export; source-freeze verification remains mandatory and any change fails closed. Review supported CSS before layout. Text/simple geometry stay native; complex original research figures and unsupported local decorations may be images. Never rasterize a whole slide. Do not disable preflight.

## Equations

Keep an independent manifest of stable equation ID, slide ID, original LaTeX, exact source location, intended appearance and measured geometry. MathJax `4.1.3` (npm, Apache-2.0) renders formulas in HTML **for preview only**; never export MathJax SVG/PNG as a formula. Native formulas use scheme B: `latex2mathml==3.81.1` (Python, MIT) converts LaTeX → MathML, then `mathml2omml@0.5.0` (npm, ESM, LGPL-3.0-or-later) converts MathML → OMML, injected by `scripts/native_office_math.py`. Point `PPTX_MATHML2OMML` at the installed mathml2omml node_module path. Ambiguous or unsupported formulas fail closed; there is no silent image or plain-text downgrade.

Follow [native operations](native-operations.md) for OfficeCLI probes and verified fallbacks. Independently map each native equation shape: first inspect the actual converted shape and verify that it corresponds to the approved LaTeX; record its XML SHA-256, slide order, name and geometry. Check native math identity/count, semantic equivalence, position and rendering, including fractions, superscripts/subscripts, brackets, radicals and matrices as applicable. Do not claim complete PPTX delivery if a required native equation is unmet or was degraded to an image.

## Speaker notes

For structured notes with adaptive duration, prepare an approved notes manifest (`presentation.duration_minutes` plus one `notes` entry per slide with `sections`/`items` or a `script`) and run `python scripts/speaker_notes.py <candidate.pptx> <noted.pptx> --manifest <notes.json>` on a separate new output. Notes are written into native PowerPoint notes slides, never into slide text or pictures; the source deck is unchanged. This is optional and does not waive any gate below.

## Gates

- Source: evidence, paragraph order, natural argument units, original figure hashes, citations and semantic emphasis.
- HTML: run scripts/qa_html.py; manually inspect all pages at actual size, title fit, overlap, figure labels and formula appearance. Recheck shared CSS/assets and locked pages. Record actual fonts and renderer.
- Conversion: check source approval and page order; preserve native text, simple shapes and tables, expected figure embedding and math. Inspect mapping from independently prepared expectations, not reconstructed output.
- PPTX: run `python scripts/qa_pptx_objects.py output.pptx --manifest expected.json` where expected.json contains slides in order with required native text snippets and exact equation names, e.g. {"slides":[{"text":["Conclusion"],"equations":["eq-01"]}]}. For the default flat academic theme additionally pass --flat-style; this restores the strict V3.2 checks for explicit white backgrounds, nonzero effect references, gray named panels and unprotected inherited effects. Fix layout/content at the approved HTML source; never globally restyle an unrelated existing deck. Inspect layout/master/theme effects, white background, no gray decorative body panels, header/footer, native object bounds and scientific content. Structural checks are not visual proof.
- Rendering: open and render the actual PPTX (PowerPoint preferred, LibreOffice with disclosed limitations). Review every slide for overflow and overlap, each equation for fidelity, and all changed pages against approved HTML. Record actual writer, fallback reasons, reviewed pages and unmet gates.

Deliver final PPTX only after approval and verified mandatory gates. Preserve approved HTML and manifests; provide a concise QA report. Partial artifacts must be labeled as such.

With the new converter there is no measurement cache or `.audited.html`; equivalent verification is the frozen-source receipt plus fresh `deck_state.py verify`, converter version check, and manual comparison of every exported page against the approved source. For legacy fixtures that still contain a single image equation preview, retain its source-relative asset path and SHA-256 in the equation manifest; `scripts/map_converted_images.py` can bind an approved local image to exactly one screenshot and one embedded picture by SHA-256 before native replacement. Legacy adapters intentionally reject multi-object previews, ambiguous matching and altered source files. They do not authenticate the math or substitute for visual review. Figure checks can reuse the same binding without replacing the figure.

For an approved **new** default flat academic deck only, `python scripts/normalize_flat.py candidate.pptx normalized.pptx --authorized-new-default-theme` restores the earlier package-level no-inherited-shadow/white-background sanitizer. It narrowly patches XML effect definitions and backgrounds, does not delete named gray panels or change text/media, and must be followed by strict `qa_pptx_objects.py --flat-style` and actual render review. It is not authorized for a local existing-deck edit or an alternate template. For mapped single-image table previews, `replace_table.py` creates an editable native table from independently approved rectangular cells (OfficeCLI first, guarded python-pptx fallback). Keep semantic HTML/table data, source locator and image hash; do not replace unidentified multi-object tables or infer cell values from screenshots. Table appearance needs separate visual review.

For native formulas, page count or XML structure alone cannot establish render visibility. With LibreOffice, install both Impress and Math and record the renderer version. `python scripts/check_rendered_math.py output.pptx actual-render.pdf --manifest manifest.json` uses one independent negative-control render with all disjoint native equation shapes removed; it requires a visible difference in each expected equation region. This checks visible contribution, not semantic or typographic fidelity. Inspect all actual rendered equations. A failure blocks final delivery; never use a screenshot replacement to make it pass.

Use `--width 13.333333 --height 7.5 --bw 1920 --bh 1080` for the canonical 16:9 canvas / 1920×1080 px; 2 CSS px = 1 final PPTX pt (other sizes require actual measurement). Preserve image aspect ratios and size previews from the approved displayed font size and screenshot pixel density, not arbitrary compression. `python scripts/qa_rendered_text.py actual-render.pdf --manifest manifest.json` checks required editable text and table-cell text in the actual PDF; it requires PyMuPDF. This can detect missing glyphs/text but does not establish visual fit or semantic correctness. Review actual CJK fonts and render each slide.

For the new default visual design contract, run the native role/geometry gate from design-system.md in addition to existing structural, flat, evidence, rendered text and visible-math checks. Use the equation and table roles in design-tokens.json; tables must be academic three-line style. Unbranded and legacy regression fixtures are not evidence of default TYUT brand delivery. If converter native boxes need alignment, do it only on a separate approved export candidate and re-render; never change source approval or silently shrink fonts.

**Acceptance limits:** native formulas are required — MathJax SVG/PNG or any image/text substitute is not an acceptable equation preview in the PPTX. Windows desktop PowerPoint visual acceptance has **not** been performed for V4.1.0-RC.1; do not claim desktop compatibility. Render checks use LibreOffice with disclosed limitations and require manual review of every slide.
