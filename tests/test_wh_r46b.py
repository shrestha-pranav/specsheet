"""r46b water-heaters pilot: ENERGY STAR pbpq-swnu adapter (crawler/adapters/energystar_waterheaters.py). Pure synthetic fixtures (invented model
codes, no source copies), no network.

  python3 -m unittest tests.test_wh_r46b
"""
import sys, unittest
from pathlib import Path

CODE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CODE / "crawler" / "adapters"))
import _contract as C  # noqa: E402
import energystar_appliances as E  # noqa: E402
import energystar_waterheaters as W  # noqa: E402
import registry as R  # noqa: E402
import yaml  # noqa: E402

BASE = {"markets": "United States, Canada", "date_certified": "2024-05-06T00:00:00.000", "connected_capable": "No"}
HPWH = dict(BASE, pd_id="9000001", brand_name="Zorvex", model_number="ZHP50-T2-AB1", type="Hybrid/Electric Heat Pump",
            heat_pump_type="240 Volt Integrated HPWH", fuel="Electric", storage_volume_gallons="47", first_hour_rating_gallons="63",
            draw_pattern="High-Usage", uniform_energy_factor_uef="3.70", electric_usage_kwh_yr="1020.0", input_volts_for_hpwh="240",
            lower_compressor_cut_off_temp_for_hpwh_f="37.0", max_amps="30.0", recovery_efficiency="430.00", tank_height_inches="62",
            tank_diameter_inches="21.5", sound_pressure_level="49", refrigerant_type="R1234YF", refrigerant_with_gwp="R-1234YF (GWP:4)",
            connected_capable="Yes", connects_using="CTA-2045,Wi-Fi")
TANKLESS = dict(BASE, pd_id="9000002", brand_name="Quillon", model_number="QT-199-**", type="Gas Tankless", fuel="Natural Gas, Propane",
                vent_type="Power Vent,Power Direct Vent", storage_volume_gallons="1", maximum_gallons_per_minute="9.8",
                minimum_gallons_per_minute="0.5", draw_pattern="High-Usage", uniform_energy_factor_uef="0.96", therms_year_for_natural_gas="170",
                gallons_year_for_propane="185.5", input_rate_for_gas_thousand_btu_per_hour="199000", max_amps="4.0", tank_height_inches="1",
                tank_diameter_inches="1", water_heater_depth_inches="10", water_heater_height_inches="26", water_heater_width_inches="14")
SOLAR = dict(BASE, pd_id="9000003", brand_name="Sunvale", model_number="SV-S2-80", type="Solar with Gas Backup", fuel="Natural Gas",
             draw_pattern="High-Usage", solar_uniform_energy_factor_suef="1.9", markets="United States")


def snap(h):
    return C.Snapshot("sha256:" + "0" * 64, C.Ref("energystar-water-heaters", f"{h['brand']}|{h['model']}", "https://data.energystar.gov/resource/x.json", h),
                      200, "2026-12-27T00:00:00Z", "https://data.energystar.gov/resource/x.json", {})


def parse(rows, model, pattern):
    h = {"brand": E.brand_id(rows[0]["brand_name"]), "model": model, "pattern": pattern, "pd_ids": [r["pd_id"] for r in rows]}
    return W.EnergyStarWaterHeaters().parse_rows(snap(h), h, rows)


def claims(pr):
    return {c["key"]: c for c in pr.claims}


