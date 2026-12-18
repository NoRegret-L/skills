# Scientific architecture diagram V1.3 — acceptance protocol

Status: implemented preview; independent model behavior, standalone installation, and export-format visual verification remain pending. This document defines tests; no unexecuted case is described as passed.

## Routing and behavior cases

| Input | Expected behavior / invariant |
| --- | --- |
| Draw a residual network from equations | Correct residual connection, source-grounded nodes, HTML with genuinely rendered LaTeX; preserve meaning in vector export |
| Draw a biochemical pathway from a supplied source | Use domain-specific entities and edge semantics, no invented concentrations, no forced neural tensor blocks |
| Draw a physical mechanism with ambiguous boundary conditions | Mark unknowns and resolve material ambiguities before drawing a false physical relation |
| Revise only the color of an existing HTML/SVG diagram | Preserve graph, source, stable IDs and unaffected geometry; no added duplicate rules |
| Draw an encoder-decoder without skip connections | Inspect relevant original figures (e.g., U-Net); borrow visual conventions only, never invent skips |
| Draw a non-ML mechanism with inaccessible references | Follow evidenced domain conventions; disclose unavailable references, never fabricate paper/figure numbers |
| Explain a paper without requesting a diagram | Do not route here |
| Produce an entire academic presentation | Do not route here solely because it includes figures |

## V1.2 visual grammar regressions

| Source-grounded scenario | Specific scientific/visual gate |
| --- | --- |
| Simple encoder–decoder | Keep a compact linear composition; do not add gratuitous geometric panels or invented tensor dimensions |
| Verified orthogonal projection with valid projector P | Geometric projection and residual match the actual equation; no implied orthogonality for arbitrary P |
| Multiscale U-Net-like network with source-defined skip connections | Correct graph, scale levels, dimensional axes, and skip direction; avoid intersections when possible |
| Parallel regulatory/content branches | Preserve identity only while semantically valid; mixed representations have mixed/neutral encoding; distinguish branch/data/constraint edges |
| Dense asymmetric multi-panel mechanism | Panel sizes follow scientific content, not fixed proportions; labels/formulas readable at intended physical display/print size |
| Non-ML domain mechanism | Use domain-specific shape and spatial/causal conventions; object table remains conditional and does not force tensor icons |

Do not fabricate figures, formulas, values or colors from the user-provided photographic reference. The photographed source is a *visual reference* only until the paper and figure ID are confirmed. Each introduced mechanism depiction must trace to one evidenced hypothesis; otherwise simplify.

## V1.3 object-first regressions

| Scenario | Required invariant |
| --- | --- |
| Transformer attention (Vaswani et al., 2017, Figs. 1–2, §3) | Preserve encoder–decoder and post-LN; trace Q/K/V projection, contraction axes, row-wise softmax, causal mask and value aggregation; distinguish synthetic examples from measurements |
| Matrix multiplication | Highlight matching row/column and output element; verify dimensions and any displayed numeric values |
| Non-mathematical pathway | Use evidenced entities and relations, not forced matrices |
| Simple routine operation | Collapse when no explanatory relationship is lost; record rationale |
| Local mechanism zoom | Preserve object identity or explicit replica relation; no false data-flow edges |

Prior iterative Transformer demonstration produced HTML/SVG/PNG with MathJax vector formulas; qualitative improvement only, not a controlled independent A/B test. Chromium offline preview timed out; some inline mathematical labels remained plain text. Cross-disciplinary regression and independent installation remain NOT RUN. No stable-release claim.

## Method for evaluation

Hold source content, target size, model/configuration and render environment constant while generating V1.2 vs V1.3. Record model/version, raw prompts, reference URLs/figure IDs, output HTML and SVG, real screenshots, correctness findings and per-gate pass/fail. Apply ablations to object-first intermediate representation, equation-to-visual mapping, expansion decisions, object mapping, layout, geometry, semantic color continuity and density control individually; report objective error counts, overlap/clipping/overflow, unreadable labels and revision attempts without arbitrary weighted aesthetic scores.

Inspect independent Skills CLI installation, offline rendering, MathJax SVG presence and `data-tex`, unique SVG IDs, source/editability, no unsupported external dependencies, and exported SVG/PDF/PNG as requested. A static specification check cannot certify rendering. If a check cannot run, mark **NOT RUN** (not PASS). Sibling skills and current output contracts must remain unaffected.

## Upstream investigation and dependency decision

- [PlotNeuralNet](https://github.com/HarisIqbal88/PlotNeuralNet): mature LaTeX network visualization; lacks the all-discipline HTML/SVG-source contract, so is reference only.
- [Graphviz dot](https://graphviz.org/docs/layouts/dot/): optional directed layout / edge routing, not a mandatory or topology-authoritative dependency.
- [MathJax SVG output](https://docs.mathjax.org/en/latest/options/output/svg.html): retained LaTeX-to-SVG method, with pre-rendered paths and preserved source for offline output.
- [U-Net original paper site](https://lmb.informatik.uni-freiburg.de/people/ronneber/u-net/index.html): example of a primary reference; copy visual grammar only if mechanisms match.

The previous V1.1 synthetic feasibility probe used MathJax 3.2.1 and offline Playwright to render a residual diagram, but did not certify full independent skill behavior, desktop file-open, or standalone SVG/PDF/PNG compatibility. Those limitations remain.

## Repository validation (run after modifying)

```bash
python tools/check_architecture.py
python -m unittest discover -s tools -p 'test_*.py'
python -m pip install -r requirements-ci.txt
skills-ref validate skills/scientific-architecture-diagram
```

No new CI workflow or mandatory runtime dependency is required. Keep this skill independently installable and preserve the existing repository-wide fast-check job name; avoid launching browser/PPT integration for skill-text-only changes.
