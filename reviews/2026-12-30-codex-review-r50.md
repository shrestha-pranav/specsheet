- **P2 — Stale or incomplete claims can pass validation.** [scripts/build_r2.py:100](/home/pranavsh/projects/specsheet/scripts/build_r2.py:100). Records differing only in claim IDs produce identical static bytes, so an old sidecar hash still matches and restores outdated IDs. A matching entry with `"claims": {}` silently exports without claims. Both reproduced. **Fix:** include a commitment to the complete omitted claims map in each trusted static record; validate it before restoration. Add regressions for both cases.

- **P3 — Report incorrectly claims release integration.** [team/reports/2026-12-30-A3-claimslim-r50.md:24](/home/pranavsh/projects/specsheet/team/reports/2026-12-30-A3-claimslim-r50.md:24). `release.sh` never invokes `build_r2.py`, so it does not enforce the claimed publish→pack order or shared data root. **Fix:** correct the report and document the separate pack step, or wire it into the release flow.

No P1 findings.

Validation: seven codec tests passed. All **41,360** existing encoded details round-tripped losslessly apart from claims; restoring claims preserved sorted serialized record bytes. Missing record entries and mismatched hashes failed closed. Reviewed readers need no claim IDs; preview files remain excluded from exports, and the sidecar stays under gitignored `state/`.

A complete pack/export rebuild was not run. Repository and report left unchanged as requested.