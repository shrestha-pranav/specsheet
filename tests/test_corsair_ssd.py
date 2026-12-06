"""A2-ssd2 r19 (2026-12-05): corsair_ssd reads the maker's DRAM-cache article table only. Pure fixtures.

  python3 -I tests/test_corsair_ssd.py
"""
import sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "crawler" / "adapters"))
import _contract as C  # noqa: E402
import corsair_ssd as K  # noqa: E402

PAGE = """<h1>Which CORSAIR SSDs Have a DRAM Cache?</h1><table><tr><th>Family</th><th>Product Name</th><th>DRAM Cache?</th></tr>
<tr><td rowspan=3>MP600</td><td>PRO</td><td>✅</td></tr><tr><td>PRO XT</td><td>✅</td></tr><tr><td>ELITE</td><td>❌</td></tr>
<tr><td rowspan=2>MP700</td><td>PRO SE</td><td>✅</td></tr><tr><td>MICRO</td><td>❌</td></tr></table><h2>What is a DRAM Cache?</h2>"""
SK = [{"pn": "CSSD-F2000GBMP600PRO", "slug": "mp600-pro-2tb-m-2-nvme-pcie-gen-4-x4-ssd-cssd-f2000gbmp600pro"},
      {"pn": "CSSD-F2000GBMP600PHXT", "slug": "mp600-pro-xt-hydro-x-edition-2tb-gen4-pcie-x4-m-2-nvme-ssd-cssd-f2000gbmp600phxt"},
      {"pn": "CSSD-F1000GBMP600ENH", "slug": "mp600-elite-1tb-pcie-gen4-x4-nvme-1-4-m-2-ssd-cssd-f1000gbmp600enh"},
      {"pn": "CSSD-F4000GBMP700PROS", "slug": "mp700-pro-se-with-air-cooler-4tb-pcie-5-0-x4-nvme-m-2-ssd-cssd-f4000gbmp700pros"},
      {"pn": "CSSD-F2000GBMP700MCR", "slug": "mp700-micro-2tb-pcie-5-0-x4-nvme-m-2-2242-ssd-cssd-f2000gbmp700mcr"},
      {"pn": "CSSD-F1000GBMP600GS", "slug": "mp600-gs-1tb-pcie-4-0-gen-4-x4-nvme-m-2-ssd-cssd-f1000gbmp600gs"}]


class T(unittest.TestCase):
    def parse(self, page=PAGE):
        ref = C.Ref(K.SOURCE, "all", K.ARTICLE, {"skus": SK})
        return K.parse_text(C.Snapshot("sha256:x", ref, 200, "2026-12-05T00:00:00Z", K.ARTICLE, {}), page)

    def test_rows(self):
        self.assertEqual(K.table(PAGE)[:3], [("MP600", "PRO", True), ("MP600", "PRO XT", True), ("MP600", "ELITE", False)])

    def test_longest_prefix_and_values(self):
        got = {c["locator"]["sku"]: c["value"] for c in self.parse().claims}
        self.assertEqual(got, {"CSSD-F2000GBMP600PRO": "dram", "CSSD-F2000GBMP600PHXT": "dram", "CSSD-F1000GBMP600ENH": "dramless",
                               "CSSD-F4000GBMP700PROS": "dram", "CSSD-F2000GBMP700MCR": "dramless"})

    def test_unlisted_family_writes_nothing(self):
        pr = self.parse()
        self.assertIn("CSSD-F1000GBMP600GS", pr.fingerprints["not_in_table"])
        self.assertFalse(any(i["value"] == "CSSD-F1000GBMP600GS" for i in pr.identifiers))

    def test_never_hmb_or_other_keys(self):
        pr = self.parse()
        self.assertEqual({c["key"] for c in pr.claims}, {"hw.dram_type"})
        self.assertNotIn("dramless_hmb", {c["value"] for c in pr.claims})

    def test_row_hint_isolates_models(self):
        ref = C.Ref(K.SOURCE, "mp600-pro-xt", K.ARTICLE + "#mp600-pro-xt", {"row": "mp600-pro-xt", "skus": SK})
        pr = K.parse_text(C.Snapshot("sha256:x", ref, 200, "2026-12-05T00:00:00Z", K.ARTICLE, {}), PAGE)
        self.assertEqual([c["locator"]["sku"] for c in pr.claims], ["CSSD-F2000GBMP600PHXT"])
        self.assertEqual({a["text"] for a in pr.aliases}, {"Corsair MP600 PRO XT"})

    def test_no_table_no_claims(self):
        pr = self.parse("<p>nothing</p>")
        self.assertEqual(pr.claims, [])
        self.assertTrue(pr.absences)


if __name__ == "__main__":
    unittest.main()
