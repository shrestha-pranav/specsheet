"""A2-home2 2026-12-01: Feit / Govee / Kasa / Wyze bulb pages and SwitchBot robot vacuums. Pure fixtures, no network.

  python3 -m unittest tests.test_a2_home2_r14
"""
import gzip, json, sys, unittest
from pathlib import Path

CODE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CODE / "crawler" / "adapters"))
import _contract as C  # noqa: E402
import feit_bulbs as F  # noqa: E402
import maker_bulbs as M  # noqa: E402
import switchbot_robovac as SB  # noqa: E402
import yaml  # noqa: E402


def snap(src, url):
    return C.Snapshot("sha256:" + "0" * 64, C.Ref(src, "k", url, {}), 200, "2026-12-01T00:00:00Z", url, {})


def val(pr, key):
    return [(c["value"], c.get("conditions")) for c in pr.claims if c["key"] == key]


def feit(tags, title="5W (40W Replacement) Color Changing A19 Smart Bulb", sku="A1940CLRGBWFIL/AG/RP", ptype="LED WI-FI SMART BULBS"):
    rec = {"id": 1, "handle": "h", "title": title, "product_type": ptype, "tags": tags, "variants": [{"sku": sku}]}
    return F.parse_bundle(snap("feit-us-bulbs", "https://www.feit.com/products/h"), {"product": rec, "tags": tags})


BASE = ["Product Category:BULBS", "Brightness (Lumens):450", "Bulb Shape:A19", "Bulb Base Type:E26", "Color Accuracy (CRI):90", "Dimmable:Yes",
        "Energy Used (Wattage):5", "Life Hours:15000", "Pack Quantity:1", "Wattage Equivalent:40", "Smart", "Technology:LED"]


class Feit(unittest.TestCase):
    def test_identity_and_core_claims(self):
        pr = feit(BASE + ["Color Temperature:2700-6500"])
        key = [i for i in pr.identifiers if i["role"] == "key"]
        self.assertEqual([(i["scheme"], i["value"], i["issuer"]) for i in key], [("mfr_model", "A1940CLRGBWFIL/AG/RP", "feit_electric")])
        self.assertEqual(val(pr, "light.lumens"), [(450, {"lumens_basis": "maker_rated"})])
        self.assertEqual(val(pr, "power.watts"), [(5, None)])
        self.assertEqual(val(pr, "form.shape"), [("a19", None)])
        self.assertEqual(val(pr, "smart.color"), [("full_color", None)])

    def test_color_lumens_never_written(self):
        pr = feit(BASE + ["Color Temperature:2700-6500"])
        self.assertEqual(val(pr, "light.lumens_color_max"), [])

    def test_single_cct_is_a_condition_and_a_claim(self):
        pr = feit(BASE + ["Color Temperature:3000"], title="Soft white A19 Wi-Fi bulb")
        self.assertEqual(val(pr, "light.lumens")[0][1], {"lumens_basis": "maker_rated", "cct_k": 3000})
        self.assertEqual(val(pr, "light.cct_k"), [(3000, None)])
        self.assertEqual(val(pr, "smart.color"), [("fixed_white", None)])

    def test_cct_list_is_min_max(self):
        pr = feit(BASE + ["Color Temperature:3000|4500|6500"], title="Selectable white")
        self.assertEqual((val(pr, "light.cct_min_k"), val(pr, "light.cct_max_k")), ([(3000, None)], [(6500, None)]))
        self.assertEqual(val(pr, "smart.color"), [("tunable_white", None)])

    def test_bound_and_non_numbers_write_nothing(self):
        pr = feit([t for t in BASE if "CRI" not in t and "Lumens" not in t] + ["Color Accuracy (CRI):80+", "Brightness (Lumens):varies"])
        self.assertEqual(val(pr, "light.cri"), [])
        self.assertEqual(val(pr, "light.lumens"), [])

    def test_non_smart_has_no_smart_claims_and_pack_count(self):
        tags = [t for t in BASE if t != "Smart"] + ["Pack Quantity:4"]
        pr = feit([t for t in tags if t != "Pack Quantity:1"], ptype="LED DIMMABLE", sku="OM60/DIM/927CA/4")
        self.assertEqual(val(pr, "smart.connected"), [])
        self.assertEqual(val(pr, "gen.pack_count"), [(4, None)])

    def test_not_a_bulb_is_an_absence(self):
        pr = feit(["Product Category:FIXTURES"])
        self.assertTrue(pr.absences and not pr.claims)

    def test_pack_dedupe_rule(self):
        self.assertEqual(F.single_sku("OM60/RGBW/CA/AG/4"), "OM60/RGBW/CA/AG")
        self.assertIsNone(F.single_sku("OM60"))
        self.assertEqual(F.ccts("2700-6500"), [2700, 6500])
        self.assertEqual(F.ccts("warm"), [])


