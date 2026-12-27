Review round r45 of ~/projects/specsheet (read-only). Commit under review: 274bf6a96 (`git show 274bf6a96`).
Context: team/reports/2026-12-27-A2-bulbscope-r45.md. Owner ruling Q5=A: light-bulbs presets count only brands with data.
Scope: scripts/presets.py new opt-in scope.brands_with_data; docs/presets.json light-bulbs presets; tests/test_presets.py.
Check: (1) the flag cannot change any non-bulb preset gate; (2) per-key exclusion is correct (brand dropped only for a key where it has zero known values; fill/min_brands computed consistently; empty denominator fails, never passes); (3) presets.json/card output names the excluded brands and the scope basis honestly (no silent shrinking of coverage); (4) tests actually exercise the new path.
Output: findings ranked P1 (wrong live data / policy breach) / P2 / P3, each with file:line, failure scenario, fix. Concise; no praise. If none at P1/P2, say so.
