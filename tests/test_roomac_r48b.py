"""r48b room-AC adapter: ENERGY STAR 5xn2-dv4h (crawler/adapters/energystar_roomac.py). Pure synthetic fixtures (invented brands / model codes, no source
copies, no stored data), no network (the Socrata fetch is mocked with a tiny synthetic page).

  python3 -m unittest tests.test_roomac_r48b
"""
import json, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

CODE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CODE / "crawler" / "adapters"))
import _contract as C  # noqa: E402
import energystar_appliances as E  # noqa: E402
import energystar_roomac as A  # noqa: E402
import registry as R  # noqa: E402
import yaml  # noqa: E402

BASE = {"markets": "United States, Canada", "date_certified": "2024-05-06T00:00:00.000", "connected_capable": "No", "variable_speed_compressor": "Yes",
        "casement_window": "None", "refrigerant_type": "R-32", "refrigerant_with_gwp": "R-32 (GWP:675 | Lower GWP)", "meets_most_efficient_criteria": "No"}
WIN = dict(BASE, pd_id="9200001", brand_name="Zorvex", model_number="ZW08-A1", type="Window", installation_mounting_type="Straddles Window",
           support_bracket="Yes", heating_mode="No", product_class="3. Without reverse cycle, with louvered sides, and 8,000 to 13,999 Btu/h",
           cooling_capacity_btu_hour="8000", combined_energy_efficiency_ratio_ceer="15", percent_less_energy_use_than_us_federal_standard="38",
           annual_energy_use_kwh_yr="400", voltage_volts="115", height_inches="13.5", width_inches="18.6", depth_inches="19.6", weight_lbs="44.1",
           upc="810000000017;810000000024")
TTW = dict(BASE, pd_id="9200002", brand_name="Quillon", model_number="QT12-**#", type="Through the Wall", heating_mode="Yes", voltage_volts="230",
           product_class="14. With reverse cycle, without louvered sides, and 14,000 Btu/h or more", cooling_capacity_btu_hour="14000",
           combined_energy_efficiency_ratio_ceer="11.9", annual_energy_use_kwh_yr="900", height_inches="15", weight_lbs="90",
           connects_using="Wi-Fi, Bluetooth", connected_capable="Yes", meets_most_efficient_criteria="Yes")


def snap(h):
    return C.Snapshot("sha256:" + "0" * 64, C.Ref("energystar-room-ac", f"{h['brand']}|{h['model']}", "https://data.energystar.gov/resource/x.json", h),
                      200, "2026-12-28T00:00:00Z", "https://data.energystar.gov/resource/x.json", {})


def parse(rows, model, pattern):
    h = {"brand": E.brand_id(rows[0]["brand_name"]), "model": model, "pattern": pattern, "pd_ids": [r["pd_id"] for r in rows]}
    return A.EnergyStarRoomAC().parse_rows(snap(h), h, rows)


def claims(pr):
    return {c["key"]: c for c in pr.claims}


