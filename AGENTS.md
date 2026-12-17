本地环境若缺失，最好使用 github ci actions workflows
# Repository maintenance rules

Read [ARCHITECTURE.md](ARCHITECTURE.md) before changing repository structure and follow the [development guide](docs/skill-development.md). The architecture document is authoritative for layout, dependency boundaries and compatibility.

## Every task: inspect, improve, verify

1. **Entry:** inspect the working tree (including existing user changes), relevant directories, local instructions, and [structural debt register](docs/structural-debt.md). Check for broken references, duplicates, misplaced resources, implicit dependencies, outdated instructions and missing tests in the area touched. Run the architecture check when the environment permits.
2. **Primary task first:** keep the requested outcome central. Before implementation, search mature upstream solutions; explain root cause, mechanism, benefit, compatibility/security risks, scope and verification. Avoid speculative abstractions and arbitrary weights.
3. **Opportunistic cleanup:** when editing files, fix verified, local, low-risk structural debt encountered along the way if behavior and public contracts are preserved and the fix is verifiable. Examples: repair stale links, remove proven duplicate instructions, correct misplaced repository-only files, or add a missing targeted regression. No mandatory cleanup quota. Never manufacture debt, churn unrelated files, silently delete user work, or broaden read-only tasks into write tasks. For breaking, uncertain, cross-skill or broad changes, record evidence and a proposed fix instead; obtain approval before expanding scope.
4. **Exit:** inspect the diff, verify touched behavior and architecture, and update the debt register only for substantive findings or verified resolutions. Keep cleanup separately reviewable when practical. Do not weaken a gate merely to make CI pass.
5. **Report:** summarize the requested change, debt fixed, actionable debt deferred (or none found), tests executed/not executed, and residual risks. Do not claim unperformed checks. If a read-only task discovers debt, report it without changing files.

## Scientific and presentation integrity

- Do not invent claims, citations, results, or mathematical derivations. Preserve evidence provenance.
- Preserve PPT quality gates (删旧规新). Do not claim support for unverified conversion, native equation insertion, or deck editing.
