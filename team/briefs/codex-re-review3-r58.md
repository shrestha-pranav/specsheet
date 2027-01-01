Re-review 3 (read-only) branch worktree-agent-a91ec4c843da11a4d of ~/projects/specsheet, commit 38ab6320a (`git show 38ab6320a`;
you are in its checkout). Earlier rounds found continuation/qualifier lines slipping past crawler/adapters/wallbox_evse.py's table parsing
(team/briefs/codex-re-review2-r58.out.md). This commit makes all three sheet tables fail-closed: an unplaceable line drops every claim from the
sheet; a line directly under a row rejects that row. Check the fail-closed rule holds generally (any indent, across blank lines, footnotes, stray
text), no regression (real datasheets give the same claims for PUP1-U-1-6-C-002 / PUP2-U-1-6-C-002), tests exist, fingerprint pin matches.
Output: findings P1/P2/P3 with file:line, scenario, fix. Concise. If none at P1/P2, say so.