class WaterHeaters(unittest.TestCase):
    def test_registration_and_parser_ids(self):
        self.assertEqual(R.SOURCES["energystar-water-heaters"]["category"], "water-heaters")
        self.assertEqual(R.parser_info("energystar-water-heaters")["parser"], W.ADAPTER)
        self.assertEqual(E.ADAPTER, "energystar_appliances@1", "shared module untouched (its fingerprint is pinned by approved policies)")
        c = parse([HPWH], "ZHP50-T2-AB1", False)
        self.assertEqual({x["method"]["extractor"] for x in c.claims}, {W.ADAPTER})
        self.assertEqual({x["method"]["extractor"] for x in parse([TANKLESS], "QT-199-**", True).claims}, {W.PATTERN_EXTRACTOR})

    def test_heat_pump_values(self):
        c = claims(parse([HPWH], "ZHP50-T2-AB1", False))
        self.assertEqual((c["config.es_type"]["value"], c["config.hpwh_type"]["value"]), ("heat_pump", "integrated_240v"))
        self.assertEqual((c["capacity.tank_gal"]["value"], c["capacity.first_hour_gal"]["value"], c["energy.uef"]["value"]), (47, 63, 3.7))
        self.assertEqual(c["energy.uef"]["conditions"], {"test_procedure": "appendix_e", "draw_pattern": "high"})
        self.assertEqual(c["energy.annual_kwh"]["conditions"], {"test_procedure": "appendix_e", "draw_pattern": "high"})
        self.assertEqual(c["capacity.first_hour_gal"]["conditions"], {"test_procedure": "appendix_e"})
        self.assertEqual((c["elec.voltage"]["value"], c["noise.dba"]["value"], c["hpwh.compressor_cutoff_low_f"]["value"]), (240, 49, 37))
        self.assertEqual((c["refrigerant.type"]["value"], c["refrigerant.gwp"]["value"]), ("r1234yf", 4))
        self.assertEqual(c["conn.protocols"]["value"], ["cta2045", "wifi"])
        self.assertIs(c["gen.is_pattern"]["value"], False)
        self.assertNotIn("energy.annual_therms", c, "blank gas column on an electric unit = unknown, no claim")

    def test_draw_pattern_disagreement_fails_closed(self):
        """Codex r46b P2: re-filings with the same UEF but different draw patterns must not leave UEF known with no comparable basis."""
        a, b = dict(HPWH), dict(HPWH, pd_id="9000009", draw_pattern="Low-Usage")
        c = claims(parse([a, b], "ZHP50-T2-AB1", False))
        self.assertEqual(c["config.draw_pattern"]["status"], "unknown")
        for k in W.DRAW_KEYS[:2]:
            self.assertEqual(c[k]["status"], "unknown", k)
            self.assertNotIn("value", c[k])
        self.assertEqual(c["capacity.tank_gal"]["value"], 47, "draw-independent keys unaffected")
        c = claims(parse([dict(HPWH, draw_pattern="")], "ZHP50-T2-AB1", False))
        self.assertEqual(c["energy.uef"]["status"], "unknown", "missing draw pattern = no basis")
        self.assertEqual({f[4] is W.TP for f in W.FIELDS if f[1] in W.DRAW_KEYS}, {True}, "class fields not mutated")
        self.assertNotIn("fields", W.EnergyStarWaterHeaters().__dict__)
        ca = dict(HPWH, pd_id="9000010", markets="Canada", draw_pattern="Low-Usage")
        c = claims(parse([HPWH, ca], "ZHP50-T2-AB1", False))
        self.assertEqual(c["energy.uef"]["value"], 3.7, "Canada-only row does not void the US draw pattern (Codex r46c P2)")
        prof = yaml.safe_load((CODE / "research" / "water-heaters" / "spec-profile.yaml").read_text())
        for s in prof["specs"]:
            if s["key"] in W.DRAW_KEYS:
                self.assertIn("draw_pattern", s["conditions"], s["key"]); self.assertIn("draw_pattern", s["basis_conditions"], s["key"])

    def test_fahrenheit_unit_affine(self):
        """Codex r46b P2: F converts to the Kelvin base (value_base = value*factor + offset)."""
        prof = yaml.safe_load((CODE / "research" / "water-heaters" / "spec-profile.yaml").read_text())
        u = {x["unit"]: x for x in prof["units"]["custom"]}["F"]
        self.assertEqual(u["base"], "K")
        for f, k in ((32, 273.15), (212, 373.15), (-40, 233.15)):
            self.assertAlmostEqual(f * u["factor"] + u["offset"], k, places=6)
        self.assertIn("draw_pattern", {c["id"] for c in prof["conditions"]})

    def test_tankless_placeholders_blanked_and_btu_unscaled(self):
        pr = parse([TANKLESS], "QT-199-**", True)
        c = claims(pr)
        for k in ("capacity.tank_gal", "dims.tank_height_in", "dims.tank_diameter_in"):
            self.assertNotIn(k, c, f"{k}: tankless placeholder 0/1 must not become a claim")
        self.assertEqual(pr.fingerprints["placeholder_blanked"]["9000002"]["storage_volume_gallons"], "1")
        self.assertEqual(c["energy.input_btu_h"]["value"], 199000)
        self.assertEqual((c["flow.max_gpm"]["value"], c["dims.height_in"]["value"]), (9.8, 26))
        self.assertEqual(c["config.fuel"]["value"], ["natural_gas", "propane"])
        self.assertEqual(c["config.vent_type"]["value"], ["power_direct_vent", "power_vent"])
        self.assertIs(c["gen.is_pattern"]["value"], True)
        self.assertIn("dims.height_in", pr.fingerprints["non_transfer_keys"])
        # a real (non placeholder) tank value on a tank-type row is kept
        self.assertEqual(claims(parse([dict(TANKLESS, type="Gas Storage", storage_volume_gallons="40")], "QT-199-**", True))["capacity.tank_gal"]["value"], 40)

    def test_cutoff_quarantine_and_solar_minimal(self):
        c = claims(parse([dict(HPWH, lower_compressor_cut_off_temp_for_hpwh_f="220.0")], "ZHP50-T2-AB1", False))
        self.assertEqual(c["hpwh.compressor_cutoff_low_f"]["status"], "unknown")
        c = claims(parse([SOLAR], "SV-S2-80", False))
        self.assertEqual(c["config.es_type"]["value"], "solar_gas_backup")
        self.assertNotIn("energy.uef", c)
        self.assertIs(c["cert.energy_star"]["value"], True)

    def test_canada_only_dropped_and_never_false(self):
        pr = parse([dict(HPWH, markets="Canada")], "ZHP50-T2-AB1", False)
        self.assertEqual(pr.claims, [])
        self.assertFalse(any(x.get("value") is False for x in parse([HPWH], "ZHP50-T2-AB1", False).claims if x["key"] == "cert.energy_star"))

    def test_model_cells_parenthesis_and_wildcards(self):
        self.assertEqual(W.model_cells("QT-199M-(N,P) 1**"), [("QT-199M-(N,P) 1**", True)], "comma inside parentheses does not split")
        self.assertEqual(W.model_cells("ZQ111DV (GQ-C32-FF US)"), [("ZQ111DV (GQ-C32-FF US)", False)])
        self.assertEqual(W.model_cells("ZHP50-A1, ZHP65-A1"), [("ZHP50-A1", False), ("ZHP65-A1", False)])
        self.assertEqual(W.model_cells("ZH76-80****"), [("ZH76-80****", True)])
        self.assertEqual(E.model_cells("QT-199M-(N,P) 1**")[0][0], "QT-199M-(N", "the shared splitter is why this module overrides it")

    def test_keys_in_profile_and_category_wiring(self):
        prof = yaml.safe_load((CODE / "research" / "water-heaters" / "spec-profile.yaml").read_text())
        keys = {s["key"] for s in prof["specs"]}
        emitted = {f[1] for f in W.FIELDS} | {"gen.is_pattern", "cert.es_date", "cert.energy_star"}
        self.assertLessEqual(emitted, keys)
        self.assertLessEqual(set(W.PATTERN_KEYS), emitted)
        for k in ("dims.height_in", "dims.width_in", "elec.voltage", "noise.dba", "conn.connected", "hpwh.compressor_cutoff_low_f"):
            self.assertNotIn(k, W.PATTERN_KEYS)
        meta = yaml.safe_load((CODE / "research" / "water-heaters" / "category.yaml").read_text())
        self.assertEqual(meta["es_patterns"], {"source": "energystar-water-heaters", "wildcard": "strict_letter"})
        man = yaml.safe_load((CODE / "research" / "water-heaters" / "manufacturers.yaml").read_text())["manufacturers"]
        self.assertEqual({k: man[k]["status"] for k in ("a_o_smith", "navien")}, {"a_o_smith": "human_only", "navien": "human_only"})
        self.assertTrue(all(v["status"] != "adapter" for v in man.values()), "no maker crawl this round")


if __name__ == "__main__":
    unittest.main()
