No P1 findings. One P2 remains:

- **P2 — Blank-separated legend continuations can still be discarded:** [crawler/adapters/wallbox_evse.py:118](crawler/adapters/wallbox_evse.py#L118). After `B    Output    U    25ft`, insert a blank line and `(optional)      [1]` indented 24 spaces. With the code column at 25, the qualifier is ignored and unconditional cable length `25` still emits. **Fix:** retain continuations across blocks with consistent column tolerance, or reject unresolved mappings. Add this regression case.

The reported case has a regression test. Both real models’ complete claims match the parent commit; the fingerprint pin matches `sha256:eff787ed8dbeba0a7db3`. Twelve read-only tests passed. Working tree unchanged.