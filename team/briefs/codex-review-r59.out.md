No P1 findings. Two P2 findings:

- **P2 — Model names are not bound to their patterns:** [flo_evse.py:140](/home/pranavsh/projects/specsheet/.claude/worktrees/agent-ab010c0e38447d8af/crawler/adapters/flo_evse.py:140). A guide pairing `FLO Home X6` with `HOX8…XXXX` and X8 with `HOX6…XXXX` still passes; `kind_of()` chooses the sheet from the digit alone. **Fix:** preserve each name-to-pattern association and reject mismatches or ambiguous grouping; add a swapped-pair regression.

- **P2 — Configuration-note restrictions are discarded:** [flo_evse.py:137](/home/pranavsh/projects/specsheet/.claude/worktrees/agent-ab010c0e38447d8af/crawler/adapters/flo_evse.py:137). Appending `only for suffix Z9Z9` to the accepted note, or adding that restriction on the next line, still admits a model ending `Q1Q1`. **Fix:** validate the complete note, including continuations across blanks; reject unknown qualifications.

Both reproduced in memory. Fifteen read-only tests passed; 2,424 sheet qualifier mutations correctly dropped claims. Real PDFs yield the reported 4/6 claims, and the fingerprint pin matches. No files changed.