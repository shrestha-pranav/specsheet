"""r58 Wallbox EV charger maker overlay (crawler/adapters/wallbox_evse.py). Pure synthetic fixtures (invented model codes).
  python3 -I tests/test_wallbox_evse_r58.py
"""
import json, sys, tempfile, types, unittest
from pathlib import Path
from unittest import mock

import yaml

CODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE / "crawler" / "adapters"))
sys.path.insert(0, str(CODE / "scripts"))
import _contract as C  # noqa: E402
import wallbox_evse as A  # noqa: E402
import normalize as N  # noqa: E402
import registry as R  # noqa: E402
import source_policy as SP  # noqa: E402

PAGE = "https://wallbox.com/en_us/pulsar-plus-ev-charger"
PDF = "https://d1lnencgr7glws.cloudfront.net/wp-content/uploads/2000/01/0/Wallbox_Datasheet_PulsarPlus_NA_ZZ.pdf"
KEY, OTHER = "ZQB-U-1-6-C-002", "ZQA-U-1-6-C-002"      # ZQB = the prefix the general table names
GENERAL = {"Product": "Pulsar Plus", "Model": "ZQB", "Cable Length": "25ft",
           "Environmental rating": "Indoor & Outdoor: NEMA Type 4 per UL 50E", "Connectivity": "WiFi, Bluetooth"}
ELECTRICAL = {"Charging Power": ("9.6 kW", "11.5 kW"), "Connection type": ("NEMA 14-50 or hardwired", "Hardwired"),
              "Connector type": ("SAE J1772 Type 1 and NACS",), "Electrical safety": ("UL Certification (NRTL) UL 2594 - UL 2231",)}
LEGEND = """     Part Number Structure
                     C E G
                  A B D F

          PN: ZQX-U-X-X-N-XX2

     A    Model          ZQA / ZQB     Pulsar Plus North America

     B    Output         U             25ft

                         1             Type 1
     C    EVC
                         T             NACS

                         5             9.6 kW
     D    Power
                         6             11.5 kW

                         C             Hardwired
     E    Version
                         N             NEMA 14-50P

     F    Custom         XX            Custom

     G    Color          2             Black


usceptible to changes.
"""


def cols(general=(), electrical=(), legend=LEGEND):
    g, e = dict(GENERAL, **dict(general)), dict(ELECTRICAL, **dict(electrical))
    return ("General Specifications\n" + "".join(f"{k}      {v}\n\n" for k, v in g.items() if v) + "www.support.wallbox.com      x\n",
            "   Electrical Specifications\n" + "".join(f"   {k}      {'      '.join(v)}\n\n" for k, v in e.items() if v) + "   Dimensions\n",
            legend)


def parse(c=None, key=KEY, page=PAGE):
    ref = C.Ref(A.SOURCE, key, PDF, {"page": page} if page else {})
    return A.parse_text(C.Snapshot("sha256:x", ref, 200, "2027-01-01T00:00:00Z", PDF, {}), c or cols())


def values(pr):
    return {c["key"]: c["value"] for c in pr.claims}


FULL = {"evse.connector": ["j1772"], "evse.cable_length_ft": 25, "evse.installation": ["hardwired"],
        "evse.enclosure_rating": "NEMA Type 4", "cert.safety_mark": ["ul"], "conn.wifi": True}
PN_ONLY = {k: FULL[k] for k in ("evse.connector", "evse.cable_length_ft", "evse.installation")}


