"""A2-pwr5 r39 (2026-12-25): ecoflow_stations@10 out.ac_outlets from 'AC Output' '<N>A(xM)' socket types.
Pure parse; rows copied verbatim from stored pages in raw/ecoflow-us-stations (python3 -I tests/test_a2_pwr5_r39.py)."""
import json, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "crawler" / "adapters"))
import _contract as C  # noqa: E402
import shopify_pwr_r39 as SP  # noqa: E402

RAW = ROOT / "raw" / "ecoflow-us-stations"


def run(rows):
    ad = SP.EcoflowStations()
    snap = C.Snapshot("sha256:x", C.Ref("ecoflow-us-stations", "k", "https://us.ecoflow.com/products/k"), 200, "2026-12-25T00:00:00Z", "u", {})
    pr = C.ParseResult()
    ad.widen(pr, snap, "M1", rows)
    return [c["value"] for c in pr.claims if c["key"] == "out.ac_outlets"]


class T(unittest.TestCase):
    def test_version(self):
        self.assertEqual(SP.VERSION, 10)
        self.assertEqual(SP.EcoflowStations.id, "ecoflow_stations")

    def test_pins(self):
        import yaml, registry as R
        self.assertEqual(R.SOURCES["ecoflow-us-stations"]["module"], "shopify_pwr_r39")
        d = yaml.safe_load((ROOT / "data" / "decisions" / "policies.yaml").read_text())
        pol = {p["id"]: p for p in d["claim_policies"]}["claim/mfr-power-stations-structured@14"]
        self.assertEqual(pol["audit"]["parsers"]["ecoflow_stations@10"], R.parser_fingerprint("shopify_pwr_r39"))
        self.assertIn("ecoflow_stations@10", pol["match"]["extractors"])
        rel = {p["id"]: p for p in d["relation_policies"]}["rel/bundle-contents@14"]
        self.assertEqual(rel["audit"]["parsers"]["ecoflow_stations@10"], R.parser_fingerprint("shopify_pwr_r39"))
        old = {p["id"]: p for p in d["retired_policies"]}
        self.assertEqual(old["claim/mfr-power-stations-structured@13"]["retired"]["superseded_by"], "claim/mfr-power-stations-structured@14")
        self.assertEqual(old["rel/bundle-contents@13"]["retired"]["superseded_by"], "rel/bundle-contents@14")

    def test_single_type(self):          # Delta 3 Max Plus / Max
        self.assertEqual(run({"AC Output": "120V~60Hz 3000W total (surge 6000W), 20A(x4) Max per port"}), [4])
        self.assertEqual(run({"AC Output": "120V 60Hz 2400W total, 20A (x4) Max per ; port"}), [4])

    def test_two_types_summed(self):     # Delta 3 Ultra / Ultra Plus
        self.assertEqual(run({"AC Output": "120V~60Hz 3600W total (surge 7200W), 20A(x4) Max per port, 30A(x1) Max per port"}), [5])

    def test_unknown_cases(self):
        for rows in ({"AC Output": "120V~60Hz 1800W total"},                       # no (xM)
                     {"AC Output": "20A(x4), 20A(x2)"},                             # repeated amperage: ambiguous
                     {"AC Output": "20A(x0)"},
                     {"AC Output": "20A(x4), 30A Max per port"},                    # uncounted socket type (Codex r39 P2)
                     {"AC Output": "20A(x4), 30A(x0)"},                             # zero multiplier on one type (Codex r39 P2)
                     {"USB-C Output": "20A(x4)"}, {"DC Output": "30A(x1)"},         # not AC rows
                     {"120V AC Output": "20A(x4)"}):
            self.assertEqual(run(rows), [], rows)

    def test_existing_count_not_overridden(self):
        ad = SP.EcoflowStations()
        snap = C.Snapshot("sha256:x", C.Ref("ecoflow-us-stations", "k", "u"), 200, "2026-12-25T00:00:00Z", "u", {})
        pr = C.ParseResult(); pr.claims.append({"key": "out.ac_outlets", "value": 6})
        ad.widen(pr, snap, "M1", {"AC Output": "20A(x4)"})
        self.assertEqual([c["value"] for c in pr.claims], [6])

    @unittest.skipUnless((RAW / "snapshots.jsonl").exists(), "raw/ is not tracked; real stored fixture needs the local crawl")
    def test_stored_pages(self):
        snaps = {}
        for line in (RAW / "snapshots.jsonl").read_text().splitlines():
            s = json.loads(line); snaps[s["ref"]] = s
        class B:
            def read(self, h, ext): return (RAW / "blobs" / (h.split(":")[1] + ext)).read_bytes()
        def oc(ref):
            s = snaps[ref]
            snap = C.Snapshot(s["snapshot"], C.Ref("ecoflow-us-stations", s["ref"], s["url"]), 200, s["fetched_at"], s["url"], {})
            return sorted(c["value"] for c in SP.EcoflowStations().parse(snap, B(), None).claims if c["key"] == "out.ac_outlets")
        self.assertEqual(oc("ecoflow-delta-3-max-portable-power-station-2048wh"), [4])
        self.assertEqual(oc("ecoflow-delta-3-max-plus-portable-power-station-2048wh"), [4])
        self.assertEqual(oc("ecoflow-delta-3-ultra-portable-power-station-3072wh"), [5])
        self.assertEqual(oc("ecoflow-delta-3-ultra-plus-portable-power-station-3072wh"), [5])
        self.assertEqual(oc("delta-3-plus-portable-power-station"), [6])         # unchanged (shared mapper)
        self.assertEqual(oc("delta-3-classic-portable-power-station"), [])


if __name__ == "__main__":
    unittest.main()
