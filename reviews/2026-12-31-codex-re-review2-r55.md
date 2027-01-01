**P2 remains open** — [crawler/adapters/leviton_evse.py:79](/home/pranavsh/projects/specsheet/.claude/worktrees/agent-a40978b18fd3f687e/crawler/adapters/leviton_evse.py:79): semicolons end the hedge scan, and `FOLLOWING` misses qualifiers beginning with a noun. Both synthetic descriptions still emit `plug_in` and `nema_14_50`:

- `Includes cable with NEMA 14-50P Plug; cable sold separately`
- `Includes cable with NEMA 14-50P Plug, Optional RFID Control; cable sold separately`

Keep trailing qualification in scope before accepting the supplied-plug claim.

The original comma-separated reproduction is blocked. All 12 stored pages retain identical claims and identifiers. The pending policy pin matches `sha256:1340180724c09d9e7bb4`. Seven parser/policy tests, Leviton strips, and fixture hygiene pass.

No P1 or P3 findings. No files changed.

Automatic approval review rejected temporary-directory access for the discovery test; that test remains unverified.