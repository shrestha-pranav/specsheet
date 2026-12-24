# r31 A2-linksys3 (coordinator brief, 2026-12-24 12:10, surplus s-pjuhxu run1 — small round)
Context: r25/r26 found Linksys has no reachable catalogue: www.linksys.com (Shopify) products.json empty, no products sitemap,
spec accordion is client-side; support/downloads hosts hold no per-model specs. www.linksys.com policy entry = crawl agent.
Goal (SCOPING first, build only if clearly small): decide whether Linksys router specs are reachable cleanly via
(a) data embedded in the server HTML of a product page (JSON-LD, Shopify product JSON in <script>, metafields, a spec API the
accordion calls) or (b) the project's headless browser path (crawler/browser.py, routing hardened in r17/review-12).
Read first: team/reports/2026-12-19-A2-linksys-r25.md, team/reports/2026-12-19-A2-linksys2-r26.md, crawler/browser.py header,
crawler/adapters/eero_routers.py (closest router adapter), research/routers/spec-profile.yaml.
Rules: re-read www.linksys.com/robots.txt with the crawler UA first; 1 req/s, cap ~30 fetches; robots Disallow / 403 / WAF = block,
no workaround; terms alone don't block (owner override 2026-12-01). Any stored fetch goes through the crawler path (BlobStore),
never /tmp-only (r25 lesson); a new source must run its offline `discover` so raw/<sid>/discovery.json exists (r30 guard).
Identity: exact model + hardware where the page names it; marketing-name only if unique. No inference from silence; series-level
specs never map to a different model.
If buildable within the time: linksys_routers@1 adapter + registry + claim/mfr-router-linksys@1 PENDING in data/decisions/policies.yaml +
pure-parse tests on fixtures; run your tests + tests/test_source_policy.py + tests/test_import_discovery_guard.py.
If not: build nothing; report exact endpoint/selector findings so a later lane can.
Do NOT run full import/release; do not commit.
HARD STOP 12:45. Report (<=20 lines) team/reports/2026-12-24-A2-linksys3-r31.md: robots verdict, route found (or why none),
models/keys, files, tests, open questions.
