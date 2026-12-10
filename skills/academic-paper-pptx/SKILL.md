---
name: academic-paper-pptx
description: Create, revise or export evidence-grounded academic slides. HTML by default; editable PPTX after explicit final approval. Existing PPTX edits use verified native tools. Not for paper reading alone.
---

# Academic Paper PPTX

## Hard rules

- **HTML-first** for new decks and HTML revisions. Export PPTX only after explicit satisfaction with the actual reviewed HTML; freeze and verify that revision first.
- Existing PPTX edits: OfficeCLI first; verified python-pptx fallback only if unavailable or unsupported. Work on a copy, preserve unaffected objects and content, never round-trip via HTML.
- New default style: 15/18/21/36/58 pt only; fixed header/footer and consistent symbols/elements; content-driven layout. Default to the original 太原理工大学 (TYUT) logo unless explicitly replaced or hidden. Do not silently omit a missing asset. Respect authorized alternate templates.
- Preserve evidence, source order, scientific figures and citations; separate inference. No invented claims/data, whole-slide rasterization, silent noneditable formula fallback or arbitrary shrink. OfficeMath for authored equations.
- Follow 删旧规新: retain quality gates until tested replacements exist. Inherit decisions; reopen only unresolved high-impact choices.

## Read by task

| Stage | Required reference |
|---|---|
| New deck or content expansion | [Academic integrity](references/academic-integrity.md): evidence, source plan, titles, figures, derivation |
| New default visual design | [Design system](references/design-system.md), [theme CSS](references/academic-theme.css): roles, verified logo, fixed chrome, adaptive body |
| HTML draft or revision | [Iteration workflow](references/iteration-workflow.md): measure, paginate, review, lock and freeze |
| Existing PPTX or native edits | [Native operations](references/native-operations.md): probe, scoped edits, integrity guards |
| Approved export | [Export and QA](references/export-qa.md): pinned converter, native objects, render and acceptance |

Identify audience, purpose, source, language, duration and deliverable; reuse known preferences. Apply only relevant stages in order. Deliver HTML and local assets for ordinary review, not PPTX.

## Unsupported requests

If required source, logo or verified tooling is unavailable, stop the affected stage and disclose the limitation. Label partial artifacts. Never silently downgrade or infer PowerPoint compatibility from structural checks or LibreOffice. Do not run untrusted embedded scripts.