class Decode(unittest.TestCase):
    def test_every_segment_must_be_listed(self):
        t = A.part_table(LEGEND)
        d = A.decode("ZQA-U-T-5-N-XY2", t)
        self.assertEqual({k: v[1] for k, v in d.items() if k != "model"},
                         {"output": "25ft", "connector": "NACS", "power": "9.6 kW", "version": "NEMA 14-50P", "color": "Black"})
        for bad in ("ZQC-U-1-6-C-002", "ZQA-V-1-6-C-002", "ZQA-U-2-6-C-002", "ZQA-U-1-7-C-002", "ZQA-U-1-6-D-002", "ZQA-U-1-6-C-003",
                    "ZQA-U-1-6-C-02", "ZQA-U-1-6-C-002-X", "ZQA-U-1-6-C", "ZQA-*1-1-6-C-*2", "ZQAX-U-1-6-C-002"):
            self.assertIsNone(A.decode(bad, t), bad)

    def test_ambiguous_or_missing_table(self):
        self.assertIsNone(A.part_table(LEGEND.replace("PN: ZQX-U-X-X-N-XX2", "")))
        self.assertIsNone(A.part_table(LEGEND.replace("ZQX-U-X-X-N-XX2", "ZQX-U-X-X-XX2")))
        self.assertIsNone(A.part_table(""))
        pr = parse(cols(legend=LEGEND.replace("PN: ", "")))
        self.assertEqual((pr.claims, pr.identifiers, pr.sources), ([], [], []))


    def test_ambiguous_code_drops_the_model(self):
        one = "                         1             Type 1\n"
        for other in ("NACS", "Type 2"):
            legend = LEGEND.replace(one, one + one.replace("Type 1", other))
            self.assertIsNone(A.decode(KEY, A.part_table(legend)), other)
            pr = parse(cols(legend=legend))
            self.assertEqual((pr.claims, pr.identifiers), ([], []), other)
        self.assertEqual(parse(cols(legend=LEGEND.replace("Type 1", "Type 2"))).claims, [], "unsupported meaning")
        self.assertIsNone(A.part_table(LEGEND.replace("     C    EVC\n", "")), "a code in no labelled block")

    def test_wrapped_qualifier_is_part_of_the_cell(self):
        row = "                         C             Hardwired\n     E    Version\n"
        note = " " * 39 + "(optional)\n"
        for legend in (LEGEND.replace(row, row.replace("Hardwired\n", "Hardwired\n" + note)),
                       LEGEND.replace(row, row.replace("Hardwired\n", "Hardwired\n\n" + note))):
            self.assertNotIn("evse.installation", values(parse(cols(legend=legend))), legend)
        for at in (39, 25):       # two cells: never a new code / meaning pair, wherever it starts
            for gap in ("", "\n"):
                two = gap + " " * at + "(optional)      [1]\n"
                legend = LEGEND.replace(row, row.replace("Hardwired\n", "Hardwired\n" + two))
                self.assertNotEqual(legend, LEGEND)
                self.assertNotIn("evse.installation", values(parse(cols(legend=legend))), (at, gap))
        g, e, legend = cols()
        line = "   Connection type      NEMA 14-50 or hardwired      Hardwired\n"
        self.assertIn(line, e)
        for gap in ("", "\n"):
            wrapped = e.replace(line, line + gap + " " * 40 + "(optional)\n")
            self.assertNotIn("evse.installation", values(parse((g, wrapped, legend))))
            safety = "UL Certification (NRTL) UL 2594 - UL 2231\n"
            self.assertNotIn("cert.safety_mark", values(parse((g, e.replace(safety, safety + gap + " " * 25 + "pending\n"), legend))))
            wifi = "WiFi, Bluetooth\n"
            self.assertNotIn("conn.wifi", values(parse((g.replace(wifi, wifi + gap + "        (optional)\n"), e, legend))))


    def test_qualifier_across_a_blank_line_under_another_segment(self):
        row = "     B    Output         U             25ft\n"
        legend = LEGEND.replace(row, row + "\n" + " " * 24 + "(optional)      [1]\n")
        self.assertNotEqual(legend, LEGEND)
        self.assertEqual(parse(cols(legend=legend)).claims, [])

    def test_unknown_line_anywhere_in_a_table(self):
        base = cols()
        for n, (first, last) in enumerate((("General Specifications", "www."), ("Electrical Specifications", "Dimensions"),
                                           ("Part Number Structure", "usceptible"))):
            lines = base[n].splitlines()
            a = next(i for i, x in enumerate(lines) if x.strip() == first)
            b = next(i for i, x in enumerate(lines) if x.strip().startswith(last))
            for at in range(a + 1, b + 1):
                for said in ("*", "(optional)      [1]", "Cable sold separately", " " * 30 + "see note"):
                    c = list(base)
                    c[n] = "\n".join(lines[:at] + [said] + lines[at:]) + "\n"
                    self.assertEqual(values(parse(tuple(c))), {}, (n, at, said))
        for n in range(3):                  # a missing end line = no claims
            c = list(base)
            c[n] = c[n].rstrip("\n").rsplit("\n", 1)[0] + "\n"
            self.assertEqual(parse(tuple(c)).claims, [], n)


    def test_rejected_cable_and_model_rows_do_not_free_the_legend_cable(self):
        g, e, legend = cols()
        for label in ("Cable Length      25ft\n", "Model      ZQB\n"):
            self.assertIn(label, g)
            g = g.replace(label, label + " " * 24 + "(optional)\n")
        self.assertEqual(parse((g, e, legend)).claims, [])
        self.assertEqual(parse(cols(general={"Cable length": "18ft"})).claims, [], "two differing cable rows")

    def test_only_the_exact_known_wraps_are_accepted(self):
        g, e, legend = cols()
        for label, rest in sorted(A.WRAPPED):
            in_general = label in A.GENERAL[3]
            text, pad, end = (g, "", "www.") if in_general else (e, "   ", "   Dimensions")
            def sheet(under, more=()):
                block = f"{pad}{under}      x\n" + "".join(f"{' ' * 30}{x}\n" for x in (*rest, *more)) + "\n"
                new = text.replace(end, block + end)
                return (new, e, legend) if in_general else (g, new, legend)
            self.assertEqual(values(parse(sheet(label))), FULL, (label, rest))
            self.assertEqual(values(parse(sheet(label, ("(optional)",)))), {}, (label, rest))
            self.assertEqual(values(parse(sheet("Color" if in_general else "EMC"))), {}, (label, rest))


