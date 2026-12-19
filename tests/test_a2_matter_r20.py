"""A2-matter r20: CSA certified-products adapter (crawler/adapters/csa_matter_products.py). Pure fixtures, no network.

  python3 -m unittest tests.test_a2_matter_r20
"""
import sys, unittest
from pathlib import Path

CODE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CODE / "crawler" / "adapters"))
import _contract as C  # noqa: E402
import csa_matter_products as M  # noqa: E402
import yaml  # noqa: E402

PAGE = """<html><body><h1>Matter Wi-Fi Switch</h1><p>By Acme</p>
<div>Product Details</div><div>Family SKU</div><div>AC-100, AC-100B</div><div>Family Variant SKU</div><div>AC-100-1G</div>
<div>Firmware Version</div><div>1.5.0</div><div>Hardware Version</div><div>1.0</div><div>Certificate ID</div><div>CSA2661SMAT57248-24</div>
<div>Certified Date</div><div>12/04/2026</div><div>Family ID</div><div>FAM1</div><div>Product ID</div><div>0x179B</div><div>Vendor ID</div><div>0x125D</div>
<div>Specification Version</div><div>1.4.1</div><div>Transport Interface</div><div>Wi-Fi, Bluetooth</div>
<div>Primary Device Type ID</div><div>0x010F</div><div>Product Type</div><div>End Product</div></body></html>"""


def snap():
    ref = C.Ref(M.SOURCE, "42", "https://csa-iot.org/csa_product/x/", {})
    return C.Snapshot("sha256:aa", ref, 200, "2026-12-05T00:00:00Z", ref.url, {})


class T(unittest.TestCase):
    def test_fields_and_tokens(self):
        f = M.page_fields(PAGE)
        self.assertEqual(f["Certificate ID"], "CSA2661SMAT57248-24")
        self.assertEqual(M.sku_tokens(f), ["AC-100", "AC-100B", "AC-100-1G"])

    def test_company_brand(self):
        b = {"philips": {}, "third_reality": {}, "ikea": {}}
        self.assertEqual(M.company_brand("Signify Netherlands B.V.", b), "philips")
        self.assertEqual(M.company_brand("Third Reality, Inc.", b), "third_reality")
        self.assertIsNone(M.company_brand("Tuya Inc.", b))

    def test_parse_match(self):
        f = M.page_fields(PAGE)
        pr = M.parse_bundle(snap(), {"fields": f, "brand": "acme", "categories": ["matter"], "matches": ["AC100"]})
        self.assertEqual({c["key"] for c in pr.claims}, {"smart.matter", "matter.cert_id", "matter.cert_date", "matter.spec_version", "matter.transport"})
        v = {c["key"]: c["value"] for c in pr.claims}
        self.assertEqual((v["smart.matter"], v["matter.cert_date"], v["matter.spec_version"], v["matter.transport"]),
                         (True, "2026-12-04", "1.4", ["wifi", "bluetooth"]))
        self.assertEqual(pr.identifiers[0]["value"], "AC100")

    def test_multiple_matches_skipped(self):   # review r20 P2
        pr = M.parse_bundle(snap(), {"fields": M.page_fields(PAGE), "brand": "acme", "categories": ["matter"], "matches": ["AC-100", "AC-100B"]})
        self.assertEqual(pr.claims, [])
        self.assertTrue(pr.absences)

    def test_no_stale_match(self):
        """A stored match that is not a SKU token of the stored page is ignored (re-checked at parse)."""
        pr = M.parse_bundle(snap(), {"fields": M.page_fields(PAGE), "brand": "acme", "categories": ["matter"], "matches": ["ZZ9"]})
        self.assertFalse(pr.claims)
        self.assertTrue(pr.absences)

    def test_no_certificate_is_absence_not_false(self):
        f = M.page_fields(PAGE)
        f["Certificate ID"] = ""
        pr = M.parse_bundle(snap(), {"fields": f, "brand": "acme", "categories": ["matter"], "matches": ["AC100"]})
        self.assertFalse([c for c in pr.claims if c["key"] == "smart.matter"])

    def test_policy_and_registry(self):
        sp = yaml.safe_load((CODE / "data" / "source-policy.yaml").read_text())
        ent = [s for s in sp["sources"] if s["domain"] == "csa-iot.org"]
        self.assertEqual(len(ent), 1)
        self.assertFalse(ent[0]["paid"] or ent[0]["licence_grant"])
        self.assertEqual(ent[0].get("crawl"), "agent")
        import registry
        self.assertEqual(registry.SOURCES[M.SOURCE]["category"], "smart-home")


if __name__ == "__main__":
    unittest.main()


class SiblingCache(unittest.TestCase):
    """r24: parse cache must not keep a first page's cert_id/cert_date live once a sibling certificate is fetched."""
    def test_sibling_arrival_invalidates_cache(self):
        import gzip, json, tempfile
        sys.path.insert(0, str(CODE / "crawler"))
        import registry as R
        with tempfile.TemporaryDirectory() as td:
            old, C.ROOT = C.ROOT, Path(td)
            try:
                st = C.BlobStore(M.SOURCE)
                refs = []

                def add(key, cert):
                    page = PAGE.replace("CSA2661SMAT57248-24", cert)
                    b = {"fields": M.page_fields(page), "brand": "acme", "categories": ["matter"], "matches": ["AC100"]}
                    sh = st.put(gzip.compress(json.dumps(b).encode()), ".json.gz")
                    r = C.Ref(M.SOURCE, key, f"https://csa-iot.org/csa_product/{key}/", {})
                    st.append(C.Snapshot(sh, r, 200, "2026-12-05T00:00:00Z", r.url, {}), M.ADAPTER, ".json.gz")
                    refs.append({"key": key, "url": r.url})
                    (st.dir / "discovery.json").write_text(json.dumps({"refs": refs}))

                def certs():
                    out = {}
                    for rec, res, _ in R._iter_observations(M.SOURCE):
                        out[rec["ref"]] = {c["key"] for c in res["claims"]}
                    return out
                add("a", "CSA-A")
                self.assertIn("matter.cert_id", certs()["a"])
                self.assertTrue((st.dir / "parsed" / "a.json").exists())   # cached
                add("b", "CSA-B")                                          # sibling arrives; page A's snapshot unchanged
                c = certs()
                for k in "ab":
                    self.assertFalse(c[k] & {"matter.cert_id", "matter.cert_date"}, k)   # both suppressed, A not served stale from cache
                    self.assertIn("smart.matter", c[k])
            finally:
                C.ROOT = old
