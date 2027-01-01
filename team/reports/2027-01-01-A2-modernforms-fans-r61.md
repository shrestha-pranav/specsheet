# A2 r61: Modern Forms ceiling-fan maker overlay (source modernforms-fans, modernforms_fans@1, policy pending)
## Coordinator rulings
- Q1: keep the TEMPLATE_GHOST exception for "FR-W1813-60L" (verified invisible by render). Without it 6 of the 15 joined models would drop.
- Q2: exact strings only; near-misses stay dropped (FH-W1802-26 / -38, FR-W2006-52L / -62L, FR-W1910-52 / -62, "FR-W2101-72l").
## Codex review (team/briefs/codex-review-r61.out.md): 2 P2, both fixed fail-closed, with synthetic tests
- Whole header block validated (series, model, one size, drawing figures only); the template label is never a model and is skipped once.
- A second, qualified or sold-separately remote line cancels the remote claim.
- Real claims unchanged: 15 models, 105 claims. New parser fingerprint pinned in the policy.
- Re-review (codex-re-review-r61.out.md), 1 P2 fixed: the title line must equal one of 11 recorded series titles. Claims unchanged (105).
## Open notes
- FH-W1803-44L and FR-W1803-44L sheets carry the 52L drawing label: dropped.
- Deviation: category pages (and their /page/N/, which repeat page 1) were read once to find fan pages; the adapter itself uses product-sitemap
  plus a recorded fan-slug list (FAN_SLUGS). New fan pages need adding there.
## Done
Adapter, registry entry, 6 new spec-profile keys (fan.blade_span_in existed), manufacturers.yaml status, pending policy
claim/mfr-fan-modernforms@1, tests/test_modernforms_fans_r61.py (11, synthetic).
Join: page-1 model line equals a concrete ES model string, in exactly one sheet. Wildcard ES rows not decoded. Fail-closed on header, FEATURES,
AIRFLOW and SPECIFICATIONS blocks. Light-kit facts not read. ETL/cETL gives no UL rating; weighted > high CFM gives no CFM.
## Models: 18 refs of 40 concrete ES Modern Forms models; 15 with claims (105 claims)
All 7 fields (fan.blade_span_in, airflow_cfm_weighted, airflow_cfm_high, motor_type dc, speed_count 6, remote_included, location_rating wet):
FH-W1803-52L, FH-W2004-44L, FH-W2004-52L, FH-W2203-44L, FH-W2203-52L, FR-W1801-52L, FR-W1801-60L, FR-W1803-52L, FR-W1819-52L,
FR-W2001-52L, FR-W2008-60L, FR-W2201-65L, FR-W2204-58, FR-W2204-70, FR-W2301-70.
Dropped sheets: FH-W1803-44L, FR-W1803-44L (other size's label), FR-W1801-42L ("(High)" suffix on CFM), FR-W2303-72L (AURA, garbled figure; now not a ref: title not recorded).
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
modernforms_fans_r61 11, flo_evse_r59 13, fixture_hygiene 5, source_policy 21, robots 17, ceilingfans_r51 11: OK. adversarial 23 of 24; the
failure is the pending policy missing from policy-lock.jsonl. Full suite not run.
## Remains
Codex re-review, approve + lock, import. Branch fast-forwarded to main (9aa0711f5) before work. No import, build, release or push.
