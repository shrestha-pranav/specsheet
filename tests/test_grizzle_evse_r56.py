"""r56 Grizzl-E EV charger maker overlay (crawler/adapters/grizzle_evse.py). Pure synthetic fixtures (invented model codes).
  python3 -I tests/test_grizzle_evse_r56.py
"""
import html as H, json, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

import yaml

CODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE / "crawler" / "adapters"))
sys.path.insert(0, str(CODE / "scripts"))
import _contract as C  # noqa: E402
import grizzle_evse as A  # noqa: E402
import normalize as N  # noqa: E402
import registry as R  # noqa: E402

ROWS = {"Model number": "ZQ-100", "Connector": "Type 1 (SAE J1772); NACS", "Plug type": "Hardwire Only", "Protection": "UL Type 4 Indoor/Outdoor Rating",
        "Certifications": "UL E000000", "Smart function": "Wi-Fi (2.4 GHz); Mobile Application", "Output cable length": "25ft (7.6m)"}


def variant(model="ZQ-100", options=("J1772", "Black"), title="Invented Black", sku="OTHER-SKU"):
    return {"sku": sku, "title": title, "metadata": {"model_number": model}, "options": [{"value": o} for o in options]}


UL = " UL Tested and Certified."     # the wording found on the live Classic page


def page(rows=ROWS, variants=None, desc="Invented charger." + UL, handle="grizzl-e-zq", extra=""):
    prod = {"id": "prod_X", "handle": handle, "title": "Invented 40", "description": desc,
            "variants": variants if variants is not None else [variant()]}
    flight = json.dumps('9:["$",{"product":%s}]' % json.dumps(prod, separators=(",", ":")))
    trs = "".join('<div data-testid="spec-row"><span class="a">%s</span><span class="b">%s</span></div>' % (H.escape(k), H.escape(v))
                  for k, v in rows.items())
    return "<script>self.__next_f.push([1,%s])</script>%s%s" % (flight, trs, extra)


def parse(htm, key="ZQ-100"):
    ref = C.Ref(A.SOURCE, key, A.BASE + "grizzl-e-zq", {})
    return A.parse_text(C.Snapshot("sha256:x", ref, 200, "2026-12-31T00:00:00Z", ref.url, {}), htm)


def values(pr):
    return {c["key"]: c["value"] for c in pr.claims}


def plug_page(desc="Invented charger." + UL, options=("NEMA 14-50",), plug="NEMA 14-50, NEMA 6-50", title="Invented"):
    return page(rows=dict(ROWS, **{"Plug type": plug}), variants=[variant(options=options, title=title)], desc=desc)


