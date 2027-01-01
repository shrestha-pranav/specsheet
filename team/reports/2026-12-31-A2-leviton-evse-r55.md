# A2 r55: Leviton EV charger maker overlay (source leviton-evse, leviton_evse@1)
## Models: 12 of 14 ENERGY STAR Leviton models matched (exact URL slug + printed SKU)
EV320 EV32W EV40P EV480 EV48G EV48S EV48S-DP EV48W EV800 EV80G EV80S EV80W. Not in sitemap: EV48S-2, EV80S-2.
## Fields filled
- All 12: evse.connector (j1772), evse.cable_length_ft, evse.enclosure_rating (NEMA Type 3R), evse.supply_voltage (208v, 240v), evse.installation.
- cert.safety_mark (cetl, etl): 10; EV40P and EV80G print no Listing Mark row (unknown).
- evse.installation: hardwired 11; plug_in + evse.input_plug nema_14_50: EV40P only.
## Decisions to check
- New key evse.supply_voltage (not in the r54 PROPOSED block): the page's '208/240 VAC' cannot go in the single ES evse.input_voltage_v.
- Hardwired / plug come from this product's own JSON-LD description ('HARDWIRED ONLY'); related-product cards carry other models' text and are not read.
- Conflict expected at import: EV48G and EV80G pages say 18 ft cable, ENERGY STAR files 25 ft. Left as filed / stated.
## Pending policy (not approved, not locked)
claim/mfr-evse-leviton@1; leviton_evse@1 = sha256:1340180724c09d9e7bb4
## Tests
test_leviton_evse_r55 6 OK; test_fixture_hygiene OK; test_evse_r49 OK; test_source_policy and test_leviton_strips OK.
test_adversarial: 23 pass, 1 expected failure (governance: the pending id is not in policy-lock.jsonl, as at r53). Full suite not run.
## Live fetch
14 leviton.com requests (robots, sitemap, 12 pages), all 200 for the pages. No import, build, release, push or Bright Data.
## Remains
- Review, approve + lock the policy. Raw pages are in this worktree's ignored raw/leviton-evse: copy it to the main checkout (or re-run discover + fetch).
- research/ev-chargers/category.yaml description still says connector and safety listing are unknown: update when the maker data is released.
- Not mapped (outside the brief): printed Wi-Fi, OCPP, amps / kW, RFID.
Fixes (codex r55, 2 P2): JSON-LD description bound to the exact model's product URL; plug / hardwired only from affirmative wording, all mentions read. Pin above refreshed; 12 stored pages parse to the same installation / plug values; new test 8 OK, fixture hygiene and leviton_strips OK.
Fixes (codex r55 re-review P2): hedge wording is checked over the whole sentence, both sides of the plug / hardwired mention (only 'Optional RFID Control' is exempt); pin above refreshed; same 12 pages unchanged, same tests as before.
