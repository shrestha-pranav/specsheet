"""r53 printers adapter: ENERGY STAR t2v6-g4nf (crawler/adapters/energystar_printers.py). Pure synthetic fixtures (invented brands / model
codes, no source copies, no stored data), no network (the Socrata fetch is mocked with a tiny synthetic page).

  python3 -m unittest tests.test_printers_r53
"""
import json, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

CODE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CODE / "crawler" / "adapters"))
import _contract as C  # noqa: E402
import energystar_appliances as E  # noqa: E402
import energystar_printers as A  # noqa: E402
import registry as R  # noqa: E402
import yaml  # noqa: E402

UNIT = {"pd_id": "9300001", "markets": "United States, Canada", "date_qualified": "2025-05-06T00:00:00.000", "brand_name": "Zorvex",
        "model_name": "Inkwell 40", "model_number": "ZK4000", "product_type": "Multifunction Devices (MFD)",
        "marking_technology": "Electro-photographic (EP)", "color_capability": "Color", "size_format": "Standard",
        "automatic_duplex_output_capable": "Yes", "professional_imaging_product": "No", "monochrome_product_speed_ipm_or_mppm": "37",
        "typical_electricity_consumption_tec_kwh_wk": "0.43", "power_in_sleep_w": "0.9", "power_in_standby_w": "0.07",
        "default_delay_time_to_sleep_minutes": "4", "upc": "810000000012;810000000013;81000000023;810000000000"}
PAT = dict(UNIT, pd_id="9300003", brand_name="Vextra", model_number="VX9##2(#=A-Z,0-9) USB+Ethernet", upc="810000000029")
NUMBERS = ("print.speed_mono_ipm", "energy.tec_kwh_week", "power.sleep_w", "power.off_w", "power.sleep_delay_min")


def snap(h):
    url = "https://data.energystar.gov/resource/x.json"
    return C.Snapshot("sha256:" + "0" * 64, C.Ref("energystar-printers", f"{h['brand']}|{h['model']}", url, h), 200, "2026-12-31T00:00:00Z", url, {})


def parse(rows, model=None, pattern=False):
    model = model or rows[0]["model_number"]
    h = {"brand": A.primary_brand_id(rows[0]["brand_name"]), "model": model, "pattern": pattern, "pd_ids": [r["pd_id"] for r in rows]}
    return A.EnergyStarPrinters().parse_rows(snap(h), h, rows)


def claims(pr):
    return {c["key"]: c for c in pr.claims}


