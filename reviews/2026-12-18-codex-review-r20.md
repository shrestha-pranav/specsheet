No P1 findings in the current snapshots.

- **P2 — Connectivity field presence still marks non-smart bulbs smart.** [feit_bulbs.py:85](/home/pranavsh/projects/specsheet/crawler/adapters/feit_bulbs.py:85): an IntelliBulb with `Connectivity:`, `Connectivity:None`, or `Connectivity:No` emits `smart.connected=true` and potentially `full_color`. Reproduced; current snapshots don’t trigger it. **Fix:** require a recognized positive connectivity value; retain the Wi-Fi family and explicit Smart checks.

- **P2 — CSA normalization can select the wrong existing model.** [csa_matter_products.py:59](/home/pranavsh/projects/specsheet/crawler/adapters/csa_matter_products.py:59): existing Heiman models `HS1CG-M` and `HS1CG_M` both normalize to `HS1CGM`; the latter overwrites the former. A certificate explicitly naming `HS1CG-M` consequently identifies `HS1CG_M`. **Fix:** use brand-aware identity normalization and reject ambiguous matches instead of overwriting them.

- **P2 — Multiple CSA matches are imported onto the first model.** [csa_matter_products.py:199](/home/pranavsh/projects/specsheet/crawler/adapters/csa_matter_products.py:199): one ParseResult contains multiple model identifiers, but `do_model` handles one primary model. Reproduced with `MODEL-A, MODEL-B`: B becomes an alias of A, and B’s claims attach to A. **Fix:** emit separate observations/results per matched model, or add explicit importer support for multiple model owners. Both CSA findings are dormant without snapshots.

- **P3 — Policy migration breaks an existing test.** [policies.yaml:260](/home/pranavsh/projects/specsheet/data/decisions/policies.yaml:260): replacing active `@2` with `@3` leaves `test_a2_home2_r14.Policies.test_new_policies` raising `KeyError`. **Fix:** update its expected active policy to `@3`.

All 15 new tests pass; policy locks and scoped parser fingerprints match.