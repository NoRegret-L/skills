# HTML-first iteration and approval

Use Git or the user's existing version control for reversible versions; do not implement another VCS. Frontend Slides (https://github.com/zarazhangrui/frontend-slides) is a design-method reference, not a mandatory sibling skill. Use its browser preview and local iteration principles; the academic rules take precedence over generic decorative presets.

## Workspace

Keep an untouched original and a dedicated working source directory containing deck.html and its local assets. Keep version receipts, previews, converter caches and exports **outside** that directory. Use one .slide root per slide, with a stable unique data-slide-id on a section, div or article. Close slide roots explicitly. Use source IDs for evidence; do not encode content in CSS pseudo-elements. Prefer static, locally available assets; no unreviewed external scripts, fonts or remote resources. Keep Git history (or snapshots in the user's existing version control) of the source, not generated cache files.

## Iteration

1. Render the working deck in a browser at the actual slide size, inspect overflow, clipping, titles, citations, figures and formula layout. Run `python scripts/qa_html.py deck.html` and, for the default academic theme, `python scripts/qa_design.py html deck.html`. Record verified font/renderer identity and manual findings. Capture the reviewed source snapshot:
   `python scripts/deck_state.py capture path/to/source --out reviewed-v1.json`
2. For each feedback round modify only authorized content. Compare before accepting changes:
   `python scripts/deck_state.py compare path/to/source --baseline reviewed-v1.json --lock slide-01`
   Repeat --lock for each approved page. A nonzero exit for locked conflicts requires reverting or explicit user approval to unlock and re-review. Shared markup, any asset change, or slide order changes conservatively require full review. Source-only diffs do not prove visual equivalence, e.g. CSS selectors within a slide may affect siblings; use a full browser review if scope is uncertain.
3. Capture a new uniquely named receipt after visual review and commit the source revision to the project's version history. Store the change request and locked IDs with that revision. Roll back through version control into a new working revision; never overwrite the immutable source.
4. Only after explicit approval of the actual reviewed version, freeze:
   `python scripts/deck_state.py freeze path/to/source --baseline reviewed-v2.json --approval "actual user confirmation reference" --out frozen-v2.json`
   The receipt records approval; the script does not authenticate a human or perform visual review.
5. Immediately before export verify:
   `python scripts/deck_state.py verify path/to/source --baseline frozen-v2.json`
   Nonzero means stop, review and obtain approval again. Export a separate copy of the frozen directory, leaving source and receipt intact.

## Export boundary

After freeze, follow [export and QA](export-qa.md) for the pinned `dom-to-pptx@2.1.3` converter and mandatory checks. The new converter has no measurement cache or `.audited.html`; source approval is verified by the freeze receipt and a fresh `deck_state.py verify`. Always run a full final export. MathJax `4.1.3` renders formulas in the HTML preview only — never export its SVG/PNG as a formula; native OMML comes from the separate scheme-B pipeline. The export derives a browser-loaded **static snapshot** from the frozen HTML: preview scripts/events are removed, MathJax's rendered layout is frozen and all slides are restored visible, while content and geometry are preserved and the approved source stays unchanged; a blocked network request or slide-count mismatch fails closed. This snapshot is for the converter only — it does not authorize untrusted scripts in the approved source.

## Limitations

The source fingerprint detects changes, not semantic equivalence, and cannot prevent changes to remote resources or fonts. Keep resources local; inspect browser rendering and compare actual PPTX render separately. No browser editor, converter engine or model-trigger evaluation is implemented by this helper.

## Measured natural pagination

Use the default design-system fixed chrome and direct .slide-body body slot for new academic decks; the historical .academic-page grid shell remains a compatibility option for other approved contracts. Put ordered, source-supported indivisible argument units (paragraphs, sentence groups, equation plus explanation, figure plus caption) as direct children of .slide-body with unique data-page-unit IDs. Do not use absolutely positioned units or slide-wide selectors that depend on sibling indices. Run:

```bash
python scripts/qa_html.py draft.html --plan-pagination
```

The planner clones each draft page with the actual computed header/body/footer geometry, inserts groups in source order, and starts a new page when the next group no longer fits. It returns ordered page groups, not an edited deck. A group that cannot fit by itself requires source-aware subdivision or a different layout; a failing plan must not be applied. Use the plan to author a separate working revision, stable new slide IDs and supported conclusion titles; remeasure the real final pages and manually review figures/overlap. No fixed word count or fill ratio. The planner does not infer semantics, split equations/figures, authenticate sources or certify layout after reauthoring.

Layout checks use floating-point DOM/text-range rectangles against the actual slide and clipping ancestors. An ordinary visible-overflow paragraph's line box is not a clipping boundary: CJK font metrics and rounded CSSOM scroll measurements may exceed it without visual loss. Keep horizontal allocated-width checks and conservative scroll checks for real clipping containers; never shrink text to satisfy a rounding artifact. Transformed/complex clips, overlap, and glyph ink remain manual visual review items. The same geometry gate is used by the pagination planner. References: https://developer.mozilla.org/en-US/docs/Web/API/Element/scrollHeight and https://developer.mozilla.org/en-US/docs/Web/API/Element/getBoundingClientRect.
