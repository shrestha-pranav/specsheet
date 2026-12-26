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
