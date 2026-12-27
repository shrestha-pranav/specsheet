# r45 A2-refreshq (Sonnet, research only, hard stop 03:50 PST 2026-12-27)
Read team/briefs/common.md + team/ROLES.md. Work in ~/projects/specsheet. NO code/policy edits, NO commits
except your report. Stored pages under raw/ first; at most ~10 polite official fetches (source policy +
robots as always; no Bright Data). 

Owner questions 2026-12-26 (context: team/reports/2026-12-25-A2-monref-r40.md lines 3-8, and
team/reports/2026-11-26-a2-r10-refresh.md):
Q3 Lenovo: ~40-100 monitors print a bare refresh range (e.g. "48-144Hz"). WHY does the range exist?
  Sample >=10 stored Lenovo pages (and PSREF for the same models if stored/allowed). Decide per pattern:
  VRR/adaptive-sync window vs list of supported modes vs overclock. Can native be told apart from OC /
  unrecommended on the page (e.g. separate "OC" line, footnote, PSREF field)?
Q4 Samsung: ~141 models print "Max NHz" (or per-input/per-resolution). Does "Max" mean overclocked, or
  just the top native mode? Sample >=10 stored pages; check footnotes, other fields on same page,
  Samsung's own definition if published.
Rule to apply (owner): native and OC kept separate; only an unambiguous native figure (plain figure,
  no OC/max/up-to wording, or page explicitly distinguishes native) may fill res.refresh_native;
  otherwise blank; never take top of range blindly.
Deliver: team/reports/2026-12-27-A2-refreshq-r45.md (<=40 lines): per maker the patterns found with
  counts + 2-3 verbatim quotes w/ URL, your answer to the owner question, and which patterns (if any)
  could be filled as native under the rule with expected row gain. Commit only that report
  (message "r45: A2-refreshq report"). Final reply = 6 lines max.
