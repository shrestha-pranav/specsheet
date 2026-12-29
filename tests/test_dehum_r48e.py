"""r48e dehumidifier adapter: ENERGY STAR mgiu-hu4z (crawler/adapters/energystar_dehumidifiers.py). Pure synthetic fixtures (invented brands / model codes,
no source copies, no stored data), no network (the Socrata fetch is mocked with a tiny synthetic page).

  python3 -m unittest tests.test_dehum_r48e
"""
import json, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

CODE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CODE / "crawler" / "adapters"))
import _contract as C  # noqa: E402
import energystar_appliances as E  # noqa: E402
import energystar_dehumidifiers as A  # noqa: E402
import registry as R  # noqa: E402
import yaml  # noqa: E402

BASE = {"markets": "United States, Canada", "date_certified": "2025-03-04T00:00:00.000", "connected_capable": "No", "refrigerant_type": "HFC-32",
        "refrigerant_with_gwp": "HFC-32 (GWP:675 | Lower GWP)", "meets_most_efficient_criteria": "No"}
PORT = dict(BASE, pd_id="9400001", brand_name="Zorvex; Quillon; Sunvale", model_number="ZD22-A1", dehumidifier_type="Portable Dehumidifier",
            dehumidifier_water_removal_capacity_per_appendix_x1_pints_day="22.5", dehumidifier_efficiency_integrated_energy_factor_l_kwh_="1.8",
            annual_energy_consumption_kwh_yr="300", refrigerant_charge_oz="3.5", upc="810000000012;810000000013")
HOME = dict(BASE, pd_id="9400002", brand_name="Vextra", model_number="VXH#-090", dehumidifier_type="Whole-home Dehumidifier",
            dehumidifier_water_removal_capacity_per_appendix_x1_pints_day="90", dehumidifier_efficiency_integrated_energy_factor_l_kwh_="2.4",
            annual_energy_consumption_kwh_yr="1000", whole_home_dehumidifier_case_volume_ft3="4.4", refrigerant_type="R-454B",
            refrigerant_with_gwp="R-454B (GWP:470 | Lower GWP)", refrigerant_charge_oz="24", connected_capable="Yes", connects_using="Wi-Fi",
            upc="810000000029")


def snap(h):
    return C.Snapshot("sha256:" + "0" * 64, C.Ref("energystar-dehumidifiers", f"{h['brand']}|{h['model']}", "https://data.energystar.gov/resource/x.json", h),
                      200, "2026-12-29T00:00:00Z", "https://data.energystar.gov/resource/x.json", {})


def parse(rows, model, pattern):
    h = {"brand": A.primary_brand_id(rows[0]["brand_name"]), "model": model, "pattern": pattern, "pd_ids": [r["pd_id"] for r in rows]}
    return A.EnergyStarDehumidifiers().parse_rows(snap(h), h, rows)


def claims(pr):
    return {c["key"]: c for c in pr.claims}


def gtins(pr):
    return [i["value"] for i in pr.identifiers if i["scheme"] == "gtin"]