def govee_page(rows):
    r = "".join(f'<div class="w-full flex"><div class="w-[50%] md:w-[30%] flex font-normal">{k}</div><div class="w-[50%] md:w-[70%] flex-1 font-light">{v}</div></div>'
                for k, v in rows)
    return f'<title>Govee A19 Smart LED Light Bulbs E26 1000 Lumens | Govee US</title><div id="product_specification">{r}</div>'


GOVEE = [("Model", "H6006"), ("Light Color", "Multicolor"), ("Bulb Shape Size", "A19"), ("Bulb Base", "E26"), ("Wattage", "9 watts"), ("Color Temperature", "6500 Kelvin"),
         ("Light Output Maximum", "1000 lumens"), ("Color Rendering Index", "90"), ("White Brightness", "1000 lumens"), ("Connectivity Protocol", "Bluetooth, Wi-Fi")]


class Govee(unittest.TestCase):
    def setUp(self):
        self.pr = M.GoveeBulbs.__new__(M.GoveeBulbs).parse_page(snap("govee-us-bulbs", "https://us.govee.com/products/x"), govee_page(GOVEE))

    def test_model_row_is_identity_and_white_brightness_wins(self):
        self.assertEqual([i["value"] for i in self.pr.identifiers if i["role"] == "key"], ["H6006"])
        self.assertEqual(val(self.pr, "light.lumens"), [(1000, {"lumens_basis": "maker_rated"})])

    def test_single_cct_on_a_colour_bulb_is_not_written(self):
        self.assertEqual((val(self.pr, "light.cct_k"), val(self.pr, "smart.color")), ([], [("full_color", None)]))
        self.assertEqual(val(self.pr, "smart.protocols"), [(["bluetooth", "wifi"], None)])

    def test_no_colour_lumens_claim(self):
        self.assertEqual(val(self.pr, "light.lumens_color_max"), [])

    def test_model_must_look_like_a_model(self):
        rows = [("Model", "Lorem ipsum")] + GOVEE[1:]
        pr = M.GoveeBulbs.__new__(M.GoveeBulbs).parse_page(snap("govee-us-bulbs", "https://us.govee.com/products/x"), govee_page(rows))
        self.assertTrue(pr.absences and not pr.claims)


class Wyze(unittest.TestCase):
    def test_lumen_range_top_is_maker_max_and_sku_stem(self):
        page = ('<div class="metafield-rich_text_field"><h3>Wyze Bulb Color Specs</h3><h3>Lumens</h3><ul><li>30-1100</li></ul><h3>Color Temperature</h3>'
                '<ul><li>1800K - 6500K</li></ul><h3>Power</h3><ul><li>12 watts</li></ul><h3>Color Rendering Index</h3><ul><li>90+</li></ul></div>')
        a = M.WyzeBulbs.__new__(M.WyzeBulbs)
        ref = C.Ref("wyze-us-bulbs", "wyze-bulb-color", "https://www.wyze.com/products/wyze-bulb-color", {"skus": ["SVB-WLPA19C2PK", "SVB-WLPA19C2PK-X2"]})
        self.assertEqual(a.model(page, a.rows(page), ref), "WLPA19C")
        pr = a.parse_page(C.Snapshot("sha256:" + "0" * 64, ref, 200, "2026-12-01T00:00:00Z", ref.url, {}), page)
        self.assertEqual(val(pr, "light.lumens"), [(1100, {"lumens_basis": "maker_max"})])
        self.assertEqual(val(pr, "light.cri"), [])             # '90+' is a bound
        self.assertEqual(val(pr, "light.cct_max_k"), [(6500, None)])

    def test_two_different_sku_stems_mint_nothing(self):
        a = M.WyzeBulbs.__new__(M.WyzeBulbs)
        ref = C.Ref("wyze-us-bulbs", "k", "u", {"skus": ["SVB-WLPA19C2PK", "SVB-WLPBR30C-2"]})
        self.assertIsNone(a.model("", [], ref))


