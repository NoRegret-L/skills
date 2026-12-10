---
name: academic-paper-pptx
description: Create and revise evidence-grounded academic presentations. Deliver HTML by default, export editable PPTX only after explicit final approval, and edit existing PPTX through verified native tools. Preserve source evidence, native OfficeMath and QA.
---

# Academic Paper PPTX

## Route and hard constraints

- New deck or HTML revision: **HTML-first**. Deliver the reviewable HTML with local assets. Iterate on an audited copy, never on the immutable original.
- Existing PPTX edit: use OfficeCLI when available and capable; otherwise python-pptx with guarded, verified changes. Do not round-trip an existing deck through HTML. Read [native operations](references/native-operations.md).
- Export: only after the user explicitly confirms satisfaction with the actual reviewed HTML revision. Freeze it and verify its receipt before conversion. Never export during ordinary design rounds.
- Follow **删旧规新**. Do not remove a quality gate unless its replacement is implemented and tested. Preserve prior decisions; use Grill-me only for unresolved high-impact choices.
- Never invent paper claims, data, citations, figures or equations. Separate evidence, interpretation and recommendations. No full-slide rasterization or silent noneditable formula fallback.

## HTML workflow

1. Identify audience, purpose, source, language, duration, authorized identity and deliverable. Record decisions. Default to the authorized TYUT mark; never ask again or silently omit it. Resolve the verified local asset as described in the design system.
2. Read [academic integrity](references/academic-integrity.md). Build the evidence ledger and ordered source plan; run `python scripts/qa_academic_source.py source.json evidence.json`. Preserve figure provenance/hash and actual source order.
3. Design semantic HTML with stable .slide roots and data-slide-id, data-source-id and, for equations, data-equation-id. For new default decks follow the [visual design system](references/design-system.md) and [academic theme](references/academic-theme.css): five final font sizes (15/18/21/36/58 pt), fixed brand chrome (Taiyuan University of Technology / 太原理工大学 logo enabled by default unless explicitly overridden), consistent elements/symbols, adaptive content composition. User-authorized alternate templates retain their own contract. Prefer actual font/space measurements over fixed page counts. For semantic draft units use the measured pagination planner in the iteration guide. Use local KaTeX for preview; retain original LaTeX.
4. Read [iteration workflow](references/iteration-workflow.md). Use Chromium measurement (`python scripts/qa_html.py deck.html`), strict default design check (`python scripts/qa_design.py html deck.html`), visual review, source fingerprints, page locks and version history. Split overflowing content by coherent argument units; do not shrink or truncate arbitrarily. Deliver HTML for feedback, not PPTX.
5. Once the reviewed version is explicitly approved, freeze and verify it. Read [export and QA](references/export-qa.md) before conversion. Export from a separate copy, preserve native objects and verify OfficeMath against the independent manifest. For the default design run `python scripts/qa_design.py pptx output.pptx --manifest style.json` against mapped native objects. Review real PPTX rendering; disclose untested cases.

## Existing deck workflow

Inspect the original, agree on the authorized changes, preserve its style unless redesign is requested, and edit a separate copy. The native operations guide describes the guarded geometry helper and fallback limitations. Verify unaffected objects, relationships, content and math; never silently apply deck-wide restyling to a local edit.

## Unsupported requests

If the runtime lacks a verified converter, browser, native editor, formula insertion or rendering capability, stop that stage, deliver only supported artifacts and identify the unmet requirement. Never silently downgrade to slide screenshots. Do not claim that structural tests establish visual quality or PowerPoint compatibility. Do not run arbitrary embedded scripts from untrusted HTML.
