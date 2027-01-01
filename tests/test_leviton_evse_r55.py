"""r55 Leviton EV charger maker overlay (crawler/adapters/leviton_evse.py). Pure synthetic fixtures (invented model codes).
  python3 -I tests/test_leviton_evse_r55.py
"""
import json, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

import yaml

CODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE / "crawler" / "adapters"))
sys.path.insert(0, str(CODE / "scripts"))
import _contract as C  # noqa: E402
import leviton_evse as A  # noqa: E402
import normalize as N  # noqa: E402
import registry as R  # noqa: E402

ROWS = [("Electrical Specifications", [("Voltage", "208/240 VAC")]),
        ("Mechanical Specifications", [("Cable Length", "18 ft. (5.5 m)"), ("Charge Connector Cord", "SAE J1772")]),
        ("Environmental Specifications", [("Enclosure Rating", "NEMA Type 3R")]),
        ("Standards and Certifications", [("UL Standards", "UL 2594, UL 62"), ("Listing Mark", "cETLus")])]
OTHER = '<div class="leviton-product-description related-product-description">Other charger, NEMA 14-50P Plug, HARDWIRED ONLY</div>'


SUPPLIED = "Invented charger, Includes bracket and pre-attached input cable with NEMA 14-50P Plug"


def page(sku="ZQ100", rows=ROWS, desc="Invented charger, HARDWIRED ONLY", crumb="EV Chargers", ld_url="https://leviton.com/products/zq100"):
    lis = "".join("<li><p>%s</p>%s</li>" % (s, "".join("<p>%s : %s</p>" % kv for kv in r)) for s, r in rows)
    ld = json.dumps({"@type": "IndividualProduct", "name": "Charger", "description": desc, "additionalType": ld_url})
    return ('<script type="application/ld+json">%s</script><a class="cmp-breadcrumb__item-link" href="https://leviton.com/x">%s</a>'
            '<h1 class="cmp-title__text">Level 2 Charger</h1><div class="leviton-pd-skuid"><h2 class="cmp-title__text">%s</h2></div>'
            '<ul class="leviton-product-tech-specs">%s</ul>%s' % (ld, crumb, sku, lis, OTHER))


def parse(html, key="ZQ100"):
    ref = C.Ref(A.SOURCE, key, "https://leviton.com/products/" + key.lower(), {})
    return A.parse_text(C.Snapshot("sha256:x", ref, 200, "2026-12-31T00:00:00Z", ref.url, {}), html)


def values(pr):
    return {c["key"]: c["value"] for c in pr.claims}


def rows_with(label, value):
    return [(s, [(k, value if k == label else v) for k, v in r]) for s, r in ROWS]


class Parse(unittest.TestCase):
    def test_stated_values(self):
        pr = parse(page())
        self.assertEqual(values(pr), {"evse.connector": ["j1772"], "evse.cable_length_ft": 18, "evse.enclosure_rating": "NEMA Type 3R",
                                      "cert.safety_mark": ["cetl", "etl"], "evse.supply_voltage": ["208v", "240v"],
                                      "evse.installation": ["hardwired"]})
        self.assertEqual([(i["scheme"], i["value"], i["issuer"]) for i in pr.identifiers], [("mfr_model", "ZQ100", "leviton")])

    def test_plug_variant_and_upc(self):
        rows = ROWS + [("General Information", [("Nema", "14-50P"), ("UPC", "810000000012")])]
        pr = parse(page(rows=rows, desc=SUPPLIED))
        v = values(pr)
        self.assertEqual((v["evse.installation"], v["evse.input_plug"]), (["plug_in"], ["nema_14_50"]))
        self.assertEqual([i["value"] for i in pr.identifiers if i["scheme"] == "gtin"], ["00810000000012"])
        both = values(parse(page(rows=rows, desc=SUPPLIED + ". HARDWIRED ONLY")))  # 'HARDWIRED ONLY' and a plug: contradiction = neither
        self.assertNotIn("evse.installation", both)
        self.assertNotIn("evse.input_plug", both)

    def test_description_bound_to_exact_model(self):
        for url in ("https://leviton.com/products/zq100-2", "https://leviton.com/products/zq10", None):
            for desc in ("Invented charger, HARDWIRED ONLY", SUPPLIED):
                v = values(parse(page(desc=desc, ld_url=url)))
                self.assertNotIn("evse.installation", v, url)
                self.assertNotIn("evse.input_plug", v, url)

    def test_only_an_affirmative_supplied_plug(self):
        self.assertEqual(values(parse(page(desc=SUPPLIED)))["evse.input_plug"], ["nema_14_50"])
        table = ROWS + [("General Information", [("Nema", "14-50P")])]
        for desc in ("Available with NEMA 14-50P Plug or NEMA 6-50P Plug", "Optional NEMA 14-50P Plug adapter sold separately",
                     "Does not include a pre-attached input cable with NEMA 14-50P Plug", "Optional pre-attached cable with NEMA 14-50P Plug",
                     "Includes input cable with NEMA 14-50P Plug or NEMA 6-50P Plug", "Includes cable with NEMA 14-50P Plug, sold separately",
                     "Includes cable with NEMA 14-50P Plug adapter", SUPPLIED + ". Also available with NEMA 6-50P Plug",
                     SUPPLIED + ". Includes a second cord with NEMA 6-50P Plug"):
            for rows in (ROWS, table):
                v = values(parse(page(desc=desc, rows=rows)))
                self.assertNotIn("evse.installation", v, desc)
                self.assertNotIn("evse.input_plug", v, desc)
        cable = "Includes cable with NEMA 14-50P Plug"
        for desc in (cable + ", optional accessory sold separately", "Includes cable with NEMA 6-50P plug (optional)",
                     "Includes cable with NEMA 14-50P plug not included", "NEMA 6-50P plug (optional)", "NEMA 14-50P plug not included",
                     cable + ", Wi-Fi, sold separately", cable + " (sold separately)", cable + ". Sold separately",
                     cable + "; cable sold separately", cable + ", Optional RFID Control; cable sold separately",
                     SUPPLIED + ", Optional RFID Control", SUPPLIED + ". Choose either",
                     cable + ", Optional RFID Control sold separately", "Does not include a 3 ft. input cable with NEMA 14-50P Plug"):
            for rows in (ROWS, table):
                v = values(parse(page(desc=desc, rows=rows)))
                self.assertNotIn("evse.installation", v, desc)
                self.assertNotIn("evse.input_plug", v, desc)
        for desc in ("Not HARDWIRED ONLY", "Optionally HARDWIRED ONLY", "HARDWIRED ONLY or plug", "HARDWIRED ONLY. Not HARDWIRED ONLY"):
            self.assertNotIn("evse.installation", values(parse(page(desc=desc))), desc)

    def test_any_hedge_vetoes_hardwired_too(self):
        self.assertNotIn("evse.installation", values(parse(page(desc="Optional card control. HARDWIRED ONLY"))))

    def test_silence_is_unknown(self):
        v = values(parse(page(desc="Invented charger", rows=[ROWS[0]])))
        self.assertEqual(v, {"evse.supply_voltage": ["208v", "240v"]}, "related-product cards are never read")
        v = values(parse(page(rows=rows_with("Listing Mark", "Pending"))))
        self.assertNotIn("cert.safety_mark", v, "a UL standards list is not a mark")
        self.assertNotIn("evse.connector", values(parse(page(rows=rows_with("Charge Connector Cord", "SAE J1772 or other")))))
        self.assertNotIn("evse.cable_length_ft", values(parse(page(rows=rows_with("Cable Length", "18-25 ft.")))))
        self.assertEqual(values(parse(page(rows=rows_with("Cable Length", "25 ft. x2"))))["evse.cable_length_ft"], 25)

    def test_wrong_page(self):
        for html in (page(sku="ZQ100-2"), page(crumb="Power Strips")):
            pr = parse(html)
            self.assertEqual((pr.claims, pr.identifiers), ([], []))


