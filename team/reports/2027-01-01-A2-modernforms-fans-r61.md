# A2 r61: Modern Forms ceiling-fan maker overlay (source modernforms-fans, modernforms_fans@1, policy pending)
## Open questions / deviations (coordinator)
- Q1: the sheet template leaves a label "FR-W1813-60L" in the text layer of several sheets (not visible on the rendered Corona 52 page; only
  that page was rendered). The adapter ignores exactly that line. Without this, 6 of the 15 joined models would drop (FH-W2203-44L / -52L,
  FR-W2201-65L, FR-W2204-58 / -70, FR-W2301-70). OK, or drop those sheets?
- Q2: near-miss strings, all dropped: sheet FH-W1802-26 / -38 vs ES ...L; sheet FR-W2006-52L / -62L vs ES without L; sheet FR-W1910-52 / -62 vs
  ES ...L; sheet "FR-W2101-72l" (lowercase l) vs ES FR-W2101-72L. Rule any as unambiguous?
- FH-W1803-44L and FR-W1803-44L sheets carry the 52L drawing label: dropped.
- Deviation: category pages (and their /page/N/, which repeat page 1) were read once to find fan pages; the adapter itself uses product-sitemap
  plus a recorded fan-slug list (FAN_SLUGS). New fan pages need adding there.
## Done
Adapter, registry entry, 6 new spec-profile keys (fan.blade_span_in existed), manufacturers.yaml status, pending policy
claim/mfr-fan-modernforms@1, tests/test_modernforms_fans_r61.py (8, synthetic).
Join: page-1 model line equals a concrete ES model string, in exactly one sheet. Wildcard ES rows not decoded. Fail-closed on header, FEATURES,
AIRFLOW and SPECIFICATIONS blocks. Light-kit facts not read. ETL/cETL gives no UL rating; weighted > high CFM gives no CFM.
## Models: 19 refs of 40 concrete ES Modern Forms models; 15 with claims (105 claims)
All 7 fields (fan.blade_span_in, airflow_cfm_weighted, airflow_cfm_high, motor_type dc, speed_count 6, remote_included, location_rating wet):
FH-W1803-52L, FH-W2004-44L, FH-W2004-52L, FH-W2203-44L, FH-W2203-52L, FR-W1801-52L, FR-W1801-60L, FR-W1803-52L, FR-W1819-52L,
FR-W2001-52L, FR-W2008-60L, FR-W2201-65L, FR-W2204-58, FR-W2204-70, FR-W2301-70.
Dropped sheets: FH-W1803-44L, FR-W1803-44L (other size's label), FR-W1801-42L ("(High)" suffix on CFM), FR-W2303-72L (garbled figure).
Blade sweep equals the ES size on all 15 (no ES conflict).
## Importer commands (needs raw/energystar-ceiling-fans/discovery.json)
  python3 -I crawler/adapters/modernforms_fans.py discover
  python3 -I crawler/adapters/modernforms_fans.py fetch      # reuses discover's PDFs
  python3 -I crawler/adapters/modernforms_fans.py parse
Or copy this worktree's ignored raw/modernforms-fans (no new download).
## Live fetch
modernforms.com only, crawl.Net (robots obeyed), 5.5 s between requests: product-sitemap (twice), product_cat sitemap, 2 category pages +
4 repeats, 71 product pages, 67 spec sheets once each. robots.txt once per process. No Bright Data or browser.
## Tests (python3 -I)
modernforms_fans_r61 8, flo_evse_r59 13, fixture_hygiene 5, source_policy 21, robots 17, ceilingfans_r51 11: OK. adversarial 23 of 24; the
failure is the pending policy missing from policy-lock.jsonl. Full suite not run.
## Remains
Codex review, approve + lock, import. Branch fast-forwarded to main (9aa0711f5) before work. No import, build, release or push.
