"""r49 EV charger adapter: ENERGY STAR 5jwe-c8xm (crawler/adapters/energystar_evse.py). Pure synthetic fixtures (invented brands / model codes,
no source copies, no stored data), no network (the Socrata fetch is mocked with a tiny synthetic page).

  python3 -m unittest tests.test_evse_r49
"""
import json, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

CODE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CODE / "crawler" / "adapters"))
import _contract as C  # noqa: E402
import energystar_appliances as E  # noqa: E402
import energystar_evse as A  # noqa: E402
import registry as R  # noqa: E402
import yaml  # noqa: E402

UNIT = {"pd_id": "9600001", "markets": "United States, Canada", "date_qualified": "2025-04-05T00:00:00.000", "brand_name": "Zorvex, LLC",
        "model_number": "ZV9-48", "product_type": "Level 2", "max_nameplate_output_current_a": "48.00", "input_voltage_v": "240.00",
        "maximum_output_power_kw": "11.52", "number_of_outputs": "1", "output_cord_length_ft": "24", "output_cord_gauge_awg": "8",
        "idle_mode_input_power_w": "6.1", "no_vehicle_mode_input_power_w": "3.2", "partial_on_mode_input_power_w": "0.0",
        "network_capability": "Yes", "network_protocol_with_wake_capability": "Wi-Fi or Gigabit Ethernet,Cellular",
        "communication_standard_application_layer": "Open Charge Point Protocol (OCPP)",
        "auxiliary_product_features": "PLC Board (ISO 15118),Radio Frequency Identification (RFID)",
        "protocols_used_to_support_smart_charging": "SAE J1772", "upc": "810000000012;810000000013"}
PAT = dict(UNIT, pd_id="9600002", brand_name="Vextra", model_number="VX2-AC##-**", upc="810000000029")


def snap(h):
    return C.Snapshot("sha256:" + "0" * 64, C.Ref("energystar-evse", f"{h['brand']}|{h['model']}", "https://data.energystar.gov/resource/x.json", h),
                      200, "2026-12-30T00:00:00Z", "https://data.energystar.gov/resource/x.json", {})


def parse(rows, model=None, pattern=False):
    model = model or rows[0]["model_number"]
    h = {"brand": A.primary_brand_id(rows[0]["brand_name"]), "model": model, "pattern": pattern, "pd_ids": [r["pd_id"] for r in rows]}
    return A.EnergyStarEvse().parse_rows(snap(h), h, rows)


def claims(pr):
    return {c["key"]: c for c in pr.claims}


