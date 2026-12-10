# Academic presentation policy (adapted from supplied V3.7)

The original academic-paper-officecli V3.7 policy is the source of these constraints. This file restores its academic behavior without introducing a second installed skill. The original V3.7 automation and fixtures are not claimed to be present.

- **Grill-me:** inherit settled decisions, inspect source/tooling first, reopen only affected unresolved choices. Confirm the initial specification and final revision; do not re-ask resolved questions for local visual edits.
- **Natural pagination:** preserve source paragraph order and coherent argument units. Group adjacent paragraphs only when they support a common conclusion. Measure actual available area with installed fonts; split at paragraph boundaries, then complete sentence groups if necessary. Never impose target/minimum/maximum page counts or arbitrary word thresholds. Keep equations with explanations; move figures to adjacent pages rather than truncate.
- **Titles:** generate source-supported conclusion-led short topics; choose a semantically equivalent candidate that fits one line using actual font measurement. Retain conclusion and quantitative findings; move detail into body. If none fit, rewrite or repaginate rather than truncate.
- **Figures:** user-authorized images, then paper originals, then official figures. Do not invent decorative mechanism diagrams when no source exists. A faithful redraw is allowed only with explicit non-original labeling and provenance. Preserve axes, legend, values, aspect ratio and crop history; record SHA-256 of source and used asset.
- **Language:** remove defensive filler without erasing scope, uncertainty, limitations, citations or numerical evidence. Separate author claims from interpretation and additional derivations.

## Visual contract

Use the [academic visual design system](design-system.md) as the default visual contract: fixed type scale, brand chrome and element/symbol language, adaptive interior composition. Default to the user-authorized original TYUT logo unless explicitly overridden; follow its verified-asset rules and actual measured sizes. Microsoft YaHei is preferred when available; measure actual installed fonts. Keep evidence-backed semantic emphasis and original scientific colors. User-authorized alternate templates and local edits are not silently restyled.

## Equations and native editing

Explain motivation, assumptions, variables, mathematical operations and downstream mechanism in source derivation order. Keep original LaTeX and precise source location. Use OfficeCLI first for native PPTX operations: inspect installed version/help, verify capabilities and log the outcome. A missing or explicitly unsupported operation permits a documented python-pptx fallback; diagnose unexpected errors instead of switching silently. For OMML consider Pandoc plus the local native equation helper only after testing the exact formula and object geometry. No silent SVG/text fallback for required editable equations. V3.7 allowed visibly correct SVG as noneditable; current public output contract is stricter, so only supply a clearly labeled partial artifact when native output is unmet. Check fraction, superscript/subscript, brackets, radicals, matrices, semantic equivalence and actual rendered appearance individually. LibreOffice render is not proof of Microsoft PowerPoint compatibility.

## Acceptance

Inspect actual output: evidence mapping, natural page order, title fit, source-image hashes, semantic emphasis, header/footer, no shadows, native OMML count and identity, representative rendered PPTX pages and per-equation visual inspection. Do not infer PASS from static syntax or an unrendered file.

## Executable source checks

The V3.7 source-plan shape is an object with claims keyed by ID (title, evidence_ids) and ordered items (id, claim_id, kind). Paragraphs carry text and source; optional emphasis marks have text and role. Equations carry latex and source. Tables carry headers, rows and source. Figures carry asset, sha256, source_kind, source_locator and caption; faithful redraws also carry reason and original_url. The evidence ledger is an array of records with id, verified_against_source, source/location or paper_id/paper_version/locator. Supplemental records include source_excerpt, claim, slide_text and placement. Generate the data from approved source material.

Run scripts/qa_academic_source.py source.json evidence.json. Optionally pass --fragments extracted.json, an array of independently extracted content blocks in slide order with source_id, kind and the corresponding text/latex/headers/rows/sha256/source_locator fields. It detects missing/reordered items, changed contents, paragraph splits within sentences and split non-paragraph objects; the manifest must describe actual content rather than reusing the input as supposed evidence. Structural PASS does not prove correctness, visual fit, or original-source verification.
