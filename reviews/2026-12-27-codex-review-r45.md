No P1 findings.

- **P2 — Excluded brands are absent from cards.** [scripts/presets.py:175](/home/pranavsh/projects/specsheet/scripts/presets.py:175) adds `keys[].excluded_brands`, but [docs/app.js:425](/home/pranavsh/projects/specsheet/docs/app.js:425) never renders it. Live bright-color excludes Ring and Greenlite from `smart.color`; neither appears in the card’s truncated `not_covered` list, and `missing_brands` becomes empty after exclusion. The basis nevertheless claims exclusions are listed per key. **Fix:** render each key’s excluded brands and row counts, with a card regression test.

Validation: 15 tests pass and exercise the new path. Non-bulb gate/count results match the parent commit; an all-unknown denominator fails under configured thresholds.