class Printers(unittest.TestCase):
    def test_registration_and_parser_ids(self):
        self.assertEqual(R.SOURCES["energystar-printers"]["category"], "printers")
        self.assertEqual(R.parser_info("energystar-printers")["parser"], A.ADAPTER)
        self.assertEqual(E.ADAPTER, "energystar_appliances@1", "shared module untouched (its fingerprint is pinned by approved policies)")
        self.assertEqual({x["method"]["extractor"] for x in parse([UNIT]).claims}, {A.ADAPTER})
        self.assertEqual({x["method"]["extractor"] for x in parse([PAT], "VX9##2", True).claims}, {A.PATTERN_EXTRACTOR})

    def test_values_and_upcs(self):
        pr = parse([UNIT])
        c = claims(pr)
        keys = ("config.device_type", "print.technology", "print.color", "print.size_format", "print.auto_duplex", "config.professional", *NUMBERS)
        self.assertEqual([c[k]["value"] for k in keys], ["mfd", "laser", "color", "standard", "included", False, 37, 0.43, 0.9, 0.07, 4])
        self.assertEqual(c["power.sleep_w"]["conditions"], {"test_procedure": "es_imaging_v3"})
        self.assertEqual(sorted(i["value"] for i in pr.identifiers if i["scheme"] == "gtin"), ["00081000000023", "00810000000012"],
                         "11-digit zero restored; bad check digit and truncated code dropped")
        self.assertIn("Inkwell 40", [a["text"] for a in pr.aliases])
        self.assertNotIn("Label Printer", [a["text"] for a in parse([dict(UNIT, model_name="Label Printer")]).aliases])

    def test_placeholders_and_page_speed(self):
        c = claims(parse([dict(UNIT, typical_electricity_consumption_tec_kwh_wk="0", power_in_sleep_w="0.00", power_in_standby_w="0",
                               default_delay_time_to_sleep_minutes="0", monochrome_product_speed_ipm_or_mppm="1", color_capability="")]))
        for k in (*NUMBERS, "print.color"):
            self.assertNotIn(k, c, k)
        for change in ({"size_format": "Small"}, {"marking_technology": "Direct Thermal (DT)"}, {"marking_technology": "Impact"},
                       {"marking_technology": "N/A (Scanner)"}):
            self.assertNotIn("print.speed_mono_ipm", claims(parse([dict(UNIT, **change)])), change)

    def test_model_cells_patterns_and_brands(self):
        self.assertEqual(A.model_cells("ZC11A201## (#=A-Z,a-9,+,-,Blank)"), [("ZC11A201##", True)])
        self.assertEqual(A.model_cells("ZC31A##3(#=A-Z,0-9) Serial+USB+Ethernet"), [("ZC31A##3", True)])
        self.assertEqual(A.model_cells("ZC45t-XX (X = A-Z)"), [("ZC45t-XX", True)])
        for cell in ("6180-***", "ZF900-Q30*II", "ZF15000c/B"):
            self.assertEqual(A.model_cells(cell), [(cell, True)], cell)
        self.assertEqual(A.model_cells("Zeos C3070 (Model-CPS-2TM)"), [("Zeos C3070 (Model-CPS-2TM)", False)])
        self.assertEqual(A.model_cells("ZD220, ZD221. ZD320"), [("ZD220", False), ("ZD221", False), ("ZD320", False)])
        self.assertEqual(A.model_cells("Zc\ufffd 01038"), [])
        self.assertEqual(A.primary_brand_id("HP Inc."), "hp")
        pr = parse([dict(UNIT, brand_name="Zorvex, Quillon", additional_model_information="ZK4000M; ZK4000Q,810000000012,Same as basic model,30ppm")])
        self.assertIn("Quillon ZK4000", [a["text"] for a in pr.aliases])
        self.assertEqual(sorted(a["text"] for a in pr.aliases if a["kind"].startswith("model_")), ["ZK4000M", "ZK4000Q"])

    def test_multi_model_cell_and_shared_filing(self):
        cell = "ZK700, ZK701"
        c = claims(parse([dict(UNIT, model_number=cell)], "ZK701"))
        self.assertEqual([(c[k]["status"], "value" in c[k]) for k in NUMBERS], [("unknown", False)] * 5)
        self.assertEqual(c["print.technology"]["value"], "laser")
        own = dict(UNIT, pd_id="9300010", model_number="ZK701", power_in_sleep_w="")
        shared = dict(UNIT, pd_id="9300011", model_number=cell, power_in_sleep_w="5.5")
        for rows in ([own, shared], [shared, own]):
            c = claims(parse(rows, "ZK701"))
            self.assertNotIn("power.sleep_w", c)
            self.assertEqual(c["print.speed_mono_ipm"]["value"], 37)

    def test_rejected_sibling_still_shared(self):
        # Codex r53 P2: a sibling over the 60-char limit is dropped from model_cells, but the filing still names two models
        cell = "ZK700; Zed 800 Printer with External 900 Print Server and Finishing Unit"
        self.assertEqual([m for m, _ in A.model_cells(cell)], ["ZK700"])
        pr = parse([dict(UNIT, model_number=cell)], "ZK700")
        c = claims(pr)
        self.assertEqual([(c[k]["status"], "value" in c[k]) for k in NUMBERS], [("unknown", False)] * 5)
        self.assertEqual([i for i in pr.identifiers if i["scheme"] == "gtin"], [], "UPCs on a shared filing name none of its models")

    def test_pattern_transfer_canada_and_scope(self):
        pr = parse([PAT], "VX9##2", True)
        self.assertEqual([i for i in pr.identifiers if i["scheme"] in ("gtin", "mfr_model")], [])
        for k in (*NUMBERS, "print.auto_duplex", "config.professional"):
            self.assertIn(k, pr.fingerprints["non_transfer_keys"], k)
        self.assertNotIn("print.technology", pr.fingerprints["non_transfer_keys"])
        pr = parse([dict(UNIT, markets="Canada")])
        self.assertEqual(pr.claims, [])
        self.assertIn("Canada-only", pr.absences[0]["reason"])

    def test_keys_in_profile_category_and_policy_wiring(self):
        prof = yaml.safe_load((CODE / "research" / "printers" / "spec-profile.yaml").read_text())
        keys = {s["key"] for s in prof["specs"]}
        emitted = {f[1] for f in A.FIELDS} | {"gen.is_pattern", "cert.es_date", "cert.energy_star"}
        self.assertLessEqual(emitted, keys)
        self.assertLessEqual(set(A.PATTERN_KEYS), emitted)
        for s in prof["specs"]:
            self.assertEqual(bool(s.get("conditions")), "basis_conditions" in s, s["key"])
        meta = yaml.safe_load((CODE / "research" / "printers" / "category.yaml").read_text())
        self.assertEqual(meta["es_patterns"], {"source": "energystar-printers"})
        self.assertLessEqual(set(meta["columns"]), keys)
        pol = {p["id"]: p for p in yaml.safe_load((CODE / "data" / "decisions" / "policies.yaml").read_text())["claim_policies"]}
        fp = R.parser_info("energystar-printers")["fingerprint"]
        for pid, ext, want in (("claim/printers-energystar@1", A.ADAPTER, emitted),
                               ("claim/printers-es-pattern@1", A.PATTERN_EXTRACTOR, set(A.PATTERN_KEYS))):
            self.assertEqual(pol[pid]["match"]["extractors"], [ext])
            self.assertEqual(set(pol[pid]["match"]["keys"]["energystar-printers"]), want)
            self.assertEqual(pol[pid]["audit"]["parsers"], {A.ADAPTER: fp})


