"""A3-fix r14: asus.discover carries dropped sales models / part numbers forward; ecovacs discover skips alias-less groups.

  python3 -I tests/test_a3_fix_r14.py
"""
import json, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "crawler" / "adapters"))
import asus  # noqa: E402


class AsusCarry(unittest.TestCase):
    def run_carry(self, prev, new):
        a = asus.Asus.__new__(asus.Asus)
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "discovery.json").write_text(json.dumps({"refs": prev}))
            a.store = type("S", (), {"dir": Path(d)})()
            a._carry_sales_models(new)
        return new

    def test_sales_model_carried_and_never_overwrites(self):
        prev = [{"url": "u/", "hints": {"configs": [{"part_no": "P1", "sales_model": "G1"}, {"part_no": "P2", "sales_model": "G2"}]}}]
        new = {"u/": {"url": "u/", "hints": {"configs": [{"part_no": "P1", "sales_model": None}, {"part_no": "P2", "sales_model": "NEW"}]}}}
        out = self.run_carry(prev, new)["u/"]["hints"]["configs"]
        self.assertEqual([(c["part_no"], c["sales_model"]) for c in out], [("P1", "G1"), ("P2", "NEW")])

    def test_vanished_part_number_kept_and_marked(self):
        prev = [{"url": "u/", "hints": {"configs": [{"part_no": "P1", "sales_model": "G1"}, {"part_no": "P3", "sales_model": "G3"}]}}]
        new = {"u/": {"url": "u/", "hints": {"configs": [{"part_no": "P1", "sales_model": "G1"}]}}}
        out = self.run_carry(prev, new)["u/"]["hints"]["configs"]
        self.assertEqual([c["part_no"] for c in out], ["P1", "P3"])
        self.assertNotIn("delisted_at", out[0])
        self.assertTrue(out[1]["delisted_at"])

    def test_no_prior_discovery_is_a_noop(self):
        a = asus.Asus.__new__(asus.Asus)
        a.store = type("S", (), {"dir": Path("/nonexistent-r14")})()
        new = {"u/": {"url": "u/", "hints": {"configs": [{"part_no": "P1", "sales_model": None}]}}}
        a._carry_sales_models(new)
        self.assertIsNone(new["u/"]["hints"]["configs"][0]["sales_model"])


class EcovacsNoAlias(unittest.TestCase):
    def test_alias_less_group_is_skipped(self):
        import ecovacs_robovac as E
        src = (ROOT / "crawler" / "adapters" / "ecovacs_robovac.py").read_text()
        self.assertIn("if not aliases:", src)
        ad = E.EcovacsRobovac.__new__(E.EcovacsRobovac)
        items = [{"name": "DEEBOT X1", "alias": ""}, {"name": "DEEBOT T30", "alias": "t30"}]
        orig = (E.is_robot, E.model_name, E.next_data)
        E.is_robot, E.model_name = (lambda p: True), (lambda n: n)
        E.next_data = lambda t: {"props": {"pageProps": {"productData": {"page_data": {"total_page": 1}, "list": items}}}}
        try:
            net = type("N", (), {"get": lambda s, u, d: type("R", (), {"status_code": 200, "text": ""})()})()
            disc = ad.discover(None, net)
        finally:
            E.is_robot, E.model_name, E.next_data = orig
        self.assertEqual([r.key for r in disc.refs], ["deebot-t30"])


class LifecycleR14(unittest.TestCase):
    """r14: a carried-forward config and a recall-only record never publish lifecycle current."""
    @staticmethod
    def mods():
        import importlib.util
        sys.path.insert(0, str(ROOT / "scripts"))
        out = []
        for n, f in (("import_r14", "import.py"), ("v1pub_r14", "v1_publish.py")):
            sp = importlib.util.spec_from_file_location(n, ROOT / "scripts" / f)
            m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); out.append(m)
        return out

    def test_config_carried_forward_is_unknown_with_last_verified(self):
        imp, v1 = self.mods()
        e, other = imp.Ent("laptops", "configuration", "asus"), imp.Ent("laptops", "configuration", "asus")
        e.idents[("mfr_sku", "P1")] = {"value": "P1", "value_raw": "p1"}
        other.idents[("mfr_sku", "P2")] = {"value": "P2", "value_raw": "P2"}
        e.obs = other.obs = {("asus", "u/", "sha:1")}
        w = type("W", (), {"ents": [e, other]})()
        imp.mark_delisted_configs({"l": w}, {("asus", "P1"): "2026-12-01"}, {("asus", "sha:1"): "2026-11-20T00:00:00Z"})
        self.assertNotIn("listing", other.extra)
        lc = v1.lifecycle_of("current", json.dumps(e.extra))
        self.assertEqual(lc, {"state": "unknown", "listing": "delisted", "delisted_at": "2026-12-01", "last_verified": "2026-11-20"})

    def test_recall_only_is_unknown_not_current(self):
        imp, v1 = self.mods()
        e = imp.Ent("power-banks", "model", "x"); e.lifecycle = "current"
        e.claims = [({"key": "gen.record_kind", "value": "recall_only"}, ("cpsc", "r", "sha:9"))]
        e.obs = {("cpsc", "r", "sha:9")}
        imp.mark_recall_only({"p": type("W", (), {"ents": [e]})()}, {("cpsc", "sha:9"): "2026-11-30T01:00:00Z"})
        self.assertIsNone(e.lifecycle)
        self.assertEqual(v1.lifecycle_of(e.lifecycle, json.dumps(e.extra)), {"state": "unknown", "last_verified": "2026-11-30"})
        plain = imp.Ent("power-banks", "model", "x"); plain.lifecycle = "current"
        imp.mark_recall_only({"p": type("W", (), {"ents": [plain]})()}, {})
        self.assertEqual(plain.lifecycle, "current")


if __name__ == "__main__":
    unittest.main()
