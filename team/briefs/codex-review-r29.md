Review round r29 of ~/projects/specsheet (read-only). Changes are UNCOMMITTED in the working tree: `git diff` plus untracked
crawler/adapters/pny_ssd_sheet.py, tests/test_pny_ssd_sheet.py, tests/fixtures/pny_sheet/. Context:
team/reports/2026-12-20-A2-pnysheet-r29.md, brief team/briefs/coord-2026-12-20-r29-A2-pnysheet.md. Raw PDFs under raw/pny-us-ssd-sheet.
Scope: new sibling adapter pny_ssd_sheet@1 (PNY sell-sheet PDFs -> per-capacity SKU records + claims), registry line,
claim/mfr-ssd-pny@2 in data/decisions/policies.yaml. Existing pny_ssd@1 (crawler/adapters/pny_ssd.py) must be unchanged.
Check: part number <-> capacity pairing per sheet (no shifted columns, no SKU paired with wrong capacity/speed); shared value
rows not assigned to one capacity; sheet-wide rows (interface, form factor, USB gen from title, DRAM Cache CS3140, HMB CS2342
= dramless_hmb) truly sheet-wide; merge with pny-us-ssd records by mfr_sku without conflicting values; units (MB/s, GB/TB);
no inferred USB gen; conditional warranty unmapped; consistency with pny_ssd.py and lexar_ssd.py; policy text matches code;
no value from silence.
Project rule: never infer false/absent from silence; facts only from the maker.
Output: findings ranked P1/P2/P3 with file:line and a concrete fix, max 15 lines. No praise.
