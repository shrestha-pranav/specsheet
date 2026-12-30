"""r52 UPS adapter: ENERGY STAR ifxy-2uty (crawler/adapters/energystar_ups.py). Pure synthetic fixtures (invented brands / model codes, no
source copies, no stored data), no network (the Socrata fetch is mocked with a tiny synthetic page).

  python3 -m unittest tests.test_ups_r52
"""
import json, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

CODE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CODE / "crawler" / "adapters"))
import _contract as C  # noqa: E402
import energystar_appliances as E  # noqa: E402
import energystar_ups as A  # noqa: E402
import registry as R  # noqa: E402
import yaml  # noqa: E402

EFF = "efficiency_at_{}_load_min_config_{}_dependency_ac"
UNIT = {"pd_id": "9300001", "markets": "United States, Canada", "date_qualified": "2025-05-06T00:00:00.000", "brand_name": "Zorvex",
        "model_name": "Keepalive", "model_number": "ZK1500-7", "product_type": "Ac-output UPS", "topology_ac": "Line Interactive",
        "normal_mode_s_input_dependency_characteristic_ac": "Voltage Independent", "default_normal_mode_ac": "Voltage Independent",
        "application": "Consumer,Commercial", "rack_mountable": "No", "modular_ups": "No", "rated_output_voltage_v": "120-120",
        "apparent_output_power_rating_minimum_configuration_va": "1450", "active_output_power_rating_minimum_configuration_w": "870",
        "weighted_efficiency_calc_min_config_lowest_dependency": "97.4",
        "total_input_power_in_w_at_0_load_min_config_lowest_dependency_ac": "11.5", "total_number_of_outlets": "8",
        "number_of_battery_backup_and_surge_protected_outlets": "5", "number_of_surge_protected_only_outlets": "3",
        "energy_storage_system_runtime_at_100_load_min": "3", "energy_storage_system_runtime_at_50_load_min": "12",
        "energy_storage_system_technology": "Valve Regulated Lead-acid Battery", "network_connections_available": "USB Port",
        "communication_protocols": "Other", "upc": "810000000012;810000000013",
        **{EFF.format(p, "lowest"): "97.0" for p in (25, 50, 75, 100)}}
PAT = dict(UNIT, pd_id="9300003", brand_name="Vextra", model_number="VX9[0|1]K", upc="810000000029")


def snap(h):
    url = "https://data.energystar.gov/resource/x.json"
    return C.Snapshot("sha256:" + "0" * 64, C.Ref("energystar-ups", f"{h['brand']}|{h['model']}", url, h), 200, "2026-12-30T00:00:00Z", url, {})


def parse(rows, model=None, pattern=False):
    model = model or rows[0]["model_number"]
    h = {"brand": A.primary_brand_id(rows[0]["brand_name"]), "model": model, "pattern": pattern, "pd_ids": [r["pd_id"] for r in rows]}
    return A.EnergyStarUps().parse_rows(snap(h), h, rows)


def claims(pr):
    return {c["key"]: c for c in pr.claims}


def unknown(c, *keys):
    return [(c[k]["status"], "value" in c[k]) for k in keys] == [("unknown", False)] * len(keys)


