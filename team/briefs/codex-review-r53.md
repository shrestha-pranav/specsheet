Review (read-only) branch worktree-agent-a67148809d3926b5f of ~/projects/specsheet, commits 660dc921d..845a749a4
(`git log -p 660dc921d..845a749a4`; you are in its checkout): r53 ENERGY STAR imaging equipment / printers (Socrata t2v6-g4nf) adapter
crawler/adapters/energystar_printers.py, registry entry, research/, pending policies claim/printers-energystar@1 + claim/printers-es-pattern@1
in data/decisions/policies.yaml, tests; report team/reports/2026-12-31-A2-printers-r53.md. Compare with the UPS adapter (energystar_ups.py) and
the r51/r52 review findings (reviews/2026-12-30-codex-review-r51.md, reviews/2026-12-30-codex-review-r52.md); check none are repeated
(e.g. case-insensitive placeholder detection).
Check: scope filter (scanners/mailing machines excluded); identity grouping and alias isolation; multi-model cells not getting model-specific
numbers; pattern rows transferring only cert facts; Canada filter; TEC units (kWh/week vs yearly) and 0 placeholders as no claim; speed sanity;
UPC handling (11-digit leading-zero restore only when check digit validates, '000000' truncations dropped, shared-UPC siblings); policy
fields/conditions and parser fingerprint pin; fixtures synthetic.
Output: findings P1/P2/P3 with file:line, scenario, fix. Concise. If none at P1/P2, say so.
