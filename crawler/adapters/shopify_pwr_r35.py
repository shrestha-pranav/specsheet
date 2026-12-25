#!/usr/bin/env python3
"""Round-35 (A2-pwr2 2026-12-25) BLUETTI station adapter v10. New module so the audited shopify_powerstations / _powerstation fingerprints do not move
(approved claim/mfr-power-stations-structured@10 keeps holding for the other stations; r13 pins shopify_powerstations).

Same fetch / discover / identity / row reader / parse_station() as shopify_powerstations.BluettiStations; after it, widen() adds POSITIVE evidence the shared
row mapper does not read, from the rows of the same stored page (no new fetch):
  out.ac_outlets  label 'OUTPUT / AC Outlet x N' with a W value (AC50P, AC50B, HandsFree 1/2): N is part of the maker's label;
                  'OUTPUT / AC Outlets' whose value is a bare integer (Premium 100 V2: '2'; its 'DC Outlets' row is a different row);
                  'Output Specs / AC' = '100-120VAC*N' (EP500, EP500Pro; N counts ports exactly as 'USB-C => 2*100W').
                  A singular 'AC Outlet' with no count (PS72), 'Yes', '0', or a missing count writes nothing. Never overrides a count the shared mapper wrote.
  exp.expandable  true only from a 'Scalability' row naming counted extra batteries ('AC240 + 4* B210 ; ...'); 'No' / 'No. Enter for ...' / silence write nothing here.
in.ac_w: no stored BLUETTI page prints an AC charging wattage the shared mapper misses (every parsed page with an AC input row is already known).
"""
import gzip, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import _powerbank as P
import _run
import shopify_powerstations as SP

VERSION = 10
CATEGORIES = {"power-stations"}


class BluettiStations(SP.BluettiStations):
    version, categories = VERSION, CATEGORIES
    OUTLET_LABEL = re.compile(r"(?i)^(?:[^/]*/ )?AC Outlets? [x×] ?(\d{1,2})$")      # 'OUTPUT / AC Outlet x 2'
    OUTLET_COUNT = re.compile(r"(?i)^(?:[^/]*/ )?AC Outlets$")                         # 'OUTPUT / AC Outlets' => '2' (bare integer only)
    OUTLET_STAR = re.compile(r"(?i)^(?:[^/]*/ )?AC$")                                  # 'Output Specs / AC' => '100-120VAC*5'
    STAR_VAL = re.compile(r"(?i)\d{2,3}\s*-\s*\d{2,3}\s*VAC\s*\*\s*([1-9]\d?)")
    EXPAND_LABEL = re.compile(r"(?i)(?:^|/ )Scalability$")

    def parse(self, snap, blobs, profile):
        d = json.loads(gzip.decompress(blobs.read(snap.snapshot, ".json.gz")))
        page, prod = d["page"], d.get("product") or {}
        pr = SP.parse_station(self, snap, page, prod)
        if any(a.get("key") == "*" for a in pr.absences):           # no identity / package / multi-model block: nothing is attributable
            return pr
        title = P.clean(prod.get("title")) or snap.ref.hints.get("title") or snap.ref.key
        blocks, _ = self.blocks(page, prod, title)
        model = self.identity(prod, page, blocks)[0]
        if model:
            for _, rows in blocks:
                self.widen(pr, snap, model, rows)
        return pr

    def widen(self, pr, snap, model, rows):
        def emit(key, value, raw, lab, quote):
            if not any(c["key"] == key for c in pr.claims):
                P.emit(pr, self.adapter, snap, key, value, raw, lab, model, None, quote)
        for lab, v in rows.items():
            v = (v or "").strip()
            m, n = self.OUTLET_LABEL.match(lab), self.OUTLET_STAR.match(lab) and self.STAR_VAL.fullmatch(v)
            if m and re.search(r"\d\s*W\b", v) and int(m[1]) > 0:
                emit("out.ac_outlets", int(m[1]), v, lab, "labelled 'AC Outlet x N' row (the count is part of the maker's label)")
            elif self.OUTLET_COUNT.match(lab) and re.fullmatch(r"[1-9]\d?", v):
                emit("out.ac_outlets", int(v), v, lab, "labelled 'AC Outlets' row whose value is the count")
            elif n:
                emit("out.ac_outlets", int(n[1]), v, lab, "labelled AC output row 'VAC*N' (N = ports, as 'USB-C => 2*100W')")
            elif self.EXPAND_LABEL.search(lab) and not re.match(r"(?i)\s*no\b", v) and re.search(r"\b[1-9]\s*\*\s*B\d{3}[A-Z]?\b", v):
                emit("exp.expandable", True, v, lab, "Scalability row names counted extra batteries ('N* B2xx')")


CLASSES = (BluettiStations,)

if __name__ == "__main__":
    which = {c.source_id: c for c in CLASSES}
    if len(sys.argv) < 2 or sys.argv[1] not in which:
        raise SystemExit("usage: shopify_pwr_r35.py <" + "|".join(which) + "> discover|fetch|parse|run")
    _run.main(which[sys.argv.pop(1)]())
