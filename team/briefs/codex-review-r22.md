Review round r22 of ~/projects/specsheet (read-only). Changes are UNCOMMITTED in the working tree: `git diff` plus untracked
crawler/adapters/router_eol.py, tests/test_a2_router_r22.py. Context: team/reports/2026-12-18-A2-router-r22.md, brief
team/briefs/coord-2026-12-18-r22-A2-router.md.
Scope: router_eol.py (GL.iNet firmware-versions table, NETGEAR EOS CSV) -> sup.eol_policy / sup.security_updates_until.
Check: date parsing (MM-DD-YYYY vs DD-MON, wrong column/row), identity (exact SKU match only, no attaching a date to the wrong
model, multi-SKU agreement), no value from silence, GL.iNet "Supported Until" only. data/source-policy.yaml new entries,
policies.yaml claim/router-eol@1 match scope, registry line.
Project rule: never infer false/absent from silence; facts only from the maker.
Output: findings ranked P1 (wrong live data / policy breach) / P2 / P3, each with file:line, failure scenario, fix. Concise; no praise.
If none at P1, say so.
