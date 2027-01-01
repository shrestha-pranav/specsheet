No P1 findings. Two P2 findings:

- **P2 — Ambiguous legend codes still decode:** [wallbox_evse.py:85](crawler/adapters/wallbox_evse.py#L85). Adding `1    Type 2` alongside `1    Type 1` silently discards the unsupported meaning; the model still decodes and emits J1772. **Fix:** bind codes to their labeled segment and retain all meanings before validation; reject conflicting or unsupported mappings for the selected code.

- **P2 — Wrapped qualifiers bypass exact-cell matching:** [wallbox_evse.py:55](crawler/adapters/wallbox_evse.py#L55). A connection cell containing `Hardwired` followed by an indented `(optional)` continuation still emits unconditional `hardwired`, because the continuation is discarded. **Fix:** reconstruct complete cells, or reject rows with unresolved continuations, before exact matching.

Both reproduced in memory. Ten read-only decode, parse, and wiring tests passed; working tree unchanged.