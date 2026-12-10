# academic-paper-pptx V4.0.0-RC.1

Status: frozen release candidate, not a stable release. This version name is a maintenance decision reflecting the changed delivery and visual defaults; no compatibility claim follows from the version number.

## Frozen source

- Source commit: `2129bf640affb492866c63f5cb9c101c3dea98bb`
- Skill tree: `53fa73cc0717c2f81211e8f9a4b3ec64f00d778b`
- Canonical path: `skills/academic-paper-pptx/`
- Converter: Hasasasa/html-to-editable-pptx at `17c1dbb76e958543dc2741a7d50ca374354f33b7`
- OfficeCLI real probe: v1.0.153

The read-only [candidate packaging workflow](../../.github/workflows/academic-pptx-release-candidate.yml) archives exactly the frozen skill subtree, records its file hashes and exercises isolated installation with Skills CLI 1.10.1. It cannot publish a plugin or a GitHub release. The archive is a public-source artifact; it does not contain the private logo, reference decks, or a sibling skill. The recorded source SHA, rather than mutable main, is the candidate identity.

## Changes

- HTML-first review, source locks, explicit final-revision approval and editable export.
- Five semantic sizes (15/18/21/36/58 pt); fixed chrome and consistent elements with content-driven interiors.
- Default original TYUT logo unless explicitly replaced or hidden; exact local asset identity check.
- Guarded native shape, formula, table and logo operations; strict flat, structural, rendered-text and equation-visibility checks.
- Stage-specific progressive disclosure; entry instructions reduced from 4172 to 2533 characters.

## Verified baseline

- [84264ef baseline](https://github.com/NoRegret-L/skills/actions/runs/48514797842): real two-page synthetic-logo conversion, strict-design English and Chinese 12-page decks, actual render and OfficeCLI geometry/formula/table (3/3).
- [2129bf6 quality](https://github.com/NoRegret-L/skills/actions/runs/48516644453) and [integration](https://github.com/NoRegret-L/skills/actions/runs/48516644312): pass after the documentation consolidation.
- `dbd087f`: separately inspected 24 actual TYUT-branded pages through guarded native insertion and independent HTML measurement. This is not a fresh full branded HTML conversion.
- See the [acceptance record](../../tests/academic-paper-pptx/README.md) for the scope of each check.

## Private ChatGPT packaging contract

Target the existing private paper-ppt plugin (V3.2.0); preserve its identity and current release until the update is authorized for this candidate. Map the canonical skill resources into its existing installed skill directory, retaining legacy resources with no tested equivalent. Keep only one active default instruction entrypoint. If filenames collide, preserve the old executable compatibility surface rather than silently overwriting it; inspect the legacy references and imports before deciding the mapping. Bundle the exact user-authorized TYUT PNG privately at the new default asset path and verify the SHA-256 in prepare_default_logo.py. Never commit the private bytes. Preserve manifest identity and scope, update only platform adaptation, and verify archive and installed source before claiming synchronization. The candidate-freeze step itself did not update the plugin. The subsequent private synchronization has now succeeded (see verification below).

## Open release gates

- Isolated Skills CLI installation passed in run 48517108184; installation is no longer an open gate.
- Full private TYUT HTML-to-PPTX conversion remains unverified; special-page brand checks have manual evidence, not complete automation.
- Historical V3.2/V3.7 binary comparison, broader edit/helper compatibility and PowerPoint desktop rendering remain uncertified. Preserve the legacy plugin resources and report these limitations.
- Independent model routing remains untested.

Do not call this stable or delete unverified historical functionality. GitHub tag/release publication is separate from this SHA-based candidate freeze.

## Candidate packaging and private synchronization verification — 2026-12-10

The [frozen-package workflow](https://github.com/NoRegret-L/skills/actions/runs/48517108184) passed: 26 canonical files, file-level SHA-256 manifest, isolated Skills CLI installation and byte-identical installed skill; the independent paper-reading skill was not installed. The existing private Paper PPT plugin was updated to 4.0.0-rc.1 using a guarded overlay after packaging acceptance and user authorization. The 25 canonical runtime files (18 scripts, 7 reference files) are in an isolated `runtime/v4/` directory and their platform-read text exactly matches the frozen source. The plugin name and private scope were retained; one active entrypoint, 81 total files, all 25 old script paths retained, no deletions. The original 119845-byte TYUT PNG was hash-verified against the approved asset before upload; platform readback lists that file at the expected private path and byte length, and the installed resolver pins the same SHA-256. The private archive download is not accessible to the local verifier, so post-upload binary SHA-256 and all old binary bytes were not independently read back. The previous release remains retrievable. This is a successfully synchronized candidate, not a certified stable release. No private binary or account identifier is committed. Independent agent behavior, fresh full TYUT conversion and PowerPoint desktop validation remain open.
