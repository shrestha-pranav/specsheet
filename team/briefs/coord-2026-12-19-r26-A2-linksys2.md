# r26 A2-linksys2 (coordinator brief, 2026-12-19 11:55, surplus run7)
Context: r25 (team/reports/2026-12-19-A2-linksys-r25.md) built eero; www.linksys.com store exposes no catalogue
(/products.json empty), policy entry only. Lead: support.linksys.com / user-guide or datasheet PDFs via /pages/documentation.
Goal: Linksys router records + claims from official Linksys support/document pages (spec tables or datasheet PDFs).
Read first: crawler/adapters/_router.py, eero_routers.py + netgear_routers.py (adapter pattern + tests), research/routers/spec-profile.yaml,
data/source-policy.yaml header (versioning + entry format; document_host pattern from r22/r23 linked_from), memory rule: owner override
2026-12-01 = terms clauses alone don't block, but robots AI opt-outs (Claude*/ClaudeBot/anthropic-ai Disallow) and blocks/challenges DO.
Steps:
1. robots.txt of support.linksys.com (and any PDF host) with crawler UA FIRST. Disallow for our UA/path, 403 or challenge => human_only
   with evidence in source-policy, build nothing, write report, stop.
2. Find cheap discovery (sitemap, product/KB JSON, documentation index). 1 req/s, crawl agent. Store raw snapshots via the normal
   crawler path (r25 lesson: fetching to /tmp gave 0 observations at import). Cap ~150 fetches.
3. Adapter crawler/adapters/linksys_routers.py on _router.py; map only fields that exactly mean a profile key; others raw unmapped.
   Exact model identity (Linksys model numbers, e.g. MX4200, E8450); hardware versions (V1/V2) follow r24 router revision rules;
   mesh packs follow existing hierarchy rules. Datasheet PDFs: sources[].linked_from must point at the page that links them.
4. Policy: source-policy version bump (2026-12-19.2) + claim/mfr-router-linksys@1 PENDING in data/decisions/policies.yaml.
5. Tests: pure parse on fixtures. Run your tests + tests/test_source_policy.py (+ tests/test_replay if registry touched).
Do NOT run full import/release; do not commit.
HARD STOP 12:50. Report (<=25 lines) team/reports/2026-12-19-A2-linksys2-r26.md: robots verdict, refs, records, keys filled, files,
tests, open questions. Short on time: fewer models cleanly > many half-mapped. No unregistered half adapter without saying so.
