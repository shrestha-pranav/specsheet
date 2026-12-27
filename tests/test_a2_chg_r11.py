"""r11 A2-chg (team/reports/2026-11-26-a2-chg-r11.md): the KUXIU store adapter kuxiu_chargers (a port '+' is not a bundle, printed Model
row identity, non-US-plug listings dropped, AVS lines never read as PPS) and its policy; shopify_chargers stays at @3. Stored-snapshot checks skip when raw/ is absent.

  python3 -m unittest tests.test_a2_chg_r11
"""
import gzip, json, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "crawler" / "adapters"))
sys.path.insert(0, str(ROOT / "tests"))
from _local_store import local_only  # noqa: E402
import yaml  # noqa: E402
import _contract as C  # noqa: E402
import kuxiu_chargers as K  # noqa: E402
import registry as R  # noqa: E402


class Kuxiu(unittest.TestCase):
    k = K.KuxiuChargers()

    def test_keep(self):
        self.assertTrue(self.k.keep({"title": "KUXIU 60W GaN Power Adapter", "variants": [{"sku": "US-60W-AVS-WHITE"}, {"sku": "EU-60W-AVS-WHITE"}]}))
        self.assertTrue(self.k.keep({"title": "KUXIU 100W Universal Travel Adapter with Built-in Retractable Cable", "variants": []}))
        self.assertFalse(self.k.keep({"title": "KUXIU 45W Adapter", "variants": [{"sku": "45W-AU-Orange"}, {"sku": "45W-mini-EU-Orange"}]}), "other-market listing")
        self.assertFalse(self.k.keep({"title": "KUXIU 45W Charger + EU & UK Plug Adapter Set", "variants": []}), "plug-adapter bundle")
        self.assertFalse(self.k.keep({"title": "KUXIU M30 Smart Connector Charger for iPad", "variants": []}))
        self.assertFalse(self.k.keep({"title": "KUXIU S2 Power Bank Charger", "variants": []}), "power banks stay in kuxiu-us-powerbanks")
        self.assertTrue(self.k.keep({"title": "KUXIU 45W GaN Charger 1C + 1A", "variants": []}), "a port '+' is a layout, not a bundle")
        self.assertFalse(self.k.keep({"title": "KUXIU 45W GaN Charger + 6ft Cable", "variants": []}), "a real bundle")

    def test_model_row(self):
        self.assertEqual(self.k.model_of({"Model": "RY-C40C-C"}, [], "", "")[0], "RY-C40C-C")
        self.assertEqual(self.k.model_of({"Model": "DP-A127G45"}, [], "", "")[0], "DP-A127G45")
        self.assertEqual(self.k.model_of({"Product Model": "GS-45W0993"}, [], "", "")[0], "GS-45W0993")
        self.assertIsNone(self.k.model_of({}, ["45W-US-ORANGE"], "", "")[0], "a SKU is not a model")

    @local_only(ROOT / "raw" / "kuxiu-us-chargers" / "snapshots.jsonl", why="reads the stored KUXIU store pages")
    def test_stored_avs_not_pps(self):
        latest = self.k.store.latest()
        if not latest:
            self.skipTest("no stored kuxiu snapshots")
        seen = {}
        for key, s in latest.items():
            snap = C.Snapshot(s["snapshot"], C.Ref(self.k.source_id, key, s["url"]), 200, s["fetched_at"], s["final_url"], {})
            pr = self.k.parse(snap, self.k.store, None)
            m = next((i["value"] for i in pr.identifiers if i["scheme"] == "mfr_model"), None)
            seen[m] = {c["key"]: c.get("value") for c in pr.claims}
        self.assertIn("RY-C40C-C", seen)
        self.assertNotIn("pd.pps", seen["RY-C40C-C"], "an AVS range is not PPS")
        if "OL-H02-PD45" in seen:
            self.assertIs(seen["OL-H02-PD45"].get("pd.pps"), True, "a protocol row naming PPS still reads as PPS")

    def test_synthetic_avs_not_pps(self):
        """CI twin of test_stored_avs_not_pps: invented pages through KuxiuChargers.parse via an in-memory store."""
        def page(model, spec_html):
            return {"product": {"title": "KUXIU SYN 45W GaN Power Adapter", "body_html": "", "variants": [{"sku": "SYN-45W-US-BLACK", "price": "29.99"}]},
                    "page": "<html><body><table><tr><th>Model</th><td>%s</td></tr></table>%s</body></html>" % (model, spec_html)}
        pages = {
            "syn-avs-inline": page("SY-A01-X", "<ul><li>- USB-C1 Output: 5V\u23933A, 9V\u23933A, 15V\u23933A, AVS 9V-15V\u23932.67A (45W Max)</li></ul>"),
            "syn-avs-cell": page("SY-A02-X", "<ul><li>- USB-C1 Output: 5V\u23933A, 9V\u23933A (45W Max)</li></ul><table><tr><td>AVS</td><td>9V-15V\u23932.67A</td></tr></table>"),
            "syn-pps-row": page("SY-P01-PD45", "<table><tr><td>Protocol</td><td>PD 3.0, PPS, QC 4+</td></tr><tr><td>Max Output</td><td>45W</td></tr></table>"),
        }
        keys = list(pages)

        class Store:
            def read(self, snapshot, ext):
                return gzip.compress(json.dumps(pages[keys[int(snapshot[-1])]]).encode())
        seen = {}
        for i, key in enumerate(keys):
            snap = C.Snapshot(f"sha256:syn{i}", C.Ref(self.k.source_id, key, "https://kuxiu.example/products/" + key), 200, "2026-12-27T00:00:00Z", "u", {})
            pr = self.k.parse(snap, Store(), None)
            m = next((x["value"] for x in pr.identifiers if x["scheme"] == "mfr_model"), None)
            seen[m] = {c["key"]: c.get("value") for c in pr.claims}
        self.assertEqual(set(seen), {"SY-A01-X", "SY-A02-X", "SY-P01-PD45"})
        self.assertNotIn("pd.pps", seen["SY-A01-X"], "an inline AVS range is not PPS")
        self.assertNotIn("pd.pps", seen["SY-A02-X"], "an AVS th/td cell range is not PPS")
        self.assertIs(seen["SY-P01-PD45"].get("pd.pps"), True, "a protocol row naming PPS still reads as PPS")

    def test_policy_pins_and_allowlist(self):
        d = yaml.safe_load((ROOT / "data" / "decisions" / "policies.yaml").read_text())
        act = {x["id"]: x for x in d["claim_policies"]}
        p = act["claim/mfr-chargers-kuxiu@2"]
        self.assertEqual(p["audit"]["parsers"]["kuxiu_chargers@2"], R.parser_fingerprint("kuxiu_chargers"))
        self.assertFalse({"gen.gan", "gen.form_factor", "gen.product_line", "pd.protocols", "id.msrp_us", "in.rating", "out.ports"} & set(p["match"]["keys"]))
        old = act["claim/mfr-chargers-structured@4"]["audit"]["parsers"]
        self.assertEqual(old["ugreen_chargers@3"], R.parser_fingerprint("shopify_chargers"), "shopify_chargers unchanged: approved @4 still holds")
        self.assertEqual(R.SOURCES["kuxiu-us-chargers"]["module"], "kuxiu_chargers")


if __name__ == "__main__":
    unittest.main()
