"""r51 ceiling fan adapter: ENERGY STAR 2te3-nmxp (crawler/adapters/energystar_ceilingfans.py). Pure synthetic fixtures (invented brands / model
codes, no source copies, no stored data), no network (the Socrata fetch is mocked with a tiny synthetic page).

  python3 -m unittest tests.test_ceilingfans_r51
"""
import json, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

CODE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CODE / "crawler" / "adapters"))
import _contract as C  # noqa: E402
import energystar_appliances as E  # noqa: E402
import energystar_ceilingfans as A  # noqa: E402
import registry as R  # noqa: E402
import yaml  # noqa: E402

UNIT = {"pd_id": "9100001", "markets": "United States, Canada", "date_qualified": "2025-05-06T00:00:00.000", "brand_name": "Zorvex, Inc.",
        "model_name": "Breezewell", "model_number": "ZF52-7", "product_type": "Standard Fan with Light Kit", "indoor_outdoor": "Indoor Ceiling Fan",
        "ceiling_fan_size_diameters_in_inches": "52.0", "ceiling_fan_efficiency_cfm_w": "181.5", "fan_power_consumption_low_speed_w": "3.1",
        "fan_power_consumption_high_speed_w": "27.4", "fan_power_consumption_standby_w": "0.0", "light_output_lumens": "1420",
        "total_input_power_watts": "17.0", "color_quality_cri": "91", "correlated_color_temperature_kelvin": "3000K,2700K",
        "light_kit_dimmability": "Yes", "connected_functionality": "No", "communication_standard_media_network_layer": "Wi-Fi,Bluetooth",
        "ceiling_fan_features": "Occupancy sensor", "meets_most_efficient_criteria": "No", "upc": "810000000012;810000000013"}
FAN = dict(UNIT, pd_id="9100002", product_type="Standard Fan Only", light_output_lumens="", total_input_power_watts="")
PAT = dict(UNIT, pd_id="9100003", brand_name="Vextra", model_number='VX60*** ("*" can be any length of characters or blank)', upc="810000000029")


def snap(h):
    url = "https://data.energystar.gov/resource/x.json"
    return C.Snapshot("sha256:" + "0" * 64, C.Ref("energystar-ceiling-fans", f"{h['brand']}|{h['model']}", url, h), 200, "2026-12-30T00:00:00Z", url, {})


def parse(rows, model=None, pattern=False):
    model = model or rows[0]["model_number"]
    h = {"brand": A.primary_brand_id(rows[0]["brand_name"]), "model": model, "pattern": pattern, "pd_ids": [r["pd_id"] for r in rows]}
    return A.EnergyStarCeilingFans().parse_rows(snap(h), h, rows)


def claims(pr):
    return {c["key"]: c for c in pr.claims}


