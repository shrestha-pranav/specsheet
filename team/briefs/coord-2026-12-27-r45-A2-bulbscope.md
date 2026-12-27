# r45 A2-bulbscope (Sonnet, hard stop 03:50 PST 2026-12-27)
Read team/briefs/common.md + team/ROLES.md. Work in ~/projects/specsheet. Do not push, do not run release.sh.

Owner ruling Q5=A (2026-12-26): light-bulbs presets count only brands with data. Context:
team/reports/2026-12-25-A5-gaps2-r33.md Findings 1 (gate counts all 2091 rows; Feit 85%, silent = unknown,
so smart.connected / smart.color / lumens_color_max presets cannot pass).

Task: make the light-bulbs preset gate denominator exclude brands with zero known values on the gate key
(per key), via preset config (scope basis) in scripts/presets.py + its preset source file — scoped to
light-bulbs presets only, not a global default. Card/presets.json must still state coverage honestly:
excluded brands listed (existing not_covered / missing_brands fields), and the scope basis named.
Minimal change; reuse the existing _scope/basis mechanism if it fits.
- Add/extend a test (tests/), run the FULL suite scripts/run-tests.sh AND scripts/ci-parity.sh; grep tests for
  pinned preset counts you change.
- Rebuild presets offline if a local command exists; report before/after gate fill + pass for each bulb preset.
- Commit your change by path (message prefix "r45:"). Report: team/reports/2026-12-27-A2-bulbscope-r45.md
  (<=25 lines: files, before/after, tests, open questions). Final reply = 5 lines max.
