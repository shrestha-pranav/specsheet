"""2026-12-01 r14 A2-docs (team/reports/2026-12-01-A2-docs-r14.md): panel-aware manual OCR (crawler/manualocr.py) and the Baseus manual reader
(baseus_store.manual_claims / parse_ports): two-read agreement, identity gates, fail-closed cases. Fixtures are real OCR lines of the stored
Baseus manuals (raw/_documents). The panel splitter test needs PIL only.

  python3 -m unittest tests.test_a2_docs_r14
"""
import sys, types, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "crawler" / "adapters")); sys.path.insert(0, str(ROOT / "crawler"))
import _contract as C  # noqa: E402
import baseus_store as B  # noqa: E402

SNAP = types.SimpleNamespace(fetched_at="2026-12-01T00:00:00Z")
CH65 = """1. Product Parameter
Model No /##zt.: CCGANG65S2-X
Type-C1 Output /H470 + 5V=3A; 9V=3A; 12V=3A; 15V=3A; 20V=3.25A
Type-C2 Output /HH7) : 5V=3A | 9V=3A; 12V=3A; 15V=3A; 20V=3.25A
USB-A Output /I477: 5V=3A;9V=:3A; 12V=3A ;20V=3A
Type-Cl+Type-C2/USB-A Output /H477: 45W+18W
Product Weight: 130g
"""
CH65_B = CH65.replace("15V=3A; 20V=3.25A\nType-C2", "15V=3A; 20V=3.25A\nType-C2")
PB = """Model No.: PPJL65C
Capacity: 5000mAh/14.8V/74Wh(20000mAh/3.7V)
Type-C/Type-C cable output: 5V/9V/12V/15V—3A, 20V—3.25A
USB1/USB2 output: 4.5V—5A(SCP), 5V~4.5A(SCP), 5V/9V=3A, 12V—2.5A
Type-C+Type-C cable output: 20W+45W
weight: About 420g
"""


def run(title, text, text4=None, cat="chargers"):
    pr = C.ParseResult()
    pr.fingerprints = {}
    B.manual_claims(pr, "baseus_chargers@2", SNAP, "M", title, {"url": "x/y.pdf", "text": text, "text4": text4 if text4 is not None else text}, cat)
    return {c["key"]: c["value"] for c in pr.claims}, pr.fingerprints


class Ports(unittest.TestCase):
    def test_rows(self):
        rows = B.parse_ports(CH65)
        self.assertEqual([r[0] for r in rows], ["typec1", "typec2", "usba"])      # the combination row is skipped
        self.assertTrue(all(r[1] == "ok" for r in rows))
        self.assertIn((20.0, 20.0, 3.25), rows[0][2])
        self.assertIn((12.0, 12.0, 3.0), rows[0][2])

    def test_prose_and_tiers_not_ports(self):
        t = "USB port, maximum output is 60W (20V=3A), and it is also\nType-C 30W :5V/9V=3A;12V=2.5A\nType-C Input: 5V=3A\nTotal Output: 5V=3A"
        self.assertEqual(B.parse_ports(t), [])

    def test_unparseable_chunk_is_bad(self):
        rows = B.parse_ports("Type-C Output : 5V=3A; 9V=3A; 20V=1 5A;")
        self.assertEqual(rows[0][1], "bad")

    def test_section_heading(self):
        rows = B.parse_ports("Output:\nUSB1: 5V=3A, 9V=2A\nType-C: 5V=3A, 9V=2.22A, 12V=1.5A")
        self.assertEqual({r[0] for r in rows}, {"usb1", "typec"})
        self.assertEqual(B.parse_ports("Input:\nType-C: 5V=3A, 9V=2A"), [])


class Charger(unittest.TestCase):
    def test_accept(self):
        c, fp = run("Baseus GaN2 3 Ports Fast Charger 65W", CH65)
        self.assertEqual(c, {"out.max_single_port_w": 65.0, "pd.max_fixed_voltage": 20.0, "phys.weight": 130.0})
        self.assertNotIn("pd.pps", c, "a fixed PDO list never says pd.pps (no false either)")

    def test_title_w_must_equal_best_port(self):
        c, fp = run("Baseus GaN2 3 Ports Fast Charger 100W", CH65)
        self.assertEqual(c, {})
        self.assertIn("rejected", fp["manual"])

    def test_port_count_gate(self):
        c, fp = run("Baseus GaN2 4 Ports Fast Charger 65W", CH65)
        self.assertEqual(c, {})

    def test_conflicting_copies_are_unresolved(self):
        t = CH65 + "Type-C1 Output: 5V=3A; 9V=3A; 12V=3A; 15V=3A; 20V=3.2A\n"
        c, fp = run("Baseus GaN2 3 Ports Fast Charger 65W", t)
        self.assertEqual(c, {})

    def test_single_read_weight_not_taken(self):
        nw = CH65.replace("Product Weight: 130g", "")
        c, _ = run("Baseus GaN2 3 Ports Fast Charger 65W", CH65, nw)
        self.assertNotIn("phys.weight", c, "one read (only one layout pass printed it) is not agreement")
        c2, _ = run("Baseus GaN2 3 Ports Fast Charger 65W", CH65, CH65.replace("130g", "13Og"))
        self.assertNotIn("phys.weight", c2, "a misread weight in the other pass leaves a single read")
    def test_variant_weight_rejected(self):
        t = CH65.replace("Product Weight: 130g", "Product Weight: 301g (240W)")
        c, _ = run("Baseus GaN2 3 Ports Fast Charger 65W", t)
        self.assertNotIn("phys.weight", c)


class PowerBank(unittest.TestCase):
    def test_accept_series_notation(self):
        c, _ = run("Baseus Elf Power Bank 65W 20000mAh", PB, cat="power-banks")
        self.assertEqual(c.get("cap.energy_wh"), 74.0)
        self.assertEqual(c.get("phys.weight"), 420.0)

    def test_inconsistent_capacity_rejected(self):
        t = PB.replace("5000mAh/14.8V/74Wh(20000mAh/3.7V)", "10000mAh/7.4V/74Wh")
        c, fp = run("Baseus Adaman2 Power Bank 30W 10000mAh", t, cat="power-banks")
        self.assertEqual(c, {})
        self.assertIn("rejected", fp["manual"])

    def test_title_mah_must_be_on_the_line(self):
        c, _ = run("Baseus Elf Power Bank 65W 30000mAh", PB, cat="power-banks")
        self.assertEqual(c, {})


class Panels(unittest.TestCase):
    def test_xy_cut(self):
        from PIL import Image, ImageDraw
        import manualocr as M
        im = Image.new("L", (1600, 800), 255)
        d = ImageDraw.Draw(im)
        d.rectangle((5, 5, 1594, 794), outline=0, width=1)                  # thin frame line: below the ink floor / full-height line = blank
        for x0 in (60, 560, 1060):
            for y in range(80, 700, 40):
                d.rectangle((x0, y, x0 + 400, y + 12), fill=0)               # text-like lines
        sp = M.panels(im)
        self.assertEqual(len(sp), 3)
        self.assertEqual([round(b[0], -2) for b in sp], [100, 600, 1100])

    def test_deskew_noop_on_straight(self):
        from PIL import Image, ImageDraw
        import manualocr as M
        im = Image.new("L", (900, 600), 255)
        d = ImageDraw.Draw(im)
        for y in range(60, 540, 30):
            d.rectangle((60, y, 840, y + 8), fill=0)
        _, ang = M.deskew(im)
        self.assertEqual(ang, 0.0)


if __name__ == "__main__":
    unittest.main()