ROWS = [
    dict(UNIT, pd_id="9400001"),
    dict(UNIT, pd_id="9400002", brand_name="ZORVEX", power_in_sleep_w="1.4"),
    dict(PAT, pd_id="9400003"),
    dict(UNIT, pd_id="9400004", model_number="ZK-C1", markets="Canada"),
    dict(UNIT, pd_id="9400005", model_number="SUMMIT"),
    dict(UNIT, pd_id="9400006", model_number="ZS100", product_type="Scanners"),
    dict(UNIT, pd_id="9400007", model_number="ZM200", product_type="Mailing Machines"),
    dict(UNIT, pd_id="9400008", product_type="Scanners", power_in_sleep_w="9.9"),
]


class DiscoverPath(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        p = mock.patch.object(C, "ROOT", Path(tmp.name)); p.start(); self.addCleanup(p.stop)
        self.urls = []

        def fake(store, ref, url, delay, ext, adapter, headers=None, store_body=True):
            self.urls.append(url)
            sha = store.put(json.dumps(ROWS).encode(), ext)
            s = C.Snapshot(sha, ref, 200, "2026-12-31T00:00:00Z", url, {})
            store.append(s, adapter, ext)
            return s, store.read(sha, ext)
        p = mock.patch.object(C, "http_snapshot", fake); p.start(); self.addCleanup(p.stop)
        self.a = A.EnergyStarPrinters()

    def test_discover_fetch_parse_grouping(self):
        d = self.a.discover(None, None)
        self.assertTrue(d.complete)
        self.assertIn("data.energystar.gov/resource/t2v6-g4nf.json", self.urls[0])
        cp = d.checkpoint
        self.assertEqual((cp["rows"], cp["out_of_scope_rows"], cp["rejected_model_cells"], cp["patterns"]), (8, 3, 1, 1))
        self.assertEqual(sorted(r.key for r in d.refs), ["vextra|VX9##2", "zorvex|ZK-C1", "zorvex|ZK4000"])
        out = {r.hints["model"]: self.a.parse(self.a.fetch(r, None, None), self.a.store, None) for r in d.refs}
        c = claims(out["ZK4000"])
        self.assertEqual((c["power.sleep_w"]["status"], c["print.speed_mono_ipm"]["value"]), ("unknown", 37), "disagreeing re-filing")
        self.assertEqual(out["ZK-C1"].claims, [])


if __name__ == "__main__":
    unittest.main()
