# Lane A3-fix review-12 (code; rules common.md + coord-2026-12-01-collect.md lock etiquette)
Source: reviews/2026-12-05-astra-review-12.md (read it fully; exit criteria there are binding).
STEP 0 (first, report it): live impact — count published values on gh-pages (docs/api/v1 as released) that each P1 bug
produced: Baseus single-read PPS / multi-model-title SKU fallback / truncated mAh; Proscenic cross-column; VTOMAN
JUMP600->600X; shopify_pwr_r13 part numbers; gan_marketing negation. If any wrong value is live, say so in the first
line of your reply.
Fix: P1-2 Baseus (agreeing PPS evidence, absent vs ambiguous title identity, whole-token numbers + occurrence count),
P1-3 identity (one consistent model across label/URL/printed identity/SKU stem, else abstain), gan negation, app.js
dual-bound short-circuit (keep presets.py parity), P1-1 browser (context-wide interception before pages, block service
workers, deny WebSockets, popups covered; local-server tests prove zero forbidden-host hits).
Re-issue affected policy versions as pending (retire old verbatim). Full strict import+build+run-tests under lock.
Report team/reports/2026-12-05-A3-review12.md (impact table before/after). Reply <= 8 lines.