class Discover(unittest.TestCase):
    def test_exact_slug_intersection(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        p = mock.patch.object(C, "ROOT", Path(tmp.name)); p.start(); self.addCleanup(p.stop)
        d = Path(tmp.name) / "raw" / A.ES_SOURCE; d.mkdir(parents=True)
        hints = [{"brand": "leviton", "model": "ZQ100", "pattern": False}, {"brand": "leviton", "model": "ZQ100-2", "pattern": False},
                 {"brand": "leviton", "model": "ZQ2##", "pattern": True}, {"brand": "zorvex", "model": "ZK9", "pattern": False}]
        (d / "discovery.json").write_text(json.dumps({"refs": [{"key": h["model"], "hints": h} for h in hints]}))
        xml = "".join(f"<loc>https://leviton.com/products/{s}</loc>" for s in ("zq100", "zq100-2x", "zk9", "zq2##"))
        net = mock.Mock()
        net.allowed.return_value = True
        net.s.get.return_value = mock.Mock(status_code=200, text=xml)
        out = A.LevitonEvse().discover(None, net)
        self.assertEqual([(r.key, r.url) for r in out.refs], [("ZQ100", "https://leviton.com/products/zq100")])
        self.assertEqual(out.checkpoint["missing"], ["ZQ100-2"])
        self.assertGreater(net.s.get.call_args.kwargs["timeout"], 60)
        net.allowed.return_value = False
        self.assertFalse(A.LevitonEvse().discover(None, net).complete)


class Wiring(unittest.TestCase):
    def test_profile_and_pending_policy(self):
        prof = yaml.safe_load((CODE / "research" / "ev-chargers" / "spec-profile.yaml").read_text())
        specs = {s["key"]: s for s in prof["specs"]}
        emitted = parse(page()).claims + parse(page(rows=ROWS + [("G", [("Nema", "14-50P")])], desc="x")).claims
        for c in emitted:
            self.assertTrue(N.normalise(specs[c["key"]], c, N.units(prof))[0], c["key"])
            for v in c["value"] if isinstance(c["value"], list) else []:
                self.assertIn(v, specs[c["key"]]["enum"], c["key"])
        pol = {p["id"]: p for p in yaml.safe_load((CODE / "data" / "decisions" / "policies.yaml").read_text())["claim_policies"]}
        p = pol["claim/mfr-evse-leviton@1"]
        self.assertEqual(set(p["match"]["keys"][A.SOURCE]), {c["key"] for c in emitted})
        self.assertEqual(p["audit"]["parsers"], {A.ADAPTER: R.parser_info(A.SOURCE)["fingerprint"]})


if __name__ == "__main__":
    unittest.main()
