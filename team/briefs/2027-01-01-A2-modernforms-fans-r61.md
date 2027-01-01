# A2 lane brief r61: Modern Forms ceiling-fan maker overlay (time-boxed)

Goal: crawler/adapters/modernforms_fans.py + tests/test_modernforms_fans_r61.py + registry entry + pending policy claim
claim/mfr-fan-modernforms@1, modelled on r59 (crawler/adapters/flo_evse.py, tests/test_flo_evse_r59.py, report
team/reports/2027-01-01-A2-flo-evse-r59.md). Probe facts: team/reports/2027-01-01-A2-fanmaker-r60.md (hosts in source-policy 2027-01-01.2).

Route: product-sitemap.xml -> product page (inline variant JSON has the SKU) -> SPECSHEET_PDF per style-size. Join only when a page/PDF
prints the exact ENERGY STAR model string (raw/energystar-ceiling-fans discovery refs, FR-W / FH-W patterns) or decodes to it
unambiguously; else drop. Rulings that bind (FINDINGS §3): maker overlays never create maker-only records; variants never borrow
values (52 vs 60 in sizes each from their own text); ES wildcard rows (XX/YYY/'/') are not decoded; parsing is fail-closed (in any read
spec block every non-blank line is a known header or a fully parsed row, else the whole sheet/page gives no claims); positive-only
flags; ES vs maker conflicts surfaced, never overridden; facts only in raw storage.
Fields (new keys: add to research/ceiling-fans/spec-profile.yaml following its conventions, basis maker-stated): airflow CFM (keep
weighted vs high-speed as separate keys, as printed, never derived), motor type (AC/DC as printed), speed count, remote included
(positive only; "optional"/"sold separately" = no claim), UL/cUL location rating (dry/damp/wet exactly as printed), blade span (in).
Skip light-kit facts if time is short. If the PDF layout varies across models, support only the layout(s) you verify and drop the rest.
Crawl politely: robots first, honest UA via crawl.Net, obey Crawl-delay (else >= 5 s), fetch each document once, no Bright Data, no
browser. Cap the live crawl at what the time box allows; a partial model list is fine.
Time box: stop new work by 13:55 2027-01-01 (check `date`). Commit on your worktree branch (wip: commit if unfinished).
No import into main, no build, no release, no push. Report: team/reports/2027-01-01-A2-modernforms-fans-r61.md (short, r59 shape, incl.
importer commands and which ES models got which claims). Tests with python3 -I (or uv as r60 did): new test, test_flo_evse_r59,
test_fixture_hygiene, test_source_policy, test_robots, test_adversarial (1 expected failure for the pending policy), and the r51 ceiling-fan tests.
