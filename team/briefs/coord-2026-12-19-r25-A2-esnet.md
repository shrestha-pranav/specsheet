# r25 A2-esnet (coordinator brief, 2026-12-19 06:50, surplus run6)
Goal: routers breadth + fill via ENERGY STAR Certified Small Network Equipment dataset on data.energystar.gov
(Socrata; host already in source-policy as government; robots Crawl-delay 1). Gap A5 #8 remainder: Eero / Linksys /
other makers missing from the routers catalogue, plus filling router keys on existing records.
Read first: crawler/adapters/energystar_monitors.py (pattern: discover group-by, fetch per model, pure parse, latest
cert row wins, unmapped fields raw in fingerprints.unmapped), research/routers/spec-profile.yaml (router keys),
crawler/adapters/energystar_siblings.py if relevant, tests for an ES adapter (tests/ grep energystar).
Steps:
1. ONE metadata request: find the SNE dataset id + columns (Socrata catalog / views API). Report fields.
2. Map ONLY fields that mean exactly a profile key (e.g. Wi-Fi standard/bands, port counts, power in idle as
   pwr.* with a basis label like other ES adapters). Anything else stays raw unmapped. Never coerce or infer.
   Restrict to product types that are routers / mesh systems / gateways that the routers category covers;
   skip modems-only, switches, ONTs, access points unless profile already covers them (report choice).
3. New adapter crawler/adapters/energystar_sne.py + registry line + tests (pure parse on a fixture; no network in tests).
4. Policy: claim/mfr... style entry claim/energystar-sne@1 PENDING in data/decisions/policies.yaml (tiers as other
   ES claims, kind government). Coordinator approves.
5. discover + fetch under crawl agent, 1 req/s, no Bright Data; if per-model fetch count > ~400, prefer one bulk
   paged SoQL (Socrata $limit/$offset) stored as snapshot pages, like other ES adapters if they do.
Run only your tests + tests/test_source_policy.py. Do NOT run full import/release (coordinator does under lock). Do not commit.
HARD STOP 07:35. Report (<=25 lines) team/reports/2026-12-19-A2-esnet-r25.md: dataset id, fields mapped, counts
(refs, matched existing routers, new records per brand), files, tests, open questions.
If time runs short: stop at a clean parse+tests with fewer brands, or report findings only (no half adapter in tree:
park it described in the report).
