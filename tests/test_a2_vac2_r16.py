"""A2-vac2 r16 2026-12-01: Tapo (server-payload spec table) and Proscenic (rendered comparison table). Pure fixtures, no network.

  python3 -m unittest tests.test_a2_vac2_r16
"""
import json, sys, unittest
from pathlib import Path

CODE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CODE / "crawler" / "adapters"))
import _contract as C  # noqa: E402
import proscenic_robovac as P  # noqa: E402
import tapo_robovac as T  # noqa: E402
import yaml  # noqa: E402


def snap(src, url):
    return C.Snapshot("sha256:" + "0" * 64, C.Ref(src, "k", url, {}), 200, "2026-12-01T00:00:00Z", url, {})


def val(pr, key):
    return [c.get("value") for c in pr.claims if c["key"] == key]


def rsc_page(model, rows):
    """A page whose only data is the Next.js payload (chunks of self.__next_f.push)."""
    body = '{"id":"product-model-name","children":"Tapo %s"}' % model
    for name, content in rows:
        body += ',{"spec":{"id":1,"specParent":null,"specName":"%s","specId":5,"updatedAt":"2026-11-06T15:15:48.660Z","createdAt":"2022-11-16T16:59:39.000Z","isParent":false},"content":"%s"}' % (name, content)
    chunk = json.dumps(body)[1:-1]
    return '<html><script>self.__next_f.push([1,"%s"])</script></html>' % chunk


ROWS = [("Max Suction Power", "12000Pa"), ("Battery Capacity", "5200 mAh"), ("Dustbin Capacity", "280 ml"), ("Mapping/Path Planning", "dToF"),
        ("Product Dimensions", "Robot Vacuum: \\u03a6350*100.3mm (\\u03a613.8 \\u00d7 3.95 in)</br>All-in-One Dock: 350*475*480mm (13.8 \\u00d7 18.7 \\u00d7 18.9 in)"),
        ("Dust Bag Capacity", "3L")]


class Tapo(unittest.TestCase):
    def parse(self, rows=ROWS, model="RV50 Omni"):
        return T.parse_bundle(snap("tapo-us-robovac", "https://www.tapo.com/en/product/tapo-rv50-omni-robot-vacuum"), {"html": rsc_page(model, rows)})

    def test_identity(self):
        pr = self.parse()
        key = [i for i in pr.identifiers if i["role"] == "key"]
        self.assertEqual([(i["scheme"], i["value"], i["issuer"]) for i in key], [("mfr_model", "RV50 Omni", "tp_link")])

    def test_claims(self):
        pr = self.parse()
        self.assertEqual(val(pr, "clean.suction_pa"), [12000])
        self.assertEqual(val(pr, "bat.capacity_mah"), [5200])
        self.assertEqual(val(pr, "clean.dustbin_ml"), [280])
        self.assertEqual(val(pr, "nav.type"), ["dtof"])
        self.assertEqual(val(pr, "phys.robot_dimensions"), [{"length": 350.0, "width": 350.0, "height": 100.3}])
        self.assertEqual(val(pr, "phys.dock_dimensions"), [{"length": 350.0, "width": 475.0, "height": 480.0}])
        self.assertEqual(val(pr, "phys.robot_height_mm"), [100.3])

    def test_mixed_navigation_is_unknown_not_guessed(self):
        pr = self.parse([("Mapping/Path Planning", "LiDAR + Gyroscope")])
        self.assertEqual([c["status"] for c in pr.claims if c["key"] == "nav.type"], ["unknown"])

    def test_robot_dims_outside_bounds_not_known(self):
        pr = self.parse([("Product Dimensions", "Robot Vacuum: 600 \\u00d7 600 \\u00d7 400 mm")])
        self.assertEqual([c["status"] for c in pr.claims if c["key"] == "phys.robot_dimensions"], ["unknown"])

    def test_conflicting_repeat_kept_first_and_recorded(self):
        pr = self.parse([("Max Suction Power", "12000Pa"), ("Max Suction Power", "9000Pa")])
        self.assertEqual(val(pr, "clean.suction_pa"), [12000])
        self.assertEqual(pr.fingerprints["conflicting_repeats"], ["Max Suction Power"])

    def test_no_payload_is_an_absence(self):
        pr = T.parse_bundle(snap("tapo-us-robovac", "https://www.tapo.com/x"), {"html": "<html></html>"})
        self.assertEqual(pr.claims, [])
        self.assertTrue(pr.absences)

    def test_nav_models_filters_accessories_and_camera_slug(self):
        nav = ('{"name":"Tapo RV30 Max","slug":"a","productSlug":"tapo-rv30-max-robot-vacuum"},{"name":"Tapo RV30 Plus","slug":"b","productSlug":"tapo-rv30-plus-security-camera"},'
               '{"name":"Tapo RVA301","slug":"c","productSlug":"tapo-rva301-robot-vacuum-accessory"}')
        html = '<script>self.__next_f.push([1,"%s"])</script>' % json.dumps(nav)[1:-1]
        self.assertEqual(T.nav_models(html), [("RV30 Max", "tapo-rv30-max-robot-vacuum")])