class Evse(unittest.TestCase):
    def test_registration_and_parser_ids(self):
        self.assertEqual(R.SOURCES["energystar-evse"]["category"], "ev-chargers")
        self.assertEqual(R.parser_info("energystar-evse")["parser"], A.ADAPTER)
        self.assertEqual(E.ADAPTER, "energystar_appliances@1", "shared module untouched (its fingerprint is pinned by approved policies)")
        self.assertEqual({x["method"]["extractor"] for x in parse([UNIT]).claims}, {A.ADAPTER})
        self.assertEqual({x["method"]["extractor"] for x in parse([PAT], pattern=True).claims}, {A.PATTERN_EXTRACTOR})

    def test_values_placeholders_and_no_connector(self):
        pr = parse([UNIT])
        c = claims(pr)
        self.assertEqual([c[k]["value"] for k in ("evse.level", "evse.max_current_a", "evse.input_voltage_v", "evse.max_power_kw", "evse.output_count",
                                                   "evse.cable_length_ft", "evse.cable_awg")], ["level_2", 48, 240, 11.52, 1, 24, 8])
        self.assertEqual(c["power.idle_w"]["conditions"], {"test_procedure": "es_certified_evse"})
        self.assertNotIn("power.partial_on_w", c, "0 W = placeholder")
        self.assertEqual(c["conn.network_types"]["value"], ["cellular", "wifi_or_ethernet"])
        self.assertEqual(c["conn.dr_protocols"]["value"], ["ocpp"])
        for k in ("conn.ocpp", "features.rfid", "features.iso15118_hardware"):
            self.assertIs(c[k]["value"], True, k)
        for k in ("features.revenue_meter", "features.hires_display", "conn.connected", "conn.protocols"):
            self.assertNotIn(k, c, k)
        self.assertFalse([k for k in c if "connector" in k or "safety" in k or "j1772" in json.dumps(c[k].get("value")).lower()])
        self.assertEqual([i["value"] for i in pr.identifiers if i["scheme"] == "gtin"], ["00810000000012"], "bad check digit dropped")

    def test_quarantines(self):
        bad = dict(UNIT, input_voltage_v="2.08", maximum_output_power_kw="0.17", output_cord_gauge_awg="18", number_of_outputs="0",
                   output_cord_length_ft="0")
        c = claims(parse([bad]))
        for k in ("evse.input_voltage_v", "evse.max_power_kw", "evse.cable_awg"):
            self.assertEqual(c[k]["status"], "unknown", k)
        self.assertNotIn("evse.output_count", c)
        self.assertNotIn("evse.cable_length_ft", c)
        self.assertEqual(claims(parse([dict(UNIT, output_cord_gauge_awg="8/9")]))["evse.cable_awg"]["status"], "unknown")
        c = claims(parse([dict(UNIT, model_number="ZV-50A-L7", max_nameplate_output_current_a="80.00")]))
        self.assertEqual((c["evse.max_current_a"]["status"], c["evse.max_power_kw"]["status"]), ("unknown", "unknown"))
        self.assertEqual(claims(parse([dict(UNIT, model_number="ZV-48A-L7")]))["evse.max_current_a"]["value"], 48)

    def test_model_cells_and_brands(self):
        for cell, want in (("ZV6000 ZV6011-50A ZV6013-50A", ["ZV6000", "ZV6011-50A", "ZV6013-50A"]),
                           ("ZVIO28 (ZVIO28-32, ZVIO28-40)", ["ZVIO28", "ZVIO28-32", "ZVIO28-40"]),
                           ("Zed US AC W12", ["Zed US AC W12"]), ("ZCE-80A Gen2", ["ZCE-80A Gen2"]), ("ZVB-AC-X9-****.", ["ZVB-AC-X9-****"]),
                           ("Zorvex Drive", [])):
            self.assertEqual([m for m, _ in A.model_cells(cell)], want, cell)
        self.assertEqual(A.model_cells("ZB80 followed by1, 2 or 3"), [("ZB80 followed by1, 2 or 3", True)])
        self.assertEqual(A.filed_brands("Zorvex Network, LLC"), ["Zorvex Network"])
        self.assertEqual(A.filed_brands("Zorvex Co.,LTD"), ["Zorvex Co."])
        pr = parse([dict(UNIT, brand_name="Zorvex; Quillon")])
        self.assertEqual([a["text"] for a in pr.aliases], ["Quillon ZV9-48"])

    def test_multi_model_cell_rating_unknown(self):
        cell = "ZM-19K, ZM-11K, ZM-09K"
        for model in ("ZM-19K", "ZM-11K"):
            c = claims(parse([dict(UNIT, model_number=cell)], model))
            for k in ("evse.max_current_a", "evse.max_power_kw"):
                self.assertEqual((c[k]["status"], "value" in c[k]), ("unknown", False), k)
            self.assertEqual(c["evse.level"]["value"], "level_2")
        base = claims(parse([dict(UNIT, model_number="ZIO28 (ZIO28-32, ZIO28-40)")], "ZIO28-32"))
        self.assertEqual(base["evse.max_current_a"]["status"], "unknown")
        own = dict(UNIT, pd_id="9600009", model_number="ZM-19K")
        self.assertEqual(claims(parse([dict(UNIT, model_number=cell), own], "ZM-19K"))["evse.max_current_a"]["value"], 48, "a row of its own attributes it")

    def test_wildcard_documentation_is_not_a_model_list(self):
        for cell in ("ZV9 (x = a-z, 0-9, blank)", "ZV9 (* = A-Z, 0-9 or blank).", "ZV9 (# = 0-9, blank)"):
            self.assertEqual(A.model_cells(cell), [("ZV9", True)], cell)
        self.assertEqual(A.model_cells("ZV9-**, ZV7-** (x = a-z, 0-9)"), [("ZV9-**", True), ("ZV7-**", True)])

    def test_pattern_transfer_dc_and_canada(self):
        pr = parse([PAT], pattern=True)
        self.assertEqual([i for i in pr.identifiers if i["scheme"] == "gtin"], [])
        for k in ("evse.max_current_a", "evse.max_power_kw", "evse.cable_length_ft", "conn.network_types", "features.rfid"):
            self.assertIn(k, pr.fingerprints["non_transfer_keys"], k)
        for k in ("evse.level", "power.idle_w"):
            self.assertNotIn(k, pr.fingerprints["non_transfer_keys"], k)
        for row, why in ((dict(UNIT, product_type="DC Fast"), "DC"), (dict(UNIT, markets="Canada"), "Canada-only")):
            pr = parse([row])
            self.assertEqual(pr.claims, [])
            self.assertIn(why, pr.absences[0]["reason"])

    def test_keys_in_profile_category_and_policy_wiring(self):
        prof = yaml.safe_load((CODE / "research" / "ev-chargers" / "spec-profile.yaml").read_text())
        keys = {s["key"] for s in prof["specs"]}
        emitted = {f[1] for f in A.FIELDS} | {"gen.is_pattern", "cert.es_date", "cert.energy_star"}
        self.assertLessEqual(emitted, keys)
        self.assertLessEqual(set(A.PATTERN_KEYS), emitted)
        for s in prof["specs"]:
            self.assertEqual(bool(s.get("conditions")), "basis_conditions" in s, s["key"])
        meta = yaml.safe_load((CODE / "research" / "ev-chargers" / "category.yaml").read_text())
        self.assertEqual(meta["es_patterns"], {"source": "energystar-evse"})
        self.assertLessEqual(set(meta["columns"]), keys)
        pol = {p["id"]: p for p in yaml.safe_load((CODE / "data" / "decisions" / "policies.yaml").read_text())["claim_policies"]}
        fp = R.parser_info("energystar-evse")["fingerprint"]
        for pid, ext, want in (("claim/ev-chargers-energystar@1", A.ADAPTER, emitted), ("claim/ev-chargers-es-pattern@1", A.PATTERN_EXTRACTOR, set(A.PATTERN_KEYS))):
            self.assertEqual(pol[pid]["match"]["extractors"], [ext])
            self.assertEqual(set(pol[pid]["match"]["keys"]["energystar-evse"]), want)
            self.assertEqual(pol[pid]["audit"]["parsers"], {A.ADAPTER: fp})


