# Skills

A collection of independent Agent Skills, starting with evidence-grounded academic workflows and open to future domains. Each implemented skill is independently installable and maintained under the [Agent Skills specification](https://agentskills.io/specification).

## Skill catalog

| Skill | Status | Purpose |
| --- | --- | --- |
| [academic-paper-pptx](skills/academic-paper-pptx/SKILL.md) | V4.1.0-RC.2 candidate | Evidence-grounded, editable academic presentations |
| [academic-paper-reading](skills/academic-paper-reading/SKILL.md) | V1.1 lightweight preview; behavioral validation pending | Source-grounded, human-stepwise paper understanding and critical analysis |
| [scientific-architecture-diagram](skills/scientific-architecture-diagram/SKILL.md) | V1.3 preview; behavioral validation pending | HTML-first, source-grounded diagrams with object-first mechanism visualization and adaptive panels |

## Installation

Install the implemented presentation skill with the [Skills CLI](https://github.com/vercel-labs/skills):

```bash
npx skills add NoRegret-L/skills --skill academic-paper-pptx
```

Or clone the repository to inspect the source and follow your agent's installation instructions:

```bash
git clone https://github.com/NoRegret-L/skills.git
```

If you previously cloned this repository under its former name, update your remote:

```bash
git remote set-url origin https://github.com/NoRegret-L/skills.git
```

The reading skill is implemented as a preview; installation smoke and independent behavioral tests remain pending. Try the canonical CLI command below; do not treat preview as a verified stable release.

```bash
npx skills add NoRegret-L/skills --skill academic-paper-reading
```

Installing a skill does not install or verify external conversion dependencies; follow the skill's own requirements.

## Academic paper reading

Source intake → method dependency reconstruction → original-figure-guided manual walkthrough → separate training and inference → evidence-based experimental and innovation analysis → retellable story. Default output is Chinese in chat; one self-contained SKILL.md, no mandatory parser or sibling skill. Missing evidence and unavailable figures must be disclosed. See the [evaluation protocol](tests/academic-paper-reading/README.md) and [accepted design](docs/proposals/academic-paper-reading.md).

## Scientific architecture diagrams

Source-grounded structure → original-figure references → object–operation intermediate representation → equation-to-visual mapping → adaptive panels and semantic color tracking → editable HTML/SVG → LaTeX rendering → anti-regression, scientific, visual, rendering and engineering gates. Install independently with `npx skills add NoRegret-L/skills --skill scientific-architecture-diagram`. See the [acceptance protocol](tests/scientific-architecture-diagram/README.md). Preview status: independent behavior and installation validation pending.

## Academic paper presentations

[V4.1.0-RC.2 candidate and release gates](docs/releases/academic-paper-pptx-v4.1.0-rc.2.md). This is a candidate, not a stable release; stable release and plugin synchronization are separate. The converter is `dom-to-pptx@2.1.3`, HTML previews use MathJax `4.1.3` (preview only), and formulas use a native LaTeX → MathML → OMML pipeline (scheme B) with fail-closed behavior and no image downgrade. Export routes local resources through a controlled loopback server, rejects external network resources and scripts, and keeps source-freeze verification. Visuals follow a CVPR×NeurIPS×TPAMI-inspired palette and academic three-line tables (best bold, second underlined, ranking only from an explicit emphasis manifest); presentation defaults are 15-minute doctoral depth, TYUT brand, 16:9, structured native speakernotes, final-page-only references and no per-page citation footer. Final delivery carries exact original figure bytes and passes exact native-object acceptance.

**HTML-first (default delivery is HTML):** evidence ledger → natural pagination → semantic HTML/CSS → visual iteration with source fingerprints and page locks → explicit approval and freeze → editable PPTX conversion → structural and visual QA. Local helpers check approved source state and native OOXML content; see the skill for commands and limitations. The converter is pinned in the skill. The default design uses five semantic font sizes, fixed chrome, adaptive interiors and the original TYUT mark unless overridden. The public package requires the verified original asset locally. **Windows PowerPoint desktop visual acceptance was not performed for V4.1.0-RC.2; structural checks never prove compatibility.** Standalone installation, private full branded conversion on the new pipeline and PowerPoint desktop validation remain open; see the [acceptance record](tests/academic-paper-pptx/README.md).

Existing-deck edits use OfficeCLI first, then guarded python-pptx fallback. Guarded geometry, equation and table helpers verify scoped package changes; broader native editing requires independent verification. If unavailable, report the limitation rather than claiming support or silently rasterizing slides.

## Principles

- Preserve source evidence, citations, figure provenance, and stable slide/object IDs.
- Keep text editable; do not rasterize entire slides.
- Use local snapshots only for effects that cannot be represented as native PPT objects.
- Never claim native editability for SVG/raster equation images.
- Keep source HTML immutable; iterate on an audited working copy.
- Preserve evidence, native equation editability, rendering, and structural QA gates. Remove a quality rule only when an equivalent or stronger replacement is implemented and tested.
- Skills are independently installable. Exchange optional, documented artifacts rather than requiring sibling skills.

## External converter

The default HTML-to-PPTX adapter targets `dom-to-pptx@2.1.3` (npm, MIT; CLI `dom-to-pptx-exporter`). MathJax `4.1.3` (npm, Apache-2.0) renders HTML previews only and is never exported as formulas. Native MathML → OMML conversion uses `mathml2omml@0.5.0` (LGPL-3.0-or-later). Upstream CLIs and compatibility matrices are authoritative; this repository does not vendor these packages.

## Maintenance

- [Repository architecture](ARCHITECTURE.md)
- [Structural debt register](docs/structural-debt.md)
- [Development guide](docs/skill-development.md)
- [Roadmap](docs/roadmap.md)
- [Agent contributor rules](AGENTS.md)

CI checks repository architecture and README catalog consistency, validates all implemented skills against the Agent Skills specification, checks Python syntax, and runs PPT-specific policy checks for relevant pull requests and pushes to main. Browser/native integration and pinned real conversion/rendering run in separate path-filtered workflows; fast CI does not certify rendering or native OfficeMath.
