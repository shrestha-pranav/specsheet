"""r47 water-heaters: discover -> fetch -> parse through the adapter's real grouping path (Codex r46b P3), with the ENERGY STAR Socrata fetch
mocked by a tiny synthetic page (invented brands / model numbers). Blob store redirected to a temp dir; no network.

  python3 -m unittest tests.test_wh_r47_discover
"""
import json, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

CODE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CODE / "crawler" / "adapters"))
import _contract as C  # noqa: E402
import energystar_waterheaters as W  # noqa: E402

BASE = {"markets": "United States, Canada", "date_certified": "2024-05-06T00:00:00.000", "connected_capable": "No", "draw_pattern": "High-Usage"}
ROWS = [
    dict(BASE, pd_id="9100001", brand_name="Zorvex", model_number="ZHP50-T2-AB1, ZHP65-T2-AB1", type="Hybrid/Electric Heat Pump",
         heat_pump_type="240 Volt Integrated HPWH", fuel="Electric", storage_volume_gallons="47", uniform_energy_factor_uef="3.70"),
    dict(BASE, pd_id="9100002", brand_name="Zorvex", model_number="ZHP50-T2-AB1", type="Hybrid/Electric Heat Pump",
         heat_pump_type="240 Volt Integrated HPWH", fuel="Electric", storage_volume_gallons="47", uniform_energy_factor_uef="3.70"),
    dict(BASE, pd_id="9100003", brand_name="Quillon", model_number="QT-199M-(N,P) 1**", type="Gas Tankless", fuel="Natural Gas, Propane",
         storage_volume_gallons="1", uniform_energy_factor_uef="0.96"),
    dict(BASE, pd_id="9100004", brand_name="Sunvale", model_number="SV-C1-40", type="Gas Storage", fuel="Natural Gas", markets="Canada",
         storage_volume_gallons="40", uniform_energy_factor_uef="0.64"),
    dict(BASE, pd_id="9100005", brand_name="Sunvale", model_number="", type="Gas Storage", fuel="Natural Gas"),
]


class DiscoverPath(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        p = mock.patch.object(C, "ROOT", Path(self.tmp.name)); p.start(); self.addCleanup(p.stop)
        self.urls = []

        def fake(store, ref, url, delay, ext, adapter, headers=None, store_body=True):
            self.urls.append(url)
            sha = store.put(json.dumps(ROWS).encode(), ext)
            snap = C.Snapshot(sha, ref, 200, "2026-12-28T00:00:00Z", url, {})
            store.append(snap, adapter, ext)
            return snap, store.read(sha, ext)
        p = mock.patch.object(C, "http_snapshot", fake); p.start(); self.addCleanup(p.stop)
        self.a = W.EnergyStarWaterHeaters()

    def test_discover_groups_rows_by_brand_and_model(self):
        d = self.a.discover(None, None)
        self.assertTrue(d.complete)
        self.assertEqual(len(self.urls), 1)
        self.assertIn("data.energystar.gov/resource/pbpq-swnu.json", self.urls[0])
        refs = {r.key: r.hints for r in d.refs}
        self.assertEqual(d.checkpoint["rows"], 5)
        self.assertEqual(d.checkpoint["rejected_model_cells"], 1, "blank model cell rejected, not invented")
        self.assertEqual(sorted(h["model"] for h in refs.values()), ["QT-199M-(N,P) 1**", "SV-C1-40", "ZHP50-T2-AB1", "ZHP65-T2-AB1"])
        z = [h for h in refs.values() if h["model"] == "ZHP50-T2-AB1"][0]
        self.assertEqual(sorted(z["pd_ids"]), ["9100001", "9100002"], "re-filings of one model share a group")
        self.assertTrue(z["multi_model_cell"])
        self.assertFalse(z["pattern"])
        q = [h for h in refs.values() if h["brand"] == "quillon"][0]
        self.assertEqual(q["model"], "QT-199M-(N,P) 1**", "parenthesised comma does not split the model cell")
        self.assertTrue(q["pattern"])
        self.assertEqual(d.checkpoint["patterns"], 1)
        self.assertEqual(len(d.refs), 4)

    def test_fetch_and_parse_end_to_end(self):
        d = self.a.discover(None, None)
        out = {}
        for ref in d.refs:
            snap = self.a.fetch(ref, None, None)
            self.assertEqual(snap.status, 200)
            out[ref.hints["model"]] = self.a.parse(snap, self.a.store, None)
        z = {c["key"]: c for c in out["ZHP50-T2-AB1"].claims}
        self.assertEqual((z["energy.uef"]["value"], z["capacity.tank_gal"]["value"]), (3.7, 47))
        self.assertEqual(z["energy.uef"]["method"]["extractor"], W.ADAPTER)
        self.assertEqual(z["energy.uef"]["conditions"], {"test_procedure": "appendix_e", "draw_pattern": "high"})
        self.assertEqual(sorted(i["value"] for i in out["ZHP50-T2-AB1"].identifiers if i["scheme"] == "x_energystar_pd_id"), ["9100001", "9100002"])
        t = {c["key"]: c for c in out["QT-199M-(N,P) 1**"].claims}
        self.assertEqual(t["energy.uef"]["method"]["extractor"], W.PATTERN_EXTRACTOR)
        self.assertNotIn("capacity.tank_gal", t, "tankless placeholder volume blanked")
        self.assertIs(t["gen.is_pattern"]["value"], True)
        self.assertEqual(out["ZHP65-T2-AB1"].claims[0]["method"]["extractor"], W.ADAPTER)

    def test_canada_only_group_parses_to_absence(self):
        d = self.a.discover(None, None)
        ref = [r for r in d.refs if r.hints["brand"] == "sunvale"][0]
        pr = self.a.parse(self.a.fetch(ref, None, None), self.a.store, None)
        self.assertEqual(pr.claims, [])
        self.assertIn("Canada-only", pr.absences[0]["reason"])

    def test_failed_page_is_incomplete(self):
        with mock.patch.object(C, "http_snapshot", lambda *a, **k: (C.Snapshot("sha256:", a[1], 503, "t", a[2], {}), None)):
            d = self.a.discover(None, None)
        self.assertFalse(d.complete)
        self.assertEqual(d.refs, [])


if __name__ == "__main__":
    unittest.main()
