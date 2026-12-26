- **P2 — Extra-radio synonym bypass** at [_docspec_routerum.py:68](/home/pranavsh/projects/specsheet/crawler/adapters/_docspec_routerum.py:68). Repro: `UM.rates(doc(*SYN[:9], "• A fourth wireless transceiver dedicated to backhaul.", *SYN[9:]))`. HEAD emits 688/4320/5760 despite the explicit fourth transceiver. Neither guard recognizes this plausible extra-radio item. It opens with no procedural word and has only one sentence, so neither accepted residual applies. Also reproducible at HEAD~5.

Stored replay: all 1,044 files compared using `git show` versions at HEAD~5 and HEAD; zero differences, three documents produce facts.

Policy pin matches `fingerprint()`: `sha256:07d4983f66bca3aa1c77`.

Requested unittest command: 31 tests, 22 temporary-directory errors; no writable TMPDIR available. Eight extractor/cell tests separately passed. Read-only; no network.