class Dehumidifiers(unittest.TestCase):
    def test_registration_and_parser_ids(self):
        self.assertEqual(R.SOURCES["energystar-dehumidifiers"]["category"], "dehumidifiers")
        self.assertEqual(R.parser_info("energystar-dehumidifiers")["parser"], A.ADAPTER)
        self.assertEqual(E.ADAPTER, "energystar_appliances@1", "shared module untouched (its fingerprint is pinned by approved policies)")
        self.assertEqual({x["method"]["extractor"] for x in parse([PORT], "ZD22-A1", False).claims}, {A.ADAPTER})
        self.assertEqual({x["method"]["extractor"] for x in parse([HOME], "VXH#-090", True).claims}, {A.PATTERN_EXTRACTOR})

    def test_portable_values_and_conditions(self):
        pr = parse([PORT], "ZD22-A1", False)
        c = claims(pr)
        self.assertEqual((c["config.es_type"]["value"], c["capacity.pints_per_day"]["value"], c["energy.ief"]["value"], c["energy.annual_kwh"]["value"]),
                         ("portable", 22.5, 1.8, 300))
        self.assertEqual(c["capacity.pints_per_day"]["conditions"], {"test_procedure": "doe_appendix_x1_2019"})
        self.assertEqual(c["energy.ief"]["conditions"], {"test_procedure": "es_certified_doe"})
        self.assertEqual((c["refrigerant.type"]["value"], c["refrigerant.gwp"]["value"], c["refrigerant.charge_oz"]["value"]), ("r32", 675, 3.5))
        self.assertNotIn("dims.case_volume_ft3", c, "blank column = unknown, no claim")
        self.assertEqual(gtins(pr), ["00810000000012"], "the UPC with a bad check digit is dropped, not repaired")

    def test_multi_brand_first_listed_others_alias(self):
        for cell in ("Zorvex; Quillon; Sunvale", "zorvex, Quillon,Sunvale", "Zorvex or Quillon or Sunvale"):
            self.assertEqual(A.primary_brand_id(cell), "zorvex", cell)
        pr = parse([PORT], "ZD22-A1", False)
        self.assertEqual({i["issuer"] for i in pr.identifiers if i["scheme"] == "mfr_model"}, {"zorvex"})
        self.assertEqual([a["text"] for a in pr.aliases], ["Quillon ZD22-A1", "Sunvale ZD22-A1"])
        self.assertEqual(A.filed_brands("Jack&Rose"), ["Jack&Rose"])

    def test_pattern_whole_home_and_transfer(self):
        pr = parse([HOME], "VXH#-090", True)
        c = claims(pr)
        self.assertEqual((c["config.es_type"]["value"], c["dims.case_volume_ft3"]["value"], c["refrigerant.type"]["value"]), ("whole_home", 4.4, "r454b"))
        self.assertEqual(c["conn.protocols"]["value"], ["wifi"])
        self.assertIs(c["gen.is_pattern"]["value"], True)
        self.assertEqual(gtins(pr), [])
        self.assertIn("covered_upc", {a["kind"] for a in pr.aliases})
        for k in ("dims.case_volume_ft3", "refrigerant.charge_oz", "refrigerant.gwp", "conn.connected", "conn.protocols"):
            self.assertIn(k, pr.fingerprints["non_transfer_keys"], k)
        for k in ("capacity.pints_per_day", "energy.ief", "config.es_type"):
            self.assertNotIn(k, pr.fingerprints["non_transfer_keys"], k)

    def test_refrigerant_spellings_and_implausible_capacity(self):
        for s in ("HFC-32", "R32", "R-32"):
            self.assertEqual(A.refrigerant_type(s), "r32", s)
        self.assertEqual(A.refrigerant_type("R290/60g"), "r290")
        self.assertIsNone(A.refrigerant_type("mystery"))
        bad = dict(PORT, dehumidifier_water_removal_capacity_per_appendix_x1_pints_day="1.8")
        self.assertEqual(claims(parse([bad], "ZD22-A1", False))["capacity.pints_per_day"]["status"], "unknown")

    def test_disagreeing_refilings_unknown_and_canada_dropped(self):
        b = dict(PORT, pd_id="9400009", dehumidifier_efficiency_integrated_energy_factor_l_kwh_="1.9")
        c = claims(parse([PORT, b], "ZD22-A1", False))
        self.assertEqual(c["energy.ief"]["status"], "unknown")
        self.assertEqual(c["capacity.pints_per_day"]["value"], 22.5)
        pr = parse([dict(PORT, markets="Canada")], "ZD22-A1", False)
        self.assertEqual((pr.claims, pr.aliases), ([], []))
        self.assertIn("Canada-only", pr.absences[0]["reason"])

    def test_keys_in_profile_category_and_policy_wiring(self):
        prof = yaml.safe_load((CODE / "research" / "dehumidifiers" / "spec-profile.yaml").read_text())
        keys = {s["key"] for s in prof["specs"]}
        emitted = {f[1] for f in A.FIELDS} | {"gen.is_pattern", "cert.es_date", "cert.energy_star"}
        self.assertLessEqual(emitted, keys)
        self.assertLessEqual(set(A.PATTERN_KEYS), emitted)
        for s in prof["specs"]:
            self.assertEqual(bool(s.get("conditions")), "basis_conditions" in s, s["key"])
        meta = yaml.safe_load((CODE / "research" / "dehumidifiers" / "category.yaml").read_text())
        self.assertEqual(meta["es_patterns"], {"source": "energystar-dehumidifiers", "wildcard": "strict_letter"})
        self.assertLessEqual(set(meta["columns"]), keys)
        pol = {p["id"]: p for p in yaml.safe_load((CODE / "data" / "decisions" / "policies.yaml").read_text())["claim_policies"]}
        fp = R.parser_info("energystar-dehumidifiers")["fingerprint"]
        for pid, ext, want in (("claim/dehumidifiers-energystar@1", A.ADAPTER, emitted), ("claim/dehumidifiers-es-pattern@1", A.PATTERN_EXTRACTOR, set(A.PATTERN_KEYS))):
            self.assertEqual(pol[pid]["match"]["extractors"], [ext])
            self.assertEqual(set(pol[pid]["match"]["keys"]["energystar-dehumidifiers"]), want)
            self.assertEqual(pol[pid]["audit"]["parsers"], {A.ADAPTER: fp})


