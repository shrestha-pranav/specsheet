# r44 A2-ngdoc-overblock (Sonnet, 2026-12-26, hard stop 07:45 PST)

Goal: fix the accepted Codex r43b P2 over-block in crawler/adapters/_docspec_routerum.py (docspec-router-um@1).
Read first: reviews/2026-12-26-codex-review-r43b.md, reviews/2026-12-26-codex-review-r43.md (P2-2),
team/reports/2026-12-26-A2-ngdoc-r43.md, tests/test_docspec_routerum.py, data/decisions/policies.yaml
(claim/document-spec-r3@3, header comment lines 1-10 on supersede/retire).

## Bug
`RADIO.search(segs[n])` (line ~62) uses an unanchored `\bGHz(?:-[12])? radios?\b` alternative, so a following
bullet like `• To change the 5 GHz radio settings, open Wireless Settings.` voids a complete, valid enumeration.

## Fix (ruling)
- The "another radio-shaped item" check must look at the START of the following bullet only: a radio item
  begins with an optional count/article word (One|Two|Three|Four|A|An|Another|\d) + optional
  (additional|extra|dedicated) + `<2.4|5|6> GHz` (optional `-1/-2` label). Prose that merely mentions
  "5 GHz radio" later in the bullet does not void the list. Keep the Codex r43 P2-2 case blocking
  (`• One 5 GHz radio delivers 9999 Mbps.`).
- Add tests: the r43b repro (complete fixture + trailing settings bullet -> all three rates), plus a
  `• An additional 5 GHz radio ...` follow bullet -> nothing.
- Results on the stored manuals must be unchanged (NETGEAR rate_5 15/21; replay the 60 stored router manuals
  as r43 did and confirm same fact set).

## Policy mechanics (follow repo convention, r43 precedent)
Code change moves the docspec-attach-r3 fingerprint. Bump the extractor to docspec-router-um@2 (VERSION=2,
docstring note r44) and, if the attach transform version must move per convention, docspec-attach-r3@4.
New claim/document-spec-r3@4 (supersedes @3, approval PENDING, audit.parsers = new pin, rationale says
"r44: only change = follow-bullet radio check anchored to bullet start"); move @3 verbatim to
retired_policies with a `retired:` note. Run scripts/decisions.py lint/check (whatever r43 used) and the
targeted tests; then full suite (expect only the pending-approval lock check to fail, as in r43).
Do NOT approve, do NOT run release.sh, do NOT fetch anything, do NOT commit.

## Report
team/reports/2026-12-26-A2-ngdoc-overblock-r44.md, <= 30 lines: diff summary, new pin, test counts,
replay result, anything that needs a ruling. Stop at 07:45 regardless; write the report with what's done.
