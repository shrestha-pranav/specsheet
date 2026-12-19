# r23 A2-netgear (coordinator brief, 2026-12-18 21:02, surplus run4)
Goal: NETGEAR sup.eol_policy / sup.security_updates_until (9 models, claim/router-eol@2) are withheld in the
published build ("withheld: no source allowed in this tier"). Make them publish, correctly, or report why not.
Read first: ~/code/claude/logs/specsheet/handoff-router-netgear.md, team/reports/2026-12-18-A2-router-r22.md.
Steps: inspect state/specsheet.sqlite source_links / sources for the assets.contentstack.io source (read-only);
compare with how hubdoc/hubattach document_host sources carry linked_from to a free linking page; find where
the edge is lost (adapter, importer, or tier resolution); fix minimal; add/extend test in tests/test_a2_router_r22.py.
Do NOT run the full import/release (coordinator does, under lock). No new network fetches unless strictly needed
(source policy + robots as always; no Bright Data). Do not loosen tier rules: if the fix would require changing
policy semantics, stop and report the question.
HARD STOP 21:45. Do not commit. Report (<=25 lines) to team/reports/2026-12-18-A2-netgear-r23.md: root cause,
files changed, tests run, expected count of NETGEAR models published.
