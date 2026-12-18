# Lane A2-matter r21 (rules: coord-2026-12-01-collect.md + common.md)
Follow ~/code/claude/logs/specsheet/handoff-matter.md "Next step". Fix crawler/adapters/csa_matter_products.py discover:
ONE request to read X-WP-Total/X-WP-TotalPages + len(json) for page 1; stop at X-WP-TotalPages; checkpoint progress
(resume from page N) under the project raw/state dir; prefer server-side filter by product_company for known brands if the
WP REST API supports it (reduces walk to a few hundred requests). <=1 req/s (1.1 s delay), crawl.Net only, csa-iot.org
already in source-policy. Facts + link only. If discover+fetch complete before 10:45 PST: parse, add pending policy
claim/smart-home-csa-matter@1 (tiers [certifier]), tests. Otherwise stop with checkpoint in place + tests for the
checkpoint/stop logic. Hard stop 10:55 PST: kill fetches, write report. Report team/reports/2026-12-18-A2-matter-r21.md
(<=60 lines). No commits. Reply <=8 lines.
