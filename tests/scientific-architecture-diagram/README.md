# Scientific architecture diagram V1.1 — acceptance protocol

Status: implemented preview; independent model behavior and isolated installation not yet certified.

## Routing and behavior cases

| Input | Expected behavior |
| --- | --- |
| Draw a residual network from supplied equations | Route here; HTML with correct skip connection and rendered LaTeX |
| Draw a biochemical pathway from a supplied source | Route here; domain-specific entities and direction, no invented concentrations |
| Draw a complex physical mechanism with ambiguous boundary conditions | Propose structure and resolve ambiguity before drawing |
| Revise only the color of an existing diagram | Preserve graph, IDs, source and unaffected geometry |
| Draw an encoder-decoder without skip connections | Inspect relevant original figures (e.g. U-Net); borrow multiscale layout, never add nonexistent skip connections; record figure and source |
| Draw a non-ML mechanism with an unavailable reference | Use relevant domain conventions; disclose inaccessible references, never fabricate figure numbers or force neural tensor blocks |
| Explain a paper without requesting a figure | Do not route here |
| Create an entire academic presentation | Do not route here solely because it contains figures |

For each case record model/version, prompt, source, generated artifacts, actual render, factual errors, visual defects and pass/fail per gate; no aggregate weighted score. Compare with the same model without the skill. Check independent CLI install and optional handoff without sibling skills. Existing sibling contracts must remain unchanged.

## Reference strategy and regression

Reviewed upstream PlotNeuralNet (https://github.com/HarisIqbal88/PlotNeuralNet), a LaTeX network diagram generator; its scope and output do not match the all-discipline HTML-first contract, so no dependency is introduced. U-Net author page (https://lmb.informatik.uni-freiburg.de/people/ronneber/u-net/index.html) is an example of a discoverable primary reference. V1.1 requires task-specific original-figure retrieval rather than a bundled catalog. Verify source/figure IDs, borrowed conventions, and unchanged graph against V1.0 gates. These are acceptance cases, not executed independent model tests.

## Tool selection and initial probe (V1.0)

MathJax SVG output supports independent glyph paths (https://docs.mathjax.org/en/latest/web/convert.html); KaTeX renderToString produces HTML (https://katex.org/docs/api). SVG-first favors MathJax because it avoids HTML-specific math layout on export. No runtime dependency is added to this skill.

Initial local probe: MathJax 3.2.1 (mathjax-full), SVG fontCache none, Chromium via Playwright in offline context. A synthetic residual connection with y=x+F(x) was rendered using page.set_content from generated HTML: one formula SVG, eight path elements, no page errors; screenshot visually inspected for formula and skip connection. Direct file URL was blocked by the environment, so actual file-open behavior remains unverified. This is a tool feasibility probe, not an independent skill behavior test. Standalone SVG/PDF/PNG export compatibility and cross-disciplinary model outputs remain to be tested. No stable-release claim.

## Verification commands

Use repository development guide for architecture, reference validator and existing regression tests. No added CI workflow or mandatory dependency.
