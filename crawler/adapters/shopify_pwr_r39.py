#!/usr/bin/env python3
"""Round-39 (A2-pwr5 2026-12-25) EcoFlow station adapter v10. New module (subclass of shopify_powerstations.EcoflowStations v9) so the audited
shopify_powerstations / _powerstation fingerprints (jackery / goalzero pins, r13) do not move.

out.ac_outlets ruling (stored pages only): the plain 'AC Output' row of Delta 3 Max / Max Plus / Ultra / Ultra Plus prints socket types as
'20A(x4) Max per port' (Ultra / Ultra Plus add '30A(x1) Max per port'). Each '<N>A(xM)' is M sockets of one AC type; sum M over DISTINCT amperage
types on that AC row only (Ultra 4 + 1 = 5). Never from USB / DC / car rows, never from wattage or model family. Written only if the shared mapper
wrote no out.ac_outlets; a repeated amperage on the row (ambiguous), a missing (xM), or M = 0 writes nothing (unknown).
"""
import re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import _powerbank as P
import _powerstation as PS
import _run
import shopify_powerstations as SP

VERSION = 10
CATEGORIES = {"power-stations"}


class EcoflowStations(SP.EcoflowStations):
    version, categories = VERSION, CATEGORIES
    AC_ROW = re.compile(r"(?i)^AC Output$")
    SOCKET = re.compile(r"(?i)\b(\d{1,2})\s*A\s*\(\s*[x×]\s*(\d{1,2})\s*\)")      # '20A(x4)'
    AMPS = re.compile(r"(?i)\b\d{1,2}\s*A\b")                                     # every '<N>A' socket mention on the row

    def socket_count(self, v):
        found = self.SOCKET.findall(v or "")
        amps = [a for a, _ in found]
        # every socket type on the row must carry its own (xM) with M > 0; an uncounted type or a zero makes the total unknown (Codex r39 P2)
        if not found or len(set(amps)) != len(amps) or len(self.AMPS.findall(v)) != len(found) or any(int(m) == 0 for _, m in found):
            return None
        return sum(int(m) for _, m in found)

    def widen(self, pr, snap, model, rows):
        if any(c["key"] == "out.ac_outlets" for c in pr.claims):
            return
        for lab, v in rows.items():
            n = self.AC_ROW.match(lab.strip()) and self.socket_count(v)
            if n:
                P.emit(pr, self.adapter, snap, "out.ac_outlets", n, v, lab, model, None, "AC Output row prints socket types '<N>A(xM)'; M summed over distinct AC socket types")
                return

    def parse(self, snap, blobs, profile):
        import gzip, json
        d = json.loads(gzip.decompress(blobs.read(snap.snapshot, ".json.gz")))
        page, prod = d["page"], d.get("product") or {}
        pr = SP.parse_station(self, snap, page, prod)
        if any(a.get("key") == "*" for a in pr.absences):
            return pr
        title = P.clean(prod.get("title")) or snap.ref.hints.get("title") or snap.ref.key
        blocks, _ = self.blocks(page, prod, title)
        model = self.identity(prod, page, blocks)[0]
        if model:
            for _, rows in blocks:
                self.widen(pr, snap, model, rows)
        return pr


CLASSES = (EcoflowStations,)

if __name__ == "__main__":
    which = {c.source_id: c for c in CLASSES}
    if len(sys.argv) < 2 or sys.argv[1] not in which:
        raise SystemExit("usage: shopify_pwr_r39.py <" + "|".join(which) + "> discover|fetch|parse|run")
    _run.main(which[sys.argv.pop(1)]())