class Kasa(unittest.TestCase):
    def test_typical_lumens_and_range(self):
        rows = {"Typical Lumen Output": "850 lm", "Color Temperature": "2500K-9000K (adjustable via app and cloud)", "Typical Color Rendering Index": "≥90",
                "Input Power (actual Power Draw In Watts)": "8.8 W", "Lamp Base": "E26", "Equivalent Wattage": "60W"}
        page = "<title>Kasa Smart Light Bulb Multicolor KL130 | Kasa</title>" + "".join(
            f'<div class="specification-item-title">{k} </div><div class="specification-item-description"><p>{v}</p></div>' for k, v in rows.items())
        a = M.KasaBulbs.__new__(M.KasaBulbs)
        pr = a.parse_page(snap("kasa-us-bulbs", "https://www.kasasmart.com/us/products/smart-lighting/kasa-smart-light-bulb-multicolor-kl130"), page)
        self.assertEqual([i["value"] for i in pr.identifiers if i["role"] == "key"], ["KL130"])
        self.assertEqual(val(pr, "light.lumens"), [(850, {"lumens_basis": "maker_rated"})])
        self.assertEqual((val(pr, "light.cct_min_k"), val(pr, "light.cct_max_k"), val(pr, "light.cri")), ([(2500, None)], [(9000, None)], []))


SB_HTML = ('<table><tr><th class="A1"><span>Size</span></th><th class="B1"><span>248 × 248 × 98.5 mm</span></th></tr>'
           '<tr><th class="A2"><span>Main Unit Weight</span></th><th class="B2"><span>2.3 kg</span></th></tr>'
           '<tr><th class="A3"><span>Charging station</span></th><th class="B3"><span>4.2 kg</span></th></tr>'
           '<tr><th class="A4"><span>Max Suction Power</span></th><th class="B4"><span>6000Pa</span></th></tr>'
           '<tr><th class="A5"><span>Battery</span></th><th class="B5"><span>3200 mAh</span></th></tr>'
           '<tr><th class="A6"><span>Mobile Base Weight</span></th><th class="B6"><span>4 kg</span></th></tr></table>')


class SwitchBot(unittest.TestCase):
    def bundle(self, html):
        p = {"title": "SwitchBot K11+", "handle": "switchbot-robot-vacuum-k11", "product_type": "HOUSEHOLD ROBOT", "variants": [{"sku": "810150544862"}]}
        return SB.parse_bundle(snap("switchbot-us-robovac", "https://us.switch-bot.com/products/switchbot-robot-vacuum-k11"), {"products": [p], "html": html})

    def test_rows_read_and_mobile_base_is_not_a_dock(self):
        pr = self.bundle(SB_HTML)
        self.assertEqual(val(pr, "clean.suction_pa")[0][0], 6000)
        self.assertEqual(val(pr, "bat.capacity_mah")[0][0], 3200)
        self.assertEqual(val(pr, "phys.dock_weight_g")[0][0], 4200)
        self.assertEqual(len(val(pr, "phys.dock_weight_g")), 1)

    def test_no_table_is_an_absence_not_a_guess(self):
        pr = self.bundle("<p>marketing only: 10,000Pa</p>")
        self.assertTrue(pr.absences and not pr.claims)
        self.assertEqual([i["value"] for i in pr.identifiers if i["role"] == "key"], ["SwitchBot K11 Plus"])

    def test_accessories_and_kits_are_not_models(self):
        for t in ("SwitchBot K20+ Pro Patrol Kit", "S Series Main Brush", "S20 and K11+ Cleaning Combo", "SwitchBot K Series Cordless Vacuum"):
            self.assertIsNone(SB.model_of({"title": t, "product_type": "HOUSEHOLD ROBOT", "variants": [{"sku": "x"}]}), t)
        self.assertEqual(SB.model_of({"title": "SwitchBot K20+ Pro", "product_type": "HOUSEHOLD ROBOT", "variants": [{"sku": "x"}]}), "K20+ Pro")


class Policies(unittest.TestCase):
    """Invariants only (never the real approval snapshot): the new policies are pending, or approved with by + at; colour lumens stay out."""
    def test_new_policies(self):
        d = yaml.safe_load((CODE / "data" / "decisions" / "policies.yaml").read_text())
        ps = {p["id"]: p for p in d["claim_policies"]}
        for pid in ("claim/light-bulbs-makers@2", "claim/mfr-robovac-switchbot@1"):
            p = ps[pid]
            a = p["approval"]
            self.assertTrue(a["state"] == "pending" or (a["state"] == "approved" and a.get("by") and a.get("at")), pid)
            keys = p["match"]["keys"]
            allk = {k for v in (keys.values() if isinstance(keys, dict) else [keys]) for k in v}
            self.assertNotIn("light.lumens_color_max", allk)
            self.assertTrue(p["match"]["source_ids"] and p["match"]["extractors"])


if __name__ == "__main__":
    unittest.main()