class Fans(unittest.TestCase):
    def test_registration_and_parser_ids(self):
        self.assertEqual(R.SOURCES["energystar-ceiling-fans"]["category"], "ceiling-fans")
        self.assertEqual(R.parser_info("energystar-ceiling-fans")["parser"], A.ADAPTER)
        self.assertEqual(E.ADAPTER, "energystar_appliances@1", "shared module untouched (its fingerprint is pinned by approved policies)")
        self.assertEqual({x["method"]["extractor"] for x in parse([UNIT]).claims}, {A.ADAPTER})
        self.assertEqual({x["method"]["extractor"] for x in parse([PAT], "VX60***", True).claims}, {A.PATTERN_EXTRACTOR})

    def test_values_placeholders_and_positive_only(self):
        pr = parse([UNIT])
        c = claims(pr)
        self.assertEqual([c[k]["value"] for k in ("fan.blade_span_in", "fan.mount", "fan.light_kit", "fan.location", "energy.cfm_per_w_weighted",
                                                   "power.high_speed_w", "light.output_lm", "light.cri")],
                         [52, "standard", True, "indoor", 181.5, 27.4, 1420, 91])
        self.assertEqual(c["light.cct_options"]["value"], ["2700K", "3000K"])
        self.assertEqual(c["conn.protocols"]["value"], ["bluetooth", "wifi"])
        self.assertEqual(c["energy.cfm_per_w_weighted"]["conditions"], {"test_procedure": "es_ceiling_fans_v4"})
        for k in ("power.standby_w", "conn.connected", "features.humidity_sensor", "energy.cfm_per_w_high_speed_standby"):
            self.assertNotIn(k, c, k)
        self.assertIs(c["features.occupancy_sensor"]["value"], True)
        self.assertEqual([i["value"] for i in pr.identifiers if i["scheme"] == "gtin"], ["00810000000012"], "bad check digit dropped")
        self.assertNotIn("light.dimmable", claims(parse([FAN])), "dimmability on a fan-only row says nothing")
        self.assertNotIn("light.dimmable", claims(parse([dict(UNIT, light_kit_dimmability="No")])))

    def test_metrics_never_mix_and_quarantine(self):
        c = claims(parse([dict(FAN, product_type="Low-Mount HSSD Fan Only")]))
        self.assertEqual(c["energy.cfm_per_w_high_speed_standby"]["value"], 181.5)
        self.assertNotIn("energy.cfm_per_w_weighted", c)
        c = claims(parse([FAN, dict(FAN, pd_id="9100009", product_type="Low-Mount HSSD Fan Only")]))
        self.assertFalse([k for k in c if k.startswith("energy.cfm")])
        self.assertEqual(claims(parse([dict(UNIT, fan_power_consumption_high_speed_w="4100.0")]))["power.high_speed_w"]["status"], "unknown")

    def test_light_kit_variants_of_one_string(self):
        c = claims(parse([UNIT, FAN]))
        self.assertEqual(c["fan.light_kit"]["status"], "unknown")
        self.assertFalse([k for k in c if k.startswith("light.")])
        self.assertEqual(c["fan.blade_span_in"]["value"], 52)

    def test_model_cells_patterns_and_brands(self):
        for cell in ('ZF9** (* = A ~ Z, 0 ~ 9 or blank)', 'ZF9** ("*" can be any length of characters or blank)', "ZF9** (*=variables, a, b)"):
            self.assertEqual(A.model_cells(cell), [("ZF9**", True)], cell)
        for cell in ("3ZZF60XX", "ZF52XXXYYYZZZ", "ZF636L-BN/SL"):
            self.assertEqual(A.model_cells(cell), [(cell, True)], cell)
        self.assertEqual(A.model_cells("ZF52ES(HUGGER)"), [("ZF52ES(HUGGER)", False)])
        self.assertEqual(A.model_cells("Zed II"), [])
        self.assertEqual(A.filed_brands("Zorvex, Inc."), ["Zorvex"])
        pr = parse([dict(UNIT, brand_name="Zorvex, Quillon & Co")])
        self.assertIn("Quillon & Co ZF52-7", [a["text"] for a in pr.aliases])
        self.assertNotIn("Ceiling Fan", [a["text"] for a in parse([dict(UNIT, model_name="Ceiling Fan")]).aliases])

    def test_multi_model_cell_numbers_unknown(self):
        cell = "27999;ZE27999"
        c = claims(parse([dict(UNIT, model_number=cell)], "ZE27999"))
        for k in ("fan.blade_span_in", "energy.cfm_per_w_weighted", "power.high_speed_w", "light.output_lm", "light.cct_options"):
            self.assertEqual((c[k]["status"], "value" in c[k]), ("unknown", False), k)
        self.assertEqual(c["fan.mount"]["value"], "standard")
        own = dict(UNIT, pd_id="9100010", model_number="27999")
        self.assertEqual(claims(parse([dict(UNIT, model_number=cell), own], "27999"))["fan.blade_span_in"]["value"], 52)

    def test_shared_filing_never_fills_a_blank(self):
        own = dict(UNIT, fan_power_consumption_high_speed_w="", light_output_lumens="")
        shared = dict(UNIT, pd_id="9100011", model_number="ZF52-7;ZF60-8", fan_power_consumption_high_speed_w="75.0",
                      ceiling_fan_size_diameters_in_inches="60.0")
        for rows in ([own, shared], [shared, own]):
            c = claims(parse(rows, "ZF52-7"))
            self.assertNotIn("power.high_speed_w", c)
            self.assertNotIn("light.output_lm", c)
            self.assertEqual(c["fan.blade_span_in"]["value"], 52)
        canada = dict(own, pd_id="9100012", markets="Canada")
        self.assertEqual(claims(parse([canada, shared], "ZF52-7"))["power.high_speed_w"]["status"], "unknown", "no US row of its own")

    def test_additional_model_pattern_aliases(self):
        pr = parse([dict(UNIT, additional_model_information="ZF52XX, ZF52YYY, ZF52-BN/SL, ZF52-9")])
        kinds = {a["text"]: a["kind"] for a in pr.aliases}
        self.assertEqual([kinds[t] for t in ("ZF52XX", "ZF52YYY", "ZF52-BN/SL", "ZF52-9")], ["model_pattern"] * 3 + ["model_variant"])

    def test_pattern_transfer_and_canada(self):
        pr = parse([PAT], "VX60***", True)
        self.assertEqual([i for i in pr.identifiers if i["scheme"] == "gtin"], [])
        for k in ("fan.blade_span_in", "energy.cfm_per_w_weighted", "power.high_speed_w", "light.output_lm"):
            self.assertIn(k, pr.fingerprints["non_transfer_keys"], k)
        self.assertNotIn("fan.mount", pr.fingerprints["non_transfer_keys"])
        pr = parse([dict(UNIT, markets="Canada")])
        self.assertEqual(pr.claims, [])
        self.assertIn("Canada-only", pr.absences[0]["reason"])

    def test_keys_in_profile_category_and_policy_wiring(self):
        prof = yaml.safe_load((CODE / "research" / "ceiling-fans" / "spec-profile.yaml").read_text())
        keys = {s["key"] for s in prof["specs"]}
        emitted = {f[1] for f in A.FIELDS} | {"gen.is_pattern", "cert.es_date", "cert.energy_star"}
        self.assertLessEqual(emitted, keys)
        self.assertLessEqual(set(A.PATTERN_KEYS), emitted)
        for s in prof["specs"]:
            self.assertEqual(bool(s.get("conditions")), "basis_conditions" in s, s["key"])
        meta = yaml.safe_load((CODE / "research" / "ceiling-fans" / "category.yaml").read_text())
        self.assertEqual(meta["es_patterns"], {"source": "energystar-ceiling-fans"})
        self.assertLessEqual(set(meta["columns"]), keys)
        pol = {p["id"]: p for p in yaml.safe_load((CODE / "data" / "decisions" / "policies.yaml").read_text())["claim_policies"]}
        fp = R.parser_info("energystar-ceiling-fans")["fingerprint"]
        for pid, ext, want in (("claim/ceiling-fans-energystar@1", A.ADAPTER, emitted),
                               ("claim/ceiling-fans-es-pattern@1", A.PATTERN_EXTRACTOR, set(A.PATTERN_KEYS))):
            self.assertEqual(pol[pid]["match"]["extractors"], [ext])
            self.assertEqual(set(pol[pid]["match"]["keys"]["energystar-ceiling-fans"]), want)
            self.assertEqual(pol[pid]["audit"]["parsers"], {A.ADAPTER: fp})


