# Evidence and academic content

Applies to source-grounded creation and authorized content expansion; existing-deck local edits preserve the original content.

- **Grill-me:** inherit settled decisions, inspect source/tooling first, reopen only affected unresolved choices. Confirm the initial specification and final revision; do not re-ask resolved questions for local visual edits.
- **Natural pagination:** preserve source paragraph order and coherent argument units. Group adjacent paragraphs only when they support a common conclusion. Measure actual available area with installed fonts; split at paragraph boundaries, then complete sentence groups if necessary. Never impose target/minimum/maximum page counts or arbitrary word thresholds. Keep equations with explanations; move figures to adjacent pages rather than truncate.
- **Titles:** generate source-supported conclusion-led short topics; choose a semantically equivalent candidate that fits one line using actual font measurement. Retain conclusion and quantitative findings; move detail into body. If none fit, rewrite or repaginate rather than truncate.
- **Figures:** user-authorized images, then paper originals, then official figures. Do not invent decorative mechanism diagrams when no source exists. A faithful redraw is allowed only with explicit non-original labeling and provenance. Preserve axes, legend, values, aspect ratio and crop history; record SHA-256 of source and used asset.
- **Language:** remove defensive filler without erasing scope, uncertainty, limitations, citations or numerical evidence. Separate author claims from interpretation and additional derivations.

## Equations and evidence boundaries

Explain motivation, assumptions, variables, mathematical operations and downstream mechanism in source derivation order. Keep canonical LaTeX and exact source location; [export and QA](export-qa.md) owns native math implementation and verification. A source figure containing an equation may remain an original evidence image; authored or rearranged standalone equations require native OfficeMath.

Use independent evidence for each added explanation; if the source cannot be verified, omit the addition. Preserve original facts, numbers, citations and order when editing a deck unless a content change is explicitly authorized. Record precise crop boundaries and original/used asset hashes. Verify diagram connections and axes, labels, units and data against the source.

For visual roles see [design system](design-system.md); for layout and page boundaries see [iteration workflow](iteration-workflow.md). 

## Executable source checks

The source-plan shape is an object with claims keyed by ID (title, evidence_ids) and ordered items (id, claim_id, kind). Paragraphs carry text and source; optional emphasis marks have text and role. Equations carry latex and source. Tables carry headers, rows and source. Figures carry asset, sha256, source_kind, source_locator and caption; faithful redraws also carry reason and original_url. The evidence ledger is an array of records with id, verified_against_source, source/location or paper_id/paper_version/locator. Supplemental records include source_excerpt, claim, slide_text and placement. Generate the data from approved source material.

Run `python scripts/qa_academic_source.py source.json evidence.json`. Optionally pass --fragments extracted.json, an array of independently extracted content blocks in slide order with source_id, kind and the corresponding text/latex/headers/rows/sha256/source_locator fields. It detects missing/reordered items, changed contents, paragraph splits within sentences and split non-paragraph objects; the manifest must describe actual content rather than reusing the input as supposed evidence. Structural PASS does not prove correctness, visual fit, or original-source verification.