class Ups(unittest.TestCase):
    def test_registration_and_parser_ids(self):
        self.assertEqual(R.SOURCES["energystar-ups"]["category"], "ups")
        self.assertEqual(R.parser_info("energystar-ups")["parser"], A.ADAPTER)
        self.assertEqual(E.ADAPTER, "energystar_appliances@1", "shared module untouched (its fingerprint is pinned by approved policies)")
        self.assertEqual({x["method"]["extractor"] for x in parse([UNIT]).claims}, {A.ADAPTER})
        self.assertEqual({x["method"]["extractor"] for x in parse([PAT], "VX9[0|1]K", True).claims}, {A.PATTERN_EXTRACTOR})

    def test_values(self):
        pr = parse([UNIT])
        c = claims(pr)
        keys = ("config.topology", "config.input_dependency", "config.applications", "config.rack_mountable", "output.apparent_va",
                "output.active_w", "output.voltage_v", "energy.efficiency_avg_lowest_dependency_pct", "power.no_load_lowest_dependency_w",
                "outlets.count", "outlets.battery_backup_count", "outlets.surge_only_count", "runtime.half_load_min",
                "runtime.full_load_min", "battery.chemistry", "conn.ports")
        self.assertEqual([c[k]["value"] for k in keys], ["line_interactive", ["vi"], ["commercial", "consumer"], False, 1450, 870, "120", 97.4,
                                                         11.5, 8, 5, 3, 12, 3, "vrla", ["usb"]])
        self.assertEqual(c["power.no_load_lowest_dependency_w"]["conditions"], {"test_procedure": "es_ups_v2"})
        for k in ("conn.protocols", "config.rack_units", "energy.efficiency_avg_highest_dependency_pct"):
            self.assertNotIn(k, c, k)
        self.assertEqual([i["value"] for i in pr.identifiers if i["scheme"] == "gtin"], ["00810000000012"], "bad check digit dropped")
        p = claims(parse([dict(UNIT, communication_protocols="Other,SNMP (v1, 2 or 3),HTTPS,Modbus TCP")]))["conn.protocols"]["value"]
        self.assertEqual(p, ["https", "modbus_tcp", "snmp"])
        self.assertNotIn("conn.ports", claims(parse([dict(UNIT, network_connections_available="None")])))

    def test_placeholders_and_quarantine(self):
        c = claims(parse([dict(UNIT, total_input_power_in_w_at_0_load_min_config_lowest_dependency_ac="0", total_number_of_outlets="0",
                               number_of_battery_backup_and_surge_protected_outlets="0", number_of_surge_protected_only_outlets="0",
                               energy_storage_system_runtime_at_100_load_min="N/A", energy_storage_system_runtime_at_50_load_min="N/A")]))
        for k in ("power.no_load_lowest_dependency_w", "outlets.count", "outlets.battery_backup_count", "outlets.surge_only_count",
                  "runtime.half_load_min", "runtime.full_load_min"):
            self.assertNotIn(k, c, k)
        bad = dict(UNIT, number_of_surge_protected_only_outlets="5", energy_storage_system_runtime_at_100_load_min="30",
                   active_output_power_rating_minimum_configuration_w="1600", **{EFF.format(25, "lowest"): "9.9"})
        self.assertTrue(unknown(claims(parse([bad])), "outlets.count", "outlets.battery_backup_count", "outlets.surge_only_count",
                                "runtime.half_load_min", "runtime.full_load_min", "output.active_w", "output.apparent_va",
                                "energy.efficiency_avg_lowest_dependency_pct"))
        c = claims(parse([dict(UNIT, modular_ups="Yes")]))
        for k in ("output.apparent_va", "output.active_w", "energy.efficiency_avg_lowest_dependency_pct", "power.no_load_lowest_dependency_w",
                  "runtime.half_load_min"):
            self.assertNotIn(k, c, k)

    def test_modes_stay_separate(self):
        two = dict(UNIT, topology_ac="Multi-Mode Double Conversion", default_normal_mode_ac="Voltage and Frequency Independent",
                   normal_mode_s_input_dependency_characteristic_ac="Voltage and Frequency Independent,Voltage and Frequency Dependent",
                   weighted_efficiency_calc_min_config_highest_dependency="98.9",
                   total_input_power_in_w_at_0_load_min_config_highest_dependency_ac="6.5", efficiency="96.0")
        c = claims(parse([two]))
        self.assertEqual((c["energy.efficiency_avg_lowest_dependency_pct"]["value"], c["energy.efficiency_avg_highest_dependency_pct"]["value"],
                          c["power.no_load_highest_dependency_w"]["value"], c["config.input_dependency"]["value"]),
                         (97.4, 98.9, 6.5, ["vfd", "vfi"]))

    def test_model_cells_patterns_brands_and_aliases(self):
        for cell in ("ZF9[0|1]A", "ZF9*30J* * *", "77S(c1)(d1)A(f)", "ZF900-T3U/1000", "Zed 900 Series"):
            self.assertEqual(A.model_cells(cell), [(cell, True)], cell)
        self.assertEqual(A.model_cells("ZK150UC (110-120V)"), [("ZK150UC", False)])
        self.assertEqual(A.model_cells("RT-6Z (ZZ602R2)"), [("RT-6Z (ZZ602R2)", False)])
        self.assertEqual(A.primary_brand_id("EATON TRIPP LITE SERIES, TRIPP.LITE, EATON"), "tripplite")
        self.assertEqual(A.filed_brands("Zorvex Co., Ltd."), ["Zorvex Co."])
        pr = parse([dict(UNIT, brand_name="Zorvex, Quillon", additional_model_information=
                         "Keepalive Tower 1450VA 120V,ZK1500M; ZK1500Q,ZK1500Q,810000000012; 120+208/240V,1450VA")])
        self.assertIn("Quillon ZK1500-7", [a["text"] for a in pr.aliases])
        self.assertEqual(sorted(a["text"] for a in pr.aliases if a["kind"].startswith("model_")), ["ZK1500M", "ZK1500Q"])

    def test_shared_filing_and_multi_model_cell(self):
        cell = "ZK700;ZK701"
        c = claims(parse([dict(UNIT, model_number=cell)], "ZK701"))
        self.assertTrue(unknown(c, "output.apparent_va", "outlets.count", "runtime.half_load_min", "output.voltage_v"))
        self.assertEqual(c["config.topology"]["value"], "line_interactive")
        own = dict(UNIT, pd_id="9300010", model_number="ZK701", energy_storage_system_runtime_at_50_load_min="")
        shared = dict(UNIT, pd_id="9300011", model_number=cell, energy_storage_system_runtime_at_50_load_min="40")
        for rows in ([own, shared], [shared, own]):
            c = claims(parse(rows, "ZK701"))
            self.assertNotIn("runtime.half_load_min", c)
            self.assertEqual(c["output.apparent_va"]["value"], 1450)

    def test_pattern_transfer_and_canada(self):
        pr = parse([PAT], "VX9[0|1]K", True)
        self.assertEqual([i for i in pr.identifiers if i["scheme"] == "gtin"], [])
        for k in ("output.apparent_va", "output.active_w", "outlets.count", "runtime.half_load_min"):
            self.assertIn(k, pr.fingerprints["non_transfer_keys"], k)
        self.assertNotIn("config.topology", pr.fingerprints["non_transfer_keys"])
        pr = parse([dict(UNIT, markets="Canada")])
        self.assertEqual(pr.claims, [])
        self.assertIn("Canada-only", pr.absences[0]["reason"])

    def test_keys_in_profile_category_and_policy_wiring(self):
        prof = yaml.safe_load((CODE / "research" / "ups" / "spec-profile.yaml").read_text())
        keys = {s["key"] for s in prof["specs"]}
        emitted = {f[1] for f in A.FIELDS} | {"gen.is_pattern", "cert.es_date", "cert.energy_star"}
        self.assertLessEqual(emitted, keys)
        self.assertLessEqual(set(A.PATTERN_KEYS), emitted)
        for s in prof["specs"]:
            self.assertEqual(bool(s.get("conditions")), "basis_conditions" in s, s["key"])
        meta = yaml.safe_load((CODE / "research" / "ups" / "category.yaml").read_text())
        self.assertEqual(meta["es_patterns"], {"source": "energystar-ups"})
        self.assertLessEqual(set(meta["columns"]), keys)
        pol = {p["id"]: p for p in yaml.safe_load((CODE / "data" / "decisions" / "policies.yaml").read_text())["claim_policies"]}
        fp = R.parser_info("energystar-ups")["fingerprint"]
        for pid, ext, want in (("claim/ups-energystar@1", A.ADAPTER, emitted),
                               ("claim/ups-es-pattern@1", A.PATTERN_EXTRACTOR, set(A.PATTERN_KEYS))):
            self.assertEqual(pol[pid]["match"]["extractors"], [ext])
            self.assertEqual(set(pol[pid]["match"]["keys"]["energystar-ups"]), want)
            self.assertEqual(pol[pid]["audit"]["parsers"], {A.ADAPTER: fp})


