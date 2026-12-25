"""A2-pwr2 r35 (2026-12-25): bluetti_stations@10 widen(): out.ac_outlets / exp.expandable from counted rows the shared mapper does not read.
Pure parse; rows copied verbatim from stored pages in raw/bluetti-us-stations (python3 -I tests/test_a2_pwr2_r35.py)."""
import sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "crawler" / "adapters"))
import _contract as C  # noqa: E402
import _powerstation as PS  # noqa: E402
import shopify_powerstations as SP0  # noqa: E402
import shopify_pwr_r35 as SP  # noqa: E402


def run(rows):
    ad = SP.BluettiStations()
    snap = C.Snapshot("sha256:x", C.Ref("bluetti-us-stations", "k", "https://www.bluettipower.com/products/k"), 200, "2026-12-25T00:00:00Z", "u", {})
    pr = C.ParseResult()
    PS.emit_rows(pr, ad.adapter, snap, "M1", rows, "Specs")
    ad.widen(pr, snap, "M1", rows)
    out = {}
    for c in pr.claims:
        out.setdefault(c["key"], []).append(c["value"])
    return out


class T(unittest.TestCase):
    def test_version(self):
        self.assertEqual(SP.VERSION, 10)               # r37 A2-pwr3: the live adapter is shopify_pwr_r37 @11 (tests/test_a2_pwr3_r37.py); this module is the frozen @10
        self.assertEqual(SP.BluettiStations.version, 10)
        self.assertEqual(SP.BluettiStations.id, "bluetti_stations")
        self.assertEqual(SP0.VERSION, 9)

    def test_pins(self):
        import yaml, registry as R
        d = yaml.safe_load((ROOT / "data" / "decisions" / "policies.yaml").read_text())
        pol = {p["id"]: p for p in d["claim_policies"] + d["retired_policies"]}["claim/mfr-power-stations-structured@11"]      # retired by r37 @12
        self.assertEqual(pol["audit"]["parsers"]["bluetti_stations@10"], R.parser_fingerprint("shopify_pwr_r35"))
        self.assertIn("bluetti_stations@10", pol["match"]["extractors"])

    def test_label_count(self):           # AC50P / AC50B / HandsFree
        self.assertEqual(run({"OUTPUT / AC Outlet x 2": "700W in total", "INPUT / AC Input": "600W Max."})["out.ac_outlets"], [2])
        self.assertEqual(run({"OUTPUT / AC Outlet x 1": "300W in total"})["out.ac_outlets"], [1])

    def test_bare_integer_count(self):    # Premium 100 V2
        self.assertEqual(run({"OUTPUT / Total Outlets": "9", "OUTPUT / AC Outlets": "2", "OUTPUT / DC Outlets": "7"})["out.ac_outlets"], [2])

    def test_vac_star_count(self):        # EP500 / EP500Pro
        self.assertEqual(run({"Output Specs / AC": "100-120VAC*5"})["out.ac_outlets"], [5])
        self.assertEqual(run({"Output Specs / AC": "100-120VAC*4"})["out.ac_outlets"], [4])

    def test_no_count_stays_unknown(self):  # PS72: a singular outlet with no count
        for rows in ({"OUTPUT / AC Outlet": "120V 700W"}, {"OUTPUT / AC Outlets": "Yes"}, {"OUTPUT / AC Outlets": "0"}, {"Output Specs / AC": "100-120VAC"}):
            self.assertNotIn("out.ac_outlets", run(rows), rows)

    def test_existing_count_not_overridden(self):
        cs = run({"OUTPUT / AC Outlets": "4 x 120V 20A"})
        self.assertEqual(cs["out.ac_outlets"], [4])

    def test_expandable_from_counted_batteries(self):   # AC240
        self.assertEqual(run({"GENERAL / Scalability": "AC240 + 4* B210 ; 2* AC240 + 8* B210 (Parallel Connection)"})["exp.expandable"], [True])
        self.assertEqual(run({"GENERAL / Scalability": "Expandable w/ Up to 2 x B230 or 2 x B300"})["exp.expandable"], [True])

    def test_expandable_never_from_no_or_silence(self):
        for v in ("No", "No. Enter for BLUETTI expandable power stations", "No. Enter for expandable BLUETTI power stations", "Parallel Connection", "AC240 + B210"):
            self.assertNotEqual(run({"GENERAL / Scalability": v}).get("exp.expandable"), [True], v)
        self.assertNotIn("exp.expandable", run({"OUTPUT / AC Outlets": "2"}))


if __name__ == "__main__":
    unittest.main()