ROWS = [
    dict(UNIT, pd_id="9700001"),
    dict(UNIT, pd_id="9700002", brand_name="ZORVEX", idle_mode_input_power_w="6.4"),
    dict(PAT, pd_id="9700003"),
    dict(UNIT, pd_id="9700004", model_number="ZV-C1", markets="Canada"),
    dict(UNIT, pd_id="9700005", model_number="Zorvex Drive"),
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
        self.a = A.EnergyStarEvse()

    def test_discover_fetch_parse_grouping(self):
        d = self.a.discover(None, None)
        self.assertTrue(d.complete)
        self.assertIn("data.energystar.gov/resource/5jwe-c8xm.json", self.urls[0])
        self.assertEqual((d.checkpoint["rows"], d.checkpoint["rejected_model_cells"], d.checkpoint["patterns"]), (5, 1, 1))
        self.assertEqual(sorted(r.key for r in d.refs), ["vextra|VX2-AC##-**", "zorvex|ZV-C1", "zorvex|ZV9-48"])
        out = {r.hints["model"]: self.a.parse(self.a.fetch(r, None, None), self.a.store, None) for r in d.refs}
        c = claims(out["ZV9-48"])
        self.assertEqual((c["power.idle_w"]["status"], c["evse.max_current_a"]["value"]), ("unknown", 48), "disagreeing re-filing")
        self.assertEqual(out["ZV-C1"].claims, [])


if __name__ == "__main__":
    unittest.main()
