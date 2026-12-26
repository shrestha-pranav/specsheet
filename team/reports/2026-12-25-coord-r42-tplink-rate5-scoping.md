# r42 scoping: "TP-Link 72 unknown rate_5" (2026-12-25 21:33, coordinator, desk check on docs/api/v1 build, no fetch, no code)

Result: **not a gate gap.** In the built routers API (release fb3590466), TP-Link Wi-Fi 7 records split:
- wifi7 + has_6ghz True: 30, all with wifi.rate_5_mbps (0 unknown). These are the only TP-Link rows the
  router-wifi7-6ghz preset counts (filter has_6ghz = yes).
- wifi7 + has_6ghz False: 19, all with rate_5.
- wifi7 + has_6ghz unknown + rate_5 unknown: **72**. These are the "72". Every one is a `kind: revision` record
  (hardware version, e.g. tp-link-deco-be85-v2, tp-link-archer-be230-v2-60) with a `variant_of` relation to its model
  record; specs are the revision page's 6-8 rows (sup.hardware_version, generation, class, band_count, wan). The model
  record holds the per-band rates. Sources: 38 home-networking, 25 deco-mesh-wifi, 9 + static manual.
- wifi7 + has_6ghz unknown + rate_5 known: 3.

So the TP-Link lever for the gate is zero. The 72 only matter if revision records should inherit the model's wifi.*
values, which is the deferred sup.hardware_versions / revision-inheritance design question (owner/coordinator, not a
lane). Do not count them toward the gate, and do not copy model rates onto revisions without that ruling (a v2 can
change radios).

Gate population now: NETGEAR 14 unknown of 21 is the only remaining wifi7+6 GHz gap among the five brands
(ASUS 10, GL.iNet 3, TP-Link 30, Ubiquiti 15 all known). The r41/r42 NETGEAR UM lane can fill up to 11 of those
(r41 rulings), which is the whole lever.
