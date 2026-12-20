Review round r28 of ~/projects/specsheet (read-only). Changes are UNCOMMITTED in the working tree: `git diff` plus untracked
crawler/adapters/pny_ssd.py and tests/test_pny_ssd.py. Context: team/reports/2026-12-20-A2-ssd3-r28.md,
brief team/briefs/coord-2026-12-20-r28-A2-ssd3.md. Raw snapshots under raw/pny-us-ssd.
Scope: new PNY SSD adapter (www.pny.com product pages -> one SKU record per page + claims), registry line, source-policy
2026-12-20.1 (pny agent; sabrent tried), claim/mfr-ssd-pny@1 in data/decisions/policies.yaml.
Check: SKU identity (part number on page vs spec table; one capacity per page; no flash drives/memory cards/RAM misfiled as SSDs
vs research/ssds spec profile scope; portable SSD handling); units (MB/s, GB vs TB, TBW, MTBF hours, temperature);
if.protocol / pcie gen/lanes / usb_standard / form_factor mean the profile keys (no inferred USB gen); warranty applies to the
SSD not an accessory; consistency with crawler/adapters/lexar_ssd.py and other SSD adapters; policy text matches code;
no value from silence.
Project rule: never infer false/absent from silence; facts only from the maker.
Output: findings ranked P1/P2/P3 with file:line and a concrete fix, max 15 lines. No praise.