ROWS = [
    dict(PORT, pd_id="9500001"),
    dict(PORT, pd_id="9500002", brand_name="zorvex, Quillon, Sunvale"),
    dict(HOME, pd_id="9500003"),
    dict(PORT, pd_id="9500004", brand_name="Sunvale", model_number="SV-D1", markets="Canada"),
    dict(PORT, pd_id="9500005", brand_name="Sunvale", model_number="V2"),
]


class DiscoverPath(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        p = mock.patch.object(C, "ROOT", Path(tmp.name)); p.start(); self.addCleanup(p.stop)
        self.urls = []

        def fake(store, ref, url, delay, ext, adapter, headers=None, store_body=True):
            self.urls.append(url)
            sha = store.put(json.dumps(ROWS).encode(), ext)
            s = C.Snapshot(sha, ref, 200, "2026-12-29T00:00:00Z", url, {})
            store.append(s, adapter, ext)
            return s, store.read(sha, ext)
        p = mock.patch.object(C, "http_snapshot", fake); p.start(); self.addCleanup(p.stop)
        self.a = A.EnergyStarDehumidifiers()

    def test_discover_fetch_parse_grouping(self):
        d = self.a.discover(None, None)
        self.assertTrue(d.complete)
        self.assertIn("data.energystar.gov/resource/mgiu-hu4z.json", self.urls[0])
        self.assertEqual((d.checkpoint["rows"], d.checkpoint["rejected_model_cells"], d.checkpoint["patterns"]), (5, 1, 1))
        self.assertEqual(sorted(r.key for r in d.refs), ["sunvale|SV-D1", "vextra|VXH#-090", "zorvex|ZD22-A1"])
        out = {r.hints["model"]: self.a.parse(self.a.fetch(r, None, None), self.a.store, None) for r in d.refs}
        self.assertEqual(sorted(i["value"] for i in out["ZD22-A1"].identifiers if i["scheme"] == "x_energystar_pd_id"), ["9500001", "9500002"],
                         "same brand list with other separators / casing folds into one model")
        self.assertEqual(claims(out["VXH#-090"])["capacity.pints_per_day"]["method"]["extractor"], A.PATTERN_EXTRACTOR)
        self.assertEqual(out["SV-D1"].claims, [])


if __name__ == "__main__":
    unittest.main()
