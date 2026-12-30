Review (read-only) branch worktree-agent-a03054e22d2e01f39 of ~/projects/specsheet, commits 262d622c..98696518
(`git log -p 262d622c..worktree-agent-a03054e22d2e01f39`; checkout at .claude/worktrees/agent-a03054e22d2e01f39): r51 ENERGY STAR ceiling
fans (Socrata 2te3-nmxp) adapter crawler/adapters/energystar_ceilingfans.py, registry entry, research/ceiling-fans/*, pending policies
claim/ceiling-fans-energystar@1 + es-pattern@1 in data/decisions/policies.yaml, tests/test_ceilingfans_r51.py; report
team/reports/2026-12-30-A2-fans-r51.md. Compare with the EV charger adapter (energystar_evse.py) and the r49 review findings
(reviews/2026-12-30-codex-review-r49.md) and check they are not repeated.
Check: identity grouping and alias isolation; multi-brand rule; Canada filter; two efficiency metrics (weighted vs high-speed+standby)
never mixed into one key; units (CFM/W, W, lumens, inches); pattern rows not transferring model-specific numbers (blade span withheld,
power W); 0 W standby treated as no claim; wildcard / XX / '/' handling with no documented alphabet (no strict_letter); positive-only
features never inferring absence; UPC check digit; policy fields/conditions and parser fingerprint pin; fixtures synthetic.
Output: findings P1/P2/P3 with file:line, scenario, fix. Concise. If none at P1/P2, say so.
