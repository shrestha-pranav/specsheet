"""A2-escomp r19: ENERGY STAR Certified Computers -> laptops (crawler/adapters/energystar_computers.py). Pure fixtures, no network.

  python3 -m unittest tests.test_a2_escomp_r19
"""
import sys, unittest
from pathlib import Path

CODE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CODE / "crawler" / "adapters"))
import _contract as C  # noqa: E402
import energystar_appliances as E  # noqa: E402
import energystar_computers as K  # noqa: E402
import registry as R  # noqa: E402
import yaml  # noqa: E402

ROW = {"pd_id": "4614634", "brand_name": "DELL", "model_name": "P212G", "model_number": "P212G", "type": "Notebook", "mux_device": "No",
       "tec_of_model_kwh": "13.9", "maximum_tec_requirements_etec_max_kwh": "19.6", "short_idle_watts": "4.2", "long_idle_watts": "1.0",
       "sleep_mode_watts": "1.0", "off_mode_watts": "0.2", "system_memory_ram_gb": "32.0", "processor_name": "Intel Core 5320",
       "date_certified": "2026-05-20T00:00:00.000", "markets": "United States, Japan, Canada", "energy_star_model_identifier": "ES_1"}


def snap(h):
    u = "https://data.energystar.gov/resource/rxdj-2c88.json"
    return C.Snapshot("sha256:" + "0" * 64, C.Ref("energystar-computers", f"{h['brand']}|{h['model']}", u, h), 200, "2026-12-05T00:00:00Z", u, {})


def parse(rows, model=None, pattern=False):
    model = model or rows[0]["model_number"]
    h = {"brand": E.brand_id(rows[0]["brand_name"]), "model": model, "pattern": pattern, "pd_ids": [r["pd_id"] for r in rows]}
    return K.EnergyStarComputers().parse_rows(snap(h), h, rows)


def claims(pr):
    return {c["key"]: c for c in pr.claims}


def row(**kw):
    return dict(ROW, **kw)


class Computers(unittest.TestCase):
    def test_own_parser_ids_and_energy_values(self):
        pr = parse([ROW])
        self.assertEqual({c["method"]["extractor"] for c in pr.claims}, {K.ADAPTER})
        c = claims(pr)
        self.assertEqual((c["energy.tec_kwh"]["value"], c["energy.tec_kwh"]["unit"]), (13.9, "kWh/yr"))
        self.assertEqual(c["energy.tec_kwh"]["conditions"], {"test_method": "energy_star_computers_v9"})
        self.assertEqual(c["pwr.idle_short_w"]["value"], 4.2)
        self.assertIs(c["cert.energy_star"]["value"], True)
        self.assertEqual(c["cert.es_date"]["value"], "2026-05-20")
        self.assertIs(c["gen.is_pattern"]["value"], False)
        self.assertIs(c["gpu.mux"]["value"], False)

    def test_tested_configuration_columns_are_never_claims(self):
        pr = parse([ROW])
        keys = set(claims(pr))
        self.assertFalse({k for k in keys if k.startswith(("cpu.", "mem.", "disp.", "stor."))} | ({"pwr.battery_wh"} & keys))
        self.assertEqual(pr.fingerprints["unmapped"]["system_memory_ram_gb"], "32.0")

    def test_gpu_type_positive_evidence_only(self):
        self.assertEqual(K.gpu_type(row(discrete_graphics_frame_buffer_data_width_bits="128")), "discrete")
        self.assertEqual(K.gpu_type(row(discrete_graphics_frame_buffer_bandwidth_gb_s="384.0")), "discrete")
        self.assertEqual(K.gpu_type(row(capable_of_switchable_graphics="Yes")), "discrete")
        self.assertEqual(K.gpu_type(row(mux_device="Yes")), "discrete")
        self.assertEqual(K.gpu_type(row(discrete_graphics_frame_buffer_data_width_bits="0")), "integrated")
        self.assertIsNone(K.gpu_type(row()))                                                    # silence is unknown, never integrated
        self.assertIsNone(K.gpu_type(row(capable_of_switchable_graphics="No")))
        self.assertEqual(K.gpu_type(row(discrete_graphics_frame_buffer_data_width_bits="0", capable_of_switchable_graphics="Yes")), "discrete")
        self.assertNotIn("gpu.type", claims(parse([ROW])))
        c = claims(parse([row(discrete_graphics_frame_buffer_data_width_bits="128", mux_device="Yes")]))["gpu.type"]
        self.assertEqual((c["value"], c["status"]), ("discrete", "known"))

    def test_gpu_type_refilings(self):
        a = row(pd_id="1", mux_device="Yes")
        b = row(pd_id="2", mux_device="No")                                  # silent re-filing: positive stays
        self.assertEqual(claims(parse([a, b]))["gpu.type"]["value"], "discrete")
        z = row(pd_id="3", discrete_graphics_frame_buffer_data_width_bits="0")
        c = claims(parse([a, z]))["gpu.type"]                                # discrete vs integrated: unresolved
        self.assertEqual((c.get("value"), c["status"]), (None, "unknown"))

    def test_disagreeing_refilings_leave_energy_unknown(self):
        c = claims(parse([row(pd_id="1"), row(pd_id="2", tec_of_model_kwh="15.1")]))
        self.assertEqual((c["energy.tec_kwh"]["status"], c["energy.tec_kwh"].get("value")), ("unknown", None))
        self.assertEqual(c["pwr.off_w"]["value"], 0.2)

    def test_other_categories_and_non_us_rows_are_not_emitted(self):
        for t in ("Desktop", "Integrated Desktop", "Slate/Tablet", "Workstation", "Thin Client"):
            pr = parse([row(type=t)])
            self.assertEqual((pr.claims, pr.identifiers), ([], []), t)
        for t in ("Notebook", "Two-In-One Notebook", "Ruggedized Notebook", "Mobile Workstation"):
            self.assertTrue(parse([row(type=t)]).claims, t)
        pr = parse([row(markets="Canada, Japan")])
        self.assertEqual(pr.claims, [])

    def test_pattern_row_is_its_own_entity_energy_only(self):
        r = row(brand_name="LG", model_name="14U40V", model_number="14U40V**", mux_device="Yes", discrete_graphics_frame_buffer_data_width_bits="128")
        pr = parse([r], "14U40V**", True)
        key = next(i for i in pr.identifiers if i.get("role") == "key")
        self.assertEqual((key["scheme"], key["value"]), ("x_energystar_model_pattern", "14U40V**"))
        self.assertEqual({c["method"]["extractor"] for c in pr.claims}, {K.PATTERN_EXTRACTOR})
        self.assertNotIn("gpu.type", claims(pr))                              # a pattern never asserts the tested configuration's GPU
        self.assertIs(claims(pr)["gen.is_pattern"]["value"], True)
        self.assertEqual(set(pr.fingerprints["non_transfer_keys"]), {"gpu.mux"})

    def test_upc_on_concrete_row_is_gtin_on_pattern_row_a_lookup_alias(self):
        pr = parse([row(upc="199291406667")])
        self.assertTrue(any(i["scheme"] == "gtin" for i in pr.identifiers))
        pr = parse([row(model_number="14U40V**", upc="195174160428")], "14U40V**", True)
        self.assertFalse(any(i["scheme"] == "gtin" for i in pr.identifiers))
        self.assertTrue(any(a["kind"] == "covered_upc" for a in pr.aliases))


