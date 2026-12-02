"""A2-hue r13: Philips Hue + WiZ US bulb pages (crawler/adapters/signify_bulbs.py). Pure fixtures, no network.

  python3 -m unittest tests.test_a2_hue_r13
"""
import json, re, sys, tempfile, unittest
from pathlib import Path

CODE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CODE / "crawler" / "adapters"))
import _contract as C  # noqa: E402
import signify_bulbs as S  # noqa: E402
import yaml  # noqa: E402

HUE_URL = "https://www.philips-hue.com/en-us/p/hue-white-and-color-ambiance-a19-e26-smart-bulb-75-w/046677563264"


def hue_page(rows, hl=("Up to 1055 lumens*", "White and color light")):
    secs = "".join(f"<section><h3>{g}</h3> <dl>" + "".join(f"<dt>{k}</dt> <dd>{v}</dd>" for k, v in kv) + "</dl></section>" for g, kv in rows)
    h = ",".join(f'{{icon:{{iconName:"about"}},alt:"",text:"{t}"}}' for t in hl)
    return f"<title>Hue White and color ambiance A19 - E26 smart bulb - 75 W | Philips Hue US</title>{secs}<script>x={{highlights:[{h}],a:1}}</script>"


HUE = [("Technical specifications", [("Lumen output at 4000K", "1,055"), ("Lumen output at 2700K", "806"), ("Fitting/cap", "E26")]),
       ("The bulb", [("Form factor", "A19"), ("Light output", "White and color light"), ("Lumen output", "1100 lm"), ("Wattage equivalent", "75 W")]),
       ("Light characteristics", [("Color temperature", "2000-6500 K"), ("Color rendering index (CRI)", "&ge;80"), ("CCT max lumen output", "4,000"),
                                  ("Total lumen output", "1,100")]),
       ("Power consumption", [("Power", "10.5 W"), ("Standby power consumption", "0.2 W")]),
       ("What's supported", [("Communication protocol", "Bluetooth, Zigbee"),
                             ("Compatibility with 3rd party systems", "Alexa, Google Home, Matter")]),
       ("Packaging dimensions and weight", [("EAN/UPC - product", "046677563264"), ("Material number (12NC)", "929002468703")])]


def wiz_page(specs, hl):
    sp = ",".join(f'{{specificationName:"{k}",valueList:[{",".join(json.dumps(x) for x in v)}],unit:"{u}"}}' for k, v, u in specs)
    h = ",".join(f'{{icon:{{iconName:"about"}},alt:"",text:"{t}"}}' for t in hl)
    return f"<title>Bulb 100W A19 E26 | WiZ</title><script>a={{highlights:[{h}],specificationList:[{sp}]}}</script>"


WIZ = [("Lamp shape", ["A19"], ""), ("Socket", ["E26"], ""), ("Dimmable", ["Yes"], ""), ("Light Color Category", ["Full color"], ""),
       ("Color temperature", ["2200-6500 K"], ""), ("Color rendering index (CRI)", ["90"], ""), ("Material number (12NC)", ["929004583106"], ""),
       ("EOC", ["640010"], ""), ("Product title", ["11.5A19/Wi-Fi BLE Color/922-65 6/1PF"], ""), ("Wattage", ["11.5"], "W"),
       ("Communication protocol", ["Bluetooth", "WiFi (2.4GHz)"], "")]


def snap(src, url):
    return C.Snapshot("sha256:" + "0" * 64, C.Ref(src, "k", url, {}), 200, "2026-11-27T00:00:00Z", url, {})


def claims(pr, key):
    return [c for c in pr.claims if c["key"] == key]