class RoomAC(unittest.TestCase):
    def test_registration_and_parser_ids(self):
        self.assertEqual(R.SOURCES["energystar-room-ac"]["category"], "room-ac")
        self.assertEqual(R.parser_info("energystar-room-ac")["parser"], A.ADAPTER)
        self.assertEqual(E.ADAPTER, "energystar_appliances@1", "shared module untouched (its fingerprint is pinned by approved policies)")
        self.assertEqual({x["method"]["extractor"] for x in parse([WIN], "ZW08-A1", False).claims}, {A.ADAPTER})
        self.assertEqual({x["method"]["extractor"] for x in parse([TTW], "QT12-**#", True).claims}, {A.PATTERN_EXTRACTOR})

    def test_window_values(self):
        pr = parse([WIN], "ZW08-A1", False)
        c = claims(pr)
        self.assertEqual((c["config.es_type"]["value"], c["config.product_class"]["value"], c["config.mounting"]["value"]), ("window", "class_3", "straddles_window"))
        self.assertEqual((c["capacity.cooling_btu_h"]["value"], c["energy.ceer"]["value"], c["energy.annual_kwh"]["value"]), (8000, 15, 400))
        self.assertEqual(c["energy.ceer"]["conditions"], {"test_procedure": "es_certified_doe"})
        self.assertEqual((c["elec.voltage"]["value"], c["dims.weight_lb"]["value"], c["energy.pct_better_than_federal"]["value"]), (115, 44.1, 38))
        self.assertEqual((c["refrigerant.type"]["value"], c["refrigerant.gwp"]["value"]), ("r32", 675))
        self.assertEqual((c["config.casement"]["value"], c["config.reverse_cycle"]["value"], c["config.support_bracket"]["value"]), ("none", False, True))
        self.assertIs(c["config.inverter"]["value"], True)
        self.assertIs(c["gen.is_pattern"]["value"], False)
        self.assertNotIn("conn.protocols", c, "blank column = unknown, no claim")
        self.assertEqual(sorted(i["value"] for i in pr.identifiers if i["scheme"] == "gtin"), ["00810000000017", "00810000000024"], "both UPCs of a ';' cell kept")

    def test_pattern_through_wall_and_transfer(self):
        pr = parse([TTW], "QT12-**#", True)
        c = claims(pr)
        self.assertEqual((c["config.es_type"]["value"], c["config.product_class"]["value"], c["elec.voltage"]["value"]), ("through_wall", "class_14", 230))
        self.assertEqual(c["conn.protocols"]["value"], ["bluetooth", "wifi"])
        self.assertIs(c["gen.is_pattern"]["value"], True)
        self.assertIs(c["config.reverse_cycle"]["value"], True)
        for k in ("elec.voltage", "dims.height_in", "dims.weight_lb", "conn.connected", "conn.protocols"):
            self.assertIn(k, pr.fingerprints["non_transfer_keys"], k)
        for k in ("energy.ceer", "capacity.cooling_btu_h", "config.product_class"):
            self.assertNotIn(k, pr.fingerprints["non_transfer_keys"], k)

    def test_product_class_and_casement_parsers(self):
        self.assertEqual(A.product_class("8a. Without reverse cycle, without louvered sides"), "class_8a")
        self.assertEqual(A.product_class("13. With reverse cycle"), "class_13")
        self.assertIsNone(A.product_class("Window"), "no leading id: unknown, never guessed")
        self.assertEqual((A.casement("None"), A.casement("Casement-slider"), A.casement("Weird"), A.casement("")), ("none", "casement_slider", "other", None))

    def test_disagreeing_refilings_unknown_and_canada_dropped(self):
        b = dict(WIN, pd_id="9200009", combined_energy_efficiency_ratio_ceer="14.5")
        c = claims(parse([WIN, b], "ZW08-A1", False))
        self.assertEqual(c["energy.ceer"]["status"], "unknown")
        self.assertEqual(c["capacity.cooling_btu_h"]["value"], 8000)
        ca = dict(WIN, markets="Canada")
        pr = parse([ca], "ZW08-A1", False)
        self.assertEqual(pr.claims, [])
        self.assertIn("Canada-only", pr.absences[0]["reason"])
        self.assertFalse(any(x.get("value") is False for x in parse([WIN], "ZW08-A1", False).claims if x["key"] == "cert.energy_star"))

    def test_keys_in_profile_and_category_wiring(self):
        prof = yaml.safe_load((CODE / "research" / "room-ac" / "spec-profile.yaml").read_text())
        keys = {s["key"] for s in prof["specs"]}
        emitted = {f[1] for f in A.FIELDS} | {"gen.is_pattern", "cert.es_date", "cert.energy_star"}
        self.assertLessEqual(emitted, keys)
        self.assertLessEqual(set(A.PATTERN_KEYS), emitted)
        for k in ("elec.voltage", "dims.height_in", "dims.weight_lb", "conn.connected"):
            self.assertNotIn(k, A.PATTERN_KEYS)
        self.assertIn("es_certified_doe", next(c for c in prof["conditions"] if c["id"] == "test_procedure")["enum"])
        for s in prof["specs"]:
            self.assertEqual(bool(s.get("conditions")), "basis_conditions" in s, s["key"])
        meta = yaml.safe_load((CODE / "research" / "room-ac" / "category.yaml").read_text())
        self.assertEqual(meta["es_patterns"], {"source": "energystar-room-ac", "wildcard": "strict_letter"})
        self.assertLessEqual(set(meta["columns"]), keys)
        man = yaml.safe_load((CODE / "research" / "room-ac" / "manufacturers.yaml").read_text())["manufacturers"]
        self.assertEqual({k: man[k]["status"] for k in ("midea", "lg", "ge")}, {"midea": "blocked", "lg": "human_only", "ge": "human_only"})
        self.assertTrue(all(v["status"] != "adapter" for v in man.values()), "no maker crawl this round")


