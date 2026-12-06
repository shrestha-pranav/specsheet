"""r13 A2-pwr (team/reports/2026-12-01-A2-pwr.md): shopify_pwr_r13 adapters for makers flipped to crawl agent by source-policy 2026-12-01.2
(OtterBox, Nimble, LENTION chargers; Dabbsson, FOSSiBOT stations). Synthetic fixtures only; shopify_chargers / shopify_powerstations stay byte-identical
so the approved @4 / @10 policy pins hold. Stored-snapshot checks skip when raw/ is absent.

  python3 -m unittest tests.test_a2_pwr_r13
"""
import sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "crawler" / "adapters"))
import yaml  # noqa: E402
import _contract as C  # noqa: E402
import shopify_pwr_r13 as R13  # noqa: E402
import registry as R  # noqa: E402

OTTER = '''<ul class="specification-list"> <li> <p class="product-key-feature-title">Output:</p> <div><ul class="metafield-single_line_text_field-array"><li class="metafield-single_line_text_field">45W</li></ul></div> </li>
<li> <p class="product-key-feature-title">Number of Ports:</p> <div><span class="metafield-single_line_text_field">1</span></div> </li> </ul> </div> </div>'''

DABB = '''<div class="product-spec-box-container"><h2>Specifications</h2><h3>General</h3><div class="spec-cell"> <div class="spec-title">Model</div> <div class="spec-value">DBS1000 Pro</div> </div>
<div class="spec-cell"> <div class="spec-title">Weight</div> <div class="spec-value">34.39lb/15.6kg</div> </div><h3>Input</h3><div class="spec-cell"> <div class="spec-title">AC Input</div> <div class="spec-value">120V, 1200W</div> </div>
<div class="spec-cell"> <div class="spec-title">AC + Solar Input</div> <div class="spec-value">1700W</div> </div></div>'''


def V(sku, title="Default"):
    return {"sku": sku, "title": title}


class Chargers(unittest.TestCase):
    def test_spec_ul_becomes_table(self):
        t = R13._spec_ul(OTTER)
        self.assertIn("<th>Output</th><td>45W</td>", t)
        self.assertIn("<th>Number of Ports</th><td>1</td>", t)

    def test_otterbox_identity_is_part_number_and_abstains_when_ambiguous(self):
        o = R13.OtterboxChargers()
        self.assertEqual(o.model_of({}, ["77-000777"], "", "")[0], "77-000777")
        self.assertIsNone(o.model_of({}, ["77-000765", "77-000766"], "", "")[0], "two part numbers and no printed model name: no entity")

    def test_nimble(self):
        n = R13.NimbleChargers()
        self.assertEqual(n.model_of({}, ["NB-AL-PD45W-1C-14378"], "", "")[0], "NB-AL-PD45W-1C-14378")
        self.assertIsNone(n.model_of({}, ["NB-AL-PD20W-1C-GRY_FAKE"], "", "")[0])
        self.assertTrue(n.keep({"title": "WALLY Stretch 45W Wall Charger", "product_type": "cell-phone-wall-chargers"}))
        self.assertFalse(n.keep({"title": "WALLY Pro 20 Portable Wall Charger", "product_type": "Wall Charger"}), "power-bank hybrid")
        self.assertFalse(n.keep({"title": "CHAMP Portable Charger", "product_type": "Portable Charger"}))

    def test_lention(self):
        self.assertEqual(R13.LentionChargers().model_of({}, [], "LENTION 60W USB C Wall Charger (SW600U)", "")[0], "SW600U")
        self.assertIsNone(R13.LentionChargers().model_of({}, [], "LENTION 60W USB C Wall Charger", "")[0])


