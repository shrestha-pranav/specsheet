# r25 A2-linksys (coordinator brief, 2026-12-19 06:45, surplus run6)
Context: A2-esnet found no ES Small Network Equipment dataset (report 2026-12-19-A2-esnet-r25.md). Pivot to maker catalogues.
Goal: routers breadth for Linksys (linksys.com) and eero (eero.com), maker spec pages -> new router records + claims.
Read first: crawler/adapters/_router.py, glinet_routers.py / netgear_routers.py (adapter pattern + tests), research/routers/spec-profile.yaml,
data/source-policy.yaml header (versioning + entry format), memory rule: owner override 2026-12-01 = terms clauses alone don't block,
but robots AI opt-outs (Claude*/ClaudeBot/anthropic-ai Disallow) and blocks/challenges DO.
Steps:
1. For each host: robots.txt with crawler UA FIRST (one request). If robots disallows our UA or the path, or 403/challenge: mark
   crawl human_only in source-policy with evidence, build nothing for it. Record terms briefly (do not block on terms).
2. Find a cheap discovery route (sitemap.xml, product JSON, category page). Prefer embedded JSON / spec tables; fetch 1 req/s, crawl agent.
3. Adapter crawler/adapters/<maker>_routers.py on _router.py; map only fields that exactly mean a profile key; others raw unmapped.
   Exact model identity; mesh multi-packs (2-pack/3-pack) follow existing router hierarchy rules in _router.py / other adapters.
4. Policy: source-policy version bump (2026-12-19.1) + claim/mfr-router-<maker>@1 PENDING in data/decisions/policies.yaml (coordinator approves).
5. Tests: pure parse on fixtures. Run only your tests + tests/test_source_policy.py (+ tests/test_replay if you touch registry).
Do NOT run full import/release; do not commit.
HARD STOP 07:40. Report (<=25 lines) team/reports/2026-12-19-A2-linksys-r25.md: per host robots verdict, refs, records, keys filled, files, tests, open questions.
If one host is blocked, do the other well. If short on time: ship one maker cleanly; describe the rest. No half adapter left unregistered without saying so.
