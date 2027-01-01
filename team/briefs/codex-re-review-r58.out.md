No P1 findings. One P2 remains:

- **P2 — Wrapped legend qualifiers can still bypass matching:** [crawler/adapters/wallbox_evse.py:111](crawler/adapters/wallbox_evse.py#L111). An indented continuation `(optional)      [1]` beneath `C    Hardwired` becomes a new code/meaning pair, leaving `C = Hardwired` and emitting unconditional `hardwired`. Reproduced in memory. **Fix:** classify continuations by column position before accepting two-cell code rows; join them or reject the affected mapping. Add this regression case.

The original ambiguous-code case is fixed. Both real models’ complete claims match the parent commit; the fingerprint pin matches `sha256:8cb7a5876697da51000f`. Twelve read-only tests passed. Working tree unchanged.