class Hue(unittest.TestCase):
    def setUp(self):
        self.pr = S.HueBulbs.__new__(S.HueBulbs).parse_page(snap("philips-hue-us-bulbs", HUE_URL), hue_page(HUE))

    def test_identity_is_the_stated_12nc(self):
        key = [i for i in self.pr.identifiers if i.get("role") == "key"]
        self.assertEqual([(i["scheme"], i["value"], i["issuer"]) for i in key], [("mfr_model", "929002468703", "philips")])
        g = [i for i in self.pr.identifiers if i["scheme"] == "gtin"]
        self.assertEqual(g[0]["package_level"], "package")

    def test_white_lumens_keep_cct_and_basis(self):
        got = sorted((c["value"], json.dumps(c.get("conditions"), sort_keys=True)) for c in claims(self.pr, "light.lumens"))
        self.assertEqual(got, [(1055, json.dumps({"cct_k": 4000, "lumens_basis": "maker_rated"}, sort_keys=True))],
                         "ONE headline figure (the highest per-CCT row): several bases with different values would resolve to unknown")
        cands = self.pr.fingerprints["lumen_candidates"]
        self.assertIn([3, 1100, {"lumens_basis": "maker_rated"}, "Lumen output: 1100 lm"], cands, "the unchosen figures stay as raw candidates")
        self.assertIn([4, 1055, {"lumens_basis": "maker_up_to"}, "highlight: Up to 1055 lumens*"], cands)
        self.assertEqual(claims(self.pr, "light.lumens_by_cct")[0]["value"], [{"cct_k": 2700, "lumens": 806}, {"cct_k": 4000, "lumens": 1055}])

    def test_traps(self):
        self.assertFalse(any(c["value"] == 4000 for c in claims(self.pr, "light.lumens")), "'CCT max lumen output: 4,000' is a CCT, not lumens")
        self.assertEqual(claims(self.pr, "light.lumens_color_max"), [], "'White and color light' is never a full-colour figure")
        self.assertEqual(claims(self.pr, "light.cri"), [], "'>=80' is a bound, not a rating")
        self.assertEqual(claims(self.pr, "smart.protocols")[0]["value"], ["bluetooth", "zigbee"], "Matter from the 3rd-party list is not a protocol")
        self.assertEqual(claims(self.pr, "smart.color")[0]["value"], "full_color")
        self.assertEqual((claims(self.pr, "light.cct_min_k")[0]["value"], claims(self.pr, "light.cct_max_k")[0]["value"]), (2000, 6500))
        self.assertEqual(claims(self.pr, "power.equiv_watts")[0]["value"], 75)
        self.assertEqual(claims(self.pr, "power.watts")[0]["value"], 10.5)

    def test_explicit_colour_row_is_read(self):
        rows = HUE + [("Technical specifications", [("Lumen output in color", "350")])]
        pr = S.HueBulbs.__new__(S.HueBulbs).parse_page(snap("philips-hue-us-bulbs", HUE_URL), hue_page(rows))
        self.assertEqual([c["value"] for c in claims(pr, "light.lumens_color_max")], [350])
        self.assertNotIn(350, [c["value"] for c in claims(pr, "light.lumens")])

    def test_lumen_output_at_cct_and_duplicates(self):
        rows = [("t", [("Lumen @4000K", "450"), ("Lumen output", "450 lm @ 4000K"), ("Material number (12NC)", "929003666601")])]
        pr = S.HueBulbs.__new__(S.HueBulbs).parse_page(snap("philips-hue-us-bulbs", HUE_URL), hue_page(rows, hl=()))
        self.assertEqual([(c["value"], c["conditions"]) for c in claims(pr, "light.lumens")], [(450, {"cct_k": 4000, "lumens_basis": "maker_rated"})])
        self.assertEqual(len({c["id"] for c in pr.claims}), len(pr.claims))

    def test_slug_contradiction_withholds_shape(self):
        url = "https://www.philips-hue.com/en-us/p/hue-white-ambiance-filament-g40-globe-e26-smart-bulb/046677563912"
        rows = [("b", [("Form factor", "G25"), ("Material number (12NC)", "929002980901")])]
        pr = S.HueBulbs.__new__(S.HueBulbs).parse_page(snap("philips-hue-us-bulbs", url), hue_page(rows, hl=()))
        self.assertEqual(claims(pr, "form.shape"), [])

    def test_no_12nc_mints_nothing(self):
        pr = S.HueBulbs.__new__(S.HueBulbs).parse_page(snap("philips-hue-us-bulbs", HUE_URL), hue_page([("t", [("Power", "9 W")])]))
        self.assertEqual((pr.identifiers, pr.claims), ([], []))

    def test_discovery_filter(self):
        self.assertTrue(S.keep(HUE_URL))
        for u in ("hue-white-and-color-ambiance-60w-a19-4pack-e26-smart-bulbs/1", "hue-white-and-color-ambiance-br30-e26-smart-bulb-2-pack/1",
                  "hue-white-and-color-ambiance-starter-kit-2-e26-smart-bulbs-60-w/1", "hue-white-and-color-ambiance-perifo-cylinder-spotlight/1",
                  "modern-bulb-bulb-60w-a19-e26-x2/1", "hue-dome-table-lamp-for-lightguide-bulbs-sage/1"):
            self.assertFalse(S.keep("https://x/en-us/p/" + u), u)


