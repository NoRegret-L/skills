# Structural debt register

Record only verified, actionable issues that cannot safely be fixed in the current task. Each entry states evidence, impact and a concrete next action; link the relevant path or issue. Close or remove an entry only after the fix and verification. No per-task log or arbitrary debt score is required; report small completed cleanups in the PR or task summary.

| ID | Evidence / debt | Impact | Next action |
| --- | --- | --- | --- |
| SD-001 | [CI requirements](../requirements-ci.txt) pin the upstream validator commit but do not fully lock transitive dependencies | Reproducibility and supply-chain risk across CI | Evaluate a reproducible dependency lock, verify clean install and cache behavior |
| SD-002 | [Roadmap](roadmap.md) records an outstanding standalone installation smoke test | Installation regressions may go undetected | Test canonical Skills CLI installation in an isolated environment; record results |
| SD-003 | [PPT tests](../tests/academic-paper-pptx/README.md) now cover source state and synthetic OOXML objects, but no real converter/render or model-trigger evaluation exists | Output or native editability regressions may go undetected | Run representative real academic source → HTML → PPTX, native equation and rendering tests; record routing results and prior-version comparison |
| SD-004 | Original V3.7 automatic measured pagination, PPTX figure-embedding/header/title/emphasis checks and native-direct tooling are not present; adapted academic rules, source/evidence/order/figure hash checks and native equation helper restore only part | Academic output and direct editing lack executable parity | Port the remaining relevant V3.7 scripts/fixtures within the existing skill, verify against the current stricter editable contract, and run real OfficeCLI and render regression tests |
| SD-005 | [Reading evaluation](../tests/academic-paper-reading/README.md) records source spot checks but no independent trigger/baseline evaluation, actual client figure display or isolated installation | V1.0 behavior and standalone installation not certified | Run the evaluation protocol and isolated CLI install before promoting preview to stable |

Current optimization adds an HTML layout measurement gate and guarded native geometry helper; SD-003/SD-004 remain open until real converter, final-page semantic pagination regression, native formula insertion/replacement, comprehensive visual/figure/header QA and old/new regression are verified. Do not interpret a helper or policy change as full parity.

Local scope checks: native geometry fallback preserved all non-target ZIP parts and blocked an unauthorized text change; Chromium DOM measurement identified overflow and grouped semantic units using actual body space. File navigation is blocked in the local sandbox, so the full browser-file integration and pinned converter remain unverified; CI must establish those results. The new export wrapper is not evidence of real conversion.
