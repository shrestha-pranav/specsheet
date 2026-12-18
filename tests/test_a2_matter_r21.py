"""A2-matter r21: sitemap discovery + Matter-category gate. No network.  python3 -m unittest tests.test_a2_matter_r21"""
import sys, unittest
from pathlib import Path

CODE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CODE / "crawler" / "adapters"))
import _contract as C  # noqa: E402
import csa_matter_products as M  # noqa: E402
sys.path.insert(0, str(CODE / "tests"))
from test_a2_matter_r20 import PAGE, snap  # noqa: E402

SM = """<urlset><url><loc>https://csa-iot.org/</loc></url>
<url><loc>https://csa-iot.org/csa_product/aqara-smart-switch-76/</loc></url>
<url><loc>https://csa-iot.org/csa_product/aqara-smart-switch-76/</loc></url>
<url><loc>https://csa-iot.org/csa_product/signify-bulb-3/</loc></url>
<url><loc>https://csa-iot.org/csa_product/unknownco-plug/</loc></url></urlset>"""


def bundle(cert, date, sv, tr):
    f = M.page_fields(PAGE)
    f.update({"Certificate ID": cert, "Certified Date": date, "Specification Version": sv, "Transport Interface": tr})
    return {"fields": f, "brand": "acme", "categories": ["matter"], "matches": ["AC100"]}


class T(unittest.TestCase):
    def test_multi_certificate(self):     # r21 ruling
        a, b = bundle("C1", "01/02/2025", "1.3", "Thread"), bundle("C2", "03/04/2026", "1.4", "Thread")
        v = {c["key"]: c["value"] for c in M.parse_bundle(snap(), a, [a, b]).claims}
        self.assertEqual(v, {"smart.matter": True, "matter.transport": ["thread"]})
        c = bundle("C3", "05/06/2026", "1.3", "Thread")
        v = {c_["key"]: c_["value"] for c_ in M.parse_bundle(snap(), a, [a, c]).claims}
        self.assertEqual((v["smart.matter"], v["matter.spec_version"], "matter.cert_id" in v), (True, "1.3", False))
        self.assertIn("matter.cert_id", {c_["key"] for c_ in M.parse_bundle(snap(), a, [a]).claims})

    def test_sitemap_refs(self):
        refs, st = M.sitemap_refs(SM, {"aqara": {}, "philips": {}})
        self.assertEqual([r.key for r in refs], ["aqara-smart-switch-76", "signify-bulb-3"])
        self.assertEqual(st["sitemap_products"], 3)       # duplicate URL counted once
        self.assertEqual((st["other_brand"], refs[1].hints["brand"]), (1, "philips"))

    def test_discover_stops_on_sitemap_failure(self):
        class N:
            def get(self, *a):
                return None
        d = M.CsaMatter().discover(None, N())
        self.assertFalse(d.complete)
        self.assertEqual(d.refs, [])

    def test_non_matter_page_gives_no_claims(self):     # a Zigbee certificate must never set smart.matter
        b = {"fields": M.page_fields(PAGE), "brand": "acme", "categories": ["zigbee-3-0"], "matches": ["AC100"]}
        pr = M.parse_bundle(snap(), b)
        self.assertEqual(pr.claims, [])
        self.assertTrue(pr.absences)


if __name__ == "__main__":
    unittest.main()
