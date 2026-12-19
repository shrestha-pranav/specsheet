# r24 A2-router2 (coordinator brief, 2026-12-19 01:45, surplus run5)
Goal: extend router_eol (claim/router-eol@2) with TP-Link + ASUS -> sup.eol_policy ONLY (no security_updates_until).
Read first: team/reports/2026-12-18-A2-router-r22.md, crawler/adapters/router_eol.py (+ tests/test_a2_router_r22.py).
RULINGS (fixed, do not re-litigate):
- TP-Link: the EOS PDF date is End of SALES. eol_policy text may state "End of sale <date> (TP-Link EOS list)" plus
  TP-Link's policy wording that support ends at EOM, usually ~3 years after EOS — never a computed per-model end date,
  never security_updates_until. Exact model + hardware-version match to stored records only; ambiguous -> skip.
- ASUS: EOL list has bare model names, no dates. eol_policy text "Listed by ASUS as end-of-life" only, exact model match;
  regional/suffix variants ambiguous -> skip.
- Mirror GL.iNet eol_policy text style; no URLs embedded in the text (existing guard).
- sources must carry linked_from (document_host) per r23 fix.
Changing the adapter means claim/router-eol@3 PENDING in data/decisions/policies.yaml (retire @2 per precedent); coordinator approves.
Fetch: crawl agent, 1 req/s, source-policy + robots as always, no Bright Data. Hosts already in policy 2026-12-18.1.
Tests: extend tests/test_a2_router_r22.py (or new test_a2_router_r24.py); run only the router tests + test_source_policy.
Do NOT run full import/release (coordinator does under lock). Do not commit.
HARD STOP 02:50. Report (<=25 lines) team/reports/2026-12-19-A2-router2-r24.md: counts per maker, files, tests, open questions.
If time runs short: ship ASUS or TP-Link alone, cleanly; describe the rest.