class Parse(unittest.TestCase):
    def test_stated_values(self):
        pr = parse(page())
        self.assertEqual(values(pr), {"evse.connector": ["j1772"], "evse.cable_length_ft": 25, "evse.enclosure_rating": "UL Type 4",
                                      "cert.safety_mark": ["ul"], "conn.wifi": True, "evse.installation": ["hardwired"]})
        self.assertEqual([(i["scheme"], i["value"], i["issuer"]) for i in pr.identifiers], [("mfr_model", "ZQ-100", "grizzl_e")])

    def test_ul_mark_needs_stated_wording(self):
        for said, want in (("UL Tested and Certified.", ["ul"]), ("UL Listed.", ["ul"]), ("Certified by UL.", ["ul"]),
                           ("This charger is UL/cUL certified.", ["cul", "ul"])):
            self.assertEqual(values(parse(page(desc="Invented charger. " + said)))["cert.safety_mark"], want, said)
        for said in ("", "UL E000000.", "Not UL Listed.", "UL Listed cable.", "UL certification pending.", "Optional UL Listed adapter."):
            rows = dict(ROWS, Certifications="UL/cUL E000000, Energy Star")
            self.assertNotIn("cert.safety_mark", values(parse(page(desc="Invented charger. " + said, rows=rows))), said)

    def test_joins_on_model_number_not_sku(self):
        for v in (variant(model="ZQ-100X"), variant(model="OTHER", sku="ZQ-100"), variant(model="ZQ-10")):
            pr = parse(page(variants=[v]))
            self.assertEqual((pr.claims, pr.identifiers), ([], []))
        self.assertEqual(parse(page(handle="grizzl-e-other")).claims, [])
        self.assertEqual(parse("<html></html>").claims, [])

    def test_connector_is_the_variants_own(self):
        both = [variant(options=("J1772",)), variant(model="ZQ-200", options=("NACS",))]
        self.assertEqual(values(parse(page(variants=both)))["evse.connector"], ["j1772"])
        self.assertNotIn("evse.connector", values(parse(page(variants=[variant(options=("Black",))]))), "order choice = unknown")
        single = page(rows=dict(ROWS, Connector="Type 1 (SAE J1772)"), variants=[variant(options=("Black",))])
        self.assertEqual(values(parse(single))["evse.connector"], ["j1772"])
        self.assertNotIn("evse.connector", values(parse(page(variants=[variant(), variant(options=("NACS",))]))), "variants disagree")

    def test_plug(self):
        v = values(parse(plug_page()))
        self.assertEqual((v["evse.installation"], v["evse.input_plug"]), (["plug_in"], ["nema_14_50"]))
        self.assertEqual(values(parse(plug_page(options=("Black",), plug="NEMA 6-50")))["evse.input_plug"], ["nema_6_50"])
        for htm in (plug_page(options=("Black",)), plug_page(plug="NEMA 6-50"), plug_page(plug="NEMA 14-50 (includes 4 adapters)"),
                    plug_page(plug="NEMA 14-50 or NEMA 6-50"), plug_page(desc="Ships with a NEMA 6-50P cord."), plug_page(desc="")):
            self.assertNotIn("evse.installation", values(parse(htm)))
            self.assertNotIn("evse.input_plug", values(parse(htm)))

    def test_table_bound_to_its_printed_model_number(self):
        both = [variant(options=("NACS",), model="ZQ-100N"), variant()]
        htm = page(rows=dict(ROWS, **{"Model number": "ZQ-100N"}), variants=both)
        self.assertEqual(values(parse(htm)), {"evse.connector": ["j1772"], "cert.safety_mark": ["ul"]})
        self.assertIn("evse.cable_length_ft", values(parse(htm, "ZQ-100N")))
        none = page(rows={k: v for k, v in ROWS.items() if k != "Model number"}, variants=[variant(options=())])
        self.assertEqual(values(parse(none)), {"cert.safety_mark": ["ul"]})

    def test_product_wide_wifi_sentence_needs_no_table(self):
        said = "Invented charger. Connect to Wi-Fi to manage charging from your phone: set schedules."
        both = [variant(options=("NACS",), model="ZQ-100N"), variant()]
        rows = dict(ROWS, **{"Model number": "ZQ-100N"})
        self.assertEqual(values(parse(page(rows=rows, variants=both, desc=said))), {"evse.connector": ["j1772"], "conn.wifi": True})
        for desc in (said + " Optional module.", "Connect to Wi-Fi to manage charging from your phone with the adapter.",
                     "Does not Connect to Wi-Fi to manage charging from your phone.", "Extends charger Wi-Fi range."):
            self.assertNotIn("conn.wifi", values(parse(page(rows=rows, variants=both, desc=desc))), desc)
        self.assertNotIn("conn.wifi", values(parse(page(rows=rows, variants=both + [variant(model="Y", title="Optional")], desc=said))))

    def test_hardwired_wording_vetoes_a_plug(self):
        for htm in (plug_page(desc="This charger is hardwired only."), plug_page(desc="Hard-wired unit."), plug_page(title="Invented Hardwire")):
            v = values(parse(htm))
            self.assertNotIn("evse.installation", v)
            self.assertNotIn("evse.input_plug", v)

    def test_hedge_in_a_sibling_variant_title_vetoes(self):
        sib = variant(model="ZQ-200", title="Optional adapter")
        self.assertNotIn("evse.installation", values(parse(page(variants=[variant(), sib]))))
        htm = page(rows=dict(ROWS, **{"Plug type": "NEMA 14-50"}), variants=[variant(options=("NEMA 14-50",)), sib])
        self.assertNotIn("evse.input_plug", values(parse(htm)))

    def test_whole_text_hedge_veto(self):
        for word in ("Optional cord.", "Black or white.", "Not for DC.", "Adapter sold separately.", "Choose your plug."):
            for htm in (plug_page(desc="Invented charger. " + word), page(desc="Invented charger. " + word), plug_page(title=word),
                        page(variants=[variant(title=word)])):
                v = values(parse(htm))
                self.assertNotIn("evse.installation", v, word)
                self.assertNotIn("evse.input_plug", v, word)
        self.assertNotIn("evse.installation", values(parse(page(desc="Works with a NEMA 14-50 outlet."))), "hardwired vs a plug mention")

    def test_silence_is_unknown(self):
        self.assertEqual(values(parse(page(rows={}, variants=[variant(options=())], desc="Invented charger."))), {})
        rows = {"Protection": "Rugged Type", "Certifications": "UL 2594", "Smart function": "No Internet Connection",
                "Output cable length": "18-25ft", "Plug type": "Hardwire available"}
        self.assertEqual(values(parse(page(rows=rows, variants=[variant(options=())], desc="Invented charger."))), {})
        card = '<a>Other charger, UL Type 4, Wi-Fi, NEMA 14-50</a>'
        self.assertEqual(values(parse(page(rows={}, variants=[variant(options=())], desc="Invented charger.", extra=card))), {})


