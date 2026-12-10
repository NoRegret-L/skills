# Export and staged acceptance

Default delivery is HTML (with assets). Only explicit user satisfaction with the reviewed revision authorizes PPTX export. A freeze receipt is evidence of the recorded confirmation, not authentication.

## Export

Run scripts/deck_state.py verify against the frozen receipt immediately before conversion. Use a clean export copy. The existing pinned upstream adapter remains authoritative:

```bash
git clone https://github.com/Hasasasa/html-to-editable-pptx.git .tools/html-to-editable-pptx
git -C .tools/html-to-editable-pptx checkout --detach 17c1dbb76e958543dc2741a7d50ca374354f33b7
python scripts/export_deck.py path/to/source --receipt path/to/frozen.json --converter .tools/html-to-editable-pptx --workspace path/to/new-export
```

Install dependencies and Chromium according to upstream documentation. The wrapper verifies the frozen source, pinned checkout and working copy, then checks the converter's effective audited HTML; the resulting candidate is not a delivery until QA passes. Preserve the workspace and audit artifacts. Review supported CSS before layout. Text/simple geometry stay native; complex original research figures and unsupported local decorations may be images. Never rasterize a whole slide. Compare actual audited.html with approved source and return to review if changed. Do not disable upstream preflight or audits.

## Equations

Keep an independent manifest of stable equation ID, slide ID, original LaTeX, exact source location, intended appearance and measured geometry. Render with locally available KaTeX in HTML. Do not assume KaTeX/SVG export is editable. Probe OfficeCLI for native operations first; if unsupported/unavailable use verified Pandoc OMML and python-pptx via scripts/native_office_math.py. Use scripts/replace_equation.py for independently mapped single text/picture placeholders or existing native math. First inspect the actual converted shape and verify that it corresponds to the approved LaTeX; record its XML SHA-256, slide order, name and geometry. Then invoke replace with a new output, --expected-sha256, --id, --latex, --source, --size-pt and --color. It attempts OfficeCLI native math first, then python-pptx/Pandoc on missing or explicitly unsupported capability. It retains shape identity/geometry and other package parts. Complex/grouped or ambiguous multi-object KaTeX previews still require verified manual mapping and must not be removed speculatively. Check actual native math identity/count, semantic equivalence, position and rendering. Do not claim complete PPTX delivery if required native equations are unmet.

## Gates

- Source: evidence, paragraph order, natural argument units, original figure hashes, citations and semantic emphasis.
- HTML: run scripts/qa_html.py; manually inspect all pages at actual size, title fit, overlap, figure labels and formula appearance. Recheck shared CSS/assets and locked pages. Record actual fonts and renderer.
- Conversion: check source approval and page order; preserve native text, simple shapes and tables, expected figure embedding and math. Inspect mapping from independently prepared expectations, not reconstructed output.
- PPTX: run `python scripts/qa_pptx_objects.py output.pptx --manifest expected.json` where expected.json contains slides in order with required native text snippets and exact equation names, e.g. {"slides":[{"text":["Conclusion"],"equations":["eq-01"]}]}. For the default flat academic theme additionally pass --flat-style; this restores the strict V3.2 checks for explicit white backgrounds, nonzero effect references, gray named panels and unprotected inherited effects. Fix layout/content at the approved HTML source; never globally restyle an unrelated existing deck. Inspect layout/master/theme effects, white background, no gray decorative body panels, header/footer, native object bounds and scientific content. Structural checks are not visual proof.
- Rendering: open and render the actual PPTX (PowerPoint preferred, LibreOffice with disclosed limitations). Review every slide for overflow and overlap, each equation for fidelity, and all changed pages against approved HTML. Record actual writer, fallback reasons, reviewed pages and unmet gates.

Deliver final PPTX only after approval and verified mandatory gates. Preserve approved HTML and manifests; provide a concise QA report. Partial artifacts must be labeled as such.

For a single-image KaTeX preview, retain its source-relative asset path and SHA-256 in the equation manifest. The pinned converter records `img` screenshots in `candidate_audit/_cache/measurements.json`. `scripts/map_converted_images.py` binds an approved local image to exactly one measured screenshot and exactly one embedded picture by SHA-256, then delegates to `replace_equation.py`. This adapter intentionally rejects multi-object previews, ambiguous matching, missing audit cache, and altered source files. It does not authenticate the math or substitute for visual review. Figure checks can reuse the same binding without replacing the figure.

For an approved **new** default flat academic deck only, `python scripts/normalize_flat.py candidate.pptx normalized.pptx --authorized-new-default-theme` restores the earlier package-level no-inherited-shadow/white-background sanitizer. It narrowly patches XML effect definitions and backgrounds, does not delete named gray panels or change text/media, and must be followed by strict `qa_pptx_objects.py --flat-style` and actual render review. It is not authorized for a local existing-deck edit or an alternate template. For mapped single-image table previews, `replace_table.py` creates an editable native table from independently approved rectangular cells (OfficeCLI first, guarded python-pptx fallback). Keep semantic HTML/table data, source locator and image hash; do not replace unidentified multi-object tables or infer cell values from screenshots. Table appearance needs separate visual review.

For native formulas, page count or XML structure alone cannot establish render visibility. With LibreOffice, install both Impress and Math and record the renderer version. `python scripts/check_rendered_math.py output.pptx actual-render.pdf --manifest manifest.json` uses one independent negative-control render with all disjoint native equation shapes removed; it requires a visible difference in each expected equation region. This checks visible contribution, not semantic or typographic fidelity. Inspect all actual rendered equations. A failure blocks final delivery; never use a screenshot replacement to make it pass.

Use the pinned converter's canonical 1920×1080 canvas for predictable type scaling (other sizes require actual measurement). Preserve image aspect ratios and choose equation preview dimensions from the approved displayed font size and screenshot pixel density, not an arbitrary maximum-height compression. `python scripts/qa_rendered_text.py actual-render.pdf --manifest manifest.json` checks required editable text and table-cell text in the actual PDF; it requires PyMuPDF. This can detect missing glyphs/text but does not establish visual fit or semantic correctness. Review actual CJK fonts and render each slide.

For the new default visual design contract, run the native role/geometry gate from design-system.md in addition to existing structural, flat, evidence, rendered text and visible-math checks. Equation and table replacement must use the approved semantic size (21 and 18 pt respectively). The legacy baseline is not evidence of the new typography contract. If converter native boxes need alignment, do it only on a separate approved export candidate and re-render; never change source approval or silently shrink fonts.