class Parse(unittest.TestCase):
    def test_bound_model(self):
        pr = parse()
        self.assertEqual(values(pr), FULL)
        self.assertEqual([(i["scheme"], i["value"], i["issuer"]) for i in pr.identifiers], [("mfr_model", KEY, "wallbox")])
        self.assertEqual(pr.sources[0]["linked_from"], PAGE)
        self.assertEqual(parse(page=None).claims, [])

    def test_table_rows_bound_to_printed_model(self):
        self.assertEqual(values(parse(key=OTHER)), PN_ONLY)
        for general in ({"Model": ""}, {"Model": "ZQA / ZQB"}, {"Product": "Pulsar Max"}):
            self.assertEqual(values(parse(cols(general=general))), PN_ONLY, general)

    def test_connector_and_plug_follow_the_code(self):
        v = values(parse(key="ZQB-U-T-5-N-002"))
        self.assertEqual((v["evse.connector"], v["evse.installation"], v["evse.input_plug"]), (["nacs"], ["plug_in"], ["nema_14_50"]))
        self.assertEqual(values(parse(key="ZQB-U-1-5-C-002"))["evse.installation"], ["hardwired"])

    def test_connection_type_must_agree(self):
        for key, electrical in (("ZQB-U-1-6-N-002", {}),       # 48 A is hardwired only
                                (KEY, {"Connection type": ("NEMA 14-50 or hardwired", "Hardwired (optional)")}),
                                ("ZQB-U-1-5-N-002", {"Connection type": ("NEMA 14-50 adapter sold separately", "Hardwired")}),
                                (KEY, {"Connection type": ("Hardwired",)}), (KEY, {"Charging Power": ()})):
            v = values(parse(cols(electrical=electrical), key=key))
            self.assertNotIn("evse.installation", v, (key, electrical))
            self.assertNotIn("evse.input_plug", v, (key, electrical))

    def test_hedged_or_other_cells_give_nothing(self):
        for label, said, key in (("Connectivity", "WiFi (optional), Bluetooth", "conn.wifi"), ("Connectivity", "Bluetooth", "conn.wifi"),
                                 ("Environmental rating", "NEMA Type 4 optional", "evse.enclosure_rating"),
                                 ("Cable Length", "18ft", "evse.cable_length_ft")):
            self.assertNotIn(key, values(parse(cols(general={label: said}))), said)
        for said in ("UL 2594", "UL Certification pending", "UL E000000"):
            self.assertNotIn("cert.safety_mark", values(parse(cols(electrical={"Electrical safety": (said,)}))), said)
        self.assertNotIn("evse.connector", values(parse(cols(electrical={"Connector type": ()}))))
        self.assertNotIn("evse.installation", values(parse(cols(legend=LEGEND.replace("Hardwired", "Hardwired or plug")))))

    def test_wifi_is_plus_only(self):
        legend = LEGEND.replace("Pulsar Plus", "Pulsar Pro")
        v = values(parse(cols(general={"Product": "Pulsar Pro"}, legend=legend)))
        self.assertEqual((v.get("evse.enclosure_rating"), v.get("conn.wifi")), ("NEMA Type 4", None))


