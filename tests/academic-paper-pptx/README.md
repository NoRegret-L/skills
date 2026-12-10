# PPT acceptance cases

Fast tests exercise source version/lock/approval changes, evidence and source order/semantic emphasis/figure hash checks, and synthetic OOXML structural regressions. They do not certify a real PowerPoint file or an agent model's behavior.

Positive triggers: "根据论文制作学术汇报 PPTX"; "修改第 3 页 HTML，保留其他页面"; "终版确认，导出可编辑 PPTX". Negative triggers: "只精读论文，不做 PPT"; "总结文章，不做幻灯片". Evaluate actual agent routing and report model/configuration and raw cases separately before claiming trigger validation.

Integration cases pending: independent Skills CLI install; browser review of a real academic deck with source evidence and formula; pinned converter export; OfficeCLI-first probe and native formula insertion; native text, title/header/footer/figure provenance and visual review in PowerPoint or LibreOffice (state which). Do not substitute synthetic XML for actual conversion. Run the same source deck on old and new versions to assess behavior retention. Test locked pages after CSS changes and source revisions; test an unsupported formula and a raster-only export failing the native requirements.

Native geometry regression: install python-pptx and lxml, run `python -m unittest discover -s tests/academic-paper-pptx -p test_edit_shape.py`. Browser integration: install Playwright/Chromium, set `PPT_BROWSER_TEST=1`, optionally `PPT_CHROMIUM` to a local executable, run `python -m unittest discover -s tests/academic-paper-pptx -p test_html_integration.py`. These do not certify full HTML conversion or formula replacement.

Fast export-gate tests use mocked conversion to verify that approval mismatches and modified audited HTML fail closed; they do not run the real converter. The path-filtered integration workflow runs actual native geometry and Chromium measurements for relevant script/CSS/test changes. Full converter and visual regression remain separate pending tasks.

Native equation regression uses real PPTX files and Pandoc, checks single-object replacement and a subsequent native formula update, rejects a stale object fingerprint, and verifies unchanged package parts. The Attention Eq. (1) subexpression is a regression fixture, not a full paper presentation. The OfficeCLI branch and PowerPoint visual compatibility remain separate checks.

The real converter workflow runs a two-slide Attention paper smoke fixture through the pinned converter, verifies native text and actual LibreOffice PDF page count, and retains audit artifacts. The fixture uses synthetic CI approval, never real user authorization. It is not a full paper demo, formula integration test, strict flat-theme visual pass or old/new comparison; those remain required for release.

Full baseline workflow: `academic-pptx-baseline` builds a 12-slide English representative Attention narrative from the NeurIPS 2017 conference version, crops Figures 1/2, renders four KaTeX previews, converts through the approved-source adapter, binds actual screenshot pictures by measurement and hash, inserts native OMML, checks strict style and renders every page. CI artifacts are for review, not proof of visual parity. Native table parity (old V3.2 had two), OfficeCLI execution, actual historical deck comparison and manual page review remain open. The fixed 12-page fixture is a regression baseline, not a general pagination constraint.
