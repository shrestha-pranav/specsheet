#!/usr/bin/env python3
"""Round-37 (A2-pwr3 2026-12-25) BLUETTI station adapter v11. New module (subclass of shopify_pwr_r35.BluettiStations v10) so the audited
shopify_powerstations / _powerstation fingerprints do not move.

in.ac_w ruling: the shared mapper reads any 'INPUT / AC ...' row whose label starts with 'AC', so Premium 100 V2's combined 'INPUT / AC + DC Charging'
(1,200W Max.) became in.ac_w, while the plain 'INPUT / AC Input (Charging + Bypass)' (1,800W Max.) was dropped by the mapper's 'bypass' exclusion.
fix_ac_w() after the r35 parse: (1) drop in.ac_w claims whose row label is a COMBINED charging row (AC + DC, AC + solar/PV, dual adapters): that figure is
not the AC input rating; (2) only if no in.ac_w claim is left, write it from a plain 'AC Input' row (optionally '(Adapter)') that
prints exactly one W figure. A page with only a combined row stays unknown. Coordinator r37 ruling: 'AC Input (Charging + Bypass)' is NOT plain: its
figure includes passthrough (r35 rule: bypass is not charging input), so Premium 100 V2 (1,800W Charging + Bypass, 1,200W AC + DC) has no
AC-only charging figure and in.ac_w stays unknown. AC-only modes ('AC Power Input (Turbo Mode)') are not combined and are kept.
"""
import gzip, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import _powerbank as P
import _powerstation as PS
import _run
import shopify_pwr_r35 as R35

VERSION = 11
CATEGORIES = {"power-stations"}


class BluettiStations(R35.BluettiStations):
    version, categories = VERSION, CATEGORIES
    COMBINED = re.compile(r"(?i)\bac\b[\w ]*?(?:\+|\band\b|&)\s*(?:dc|solar|pv)\b|\b(?:solar|pv|dc)\b[\w ]*?\+\s*ac\b|\bdual\s+(?:ac\b|(?:ac\s+)?adapters?\b)")
    PLAIN = re.compile(r"(?i)(?:^|/ )AC Input(?: \(Adapter\))?$")

    def parse(self, snap, blobs, profile):
        pr = super().parse(snap, blobs, profile)
        if any(a.get("key") == "*" for a in pr.absences) or not pr.claims:
            return pr
        d = json.loads(gzip.decompress(blobs.read(snap.snapshot, ".json.gz")))
        page, prod = d["page"], d.get("product") or {}
        blocks, _ = self.blocks(page, prod, P.clean(prod.get("title")) or snap.ref.hints.get("title") or snap.ref.key)
        self.fix_ac_w(pr, snap, pr.claims[0]["locator"]["model_code"], [rows for _, rows in blocks])
        return pr

    def fix_ac_w(self, pr, snap, model, row_sets):
        pr.claims = [c for c in pr.claims if not (c["key"] == "in.ac_w" and self.COMBINED.search((c.get("locator") or {}).get("label") or ""))]
        if any(c["key"] == "in.ac_w" for c in pr.claims):
            return
        for rows in row_sets:
            for lab, v in rows.items():
                w = set(PS.watts(v or ""))
                if self.PLAIN.search(lab) and len(w) == 1:
                    P.emit(pr, self.adapter, snap, "in.ac_w", w.pop(), v, lab, model, None, "labelled plain AC Input row (not a combined AC + DC / solar row)")


CLASSES = (BluettiStations,)

if __name__ == "__main__":
    which = {c.source_id: c for c in CLASSES}
    if len(sys.argv) < 2 or sys.argv[1] not in which:
        raise SystemExit("usage: shopify_pwr_r37.py <" + "|".join(which) + "> discover|fetch|parse|run")
    _run.main(which[sys.argv.pop(1)]())
