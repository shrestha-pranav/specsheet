# API size check (2026-12-30, surplus run40, coordinator; measurement only, no code change)

Live API after r49: 143.3 MiB logical (warn 150 / fail 250, data/release-budget.json).
Growth: 131.1 MiB (12-26) -> 136.8 -> 139.4 -> 141.0 -> 143.3 (12-30). Each ENERGY STAR-only
category adds ~1.5-2.5 MiB, so ~3 more categories cross the warn line.

## Where the bytes are (docs/api/v1, apparent bytes)
| dir | MB | note |
|---|---|---|
| preview/ | 27.8 | laptops 9.2, refrigerators 4.4, monitors 3.2, tvs 2.1, water-heaters 1.8 |
| laptops | 27.0 | products/ 22.0 (4,645 files), index 5.0 |
| smart-home | 17.7 | products/ 12.0, index 5.6 |
| refrigerators | 16.7 | products/ 13.3 |
| monitors | 14.8 | products/ 12.0 |
| others | <7 each | ES categories 1.3-2.6 each |

Inside detail records (laptops): specs 14.5 MB, identifiers 2.8, sources 1.0.
Inside spec entries (laptops+refrigerators+smart-home+monitors, 330k specs, 29.0 MB):
claims 36.4 %, value 24.1 %, sources 19.3 %, kind 5.1 %, conditional 4.0 %, unit 3.7 %.

## Levers (largest first; each needs a brief + Codex review, not done here)
1. Claim ids (`"c_" + 16 hex` per spec): ~14 MiB live. ARCHITECTURE kept them for correction
   references. Options: shorter ids in detail files with the full id resolvable via a
   per-category sidecar (keeps corrections working), or drop from detail and serve a
   claim map only in `preview/`/export. Estimated saving 6-10 MiB.
2. preview/ (27.8 MB, 19 % of total): laptops preview index alone 3.7 MB. Option: drop
   preview index columns duplicated from trusted rows, or publish preview only for
   categories with open review work.
3. Per-spec `sources` lists (19 % of spec bytes): default to the record's single source
   when there is only one (detail/2 default).
Raising api_warn_mib is the cheap path but needs a dated `_raised_` rationale; prefer lever 1.
