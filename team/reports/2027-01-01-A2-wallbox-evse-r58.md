# A2 r58: Wallbox EV charger maker overlay (source wallbox-evse, wallbox_evse@1)
## Open questions (coordinator)
- PUP1: the Plus sheet's part number table lists PUP1 / PUP2, but its General Specifications row says 'Model PUP2'. Applying the r56 binding ruling,
  PUP1 gets part-number facts only (connector, cable, hardwired); enclosure / UL / Wi-Fi are withheld. Accept, or extend to PUP1?
- The sheet's sample label graphic reads 'Enclosure Type 3R'; its spec row reads NEMA Type 4 per UL 50E. The spec row is claimed.
- Hedge veto: a sheet-wide veto is impossible ('SAE J1772 or NACS', 'NEMA 14-50 or hardwired'). Instead every cell must match exactly, and the
  electrical table's Connection type for that power must agree with the part number's Version code.
## Done
Adapter, registry entry, 11 tests, manufacturers.yaml status, pending policy claim/mfr-evse-wallbox@1. No new spec keys.
## Models: 2 of 3 ENERGY STAR Wallbox rows
PUP1-U-1-6-C-002, PUP2-U-1-6-C-002. PUP3-*1-1-6-C-*2 is an ES wildcard pattern (its '*1' segment does not fit the Pro sheet's structure): dropped.
This differs from r57's 3 of 3. No concrete PUP3 number exists in ES, so the Pro sheet yields no record.
## Fields
Both: connector j1772, cable 25 ft, hardwired. PUP2 only: enclosure 'NEMA Type 4', safety mark ul, Wi-Fi true. No plug claim (both are C = hardwired).
Conflict expected at import: ES files 24 ft for PUP2, the sheet says 25 ft. Left as stated.
## Importer commands (needs raw/energystar-evse/discovery.json)
  python3 -I crawler/adapters/wallbox_evse.py discover
  python3 -I crawler/adapters/wallbox_evse.py fetch      # reuses discover's PDFs, no second download
  python3 -I crawler/adapters/wallbox_evse.py parse
Or copy this worktree's ignored raw/wallbox-evse.
Claim sources are the PDF with linked_from = the wallbox.com product page (document_host inheritance; the CDN alone is free: false).
## Live fetch
crawl.Net (robots obeyed, 5 s delay): wallbox.com robots (also read once by hand), sitemap.xml, en_us/sitemap.xml, the Pulsar Plus and Pro pages;
CDN robots and the two PDFs, once each. Discovery was replayed offline from those snapshots (same code). No Bright Data or browser.
## Tests (python3 -I)
test_wallbox_evse_r58 11, test_grizzle_evse_r56 13, test_evse_r49 9, test_leviton_evse_r55 9, test_fixture_hygiene 5, test_source_policy 21,
test_robots 17, test_independent_sources 10: OK. test_adversarial 23 of 24; the failure is the pending policy missing from policy-lock.jsonl.
Full suite not run. No import, build, release or push.
## Shared files changed
crawler/adapters/registry.py (1 line), data/decisions/policies.yaml (1 policy), research/ev-chargers/manufacturers.yaml (1 line).
## Remains
Codex review, then approve + lock and import. The branch was fast-forwarded to main (f048eaf10) before work.
