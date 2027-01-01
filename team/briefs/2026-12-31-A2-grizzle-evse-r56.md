# A2 lane brief r56: Grizzl-E EVSE maker overlay (draft, time-boxed)

Goal: crawler/adapters/grizzle_evse.py + tests/test_grizzle_evse_r56.py, modelled exactly on r55
(crawler/adapters/leviton_evse.py, tests/test_leviton_evse_r55.py, brief 2026-12-31-A2-leviton-evse-r55.md,
Codex review briefs codex-*-r55.md for the rulings it had to satisfy).
Facts from r54 (team/reports/2026-12-31-A2-evmaker-r54.md): robots allow; 3 of 8 ES strings appear on 2 pages
(GR1-14-24-PB, GRS-077-W-HW-25J48-A-GB, GRU-077-W-HW-25DJ80-A-GB). Join on the page's "Model number", NOT the SKU
(they differ, e.g. GRS-HW-25NACS48-B). Fields: connector, cable length, enclosure (UL Type 4), safety (UL file E510712),
Wi-Fi, plug/hardwired. Plug claims: same whole-text hedge veto as r55. Crawl politely (robots, source-policy, no Bright Data).
Time box: stop by 23:57 2026-12-31. Commit whatever exists on the worktree branch (wip: commit if unfinished).
No import into main, no build, no release, no push. Report: team/reports/2026-12-31-A2-grizzle-evse-r56.md (short).
