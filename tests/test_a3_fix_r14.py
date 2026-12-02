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


if __name__ == "__main__":
    unittest.main()
