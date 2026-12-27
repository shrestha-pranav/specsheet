Re-check round r45b of ~/projects/specsheet (read-only). Prior review: reviews/2026-12-27-codex-review-r45.md (P2: excluded brands absent from cards).
Fix under review: HEAD commit (`git show HEAD`): docs/app.js excludedLine on preset cards; scripts/frontend-smoke.mjs d8Gate mirror of scope.brands_with_data + card test.
Check: P2 fixed; the JS mirror matches scripts/presets.py exactly (per key, brand '' handling, after by-filters/not_applicable); escaping; no change for presets without the flag.
Output: findings P1/P2/P3 with file:line, scenario, fix. Concise. If none at P1/P2, say so.
