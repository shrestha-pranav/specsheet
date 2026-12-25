#!/usr/bin/env python3
"""Round-38 (A2-pwr4 2026-12-25) BLUETTI station adapter v12. New module (subclass of shopify_pwr_r37.BluettiStations v11) so the audited
r35 / r37 / shopify_powerstations / _powerstation fingerprints do not move.

in.ac_w ruling: in.ac_w is the station's OWN AC charging wattage. A figure printed only for a station paired with an expansion battery is not in.ac_w.
fix_paired() after the r37 parse drops in.ac_w claims whose figure is qualified by a pairing clause in the same ';' segment of the printed value:
  - 'Pair with B210 for 2,400W Max.' / '(with B300 ...)': the figures INSIDE the clause are paired (AC240: 2,200W kept, 2,400W dropped);
  - '(w/2 batteries)' is NOT a pairing clause (AC180T's own removable internal packs): that 1,440W stays in.ac_w (coordinator ruling r38).
A base figure (no clause) is always kept; if only paired figures exist the key stays unknown.
"""
import re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import _powerstation as PS
import _run
import shopify_pwr_r37 as R37

VERSION = 12
CATEGORIES = {"power-stations"}


class BluettiStations(R37.BluettiStations):
    version, categories = VERSION, CATEGORIES
    PAIR_FOR = re.compile(r"(?i)\(?\s*pair(?:ed)?\s+with\b[^)]*\)?")                          # 'Pair with B210 for 2,400W Max.': figures inside are paired

    def paired(self, raw, value):
        """True when `value` (watts) appears in `raw` only as a paired-with-expansion figure."""
        hit = False
        for seg in re.split(r"\s*;\s*", raw or ""):
            m = self.PAIR_FOR.search(seg)
            if m:
                base = seg[:m.start()] + seg[m.end():]
                if value in PS.watts(m.group(0)) and value not in PS.watts(base):
                    hit = True
                    continue
            if value in PS.watts(seg):
                return False
        return hit

    def fix_ac_w(self, pr, snap, model, row_sets):
        super().fix_ac_w(pr, snap, model, row_sets)
        pr.claims = [c for c in pr.claims if not (c["key"] == "in.ac_w" and isinstance(c.get("value"), (int, float)) and self.paired(c.get("raw") or c.get("evidence") or "", c["value"]))]


CLASSES = (BluettiStations,)

if __name__ == "__main__":
    which = {c.source_id: c for c in CLASSES}
    if len(sys.argv) < 2 or sys.argv[1] not in which:
        raise SystemExit("usage: shopify_pwr_r38.py <" + "|".join(which) + "> discover|fetch|parse|run")
    _run.main(which[sys.argv.pop(1)]())
