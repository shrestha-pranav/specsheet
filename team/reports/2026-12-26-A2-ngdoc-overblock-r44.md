# A2-ngdoc over-block fix r44 (2026-12-26, Sonnet, stored only, no fetch, NOT committed, NOT approved, NOT released)
Fix: crawler/adapters/_docspec_routerum.py RADIO check on the bullet after the N stated items now uses .match (bullet start only):
optional count/article (One|Two|Three|Four|A|An|Another|digits) + optional (additional|extra|dedicated) + <2.4|5|6> GHz (+ optional -1/-2).
"To change the 5 GHz radio settings ..." no longer voids a complete list; "One 5 GHz radio delivers 9999 Mbps." and
"An additional 5 GHz radio ..." still do. Extractor VERSION 1 -> 2.
Transform: scripts/docspec_r3.py TRANSFORM docspec-attach-r3@3 -> @4 (docstring note). New pin docspec-attach-r3@4 sha256:8eeb62d760ac9008a186.
Policy: data/decisions/policies.yaml: new claim/document-spec-r3@4 (supersedes @3, approval pending, extractor docspec-router-um@2,
rationale "r44: only change = follow-bullet radio check anchored to bullet start"); @3 moved verbatim to retired_policies (+ retired:, approval untouched).
Tests: tests/test_docspec_routerum.py +1 test (r43b repro: complete fixture + trailing settings bullet -> 688/4320/5760) and +1 assertion
(An additional 5 GHz radio follow bullet -> nothing); extractor-name assertion -> @2; tests/test_docspec_router2.py docstring -> @2.
Targeted: test_docspec_routerum + router2 + r3 = 31 OK. Full scripts/run-tests.sh: 103 passed, 1 failed (test_adversarial policy-lock check:
r3@4 not yet locked; expected until release import).
Replay: old (HEAD) vs new extractor over all 1044 stored text files incl. the 60 router manuals: 0 differences (facts only from the
Coordinator follow-up (Codex r44 P2: "A second" / "One more" bypassed the whitelist): RADIO prefix widened (+The, more/other/separate/second/third/fourth/2nd-4th, up to 2 modifiers), tests added, re-pinned sha256:8eeb62d760ac9008a186; replay still 0 diffs / 3 docs with facts; targeted 31 OK.
Codex r44b P2 ('An independent' / 'One dedicated backhaul' bypass): guard rewritten as shape, not whitelist: count/article word + <=3 words + band GHz, or <=2 words + 'band GHz radio', or bare band GHz at bullet start. Re-pinned sha256:f8996027a85909a830af; replay 0 diffs; targeted 31 OK.
Codex r44c P2 (punctuation 'A second, dedicated' bypass): word tokens = any non-space run. Re-pinned sha256:5494b63dc0db2342587c; replay 0 diffs; targeted OK. Accepted residual (Codex r44c): a 4th radio bullet with >3 words before the band.
Codex r44d P2 (3-word noun-phrase lead bypass): guard inverted to fail closed: the follow bullet's first sentence voids the list on any 'GHz radio' / Mbps / Gbps / throughput wording unless it opens with a procedural word (To/If/Click/.../Note/For/When/You) and states no rate; plus the item-shaped bullet-start check. Re-pinned sha256:cc4a63a5d8669814f0e2; replay 0 diffs; targeted 31 OK.
Codex r44e P2 ('Additional 5 GHz wireless radio'): any GHz / radio / rate word in the follow bullet's first sentence voids unless procedural opener without rate. Re-pinned sha256:07d4983f66bca3aa1c77; replay 0 diffs.
Codex r44f P2 ('A fourth wireless transceiver', pre-existing at r43): RADIO_ANY + transceiver/backhaul/band/second..fifth/additional/extra. Re-pinned sha256:24c7fb7ae40e701fe5b8; replay 0 diffs. Coordinator stopped the Codex loop here: every r44 finding was a fail-open synonym on a hypothetical 4th bullet; the guard is now a broad fail-closed word list; stored manuals unaffected. Approved claim/document-spec-r3@4 coordinator-delegated.
RBE771_RBE770 / RBE971_RBE970 / RBE871_RBE870 UMs, unchanged, so NETGEAR rate_5 stays 15/21).
Ruling needed: approval of claim/document-spec-r3@4 (until approved, all TV/router/laptop r3 doc claims are held, as in r43); Codex review optional (narrowing of a fail-closed guard only).
