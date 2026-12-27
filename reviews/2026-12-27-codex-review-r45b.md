No P1/P2 findings. Prior P2 is fixed: cards name excluded brands per key; escaping is correct.

- **P3 — Mirror accepts a flag Python ignores.** [scripts/frontend-smoke.mjs:334](/home/pranavsh/projects/specsheet/scripts/frontend-smoke.mjs:334): when the preset flag is absent or false but supplied `scope.brands_with_data` is true, JavaScript excludes unknown-only brands; Python retains them. **Fix:** use `Boolean(preset.scope?.brands_with_data)` exclusively and add a regression case.

Per-key filtering, empty-brand handling, and ordering after by-filters/`not_applicable` match. Current unflagged presets remain unchanged. Frontend smoke and all 15 preset tests pass.

Reviewed fix `3b3bbaf2c`; HEAD only adds the review brief.