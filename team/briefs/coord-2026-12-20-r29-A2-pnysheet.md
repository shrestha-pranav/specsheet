# r29 A2-pnysheet (coordinator brief, 2026-12-20 08:25, surplus run10)
Context: r28 adopted PNY (crawler/adapters/pny_ssd.py, pny_ssd@1 RELEASED, 28 SKUs = one displayed capacity per series page).
Other capacities sit behind ASP.NET __doPostBack (viewstate POST: do NOT send). Pages link "Product Sell Sheet" PDFs that may
list every capacity SKU (part number) + TBW + warranty per capacity. Some PDF paths are robots-Disallowed on www.pny.com.
Goal: add the missing per-capacity SKUs (records + id.part_numbers, capacity, perf, TBW, warranty, dram/HMB only if printed)
from PNY's official sell-sheet / datasheet PDFs, cleanly, as a pny_ssd v2 (bump the adapter version; claim/mfr-ssd-pny@2 PENDING)
or a sibling adapter if that's cleaner. Do NOT change released @1 semantics silently.
Read first: crawler/adapters/pny_ssd.py + tests/test_pny_ssd.py, team/reports/2026-12-20-A2-ssd3-r28.md,
team/reports/codex-review-r28.md, an existing PDF adapter path (grep kingston_ssd for datasheet PDF handling),
data/source-policy.yaml header. Owner override 2026-12-01: terms alone don't block; robots Disallow / AI opt-outs / 403 / WAF DO block.
Steps:
1. Re-read www.pny.com robots with crawler UA; list which sell-sheet PDF paths are allowed. Disallowed = skip, note count.
2. Find the PDF links from the stored raw r28 page snapshots (raw/pny-us-ssd/) first; fetch only allowed PDFs, 1 req/s,
   cap ~60 fetches, store via the normal crawler/BlobStore path (r25 lesson: /tmp fetches = 0 observations at import).
3. Map only per-capacity rows that exactly name a SKU/part number; series-level values apply to a SKU only when the sheet
   states they apply to all capacities. TBW/warranty per capacity as printed. No inference from silence. Keep r28/Codex rules
   (no bare 'USB 3.2' gen, one form factor per record, conditional warranty prose unmapped).
4. Dedupe against the 28 r28 SKUs (same part number = same record, no duplicates, no conflicting values unless the source differs).
5. Policy: source-policy bump 2026-12-20.2 only if a new host/path pattern is needed; claim decision PENDING in data/decisions/policies.yaml.
6. Tests: pure parse on fixtures (pdftotext text fixtures OK). Run your tests + tests/test_source_policy.py + tests/test_replay.
If the sheets add nothing (no per-capacity SKUs, or all Disallowed): build nothing, report why.
Do NOT run full import/release; do not commit.
HARD STOP 09:30. Report (<=25 lines) team/reports/2026-12-20-A2-pnysheet-r29.md: robots verdict, PDFs fetched/skipped,
SKUs added, keys filled, files, tests, open questions. Fewer SKUs cleanly > many half-mapped.
