# Lane A2-router r22 (rules: coord-2026-12-01-collect.md + common.md)
A5 gaps #8: routers sup.security_updates_until / sup.eol_policy / sup.hardware_versions (all 0%; 855 records:
TP-Link 627, ASUS 81, NETGEAR 60, UBNT 53, GL.iNet 34). Sources: maker official EOL / product-support-policy docs
(TP-Link support policy + EOL list, NETGEAR EOL list on kb.netgear.com, ASUS EOL notice, Ubiquiti/GL.iNet if any).
Check source-policy first; new hosts need robots + terms read and a pending policy entry BEFORE any fetch
(default-deny; blocked/AI-opt-out => human_only, stop). No Bright Data. Browser only if listed + needed. <=1 req/s, crawl.Net into raw/.
Values only where the maker states them for that model (an EOL list naming the model, or a dated policy applying
to it by stated rule). Silence stays unknown. Don't derive dates from a generic "N years" policy unless the doc
states the start date for that model; record the policy URL as eol_policy where the policy explicitly covers the model.
PHASE GATE: scripts/release.sh is running now and snapshots the tree. Until the coordinator sends "go", do research
only: read code/schemas, robots/terms, fetch docs into /tmp/s-lmrhxa-router/ (outside repo). Do NOT edit files under
scripts crawler schemas research data or run imports. After "go": adapter + claim policy (pending, do not approve) +
tests, import under the project lock (never wrap scripts/release.sh).
Hard stop 16:05 PST: write report even if incomplete, kill fetches. Report team/reports/2026-12-18-A2-router-r22.md
(<=60 lines, decisions + open questions first). No commits. Reply <=8 lines.
