Review (read-only) branch worktree-agent-a09d14d41031bdc73 of ~/projects/specsheet, commits 6e0d9e12f..aaeeeb8d8
(`git log -p 6e0d9e12f..worktree-agent-a09d14d41031bdc73`; checkout at .claude/worktrees/agent-a09d14d41031bdc73): r52 ENERGY STAR UPS
(Socrata ifxy-2uty) adapter crawler/adapters/energystar_ups.py, registry entry, research/ups/*, pending policies claim/ups-energystar@1 +
claim/ups-es-pattern@1 in data/decisions/policies.yaml, tests; report team/reports/2026-12-30-A2-ups-r52.md. Compare with the ceiling fan
adapter (energystar_ceilingfans.py) and the r49/r51 review findings (reviews/2026-12-30-codex-review-r49.md, reviews/2026-12-30-codex-review-r51.md)
and check none are repeated.
Check: identity grouping and alias isolation; multi-brand rule; Canada filter; efficiency metric definitions never mixed (load-weighted vs
single-point); units (VA, W, %, minutes); modular units and pattern rows not transferring model-specific numbers; 0 W placeholders treated as
no claim; application multi-value key; wildcard handling with no documented alphabet (no strict_letter); positive-only features never
inferring absence; UPC check digit and shared-UPC siblings; policy fields/conditions and parser fingerprint pin; fixtures synthetic.
Output: findings P1/P2/P3 with file:line, scenario, fix. Concise. If none at P1/P2, say so.
