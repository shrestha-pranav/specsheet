"""r14 A2-dji: DJI per-variant cell splitter (dji_stations) and VTOMAN column-per-model binding (vtoman_stations). Synthetic fixtures only.

  python3 -m unittest tests.test_a2_dji_r14
"""
import sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "crawler" / "adapters"))
import yaml  # noqa: E402
import dji_stations as D  # noqa: E402
import vtoman_stations as V  # noqa: E402


class Splitter(unittest.TestCase):
    def test_untagged_cell_kept(self):
        self.assertEqual(D.split_cell("1024 Wh", "1000"), ("1024 Wh", None))

    def test_us_line_kept_footnotes_dropped(self):
        v, why = D.split_cell("DYM1000L: AC 100-120 V, 2200 W<br> DYM1000H: AC 220-240 V, 2200 W<br><br><sup>varies by region</sup>", "1000")
        self.assertEqual((v, why), ("AC 100-120 V, 2200 W", None))

    def test_zero_width_and_nbsp_tags(self):
        v, _ = D.split_cell("DYM1000L: 120 V, 12 A<br> ‌DYM1000H: 220 V, 10 A", "1000")
        self.assertEqual(v, "120 V, 12 A")

    def test_untagged_continuation_is_unresolved(self):
        v, why = D.split_cell("DYM1000L: 120 V<br>extra line<br>DYM1000H: 220 V", "1000")
        self.assertIsNone(v); self.assertIn("untagged", why)

    def test_missing_us_or_duplicate_us_or_other_model_unresolved(self):
        self.assertIsNone(D.split_cell("DYM1000H: 220 V", "1000")[0])
        self.assertIsNone(D.split_cell("DYM1000L: 1<br>DYM1000L: 2<br>DYM1000H: 3", "1000")[0])
        self.assertIsNone(D.split_cell("DYM500L: 1<br>DYM500H: 2", "1000")[0])
        self.assertIsNone(D.split_cell("DYM1000L: 1", "1000")[0], "no 220 V line: not a clean pair")

    PAGE = ('<title>DJI Power 1000 - Specs</title><h3 class="group-list-title">General</h3><ul class="detailed-parameter-list"><li class="detailed-parameter-key"><h4>Model</h4></li>'
            '<li class="detailed-parameter"><div class="detailed-parameter-value">DYM1000L/DYM1000H</div></li></ul><ul class="detailed-parameter-list"><li class="detailed-parameter-key"><h4>Capacity</h4></li>'
            '<li class="detailed-parameter"><div class="detailed-parameter-value">1024 Wh</div></li></ul><h3 class="group-list-title">Output</h3><ul><li class="detailed-parameter-key"><h4>AC Output</h4></li>'
            '<li class="detailed-parameter"><div class="detailed-parameter-value">DYM1000L: AC 100-120 V, max continuous output: 2200 W<br>DYM1000H: AC 220-240 V, max continuous output: 2000 W</div></li></ul>')

    def test_page_parse_us_only(self):
        import _contract as C
        snap = C.Snapshot("sha256:x", C.Ref(D.SOURCE, "power-1000", "https://www.dji.com/power-1000/specs"), 200, "2026-12-01T00:00:00Z", "u", {})
        pr = D.parse_page(snap, self.PAGE)
        ids = {i["value"]: i["role"] for i in pr.identifiers}
        self.assertEqual(ids["DYM1000L"], "key"); self.assertEqual(ids["DYM1000H"], "alias")
        c = {x["key"]: x["value"] for x in pr.claims}
        self.assertEqual(c["cap.energy_wh"], 1024); self.assertEqual(c["out.ac_continuous_w"], 2200, "never the 2000 W 220 V figure")

    def test_identity_abstains_when_title_number_differs(self):
        import _contract as C
        snap = C.Snapshot("sha256:x", C.Ref(D.SOURCE, "power-1000", "u"), 200, "2026-12-01T00:00:00Z", "u", {})
        pr = D.parse_page(snap, self.PAGE.replace("Power 1000", "Power 500"))
        self.assertEqual(pr.claims, []); self.assertTrue(pr.absences)


