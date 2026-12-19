Review round r24 of ~/projects/specsheet (read-only). Changes are UNCOMMITTED in the working tree: `git diff` plus untracked
tests/test_a2_router_r24.py. Context: team/reports/2026-12-19-A2-router2-r24.md, team/reports/2026-12-19-A2-matter-r24.md,
briefs team/briefs/coord-2026-12-19-r24-A2-router2.md and coord-2026-12-19-r24-A2-matter.md.
Scope 1: crawler/adapters/router_eol.py adds TP-Link (US EOS PDF -> sup.eol_policy on hardware-version entities) and ASUS
(EOL list -> sup.eol_policy). Check: TP-Link date is end of SALES and must never become security_updates_until or a computed
end date; model + hardware-version identity (numeric version match 1.6=V1.60, exactly one stored revision; wrong row/column in
PDF text parsing; region US only); ASUS exact match, variants skipped; no value from silence; no URL in text; GL.iNet/NETGEAR
behaviour unchanged; linked_from present. policies.yaml claim/router-eol@3 scope + @2 retirement.
Scope 2: crawler/adapters/registry.py csa-matter-products parse-cache key includes sibling snapshot digest — correct
invalidation, no effect on other sources.
Project rule: never infer false/absent from silence; facts only from the maker.
Output: findings ranked P1 (wrong live data / policy breach) / P2 / P3, each with file:line, failure scenario, fix. Concise; no praise.
If none at P1, say so.
