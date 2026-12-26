# r41 scoping note: NETGEAR wifi7 rate_5_mbps from stored documents (2026-12-25, coordinator, no lane run)

Scope check only: no fetch, no code. Lane for a later window. Gap: 19 NETGEAR wifi7 pages have unknown
`wifi.rate_5_mbps` (team/reports/2026-12-25-A2-routerrate-r34.md); the router-wifi7-6ghz gate needs about +25.

## What is already stored (raw/_documents, documents@1, text in raw/_documents/text/<blob>.json)
- `_TS.pdf` tech specs exist for all 19 models, plus RS150-RS700S. **They are a dead end**: only RBE870/RBE870B
  print per-band Mbps (and those models are already known from c_wifiBands). The rest print class (BE5000) and
  streams ("5 GHz (2x2)") only. Never derive a rate from class or streams (r34 ruling).
- User manuals with a per-band "throughput of N Mbps" sentence, one per radio:
  - `GDC/RBE773/RBE771_RBE770_UM.pdf`: 2.4 GHz 688, 5 GHz 4320 (240 MHz), 6 GHz 5760, total 11000.
    Covers 770 series: rbe770, rbe772, rbe773 (3 unknown).
  - `GDC/RBE973S/RBE971_RBE970_UM.pdf`: 2.4 GHz 1147, **two** 5 GHz radios 5765 (160 MHz) + 8647 (240 MHz),
    6 GHz 11530. Covers 970 series: rbe970/970b/971s/971sb/972s/972sb/973s/973sb (8 unknown).
  - RBE371_RBE370_UM and RS100/RS200/RS300/RS500/RS600/RS700 UMs: no per-band rate.
- Ceiling: +11 out of 19 NETGEAR, so NETGEAR alone cannot pass the gate. TP-Link (72 unknown) is still the bigger lever.

## Questions to rule before a lane
1. Series attribution: a series UM ("RBE771/RBE770") stands for every kit SKU of the series (772 = router + 1
   satellite, 773 = router + 2; the same radios). Accept as maker-stated for the kit pages only when the UM names
   the series and the kit's page names the same series. Recommended: yes, with a linked_from or doc-to-model
   provenance row, the same as the router_eol contentstack precedent.
2. Two 5 GHz radios (970 series): does `wifi.rate_5_mbps` mean the fastest 5 GHz radio (8647) or the sum
   (14412)? Check schema.json for the key's definition first. Recommended: the fastest single radio, if the schema
   says "per band" and does not define a sum. Otherwise leave it unknown and ask the owner.
3. A documents-to-claims path exists: scripts/docspec_attach.py (docspec-attach@2, extractor crawler/adapters/_docspec.py;
   SSD and monitor datasheets). Its identity guard attaches a document only to an entity observed on a page that links
   the document, and only when the text names that entity's own mfr_model/mfr_sku. A multi-model document that also
   names a same-brand model not on its linking pages attaches nothing (multi_model_other_page). Series UMs name
   several SKUs (RBE771/RBE770/...), so check the guard against each UM's linking pages before writing a lane. The
   guard may block it, and widening the guard is a design change (Opus plus a Codex review), not a Sonnet lane.
   Not in schema.json: the definition of wifi.rate_5_mbps (grep found nothing; look in the router preset or the
   adapter docstrings).

## Lane sketch (once ruled)
Sonnet, no fetch: a parser over the two stored UM texts, `throughput of N Mbps` per radio sentence, mapping to
the 11 model pages. Bump the netgear_routers (or new) adapter version, grep tests for pins, run the full suite,
then Codex review. Claims follow the r22 claim/router-* approval flow.

## Rulings (2026-12-25 21:32, coordinator, run15; desk check, no fetch, no code)
Facts checked: discovery.json `found_on` for RBE771_RBE770_UM = rbe770/rbe772/rbe773 pages; for RBE971_RBE970_UM = all 8
970-series pages (rbe970, rbe970b, rbe971s, rbe971sb, rbe972s, rbe972sb, rbe973s, rbe973sb). Stored text names only
RBE770+RBE771 / RBE970+RBE971 (no kit SKU). Router documents go through scripts/docspec_r3.py (extractor _docspec_router),
whose guard is the same as docspec_attach: exact own mfr_model/mfr_sku in text, or base SKU before the first '-'.

1. **Series attribution: yes, as a bounded guard widening, not a Sonnet lane.** Under the current guard only rbe770 and
   rbe970 attach (kits 772/773, 970B, 971S..973SB fail model_not_named; 'RBE973S' has no '-' so the base-SKU rule misses).
   Widening rule to build: a document may attach to a kit entity when (a) the document is linked from that entity's own
   page (found_on), (b) every same-brand identifier the text names is the series stem the kit's mfr_model shares
   (RBE77x <-> RBE770/RBE771; RBE97x[S][B] <-> RBE970/RBE971; stem = letters + first two digits, compared within brand),
   (c) no catalogued same-brand entity outside the linking pages is named (multi_model_other_page unchanged). Record
   condition `identity: series_document` + locator.linked_from on each claim so it can be revoked. Opus build + Codex review;
   a new transform version (docspec-r3 bump), pins grepped.
2. **Two 5 GHz radios: follow the existing per_band convention** (crawler/adapters/_router.py per_band): the first-listed
   (or '-1'-labelled) 5 GHz radio is `wifi.rate_5_mbps`, the second is `wifi.rate_5_2_mbps`. Never sum, never pick the max.
   The lane reads the UM's radio order from the text; if the order or labels are ambiguous, rate_5 stays unknown for the 970 series.
3. Only per-radio "throughput of N Mbps" sentences in the router's own section are read; satellite sections are a different
   unit (same rule as the TS bullets). 2.4 / 6 GHz rates from the same sentences may fill rate_24 / rate_6 where unknown.

Next: Opus lane r42 (needs ~60 min + Codex + release: start early in a window, not after 21:00).
