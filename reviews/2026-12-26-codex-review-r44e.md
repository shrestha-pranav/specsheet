- **P2 — Extra-radio bullet bypass** at [_docspec_routerum.py:35](/home/pranavsh/projects/specsheet/crawler/adapters/_docspec_routerum.py:35). Repro: `UM.rates(doc(*SYN[:9], "• Additional 5 GHz wireless radio dedicated to backhaul.", *SYN[9:]))`. HEAD emits 688/4320/5760; HEAD~4 emits nothing. This plausible extra-radio item escapes because `RADIO_ANY` requires adjacent `GHz radio`, while `RADIO` excludes `Additional`. The incomplete enumeration should be rejected.

Stored-text comparison: all 1,044 files identical; three produce facts; no regression.
Policy pin matches `fingerprint()`: `sha256:cc4a63a5d8669814f0e2`.
Requested unittest command ran: 31 tests, 22 errors from unavailable writable temporary directories. Eight separately run extractor/cell tests passed.
Read-only; no network.