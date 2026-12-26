- **P2 — Punctuation bypasses the radio-prefix guard.** [crawler/adapters/_docspec_routerum.py:34](/home/pranavsh/projects/specsheet/crawler/adapters/_docspec_routerum.py:34). Insert `• A second, dedicated 5 GHz radio provides a throughput of 2400 Mbps.` between `SYN[:9]` and `SYN[9:]`. HEAD emits 688/4320/5760; pre-r44 emits nothing. The comma defeats both prefix branches. This is plausible router-manual wording for an extra backhaul radio.

Policy checks passed: @3 retired verbatim plus retirement metadata; pending @4 changes only intended fields; other active policies unchanged. Pin matches `fingerprint()`: `sha256:f8996027a85909a830af`.

Tests cover r43b and original P2-2. Eight extractor/cell tests passed; requested pytest run unavailable (`No module named pytest`). Read-only; no network.

The longer “To complement the others…” residual under-block is an acceptable tradeoff for this narrowly scoped parser’s prose over-block fix. The short, punctuated radio-item bypass above warrants P2 independently.