HDR = "<tr>" + "".join(f"<th>{h}</th>" for h in ["Product", "Jump 1800", "FlashSpeed Pro 3600", "Jump 600X"]) + "</tr>"
CMP = f"<table>{HDR}<tr><th>Capacity</th><td>1408Wh</td><td>3096Wh</td><td>268.8Wh</td></tr><tr><th>AC Output</th><td>1800W</td><td>3600W</td><td>600W</td></tr></table>"


class Vtoman(unittest.TestCase):
    def test_comparison_binds_own_column_only(self):
        rows, used = V.comparison_rows(V.tables(CMP), ("jump", "", "600x"))
        self.assertEqual(used, 1)
        self.assertEqual(rows, {"Comparison / Capacity": "268.8Wh", "Comparison / AC Output": "600W"})

    def test_header_must_name_one_distinct_model_per_column(self):
        two = CMP.replace("<th>Jump 600X</th>", "<th>Jump 600X / Jump 600</th>")
        self.assertEqual(V.comparison_rows(V.tables(two), ("jump", "", "600x")), ({}, 0))
        dup = CMP.replace("<th>FlashSpeed Pro 3600</th>", "<th>Jump 600X</th>")
        self.assertEqual(V.comparison_rows(V.tables(dup), ("jump", "", "600x")), ({}, 0))
        self.assertEqual(V.comparison_rows(V.tables(CMP), ("jump", "", "300")), ({}, 0), "no own column: nothing")

    SPEC = ("<table><tr><th>General</th><th> </th><th>Output</th><th> </th></tr><tr><td>Product Name</td><td>VTOMAN Jump 600X</td><td>AC Output</td><td>Total 600W</td></tr>"
            "<tr><td>Weight</td><td>4.5KG</td><td></td><td></td></tr></table><table><tr><th>General</th><th></th></tr><tr><td>Product Name</td><td>VTOMAN Jump 600X</td></tr>"
            "<tr><td>Weight</td><td>4.5 KG</td></tr></table>")

    def test_spec_rows_sections_and_copies(self):
        rows, names, dropped = V.spec_rows(V.tables(self.SPEC))
        self.assertEqual(names, ["VTOMAN Jump 600X", "VTOMAN Jump 600X"])
        self.assertEqual(rows["General / Weight"], "4.5KG"); self.assertEqual(rows["Output / AC Output"], "Total 600W")
        self.assertEqual(dropped, [], "whitespace-only difference")
        rows, _, dropped = V.spec_rows(V.tables(self.SPEC.replace("4.5 KG", "5 KG")))
        self.assertEqual(dropped, ["General / Weight"]); self.assertNotIn("General / Weight", rows)

    def test_keep(self):
        v = V.VtomanStations()
        self.assertTrue(v.keep({"title": "VTOMAN FlashSpeed 2400 V-BEYOND Portable Power Station with Jumper Cable"}))
        self.assertFalse(v.keep({"title": "VTOMAN Jump 1800 V-BEYOND Portable Power Station 1548Wh (ONLY MEX)"}))
        self.assertFalse(v.keep({"title": "VTOMAN Jumper Cable for VTOMAN Power Station"}))
        self.assertFalse(v.keep({"title": "VTOMAN Jump 1800 Power Station with 400W Solar Panel"}))


class Policy(unittest.TestCase):
    def test_policy_pending_or_approved_and_pinned(self):
        pol = {p["id"]: p for p in yaml.safe_load((ROOT / "data/decisions/policies.yaml").read_text())["claim_policies"]}["claim/mfr-power-stations-r14@1"]
        a = pol["approval"]
        self.assertTrue(a["state"] == "pending" or (a.get("by") and a.get("at")))
        import registry as R
        for ex in pol["match"]["extractors"]:
            ad = ex.split("@")[0]
            self.assertEqual(pol["audit"]["parsers"][ex], R.parser_fingerprint(ad))


if __name__ == "__main__":
    unittest.main()
