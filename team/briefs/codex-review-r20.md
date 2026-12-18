Review round r20 of ~/projects/specsheet (read-only). Changes are UNCOMMITTED in the working tree: `git diff` plus untracked files
crawler/adapters/leviton_strips.py, crawler/adapters/csa_matter_products.py, tests/test_a2_bulb_r20.py, tests/test_leviton_strips.py, tests/test_a2_matter_r20.py.
Context reports: team/reports/2026-12-05-A2-{bulb,strip,matter}-r20.md.

Scope:
1. crawler/adapters/feit_bulbs.py (v2): fixes a live bug where non-radio "LED INTELLIBULB" items were marked smart.connected/full_color. Check the
   new smart detection cannot still mark non-smart items smart, and that it does not drop genuine Wi-Fi smart bulbs. smart.protocols=[wifi] from family name.
2. crawler/adapters/leviton_strips.py + scripts/import.py do_strip hunk (DISCONTINUED badge -> lifecycle) + registry 'leviton': value correctness
   (VPR, joules, MCOV, UL1449 edition), identity (SKU keys, no merging of distinct SKUs), wrong-unit / wrong-row parsing risks.
3. csa_matter_products.py: not shipping data this round (no snapshots yet) — check only that registering it with no raw data is inert and that
   the matching rule (exact normalised Family SKU == existing model) cannot attach a certificate to the wrong model.
4. data/source-policy.yaml additions and policies.yaml (@3 bulb, leviton@1).
Project rule: never infer false/absent from silence; facts only from the maker/certifier.

Output: findings ranked P1 (wrong live data / policy breach) / P2 / P3, each with file:line, failure scenario, fix. Be concise; no praise. If none at P1, say so.
