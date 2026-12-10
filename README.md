# Skills

A collection of independent Agent Skills, starting with evidence-grounded academic workflows and open to future domains. Each implemented skill is independently installable and maintained under the [Agent Skills specification](https://agentskills.io/specification).

## Skill catalog

| Skill | Status | Purpose |
| --- | --- | --- |
| [academic-paper-pptx](skills/academic-paper-pptx/SKILL.md) | V4.0.0-RC.1 frozen candidate | Evidence-grounded, editable academic presentations |
| [academic-paper-reading](skills/academic-paper-reading/SKILL.md) | V1.1 lightweight preview; behavioral validation pending | Source-grounded, human-stepwise paper understanding and critical analysis |
| [scientific-architecture-diagram](skills/scientific-architecture-diagram/SKILL.md) | V1.1 preview; behavioral validation pending | HTML-first, source-grounded scientific diagrams across disciplines |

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

Source-grounded structure → relevant original-figure references and adaptive visual design → editable HTML/SVG → LaTeX rendering → visual and scientific checks. Install independently with `npx skills add NoRegret-L/skills --skill scientific-architecture-diagram`. See the [acceptance protocol](tests/scientific-architecture-diagram/README.md). Preview status: independent behavior and installation validation pending.

## Academic paper presentations

[V4.0.0-RC.1 candidate and release gates](docs/releases/academic-paper-pptx-v4.0.0-rc.1.md). The recorded source SHA is the candidate baseline; stable release and plugin synchronization are separate.

**HTML-first (default delivery is HTML):** evidence ledger → natural pagination → semantic HTML/CSS → visual iteration with source fingerprints and page locks → explicit approval and freeze → editable PPTX conversion → structural and visual QA. Local helpers check approved source state and native OOXML content; see the skill for commands and limitations. The converter is pinned in the skill. Real conversion and LibreOffice rendering have passed for 12 English and 12 Chinese strict-design pages; OfficeCLI geometry, formula and table probes passed. The default design uses five semantic font sizes, fixed chrome, adaptive interiors and the original TYUT mark unless overridden. The public package requires the verified original asset locally. Standalone installation, private full branded conversion and PowerPoint desktop validation remain open; see the [acceptance record](tests/academic-paper-pptx/README.md).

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

The default HTML-to-PPTX adapter targets [Hasasasa/html-to-editable-pptx](https://github.com/Hasasasa/html-to-editable-pptx), an MIT-licensed project. Its upstream CLI and compatibility matrix are authoritative; this repository does not vendor or fork the converter.

## Maintenance

- [Repository architecture](ARCHITECTURE.md)
- [Structural debt register](docs/structural-debt.md)
- [Development guide](docs/skill-development.md)
- [Roadmap](docs/roadmap.md)
- [Agent contributor rules](AGENTS.md)

CI checks repository architecture and README catalog consistency, validates all implemented skills against the Agent Skills specification, checks Python syntax, and runs PPT-specific policy checks for relevant pull requests and pushes to main. Browser/native integration and pinned real conversion/rendering run in separate path-filtered workflows; fast CI does not certify rendering or native OfficeMath.
