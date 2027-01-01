Re-review 4 (read-only) branch worktree-agent-a91ec4c843da11a4d of ~/projects/specsheet, commit bfc7d8dc0 (`git show bfc7d8dc0`;
you are in its checkout). Fixes team/briefs/codex-re-review3-r58.out.md: now any rejected row or unplaceable line anywhere in a sheet drops every
claim from that sheet (crawler/adapters/wallbox_evse.py). Exception: exact label + wrapped-text pairs on rows the adapter never reads (`WRAPPED`),
because the real sheets wrap them. Check: the WRAPPED allow-list is exact and cannot admit a qualifier on a row the adapter does read; no path
left where a rejected row falls back to a sheet/legend-wide value; real datasheets give the same claims for PUP1-U-1-6-C-002 / PUP2-U-1-6-C-002;
tests exist; fingerprint pin matches.
Output: findings P1/P2/P3 with file:line, scenario, fix. Concise. If none at P1/P2, say so.