class Wiring(unittest.TestCase):
    def test_registry_and_category(self):
        m = R.SOURCES["energystar-computers"]
        self.assertEqual((m["category"], m["module"], m["importer"]), ("laptops", "energystar_computers", "model"))
        self.assertEqual(R.adapter_for("energystar-computers").dataset, "rxdj-2c88")
        cat = yaml.safe_load((CODE / "research" / "laptops" / "category.yaml").read_text())
        self.assertIn("es_pattern_entities", cat["features"])
        self.assertEqual(cat["es_patterns"]["source"], "energystar-computers")
        self.assertEqual(cat["identity_scope"]["cross_market_brands"], "*")

    def test_every_emitted_key_is_a_profile_key(self):
        prof = {s["key"] for s in yaml.safe_load((CODE / "research" / "laptops" / "spec-profile.yaml").read_text())["specs"]}
        emitted = {f[1] for f in K.FIELDS} | {"gpu.type", "cert.energy_star", "cert.es_date", "gen.is_pattern"}
        self.assertEqual(emitted - prof, set())

    def test_policies_allowlists_pending_and_pattern_energy_only(self):
        d = yaml.safe_load((CODE / "data" / "decisions" / "policies.yaml").read_text())
        pol = {p["id"]: p for p in d["claim_policies"]}
        conc, pat = pol["claim/laptops-energystar@1"], pol["claim/laptops-es-pattern@1"]
        for p in (conc, pat):                      # the coordinator approves at release: assert the invariant, never the state
            ap = p["approval"]
            self.assertTrue(ap["state"] == "pending" or (ap["state"] == "approved" and ap.get("by") and ap.get("at")))
            self.assertEqual(p["match"]["source_ids"], ["energystar-computers"])
            self.assertEqual(p["audit"]["parsers"], {"energystar_computers@1": R.parser_fingerprint("energystar_computers")})
        self.assertEqual(conc["match"]["extractors"], [K.ADAPTER])
        self.assertEqual(pat["match"]["extractors"], [K.PATTERN_EXTRACTOR])
        self.assertEqual(set(pat["match"]["keys"]["energystar-computers"]), set(K.PATTERN_KEYS))
        self.assertFalse({k for k in pat["match"]["keys"]["energystar-computers"] if k.startswith("gpu.")})
        emitted = {f[1] for f in K.FIELDS} | {"gpu.type", "cert.energy_star", "cert.es_date", "gen.is_pattern"}
        self.assertEqual(set(conc["match"]["keys"]["energystar-computers"]), emitted)
        self.assertEqual(conc["match"]["tiers"], ["regulatory"])


if __name__ == "__main__":
    unittest.main()
