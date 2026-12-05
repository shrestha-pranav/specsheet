# Lane A2-browser r17 (rules: coord-2026-12-01-collect.md + common.md)
Use the project-local headless browser (crawler/browser.py, .venv-browser/, .browsers/; headless only, honest UA,
robots before each page, >= Crawl-delay or 1 s). Read team/reports/2026-12-01-A2-vac2-r16.md first.
1. support.hp.com (crawl agent since source-policy 2026-12-01.8; robots Crawl-delay 1): HP laptop + monitor spec pages.
   Prefer any JSON endpoint the page calls (fetch via crawl.Net) over rendered DOM. Identity: HP product number
   (e.g. 7Z1A3UA) printed on the page; multi-SKU pages = absence. Reuse laptop/monitor key mapping from existing adapters.
2. eufy robot vacuums: rendered per-page comparison table (us.eufy.com; robots Disallow /*.json stays binding — no .json).
   Bind a column only when its header names exactly one model; disagreement with the page's own spec = drop key.
New policies pending. Report team/reports/2026-12-04-A2-browser-r17.md. Reply <= 8 lines.