ROWS = [
    dict(UNIT, pd_id="9400001"),
    dict(UNIT, pd_id="9400002", brand_name="ZORVEX", weighted_efficiency_calc_min_config_lowest_dependency="98.1"),
    dict(PAT, pd_id="9400003"),
    dict(UNIT, pd_id="9400004", model_number="ZK-C1", markets="Canada"),
    dict(UNIT, pd_id="9400005", model_number="SUMMIT"),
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
        self.a = A.EnergyStarUps()

    def test_discover_fetch_parse_grouping(self):
        d = self.a.discover(None, None)
        self.assertTrue(d.complete)
        self.assertIn("data.energystar.gov/resource/ifxy-2uty.json", self.urls[0])
        self.assertEqual((d.checkpoint["rows"], d.checkpoint["rejected_model_cells"], d.checkpoint["patterns"]), (5, 1, 1))
        self.assertEqual(sorted(r.key for r in d.refs), ["vextra|VX9[0|1]K", "zorvex|ZK-C1", "zorvex|ZK1500-7"])
        out = {r.hints["model"]: self.a.parse(self.a.fetch(r, None, None), self.a.store, None) for r in d.refs}
        c = claims(out["ZK1500-7"])
        self.assertEqual((c["energy.efficiency_avg_lowest_dependency_pct"]["status"], c["output.apparent_va"]["value"]), ("unknown", 1450),
                         "disagreeing re-filing")
        self.assertEqual(out["ZK-C1"].claims, [])

    def test_uppercase_placeholders_stay_patterns_through_discover_and_parse(self):
        patterns = ["Z900(C1)(D1)A(F)", "Z900(c1)(d1)a(f)Q", "Z910XXX", "Z920xxx", "Z930(X)", "ZED 940 SERIES"]
        concrete = ["Z950UXL", "Z960 (ZZ602R2)"]
        rows = [dict(UNIT, pd_id=str(9500000 + i), model_number=m) for i, m in enumerate(patterns + concrete)]
        with mock.patch.object(sys.modules[__name__], "ROWS", rows):
            d = self.a.discover(None, None)
            out = {r.hints["model"]: self.a.parse(self.a.fetch(r, None, None), self.a.store, None) for r in d.refs}
        self.assertEqual(sorted(out), sorted(patterns + concrete))
        for m in patterns:
            pr = out[m]
            self.assertEqual({c["method"]["extractor"] for c in pr.claims}, {A.PATTERN_EXTRACTOR}, m)
            self.assertFalse([i for i in pr.identifiers if i["scheme"] in ("gtin", "mfr_model")], m)
            self.assertIn("output.active_w", pr.fingerprints["non_transfer_keys"], m)
        for m in concrete:
            self.assertIn("mfr_model", [i["scheme"] for i in out[m].identifiers], m)


if __name__ == "__main__":
    unittest.main()
