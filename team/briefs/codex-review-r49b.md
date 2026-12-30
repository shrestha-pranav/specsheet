Review ~/projects/specsheet (read-only) commit 9580ac86 (`git show 9580ac86`): fixes for the two P2 in reviews/2026-12-30-codex-review-r49.md
(mixed-rating lists now leave amps/kW unknown unless some row names the model alone; '(x = ...)' wildcard notes stripped before list expansion,
pattern flag kept). Check both P2 are closed, no new regression (concrete single-model rows still get amps/kW; parenthesised model lists
'BASE (A, B, C)' still expand), quarantined claims are well formed for scripts/import.py (status unknown, no value), fingerprint pins match.
Output: findings P1/P2/P3 with file:line, scenario, fix. Concise. If none at P1/P2, say so.
