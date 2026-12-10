# Academic visual system: fixed language, adaptive composition

The default new academic deck uses this system, not a fixed set of slide templates. User-approved alternate templates and existing-deck local edits retain their own contract. Do not apply global restyling to a local edit.

## One contract

Use design-tokens.json as the normative size/role/slot contract and academic-theme.css as its CSS implementation. The pinned converter maps 1920×1080 CSS pixels to 12192000×6858000 EMU: 2 CSS px = 1 final PPTX pt. Do not use HTML CSS pt as the final PPTX size. Changes to tokens and CSS must be tested together.

| Final pt | Semantic role |
|---|---|
| 58 | cover main title |
| 36 | slide, contents and chapter title |
| 21 | body, subheading, number badge, equation base |
| 18 | secondary explanation, table cells, authored diagram labels |
| 15 | section, caption, citation/source, page number |

All authored visible text has a data-style-role; nested emphasis inherits the role. No other size, auto-fit shrink, or content deletion to make text fit. Native equation base follows 21 pt; intrinsic mathematical scripts may be smaller. Text inside unchanged original scientific figures is exempt. Redrawn diagrams, tables and annotations are authored content, not exempt. Never rasterize text to evade QA.

## Fixed chrome

The SCC supplied original uses 16:9, number block (0.41,0.25,0.73,0.63 inches), logo (11.98,0.194,0.73,0.724 inches), header rule at y=0.95 inches and footer rule at y=7.10 inches. New slots round these anchors to canonical canvas pixels and reserve nonoverlapping space for 36 pt title and 15 pt metadata. These are **new design decisions**, not verbatim original shape coordinates. The paper-sharing reference contributes numbered logical sections and problem/method/evidence organization; the doctoral proposal contributes adaptive multi-image, table and research-route compositions. Do not copy author identities, data or private logo assets into the public skill.

Use a direct component for each named slot on body slides. The native number badge consists of a fixed blue rectangle and a separately editable white number. The header number and footer page show the same two-digit body-page sequence. Keep cover/contents/section-divider layouts independent. Title is black, short and single-line. Default branding is the original blue circular 太原理工大学 (Taiyuan University of Technology / TYUT) logo, already authorized by the user. Use it on the cover, contents, body and chapter-divider pages; only cover/contents/divider placement is flexible. Body pages use the fixed upper-right slot. An explicit user instruction to replace or hide it takes precedence; absence of a file is not permission to omit it. Use data-brand="authorized" for the default or an explicitly approved replacement; data-brand="none" only for an explicit no-logo request or a named unbranded regression fixture. Never invent a logo. Keep the logo outside editable-text QA. Use a consistent brand mode throughout the body pages.

Example:

```html
<section class="slide academic-page" data-layout="body" data-brand="authorized" data-slide-id="s01">
  <div data-component="number_bg"></div>
  <div data-component="number" data-style-role="number">01</div>
  <h1 data-component="title" class="slide-title" data-style-role="title">结构约束保留像素依赖</h1>
  <div data-component="section" data-style-role="section">方法设计</div>
  <img data-component="logo" src="assets/tyut-logo.png" alt="太原理工大学校徽">
  <div data-component="header_rule"></div>
  <div data-component="body" class="slide-body" data-style-role="body">
    <p data-page-unit="p1" data-source-id="claim-01">用对应像素估计统计依赖。</p>
  </div>
  <div data-component="footer_rule"></div>
  <div data-component="source" data-style-role="source">Guo et al., CVPR 2022 · §2.2</div>
  <div data-component="page" data-style-role="page">01</div>
</section>
```

Resolve the default original via `python scripts/prepare_default_logo.py --output path/to/source/assets/tyut-logo.png` before constructing HTML. This first uses the installed private skill asset `assets/tyut-logo.png`; if absent, pass `--source` with the actual original reference PPTX or extracted PNG. It verifies the original SHA-256, not merely appearance. If inaccessible, report the missing asset and request the exact original; do not silently switch to no-logo mode. The official source for identity verification is https://www.tyut.edu.cn/info/1425/22991.htm; an official alternative file with different bytes must be visually verified and explicitly approved before replacing the pinned asset. For non-body pages declare data-layout="cover", "contents" or "divider"; mark all visible text with semantic roles and include exactly one cover/title role as appropriate. Cover may use the blue band; metadata is 18 or 15 pt. Include the same unmodified logo on special pages; review position and fit according to their composition. Record its asset identity in the deck evidence. The current native fixed-slot gate covers body pages; special-page logo placement and presence require separate visual/source verification.

## Adaptive interior

Arrange content by semantic dependency, reading order, original figure aspect ratio and measured available space. Free text, wide figures, split columns, formulas, comparison grids, native tables, timelines and route diagrams can be combined. No fixed layout family, module count, fill ratio or image/text ratio. Use blue headings, black/near-black text, semantic short highlights, flat white base, consistent thin rules, square flat nodes, unambiguous arrows and numbered steps. Blue table header, white/light alternating rows, result emphasis only where supported. Original scientific marks and colors remain intact. Never introduce decorative gray body cards or shadows. Use arrows for actual flow; do not mix numbering/symbol conventions for equivalent roles.

## Acceptance

Run `python scripts/qa_html.py deck.html` and `python scripts/qa_design.py html deck.html`. The style gate checks actual computed roles and exact component slots; the layout gate checks actual clipping. Then perform visual review, especially title/section fit, figure legibility and overlaps. Natural pagination is based on semantic units and actual body space; split or recompose, not shrink.

After explicit final approval, export as usual and independently map actual authored PPTX shapes to their approved semantic roles. A separate style manifest contains slides in order, each with layout, brand, roles (unique native shape name → role), and components (slot → unique native shape name). All native nonempty text and equation/table shapes must be mapped. For body slides, reserve the same canonical slots; use scripts/align_design_chrome.py to align explicitly mapped and fingerprinted native chrome on a separate new-deck export copy. This reuses edit_shape.py (OfficeCLI first, guarded python-pptx fallback) for geometry and normalizes only the five mapped text frames to fixed semantic alignment; never auto-shrink. It is not a general restyling operation. Record the name mapping after inspecting the actual native deck; the expected roles/positions are decided from approved HTML, not copied from observed font size. Native text must have explicit sizes; inherited/unknown sizes or auto-fit shrink fail closed. Native logo is a single picture centered and contained in the authorized fixed slot; the style manifest must carry logo_sha256 for the approved original embedded image bytes. If conversion creates a screenshot rather than the original logo, use map_converted_images.py locate (exact measured asset URI and screenshot hash) and scripts/restore_design_logo.py with the independently approved asset SHA-256 and mapped shape fingerprint before alignment. This new-deck-only adapter uses python-pptx OPC image registration and a scoped source package patch; it does not replace a shared media part, crop the mark, or restyle existing decks. The public repository records the approved default logo hash and extraction procedure; the original logo is a local/private asset, not a public repository attachment. The private ChatGPT plugin must bundle the verified asset before release so normal use needs no repeated upload. The synthetic rectangular logo smoke exercises the authorized-asset path without publishing private reference materials. Run `python scripts/qa_design.py pptx output.pptx --manifest style.json` in addition to native-object and rendered QA.

The new style gate is mandatory for new default-system delivery; old historical fixtures and local edits with another approved visual contract continue their existing regression paths. It is not a converter, automatic object mapper or visual certification. Until the full approved-system export and actual render pass, do not claim end-to-end style parity. Public repository contains no private original decks or logo.
