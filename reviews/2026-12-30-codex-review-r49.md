No P1 findings. Two P2 findings:

- **P2 — Mixed-rating lists receive shared amps/kW.** [energystar_evse.py:165](/home/pranavsh/projects/specsheet/crawler/adapters/energystar_evse.py:165). The conflict guard recognizes only `-NN A` without the space. Filing `4622354` lists `iM3C-19K2B`, `iM3C-11K5B`, and `iM3C-09K6B`; all receive **80 A / 19.2 kW, known**. Likewise, `EVIO28-32` receives its shared row’s 50 A / 12 kW. **Fix:** quarantine amps/kW on mixed-rating lists unless attribution to each model is established; never derive replacement values from model codes.

- **P2 — Parenthesis expansion corrupts wildcard documentation.** [energystar_evse.py:63](/home/pranavsh/projects/specsheet/crawler/adapters/energystar_evse.py:63). Synthetic `ZV9 (x = a-z, 0-9, blank)` becomes concrete identities `ZV9` and `0-9`, both carrying unrestricted concrete claims. The shared parser correctly returns one pattern identity. **Fix:** process wildcard documentation before expanding parenthesized model lists, preserve the pattern flag, and add a regression test.

The remaining requested safeguards checked out, including policy allowlists, conditions, and fingerprint `sha256:b1217d428440ea50701f`. Fixtures are synthetic.

Validation: **18 tests passed**. The broader run encountered 12 temporary-directory sandbox errors; escalation failed. Both pending policies remain intentionally unlocked. Repository unchanged.