class Discover(unittest.TestCase):
    def test_decoded_concrete_models_and_one_download(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        p = mock.patch.object(C, "ROOT", Path(tmp.name)); p.start(); self.addCleanup(p.stop)
        d = Path(tmp.name) / "raw" / A.ES_SOURCE; d.mkdir(parents=True)
        hints = [{"brand": "wallbox", "model": OTHER, "pattern": False}, {"brand": "wallbox", "model": KEY, "pattern": False},
                 {"brand": "wallbox", "model": "ZQB-U-9-6-C-002", "pattern": False}, {"brand": "wallbox", "model": "ZQB-*1-1-6-C-*2", "pattern": True},
                 {"brand": "zorvex", "model": "ZK9", "pattern": False}]
        (d / "discovery.json").write_text(json.dumps({"refs": [{"key": h["model"], "hints": h} for h in hints]}))
        pages = {A.SITEMAP: f"<loc>{PAGE}</loc><loc>https://wallbox.com/en_us/supernova-fast-ev-charger</loc>",
                 PAGE: f'<a href="{PDF}">x</a>', PDF: "%PDF synthetic"}
        net = mock.Mock()
        net.get.side_effect = lambda u, delay: types.SimpleNamespace(status_code=200, text=pages[u], content=pages[u].encode())
        ad = A.WallboxEvse()
        ad.columns = lambda path: cols()
        out = ad.discover(None, net)
        self.assertEqual([(r.key, r.url, r.hints["page"]) for r in out.refs], [(OTHER, PDF, PAGE), (KEY, PDF, PAGE)])
        self.assertEqual((out.complete, out.checkpoint["missing"]), (True, ["ZQB-U-9-6-C-002"]))
        for ref in out.refs:
            snap = ad.fetch(ref, None, net)
            self.assertEqual(values(ad.parse(snap, ad.store, None))["evse.connector"], ["j1772"])
        self.assertEqual([c.args[0] for c in net.get.call_args_list].count(PDF), 1)
        net.get.side_effect = lambda u, delay: "robots"
        self.assertFalse(ad.discover(None, net).complete)


class Wiring(unittest.TestCase):
    def test_linked_document_takes_the_maker_disposition(self):
        pol = SP.load()
        self.assertTrue(pol.disposition(PDF, PAGE)["free"])
        self.assertFalse(pol.disposition(PDF)["free"])

    def test_profile_and_pending_policy(self):
        prof = yaml.safe_load((CODE / "research" / "ev-chargers" / "spec-profile.yaml").read_text())
        specs = {s["key"]: s for s in prof["specs"]}
        emitted = parse().claims + parse(key="ZQB-U-T-5-N-002").claims
        for c in emitted:
            self.assertTrue(N.normalise(specs[c["key"]], c, N.units(prof))[0], c["key"])
            for v in c["value"] if isinstance(c["value"], list) else []:
                self.assertIn(v, specs[c["key"]]["enum"], c["key"])
        pol = {p["id"]: p for p in yaml.safe_load((CODE / "data" / "decisions" / "policies.yaml").read_text())["claim_policies"]}
        p = pol["claim/mfr-evse-wallbox@1"]
        self.assertEqual(set(p["match"]["keys"][A.SOURCE]), {c["key"] for c in emitted})
        self.assertEqual(p["audit"]["parsers"], {A.ADAPTER: R.parser_info(A.SOURCE)["fingerprint"]})


if __name__ == "__main__":
    unittest.main()