class Discover(unittest.TestCase):
    def test_exact_model_number_on_own_variants(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        p = mock.patch.object(C, "ROOT", Path(tmp.name)); p.start(); self.addCleanup(p.stop)
        d = Path(tmp.name) / "raw" / A.ES_SOURCE; d.mkdir(parents=True)
        hints = [{"brand": "grizzl_e", "model": "ZQ-100", "pattern": False}, {"brand": "grizzl_e", "model": "ZQ-300", "pattern": False},
                 {"brand": "grizzl_e", "model": "ZQ-2##", "pattern": True}, {"brand": "zorvex", "model": "ZK9", "pattern": False}]
        (d / "discovery.json").write_text(json.dumps({"refs": [{"key": h["model"], "hints": h} for h in hints]}))
        pages = {A.SITEMAP: "<loc>https://grizzl-e.com/sitemap/1.xml</loc>",
                 "https://grizzl-e.com/sitemap/1.xml": f"<loc>{A.BASE}grizzl-e-zq</loc><loc>{A.BASE}mountingkit</loc>"
                                                       "<loc>https://grizzl-e.com/ca/products/grizzl-e-ca</loc>",
                 A.BASE + "grizzl-e-zq": page(variants=[variant(), variant(model="ZQ-300X")], extra="ZQ-300")}
        net = mock.Mock()
        net.get.side_effect = lambda u, delay: mock.Mock(status_code=200, text=pages[u])
        out = A.GrizzleEvse().discover(None, net)
        self.assertEqual([(r.key, r.url) for r in out.refs], [("ZQ-100", A.BASE + "grizzl-e-zq")])
        self.assertEqual((out.complete, out.checkpoint["missing"]), (True, ["ZQ-300"]))
        net.get.side_effect = lambda u, delay: "robots"
        self.assertFalse(A.GrizzleEvse().discover(None, net).complete)


class Wiring(unittest.TestCase):
    def test_profile_and_pending_policy(self):
        prof = yaml.safe_load((CODE / "research" / "ev-chargers" / "spec-profile.yaml").read_text())
        specs = {s["key"]: s for s in prof["specs"]}
        emitted = parse(page()).claims + parse(plug_page()).claims
        for c in emitted:
            self.assertTrue(N.normalise(specs[c["key"]], c, N.units(prof))[0], c["key"])
            for v in c["value"] if isinstance(c["value"], list) else []:
                self.assertIn(v, specs[c["key"]]["enum"], c["key"])
        pol = {p["id"]: p for p in yaml.safe_load((CODE / "data" / "decisions" / "policies.yaml").read_text())["claim_policies"]}
        p = pol["claim/mfr-evse-grizzle@1"]
        self.assertEqual(set(p["match"]["keys"][A.SOURCE]), {c["key"] for c in emitted})
        self.assertEqual(p["audit"]["parsers"], {A.ADAPTER: R.parser_info(A.SOURCE)["fingerprint"]})


if __name__ == "__main__":
    unittest.main()
