"""A2-dev 2026-12-01: lg_laptops@1 (LG US gram laptop product pages, __NEXT_DATA__ spec table). Pure fixtures, no network."""
import json, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "crawler" / "adapters"))
import _contract as C  # noqa: E402
import lg_laptops as A  # noqa: E402
import registry  # noqa: E402


def page(rows, key="lg-16z90r-k.aab7u1-gram-laptop", sku="16Z90R-K.AAB7U1", upc="195174035429"):
    snap = C.Snapshot("sha256:x", C.Ref("lg-us-laptops", key, f"https://www.lg.com/us/laptops/{key}"), 200, "2026-12-01T00:00:00Z", "u", {})
    prod = {"sku": sku, "modelCode": "MD08002420", "title": "LG gram 16” Lightweight Laptop,\xa0Intel Core Ultra 7", "modelStatus": "ACTIVE",
            "productIdentifier": {"type": "UPC", "value": upc}}
    nd = {"props": {"pageProps": {"productData": {"product": prod, "allInfo": [{"tableData": [{"term": t, "description": d} for t, d in rows]}]}}}}
    return A.parse_html(snap, f'<script id="__NEXT_DATA__" type="application/json">{json.dumps(nd)}</script>')


def vals(pr):
    return {c["key"]: c["raw"] for c in pr.claims}


class LgLaptops(unittest.TestCase):
    def test_registered(self):
        self.assertEqual(registry.SOURCES["lg-us-laptops"]["module"], "lg_laptops")
        self.assertEqual(registry.SOURCES["lg-us-laptops"]["category"], "laptops")

    def test_identity(self):
        pr = page([("Weight", "2.7 lbs (1,199g)")])
        ids = {(i["scheme"], i["value"], i.get("package_level")) for i in pr.identifiers}
        self.assertIn(("mfr_model", "16Z90R-K", "model"), ids)
        self.assertIn(("mfr_sku", "16Z90R-K.AAB7U1", "configuration"), ids)
        self.assertIn(("gtin", "00195174035429", "package"), ids)
        sku = next(i for i in pr.identifiers if i["scheme"] == "mfr_sku")
        self.assertEqual(sku["parent"], "16Z90R-K")
        self.assertEqual(pr.claims[0]["locator"]["sku"], "16Z90R-K.AAB7U1")

    def test_page_sku_must_match_slug(self):
        pr = page([("Weight", "2 lbs")], key="lg-14z90r-k.aab5u1-gram-laptop")
        self.assertFalse(pr.identifiers); self.assertFalse(pr.claims); self.assertTrue(pr.absences)

    def test_gram_prefix_sku(self):
        pr = page([("Weight", "2 lbs")], key="lg-gram-13Z950-AAA3WU1-ultra-slim-laptop", sku="GRAM-13Z950-A.AA3WU1")
        self.assertTrue(pr.claims)

    def test_labels_mapped_and_unmapped_kept(self):
        v = vals(page([("Operating System", "Windows 11 Home"), ("RAM", "16GB LPDDR5X"), ("Screen Size", '16"'), ("Weight", "2.7 lbs (1,199g)"),
                       ("Headphone Out", "Yes"), ("UPC", "195174035429")]))
        self.assertEqual((v["sw.os"], v["mem.size"], v["disp.size"], v["phys.weight"]), ("Windows 11 Home", "16GB LPDDR5X", '16"', "2.7 lbs (1,199g)"))
        pr = page([("Headphone Out", "Yes"), ("UPC", "1")])
        self.assertEqual(pr.fingerprints["unmapped_labels"], {"Headphone Out": "Yes"})     # UPC is identity, ignored

    def test_not_a_product_page(self):
        snap = C.Snapshot("sha256:x", C.Ref("lg-us-laptops", "lg-gram-ai-laptop", "https://www.lg.com/us/laptops/lg-gram-ai-laptop"), 200, "t", "u", {})
        pr = A.parse_html(snap, "<html></html>")
        self.assertTrue(pr.absences); self.assertFalse(pr.claims)

    def test_policy_is_pending_and_allowlisted(self):
        import yaml
        d = yaml.safe_load((ROOT / "data" / "decisions" / "policies.yaml").read_text())
        p = next(x for x in d["claim_policies"] if x["id"] == "claim/mfr-laptop-lg@1")
        self.assertIn(p["approval"]["state"], ("pending", "approved"))
        if p["approval"]["state"] == "approved":
            self.assertTrue(p["approval"].get("by") and p["approval"].get("at"))
        self.assertEqual(p["match"]["source_ids"], ["lg-us-laptops"])
        self.assertNotIn("port.usbc_list", p["match"]["keys"]["lg-us-laptops"])


if __name__ == "__main__":
    unittest.main()