class Wiz(unittest.TestCase):
    def test_spec_list(self):
        url = "https://www.wizconnected.com/en-us/p/modern-bulb-bulb-100w-a19-e26/046677640019"
        pr = S.WizBulbs.__new__(S.WizBulbs).parse_page(snap("wiz-us-bulbs", url), wiz_page(WIZ, ["Full color smart bulb", "Up to 1550 @ 2700K lumens"]))
        self.assertEqual([i["value"] for i in pr.identifiers if i.get("role") == "key"], ["929004583106"])
        self.assertEqual([(c["value"], c["conditions"]) for c in claims(pr, "light.lumens")], [(1550, {"lumens_basis": "maker_up_to", "cct_k": 2700})],
                         "no rated row: the 'up to' highlight is the figure, qualified")
        self.assertEqual(claims(pr, "smart.color")[0]["value"], "full_color")
        self.assertEqual(claims(pr, "smart.protocols")[0]["value"], ["bluetooth", "wifi"])
        self.assertEqual(claims(pr, "light.cri")[0]["value"], 90)
        self.assertIs(claims(pr, "ctl.dimmable")[0]["value"], True)
        self.assertEqual(claims(pr, "light.lumens_color_max"), [])
        self.assertIn("640010", [a["text"] for a in pr.aliases])


class Binding(unittest.TestCase):
    def test_bind_only_unique_verbatim_12nc(self):
        with tempfile.TemporaryDirectory() as d:
            def es(name, issuer, model, aliases):
                r = {"identifiers": [{"scheme": "mfr_model", "value": model, "issuer": issuer, "role": "key"}],
                     "aliases": [{"text": a, "kind": "model_variant"} for a in aliases]}
                Path(d, name).write_text(json.dumps({"result": r}))
            es("a.json", "philips_hue", "9290011998B", ["929001199871", "461004"])
            es("b.json", "wiz", "9290023833A", ["929002383306", "603449"])
            es("c.json", "wiz", "9290023833B", ["929002383306", "603449"])
            es("d.json", "ge", "93128981", ["929000000001"])
            b = S.build_bind(d)
        self.assertEqual(b, {("philips", "929001199871"): "9290011998B"}, "listed on two filings = ambiguous; 6-digit EOCs never bind; other brands ignored")

    def test_bound_page_keys_on_the_es_model(self):
        old = dict(S.ES_BIND)
        try:
            S.ES_BIND.clear(); S.ES_BIND[("philips", "929002468703")] = "9290024687X"
            pr = S.HueBulbs.__new__(S.HueBulbs).parse_page(snap("philips-hue-us-bulbs", HUE_URL), hue_page(HUE))
        finally:
            S.ES_BIND.clear(); S.ES_BIND.update(old)
        self.assertEqual([i["value"] for i in pr.identifiers if i.get("role") == "key"], ["9290024687X"])
        self.assertIn(("x_signify_12nc", "929002468703"), [(i["scheme"], i["value"]) for i in pr.identifiers])

    def test_stem_is_proposal_config(self):
        cat = yaml.safe_load((CODE / "research" / "light-bulbs" / "category.yaml").read_text())
        rx = cat["stem"]["strip_regex"]
        self.assertEqual(re.sub(rx, "", "929002383306"), re.sub(rx, "", "9290023833A"))
        self.assertEqual(re.sub(rx, "", "9290023833"), "9290023833")


class Policy(unittest.TestCase):
    def test_policy_invariant_and_allowlist(self):
        pol = yaml.safe_load((CODE / "data" / "decisions" / "policies.yaml").read_text())
        p = next(x for x in pol["claim_policies"] if x["id"] == "claim/light-bulbs-signify@1")
        a = p["approval"]
        self.assertTrue(a["state"] == "pending" or (a["state"] == "approved" and a.get("by") and a.get("at")))
        self.assertEqual(sorted(p["match"]["source_ids"]), ["philips-hue-us-bulbs", "wiz-us-bulbs"])
        self.assertEqual(p["match"]["tiers"], ["manufacturer"])
        for src in p["match"]["source_ids"]:
            self.assertNotIn("light.lumens_color_max", p["match"]["keys"][src], "no full-colour figure is printed yet: not auto-accepted blind")


if __name__ == "__main__":
    unittest.main()