ROWS = [
    dict(FAN, pd_id="9200001"),
    dict(FAN, pd_id="9200002", brand_name="ZORVEX", ceiling_fan_efficiency_cfm_w="190.0"),
    dict(PAT, pd_id="9200003"),
    dict(UNIT, pd_id="9200004", model_number="ZF-C1", markets="Canada"),
    dict(UNIT, pd_id="9200005", model_number="Zed II"),
]


class DiscoverPath(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        p = mock.patch.object(C, "ROOT", Path(tmp.name)); p.start(); self.addCleanup(p.stop)
        self.urls = []

        def fake(store, ref, url, delay, ext, adapter, headers=None, store_body=True):
            self.urls.append(url)
            sha = store.put(json.dumps(ROWS).encode(), ext)
            s = C.Snapshot(sha, ref, 200, "2026-12-30T00:00:00Z", url, {})
            store.append(s, adapter, ext)
            return s, store.read(sha, ext)
        p = mock.patch.object(C, "http_snapshot", fake); p.start(); self.addCleanup(p.stop)
        self.a = A.EnergyStarCeilingFans()

    def test_discover_fetch_parse_grouping(self):
        d = self.a.discover(None, None)
        self.assertTrue(d.complete)
        self.assertIn("data.energystar.gov/resource/2te3-nmxp.json", self.urls[0])
        self.assertEqual((d.checkpoint["rows"], d.checkpoint["rejected_model_cells"], d.checkpoint["patterns"]), (5, 1, 1))
        self.assertEqual(sorted(r.key for r in d.refs), ["vextra|VX60***", "zorvex|ZF-C1", "zorvex|ZF52-7"])
        out = {r.hints["model"]: self.a.parse(self.a.fetch(r, None, None), self.a.store, None) for r in d.refs}
        c = claims(out["ZF52-7"])
        self.assertEqual((c["energy.cfm_per_w_weighted"]["status"], c["power.high_speed_w"]["value"]), ("unknown", 27.4), "disagreeing re-filing")
        self.assertEqual(out["ZF-C1"].claims, [])


if __name__ == "__main__":
    unittest.main()
