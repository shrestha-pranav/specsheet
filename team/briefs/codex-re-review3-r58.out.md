No P1 findings. One P2:

- **P2 — Rejected cable row can still emit 25 ft:** [crawler/adapters/wallbox_evse.py:210](crawler/adapters/wallbox_evse.py#L210). Consecutive lines `Cable Length    25ft`, `(optional)`, `Model    PUP2` reject both rows. The rejected model makes `bound=False`, which converts the rejected cable’s `[]` into `None`, allowing the unconditional legend claim. Reproduced at six indents. **Fix:** preserve the rejected-cable veto regardless of binding; add this regression test.

Both real models’ complete claims match the parent. Fourteen read-only tests passed; fingerprint pin matches `sha256:e4124794e3e2d48320dd`. Working tree unchanged.