Review round r27 of ~/projects/specsheet (read-only). Changes are UNCOMMITTED in the working tree: `git diff` plus untracked
crawler/adapters/lexar_ssd.py and tests/test_lexar_ssd.py. Context: team/reports/2026-12-19-A2-ssd-r27.md,
brief team/briefs/coord-2026-12-19-r27-A2-ssd.md. Raw snapshots under raw/lexar-us-ssd.
Scope: new Lexar SSD adapter (lexar.com Nuxt payload.js -> SKU records + claims), registry line, source-policy 2026-12-19.3
(lexar agent, crucial human_only), claim/mfr-ssd-lexar@1 in data/decisions/policies.yaml.
Check: payload.js -> JSON conversion is safe (pure parse, no code execution) and robust; SKU identity (part numbers per capacity,
no external/USB enclosures or memory cards misfiled as SSDs vs research/ssds spec profile scope); per-capacity speed/TBW blocks
matched to the right capacity; units (MB/s, GB vs TB, TBW, MTBF hours, temperature); hw.dram_type only where stated (never from
silence); if.protocol / pcie gen/lanes / usb_standard mean the profile keys; consistency with _ssd.py and other SSD adapters;
policy text matches code; no value from silence.
Project rule: never infer false/absent from silence; facts only from the maker.
Output: findings ranked P1 (wrong live data / policy breach) / P2 / P3, each with file:line, failure scenario, fix. Concise; no praise.
If none at P1, say so.
