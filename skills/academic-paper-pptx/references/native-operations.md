# Native editing path

Prefer OfficeCLI (https://github.com/iOfficeAI/OfficeCLI) for native operations. Check its installed version and operation-specific help; only missing executable or verified unsupported capability permits python-pptx fallback. Diagnose unexpected command failures; never silently switch. Work on a separate output. For math use the native OfficeMath rules in export-qa.md.

The guarded helper supports geometry changes to one uniquely named, non-grouped native shape (position and size, in inches):

```bash
python scripts/edit_shape.py input.pptx output.pptx --slide 3 --name chapter-title --x 1.31
```

It resolves the slide by presentation order, not filename numbering. With OfficeCLI available it attempts the actual operation; otherwise python-pptx is used. It checks that the candidate changes only the requested geometry and reconstructs the output from original package parts, replacing just the approved slide XML. Other package members are preserved byte-for-byte after decompression. It rejects ambiguous names, unsupported transforms, unrelated slide modifications and geometry mismatches. It never silently strips branding or changes theme/style throughout the deck. Existing-deck style changes outside this helper must be explicitly authorized and independently audited. Preserve animations, charts, relationships, equations and other objects; render the edited slide and inspect relevant layout effects. A failed guard is not permission to overwrite the source.

Do not infer general native editing support from this narrow helper. Additional operations require verified tooling and a scope-specific preservation audit.

For equations use scripts/replace_equation.py inspect and replace (see export-qa.md). This is a narrow single-object replacement, not a general HTML math importer. Source semantics, approved styling, actual geometry and rendered math still require verification.
