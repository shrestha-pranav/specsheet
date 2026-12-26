# r43 A2-ngdoc (coordinator brief, written 2026-12-25 21:40, surplus s-pjuhxu run17 — READY TO SPAWN, Opus, stored only, NO network)
Spawn early in a window (needs ~60 min + Codex + release ~25 min). Not spawned in run17 (window ends 22:20).

Context: team/briefs/coord-2026-12-25-r41-A2-ngdoc-scoping.md (facts + RULINGS 1-3, read them first), team/reports/2026-12-25-A2-routerrate-r34.md,
team/reports/2026-12-25-coord-r42-tplink-rate5-scoping.md (NETGEAR 14/21 is the only router-wifi7-6ghz gate gap).
Code: scripts/docspec_r3.py (router document attach; identity guard incl. multi_model_other_page at ~line 132),
crawler/adapters/_docspec_router.py (extractor), crawler/adapters/_router.py per_band (5 GHz radio order convention).
Tests touching it: tests/test_docspec_r3.py, tests/test_docspec_router2.py.

Goal: fill wifi.rate_5_mbps (and rate_5_2 / rate_24 / rate_6 where unknown) for the 770 series (rbe770/772/773) and the 970 series
(rbe970/970b/971s/971sb/972s/972sb/973s/973sb) from the two stored user manuals RBE771_RBE770_UM.pdf and RBE971_RBE970_UM.pdf.
1. Guard widening per r41 ruling 1: kit entity may take a document only when (a) document found_on that entity's own page, (b) every
   same-brand identifier in the text shares the kit's series stem (letters + first two digits, within brand), (c) multi_model_other_page
   unchanged. Claims carry condition `identity: series_document` + locator.linked_from. Existing exact/base-SKU attaches unchanged.
2. Extract only per-radio "throughput of N Mbps" sentences in the router's own section (ruling 3; satellite sections skipped).
   Two 5 GHz radios: first-listed / '-1' = rate_5, second = rate_5_2 (ruling 2); ambiguous order -> unknown. Never sum/max/class-derive.
3. New transform version (docspec-r3 bump) + new pending claim policy version (retire old) for every policy pinning it; do NOT change any
   other policy's approval state. `grep -rn` tests/ for every bumped id/version and update pins.
4. Tests on real stored text: positive (kit attaches via series), negative (document naming an out-of-series same-brand model stays
   blocked), radio order. Measure NETGEAR gate known count before/after with a local parse (expect 7/21 -> up to 18/21).
5. FULL suite: scripts/run-tests.sh (only test_adversarial lock check may fail until release import). Do not commit.
HARD STOP: start + 60 min (check `date`). If unfinished, revert and report.
Report (<=20 lines): team/reports/<date>-A2-ngdoc-r43.md: guard change, per-model before/after, files, tests, open questions.
Coordinator after: Codex review (design change, required), fix, approve coordinator-delegated, release.sh.
