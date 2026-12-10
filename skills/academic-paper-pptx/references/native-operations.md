# Native editing path

Prefer OfficeCLI (https://github.com/iOfficeAI/OfficeCLI) for native operations. Check its installed version and operation-specific help. If absent, check PATH and an isolated tool directory; attempt safe local installation when supported and authorized, not global installation, sudo or remote shell execution. Only unavailable or verified unsupported capability permits python-pptx fallback. Diagnose unexpected command failures; never silently switch. Work on a separate output. For math use the native OfficeMath rules in export-qa.md.

The guarded helper supports geometry changes to one uniquely named, non-grouped native shape (position and size, in inches):

```bash
python scripts/edit_shape.py input.pptx output.pptx --slide 3 --name chapter-title --x 1.31
```

It resolves the slide by presentation order, not filename numbering. With OfficeCLI available it attempts the actual operation; otherwise python-pptx is used. It checks that the candidate changes only the requested geometry and reconstructs the output from original package parts, replacing just the approved slide XML. Other package members are preserved byte-for-byte after decompression. It rejects ambiguous names, unsupported transforms, unrelated slide modifications and geometry mismatches. It never silently strips branding or changes theme/style throughout the deck. Existing-deck style changes outside this helper must be explicitly authorized and independently audited. Preserve animations, charts, relationships, equations and other objects; render the edited slide and inspect relevant layout effects. A failed guard is not permission to overwrite the source.

Do not infer general native editing support from this narrow helper. For broader edits, independently audit all text, data, figure bytes, relationships and native objects against the original. Complex objects require dedicated preservation checks; stop if the authorized scope cannot be verified. Additional operations require verified tooling and a scope-specific preservation audit.

For equations use scripts/replace_equation.py inspect and replace (see export-qa.md). This is a narrow single-object replacement, not a general HTML math importer. Source semantics, approved styling, actual geometry and rendered math still require verification.

Single-operation candidate mutations use the documented `OFFICECLI_NO_AUTO_RESIDENT=1` direct mode so a third-party reader sees the committed bytes immediately. Do not read the on-disk file after resident-mode mutation until explicit `save` or `close`. Direct mode also applies to the version probe. Cache only successful version probes within the running Python process, keyed by the actual executable identity; every mutation still executes and passes its original integrity guard. A changed executable must be probed again; failures are propagated, never cached or silently downgraded. Reference: https://github.com/iOfficeAI/OfficeCLI/wiki/command-save.

Managed invocations also set `OFFICECLI_SKIP_UPDATE=1` in the subprocess environment only. The pinned v1.0.153 Program.cs explicitly skips CheckInBackground with this setting; this prevents background upgrade/skill-refresh code from running during reproducible operations. No global user setting is changed. Actual native edit validation is unchanged.
