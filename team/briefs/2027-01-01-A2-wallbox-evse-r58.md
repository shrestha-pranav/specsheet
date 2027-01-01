# A2 lane brief r58: Wallbox EVSE maker overlay (time-boxed)

Goal: crawler/adapters/wallbox_evse.py + tests/test_wallbox_evse_r58.py + registry entry + pending policy
claim/mfr-evse-wallbox@1, modelled exactly on r56 (crawler/adapters/grizzle_evse.py, tests/test_grizzle_evse_r56.py,
report team/reports/2026-12-31-A2-grizzle-evse-r56.md, Codex review briefs team/briefs/codex-*-r56.md for the rulings
it had to satisfy: rows bound to their printed part number, hedge veto on plug/hardwired, positive-only Wi-Fi,
'ul' only from stated UL listing/certification wording).
Facts from r57 (team/reports/2027-01-01-A2-evmaker-r57.md): robots allow; source-policy 2027-01-01.1 already has the
hosts (d1lnencgr7glws.cloudfront.net datasheet PDFs). 3 of 3 ES rows (PUP1 / PUP2 / PUP3) match via the part-number
tables in the Pulsar Plus and Pulsar Pro datasheets: a structure match, not literal strings, so the join must decode
the table's part-number pattern to the exact ES model number and test it; a row that does not decode unambiguously
is dropped. Fields per variant only as the table / sheet states: connector (J1772 / NACS), cable length, enclosure
(NEMA 4), safety (UL listing wording only), Wi-Fi (Plus only, positive), plug (NEMA 14-50) / hardwired.
Wallbox terms bar copying/republishing website content: store facts only, never prose (ToS-only = agent OK, owner 2026-12-01).
Crawl politely (robots first, source-policy, no Bright Data, no browser). Fetch each PDF once.
ES adapters in a fresh importing checkout need discover+fetch: put the exact commands the importer needs in the report.
Time box: stop by 09:05 2027-01-01. Commit on the worktree branch (wip: commit if unfinished).
No import into main, no build, no release, no push. Report: team/reports/2027-01-01-A2-wallbox-evse-r58.md (short,
same shape as r56's). Run tests with python3 -I: the new test, test_grizzle_evse_r56, test_evse_r49, test_fixture_hygiene,
test_source_policy, test_robots, test_adversarial (1 expected governance failure for the pending policy).
