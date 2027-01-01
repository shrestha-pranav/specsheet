# A2 r58: Wallbox EV charger maker overlay (source wallbox-evse, wallbox_evse@1)
## Coordinator rulings (recorded)
- Q1 accepted: PUP1 gets only its part-number-table facts; nothing is borrowed from PUP2.
- Q2: the spec row (NEMA Type 4) wins over the sample label graphic ('Enclosure Type 3R').
- Q3: per-cell exact match accepted instead of a sheet-wide hedge veto (plus the Connection type agreement check).
## Codex review (team/briefs/codex-review-r58.out.md): 2 P2, both fixed, each with a synthetic test
- Legend codes are bound to their block's segment label and keep every meaning; a conflicting or unsupported selected code drops the model.
- Wrapped lines are joined into their cell before exact matching; multi-column rows with a continuation and wrapped labels are rejected.
Re-review (codex-re-review-r58.out.md): 1 P2, fixed with a test: a legend code row is accepted only in the code column, else it is a wrapped line.
Re-review 2 (codex-re-review2-r58.out.md): 1 P2. Coordinator ruling: all three sheet tables now parse fail-closed between start and end lines
(known headers and fully parsed rows only; an unplaceable line drops every claim from the sheet). Both real sheets give the same claims.
Re-review 3: 1 P2. Coordinator ruling: no per-row rejection left; any rejected row or unplaceable line drops the whole sheet. The real sheets
wrap some rows the adapter never reads; only those exact wraps are accepted (WRAPPED). Both sheets parse; claims unchanged.
Parser fingerprint re-pinned in the pending policy; the real sheets parse to the same claims as before.
## Done
Adapter, registry entry, 17 tests, manufacturers.yaml status, pending policy claim/mfr-evse-wallbox@1. No new spec keys.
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
test_wallbox_evse_r58 17, test_grizzle_evse_r56 13, test_evse_r49 9, test_leviton_evse_r55 9, test_fixture_hygiene 5, test_source_policy 21,
test_robots 17, test_independent_sources 10: OK. test_adversarial 23 of 24; the failure is the pending policy missing from policy-lock.jsonl.
Full suite not run. No import, build, release or push.
## Shared files changed
crawler/adapters/registry.py (1 line), data/decisions/policies.yaml (1 policy), research/ev-chargers/manufacturers.yaml (1 line).
## Remains
Codex re-review, then approve + lock and import. The branch was fast-forwarded to main (f048eaf10) before work.
