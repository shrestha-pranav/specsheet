# r34 A2-routerrate (coordinator brief, 2026-12-25 01:17, surplus s-pjuhxu run7 — small, no fetch)
Context: team/reports/2026-12-25-A5-gaps2-r33.md lane #2. routers wifi.rate_5_mbps is unknown on wifi7 rows: TP-Link 72/124,
NETGEAR 19/28 (gate router-wifi7-6ghz needs ~+25). Stored pages: raw/ dirs of the existing TP-Link and NETGEAR router adapters
(find them under the adapters dir; see data/decisions/policies.yaml for their claim entries). Keys/enums: research/routers/spec-profile.yaml.
Goal: widen the existing TP-Link and/or NETGEAR router adapter parse so per-band rate rows (e.g. '5 GHz: 5760 Mbps', 'BE19000 ...
2.4GHz/5GHz/6GHz' breakdowns) map to wifi.rate_5_mbps, from STORED pages only. NO network fetches.
Rules: positive evidence only; silence stays unknown. Only a maker-stated per-band 5 GHz figure counts; never derive it from the
class name total (BE9300 etc.) unless the page itself prints the per-band split. If the page states two 5 GHz radios, follow the
profile definition (if it does not say, take no value and list it as an open question). Match how existing adapters already map rate rows.
Deliver: adapter version bump(s), claim policy as a NEW pending version in data/decisions/policies.yaml (retire old per precedent),
pure-parse tests on real stored-page fixtures. Run your tests + tests/test_source_policy.py + tests/test_import_discovery_guard.py +
existing tp-link/netgear adapter tests. Report before/after unknown counts per maker from a local parse (no full import/build/release).
Pick whichever maker is cheaper first; one maker done well beats two half-done.
Do not commit. HARD STOP 01:45 (check `date`). If not finishable by then, revert your edits and report what you found.
Report (<=20 lines): team/reports/2026-12-25-A2-routerrate-r34.md: keys/counts, wording ruled, files, tests, open questions.
