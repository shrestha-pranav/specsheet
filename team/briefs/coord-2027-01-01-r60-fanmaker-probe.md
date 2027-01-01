# r60 brief: ceiling-fan maker overlay probe (A2, Sonnet, no adapter)

Goal: pick the best maker overlay source(s) for the ENERGY STAR ceiling-fan category (raw/energystar-ceiling-fans,
research/ceiling-fans/). ES has no CFM, motor type (AC/DC), speed count, remote, damp/wet columns (FINDINGS §3, r51),
so a maker page with those facts per exact ES model string is the value.

Model: r54 EV maker probe (team/reports/2026-12-31-A2-evmaker-r54.md): same shape, same rules.

Steps
1. Count ES rows per brand in raw/energystar-ceiling-fans; take the top 4-5 brands (Hunter, Visual Comfort/Monte Carlo,
   Modern Forms listed in research/ceiling-fans/manufacturers.yaml; add others the counts surface).
2. Per maker: add a source-policy entry first (default-deny: fetch paths refuse unlisted hosts; follow data/source-policy.yaml
   conventions, new version line), then read robots.txt (AI opt-outs by name = human_only, ViewSonic precedent), terms
   (ToS-only clauses = crawl agent per owner override 2026-12-01), sitemap, 1-2 product pages. Honest UA, Crawl-delay, a few
   page loads per host. No Bright Data. Block/403/challenge = record, no workaround.
3. Per maker: how many ES model strings appear as exact model/SKU on pages seen; which fields (CFM, motor, speeds, remote,
   damp/wet rating, blade span, light kit) are printed; server-rendered or JS.
4. Update research/ceiling-fans/manufacturers.yaml statuses.

Output: team/reports/2027-01-01-A2-fanmaker-r60.md (<= 40 lines: verdicts, fields, recommended r61 adapter order, open
questions). Run tests: test_source_policy, test_robots, test_fixture_hygiene. No import, build, release, commit or push;
no raw copies committed.

HARD DEADLINE 09:57 local (check `date`): stop fetching, write the report with what you have, return a <= 10 line summary.