class Stations(unittest.TestCase):
    def test_dabbsson_rows_skip_combined_input_and_read_printed_model(self):
        d = R13.DabbssonStations()
        blocks, why = d.blocks(DABB, {}, "Dabbsson DBS1000 Pro Portable Power Station")
        self.assertIsNone(why)
        rows = blocks[0][1]
        self.assertEqual(rows["General / Model"], "DBS1000 Pro")
        self.assertNotIn("Input / AC + Solar Input", rows, "AC+solar is not the AC input rating")
        model, w, unit, pkg = d.identity({"variants": [V("USOWDBS1000PRO-B-US001"), V("USOWDBS1000PRO-420S-B-US001", "DBS1000 Pro + 420W Solar Panel")]}, "", blocks)
        self.assertEqual(model, "DBS1000 PRO")
        self.assertEqual([v["sku"] for v in unit], ["USOWDBS1000PRO-B-US001"])

    def test_dabbsson_keep(self):
        d = R13.DabbssonStations()
        self.assertTrue(d.keep({"title": "Dabbsson DBS1000 Pro Portable Power Station | 1024Wh, 2000W"}))
        self.assertFalse(d.keep({"title": "Dabbsson DBS1000 Pro Solar Generators"}))
        self.assertFalse(d.keep({"title": "Dabbsson DBS1300 x2 + Free Parallel Connector Power Station"}))
        self.assertFalse(d.keep({"title": "Dabbsson DBS2000B Expandable Battery | 2048Wh"}))

    def test_fossibot_us_variant_only(self):
        f = R13.FossibotStations()
        m, why, unit, pkg = f.identity({"variants": [V("EUF1800", "EU Version"), V("USF1800", "US Version")]}, "", [])
        self.assertEqual(m, "F1800")
        m, why, unit, pkg = f.identity({"variants": [V("USF2400-Green", "US Version / Green"), V("USF2400-Black", "US Version / Black"), V("EUF2400-Black", "EU Version / Black")]}, "", [])
        self.assertEqual(m, "F2400", "colour suffix stripped, one model")
        m, why, unit, pkg = f.identity({"variants": [V("EUF7200", "EU Version")]}, "", [])
        self.assertIsNone(m, "EU-only listing mints nothing")

    def test_fossibot_market_split_cell_dropped(self):
        page = ('<div data-section-type="product-tech-specs"><h4 class="uk-text-bold x">OUTPUT</h4>'
                '<span class="uk-h5 uk-text-bold uk-margin-remove uk-text-break"> AC Outlet: </span></div><div class="uk-width-expand"> <span class="uk-text-break">EU Model(3 x AC) US Model(2 x AC)</span>'
                '<h4 class="uk-text-bold x">BATTERY INFO</h4>'
                '<span class="uk-h5 uk-text-bold uk-margin-remove uk-text-break"> Capacity: </span></div><div class="uk-width-expand"> <span class="uk-text-break">1,024Wh</span>')
        blocks, why = R13.FossibotStations().blocks(page, {}, "x")
        rows = blocks[0][1] if blocks else {}
        self.assertNotIn("OUTPUT / AC Outlet", rows)
        self.assertEqual(rows.get("BATTERY INFO / Capacity"), "1,024Wh")


class Wiring(unittest.TestCase):
    def test_registry(self):
        for sid, cat in (("otterbox-us-chargers", "chargers"), ("nimble-us-chargers", "chargers"), ("lention-us-chargers", "chargers"),
                         ("dabbsson-us-stations", "power-stations"), ("fossibot-us-stations", "power-stations")):
            self.assertEqual(R.SOURCES[sid]["module"], "shopify_pwr_r13")
            self.assertEqual(R.SOURCES[sid]["category"], cat)
            self.assertEqual(R.adapter_for(sid).source_id, sid) if hasattr(R, "adapter_for") else None

    def test_old_modules_untouched(self):
        d = yaml.safe_load((ROOT / "data" / "decisions" / "policies.yaml").read_text())
        act = {x["id"]: x for x in d["claim_policies"]}
        self.assertEqual(act["claim/mfr-chargers-structured@4"]["audit"]["parsers"]["ugreen_chargers@3"], R.parser_fingerprint("shopify_chargers"))
        self.assertEqual(act["claim/mfr-power-stations-structured@10"]["audit"]["parsers"]["bluetti_stations@9"], R.parser_fingerprint("shopify_powerstations"))

    def test_policy_invariant(self):
        d = yaml.safe_load((ROOT / "data" / "decisions" / "policies.yaml").read_text())
        for p in d["claim_policies"]:
            if p["id"] in ("claim/mfr-chargers-r13@2", "claim/mfr-power-stations-r13@2"):
                ap = p["approval"]
                self.assertTrue(ap["state"] == "pending" or (ap["state"] == "approved" and ap.get("by") and ap.get("at")))
                fp = p["audit"]["parsers"]
                for k, v in fp.items():
                    self.assertEqual(v, R.parser_fingerprint("shopify_pwr_r13"), k)
                self.assertFalse({"gen.form_factor", "id.msrp_us", "gen.gan"} & {k for ks in p["match"]["keys"].values() for k in ks})


if __name__ == "__main__":
    unittest.main()