ROWS = [
    dict(WIN, pd_id="9300001", model_number="ZW08-A1, ZW10-A1"),
    dict(WIN, pd_id="9300002", model_number="ZW08-A1"),
    dict(TTW, pd_id="9300003"),
    dict(WIN, pd_id="9300004", brand_name="Sunvale", model_number="SV-C1", markets="Canada"),
    dict(WIN, pd_id="9300005", brand_name="Sunvale", model_number=""),
]


class DiscoverPath(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        p = mock.patch.object(C, "ROOT", Path(tmp.name)); p.start(); self.addCleanup(p.stop)
        self.urls = []

        def fake(store, ref, url, delay, ext, adapter, headers=None, store_body=True):
            self.urls.append(url)
            sha = store.put(json.dumps(ROWS).encode(), ext)
            s = C.Snapshot(sha, ref, 200, "2026-12-28T00:00:00Z", url, {})
            store.append(s, adapter, ext)
            return s, store.read(sha, ext)
        p = mock.patch.object(C, "http_snapshot", fake); p.start(); self.addCleanup(p.stop)
        self.a = A.EnergyStarRoomAC()

    def test_discover_fetch_parse(self):
        d = self.a.discover(None, None)
        self.assertTrue(d.complete)
        self.assertIn("data.energystar.gov/resource/5xn2-dv4h.json", self.urls[0])
        self.assertEqual(d.checkpoint["rows"], 5)
        self.assertEqual(d.checkpoint["rejected_model_cells"], 1)
        self.assertEqual(d.checkpoint["patterns"], 1)
        models = sorted(r.hints["model"] for r in d.refs)
        self.assertEqual(models, ["QT12-**#", "SV-C1", "ZW08-A1", "ZW10-A1"])
        out = {r.hints["model"]: self.a.parse(self.a.fetch(r, None, None), self.a.store, None) for r in d.refs}
        z = {c["key"]: c for c in out["ZW08-A1"].claims}
        self.assertEqual((z["energy.ceer"]["value"], z["config.es_type"]["value"]), (15, "window"))
        self.assertEqual(sorted(i["value"] for i in out["ZW08-A1"].identifiers if i["scheme"] == "x_energystar_pd_id"), ["9300001", "9300002"])
        self.assertFalse([i for i in out["ZW10-A1"].identifiers if i["scheme"] == "gtin"], "no UPC attributed from a multi-model cell")
        t = {c["key"]: c for c in out["QT12-**#"].claims}
        self.assertIs(t["gen.is_pattern"]["value"], True)
        self.assertEqual(t["energy.ceer"]["method"]["extractor"], A.PATTERN_EXTRACTOR)
        self.assertEqual(out["SV-C1"].claims, [])


if __name__ == "__main__":
    unittest.main()
