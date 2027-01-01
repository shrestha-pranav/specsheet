# A2 r56: Grizzl-E EV charger maker overlay (source grizzl-e-evse, grizzle_evse@1)
## Done
Adapter, registry entry, tests, new key conn.wifi (positive only), manufacturers.yaml status, pending policy claim/mfr-evse-grizzle@1.
## Models: 3 of 8 ENERGY STAR Grizzl-E numbers (exact "Model number" of a variant on the page's own product; SKU never used)
GR1-14-24-PB (classic), GRS-077-W-HW-25J48-A-GB (ultimate-48), GRU-077-W-HW-25DJ80-A-GB (ultimate).
Not on the 6 US charger pages: GRD-077-W-HW-25J48-25J48-A-GB, GRM-070-W-14-25DJ40-A-GB, GRS-14-24-P, GRU-077-WLR-HW-25J80-F-GB / -P-GB.
## Fields
All 3: connector j1772. Classic and Ultimate 80: cable 25 ft, enclosure UL Type 4. Classic only: safety mark ul. Ultimate 80 only: hardwired. conn.wifi true: both Ultimates.
Ultimate 48 J1772 gets connector and Wi-Fi only: the page's table names the NACS model GRS-077-W-HW-25N48-A-GB.
Classic: no installation / plug: its description has hedge words ('or', 'not'), so the r55 whole-text veto applies.
Conflict expected at import: ENERGY STAR files 24 ft for GR1-14-24-PB, the page says 25 ft. Left as stated.
## Coordinator rulings (applied)
- Enclosure value is 'UL Type 4' only (no 'Indoor/Outdoor Rating').
- 'ul' only from a whole description sentence stating UL listing / certification. Classic prints 'UL Tested and Certified.' (qualifies). Ultimate 48 / 80
  print only the file number 'UL E510712': no mark.
- ES 24 ft vs page 25 ft (now GR1-14-24-PB only) stays a surfaced conflict, no override.
## Codex review (reviews/codex-review-r56.md): 3 P2, all fixed
Table rows bound to their printed Model number; hardwired wording beside a plug gives neither; a hedge in any variant title of the product vetoes.
Re-review (reviews/codex-re-review-r56.md): 1 P2, fixed: Wi-Fi also from the description's 'Connect to Wi-Fi to manage charging from your phone' sentence.
## Tests (python3 -I)
test_grizzle_evse_r56 13, test_leviton_evse_r55 9, test_evse_r49 9, test_fixture_hygiene 5, test_source_policy 21, test_robots 17: OK.
test_adversarial: 23 of 24; the 1 failure is governance (pending policy not in policy-lock.jsonl, expected until approval). Full suite not run.
## Live fetch
grizzl-e.com via crawl.Net (robots obeyed, 4-5 s delay): robots, 11 sitemap files, 6 US product pages, then 3 page re-fetches. No Bright Data.
Discovery was replayed offline from the first snapshots (same code), not crawled twice. No import, build, release or push.
## Remains
Codex re-review, then approve + lock. Raw pages are in this worktree's ignored raw/grizzl-e-evse (copy to main or re-run discover + fetch).
Probe snapshots (adapter tag grizzle_probe, sitemaps and 6 pages) sit in the same store and are not parsed.
