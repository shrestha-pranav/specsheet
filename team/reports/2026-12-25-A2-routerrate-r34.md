# A2-routerrate r34 (2026-12-25): no change built, evidence absent

Decision: NO adapter/policy edit. Stored pages print no maker-stated per-band 5 GHz rate for the unknown wifi7 rows; deriving from class totals is forbidden.

Local parse of latest stored snapshots (current adapters, no network), wifi7 rows with wifi.rate_5_mbps:
- TP-Link (tplink_routers@3): 52/53 known, 1 unknown (archer-be550-pro: 'WiFi Speeds' row = 'BE9700' only, no per-band split). The brief's 72/124 does not reproduce from stored pages (adapter already maps '5 GHz: N Mbps' rows); likely counts another population (older import or revisions/all gens). Open q for coordinator.
- NETGEAR (netgear_routers@?): 9/28 known (rbe870/870b via c_wifiBands, rs150/200/280s/300/500/600/700s), 19 unknown: rbe370/372/373/374, rbe770/772/773, rbe872/873/873b, rbe970/970b/971s/971sb/972s/972sb/973s/973sb, rs100.
  Pages carry only: 'WiFi speed Up to N Gbps' (total), 'Bands 2.4 + 5 + 6 GHz', class in meta (BE11000), ports in Mbps, stream totals ('6 streams', '16 streams'), 'Backhaul/Fronthaul: 5 GHz & 6 GHz' (RBE87x, no figures). rs100 c_wifiBands '2.4 GHz (2x2) - 5 GHz (2x2)' has streams but no rate (3.6 Gbps total).
  Orbi 970/972/973 are quad-band with 5GHz-1/5GHz-2 listed, still no rates.
Ruling basis: notes.md Coordinator ruling 2 (Orbi class numbers not used; no maker table maps class to per-band rate).
Files changed: none (scratch scripts only in /tmp/rr). Tests (source_policy, import_discovery_guard, preset_fill_routers, a2_router_r22/r24): see lead reply.
Open questions: (1) where does TP-Link 72/124 come from (data/ claims older than adapter v3? re-import would show). (2) Gate +25 cannot come from stored NETGEAR/TP-Link pages; needs a new source (e.g. NETGEAR support datasheets/PDFs, FCC filings) or owner ruling allowing class-derived rates (not recommended).
