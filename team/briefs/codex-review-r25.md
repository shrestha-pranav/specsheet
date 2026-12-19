Review round r25 of ~/projects/specsheet (read-only). Changes are UNCOMMITTED in the working tree: `git diff` plus untracked
crawler/adapters/eero_routers.py and tests/test_a2_router_r25.py. Context: team/reports/2026-12-19-A2-linksys-r25.md,
brief team/briefs/coord-2026-12-19-r25-A2-linksys.md.
Scope: new eero adapter (eero.com/shop pages -> router records + claims), registry line, source-policy 2026-12-19.1 (eero.com +
www.linksys.com entries), claim/mfr-router-eero@1 in data/decisions/policies.yaml.
Check: identity (marketing name as mfr_model; no pack SKUs; dropped pages correct; slug collisions); each mapped key truly means
the profile key (research/routers/spec-profile.yaml) — wifi.has_6ghz False only from a complete band enumeration; wan speed /
multigig counts; dimensions/weight unit parsing; PoE Gateway not_applicable basis; Wi-Fi 7 combined speed stays unmapped;
consistency with other router adapters (_router.py); policy text matches code; no value from silence.
Project rule: never infer false/absent from silence; facts only from the maker.
Output: findings ranked P1 (wrong live data / policy breach) / P2 / P3, each with file:line, failure scenario, fix. Concise; no praise.
If none at P1, say so.