def table(cols, labels):
    def col(i, model, url, cells):
        items = "".join('<div class="list-item"><div class="list-item-label">%s</div></div>' % c for c in cells)
        return ('<div class="product-comparison-list product-comparison-list-%d"><select><option value="Zzz" data-url="/products/zzz">Zzz</option>'
                '<option value="%s" selected="" data-price="x" data-url="%s">%s</option></select><div class="list-items">%s</div></div>' % (i, model, url, model, items))
    head = '<div class="product-comparison-list product-comparison-list-title"><div class="list-items">%s</div></div>' % "".join(
        '<div class="list-item"><div class="list-item-label">%s</div></div>' % x for x in labels)
    return head + "".join(col(i + 1, *c) for i, c in enumerate(cols))


class Proscenic(unittest.TestCase):
    LABELS = ["Navigation Type", "Battery Capacity", "Suction Power", "Noise Level"]
    HTML = table([("Q20 Plus", "/products/proscenic-q20-plus", ["DTOF LiDAR", "3200 mAh", "10,000 pa", "65dB"]),
                  ("Q10", "/products/updated-version-proscenic-q10", ["DTOF LiDAR", "3200 mAh", "8000 pa", "64dB"])], LABELS)

    def prod(self, handle, title, sku):
        return {"handle": handle, "title": title, "product_type": "", "variants": [{"sku": sku}]}

    def test_own_column_only(self):
        s = snap("proscenic-us-robovac", "https://www.proscenic.com/products/updated-version-proscenic-q10")
        pr = P.parse_bundle(s, {"html": self.HTML, "products": [self.prod("updated-version-proscenic-q10", "Proscenic Q10 Robot Vacuum | 8000Pa Suction", "8801471172")]})
        self.assertEqual(val(pr, "clean.suction_pa"), [8000])
        self.assertEqual(val(pr, "bat.capacity_mah"), [3200])
        self.assertEqual(val(pr, "nav.type"), ["dtof"])
        self.assertEqual([i["value"] for i in pr.identifiers if i["role"] == "key"], ["Q10"])

    def test_no_table_is_absence(self):
        s = snap("proscenic-us-robovac", "https://www.proscenic.com/products/proscenic-q20-plus")
        pr = P.parse_bundle(s, {"html": "<html></html>", "products": [self.prod("proscenic-q20-plus", "Proscenic Q20 Plus Robot Vacuum", "88")]})
        self.assertEqual(pr.claims, [])
        self.assertTrue(pr.absences)

    def test_model_filter(self):
        ok = lambda t: P.model_of(self.prod("h", t, "1"))
        self.assertEqual(ok("Proscenic Q8 Max+ Robot Vacuum | 8000Pa Suction"), "Q8 Max+")
        self.assertEqual(ok("Proscenic Q10 Robot Vacuum"), "Q10")
        self.assertIsNone(ok("Refurbished Proscenic Q20 Plus Robot Vacuum"))
        self.assertIsNone(ok("Proscenic W10 Pro Window Cleaning Robot"))
        self.assertIsNone(ok("Proscenic Q20 Plus - Mop *3"))


class Policy(unittest.TestCase):
    def test_new_policy_pending_or_approved_with_by_and_at(self):
        pol = {p["id"]: p for p in yaml.safe_load((CODE / "data/decisions/policies.yaml").read_text())["claim_policies"]}["claim/mfr-robovac-vac2@1"]
        a = pol["approval"]
        self.assertTrue(a["state"] == "pending" or (a["state"] == "approved" and a.get("by") and a.get("at")))
        self.assertEqual(set(pol["match"]["keys"]), set(pol["match"]["source_ids"]))


if __name__ == "__main__":
    unittest.main()
