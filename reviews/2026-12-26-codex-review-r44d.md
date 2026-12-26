- **P2 — Three-word radio prefixes still bypass the guard.** [crawler/adapters/_docspec_routerum.py:34](/home/pranavsh/projects/specsheet/crawler/adapters/_docspec_routerum.py:34). Insert `• Dedicated wireless backhaul 5 GHz radio provides a throughput of 2400 Mbps.` between `SYN[:9]` and `SYN[9:]`. HEAD emits 688/4320/5760; pre-r44 emits nothing. This is plausible router-manual wording for an additional radio. The non-article branch permits only two prefix tokens, leaving this short radio-item bypass.

Policy mechanics pass: @3 is preserved verbatim plus retirement metadata; pending @4 changes only intended fields; other policies are unchanged. `fingerprint()` matches `sha256:5494b63dc0db2342587c`.

Tests explicitly cover r43b and original P2-2. Requested pytest unavailable (`No module named pytest`); 16 extractor/cell/parser unittest tests passed.

The longer “To complement the others…” residual is an acceptable tradeoff for removing the procedural-prose over-block. The short noun-phrase bypass above warrants P2 separately. Read-only; no network.