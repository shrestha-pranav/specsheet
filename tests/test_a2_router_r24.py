"""A2-router2 r24: TP-Link EOS list + ASUS EOL list in router_eol@2, pure parsers. No network.  python3 -m unittest tests.test_a2_router_r24"""
import sys, unittest
from decimal import Decimal
from pathlib import Path

CODE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CODE / "crawler" / "adapters"))
import _contract as C  # noqa: E402
import router_eol as R  # noqa: E402


def w(x, y, t):
    return f'<word xMin="{x}" yMin="{y}" xMax="{x + 10}" yMax="{y + 8}">{t}</word>'


def row(y, model, ver, reg, nd, ed, dy=0):
    mw = model.split()
    s = "".join(w(60 + 33 * i, y, t) for i, t in enumerate(mw)) + w(172, y, ver) + w(259, y, reg) + w(320, y + dy, "Description")
    return s + w(510, y + dy, nd) + w(665, y + dy, ed)


PAGE = "<doc><page width='1'>" + w(70, 10, "Models") + row(100, "Archer AX55", "1.6", "US", "1/23/2025", "7/23/2025", dy=13) \
    + row(160, "Archer AX55", "2.6", "USW", "2/22/2025", "8/22/2025") \
    + row(220, "Archer C7", "5.8", "US", "9/27/2021", "3/26/2022") + row(280, "Archer C7", "5.8", "US", "12/1/2023", "5/29/2024") \
    + row(340, "Archer C7", "4.0", "US", "Before", "Before") \
    + row(400, "Archer A10", "1.0", "US", "12/31/2021", "6/29/2022") + "</page></doc>"


def snap(url="https://x/doc"):
    return C.Snapshot("sha256:ab", C.Ref("router-eol", "k", url, {}), 200, "2026-12-19T00:00:00Z", url, {})


class T(unittest.TestCase):
    def test_tp_rows(self):
        r = R.tp_rows(PAGE)
        self.assertIn(("Archer AX55", "1.6", "US", "2025-07-23"), r)       # date cells centred vertically (dy) still reach their row
        self.assertIn(("Archer AX55", "2.6", "USW", "2025-08-22"), r)
        self.assertEqual([x for x in r if x[1] == "4.0"], [])               # 'Before' dates dropped

    def test_tp_matching_keys(self):
        g = R.tp_by_key(R.tp_rows(PAGE))
        self.assertEqual(g[(R.norm("Archer AX55"), Decimal("1.6"))], ({"2025-07-23"}, True))
        self.assertEqual(R.vnum("V1.60"), R.vnum("1.6"))                       # list 1.6 == stored V1.60
        self.assertEqual(R.vnum("V2"), R.vnum("2.0"))
        self.assertNotEqual(R.vnum("V1.2"), R.vnum("1.26"))
        self.assertEqual(len(g[(R.norm("Archer C7"), Decimal("5.8"))][0]), 2)   # same model+version, two dates: ambiguous, discover skips it
        self.assertFalse(g[(R.norm("Archer AX55"), Decimal("2.6"))][1])        # USW only: no US row, skipped

    def test_tp_claims(self):
        b = {"maker": "tplink", "brand": "tp_link", "model": "Archer AX55", "revs": {"V1.60": "2025-07-23"}}
        pr = R.parse_bundle(snap("https://static.tp-link.com/a.pdf"), b)
        self.assertEqual([c["key"] for c in pr.claims], ["sup.eol_policy"])    # never security_updates_until
        c = pr.claims[0]
        self.assertEqual(c["locator"]["hw_rev"], "V1.60")
        self.assertIn("2025-07-23", c["value"])
        self.assertIn("end of sales", c["value"])
        self.assertNotIn("http", c["value"] + c["raw"])
        self.assertEqual(pr.sources[0]["linked_from"], R.TP_FAQ)
        self.assertTrue(any(i["scheme"] == "hw_version" and i["revision_label"] == "V1.60" and i["value"] == "Archer AX55 V1.60" for i in pr.identifiers))

    def test_tp_pick_duplicate_revisions(self):
        g = R.tp_by_key(R.tp_rows(PAGE))
        self.assertEqual(R.tp_pick({"V1.60": ["a"]}, ["Archer AX55"], g), {"V1.60": "2025-07-23"})
        self.assertEqual(R.tp_pick({"V1.60": ["a", "b"]}, ["Archer AX55"], g), {})              # same label, two entities
        self.assertEqual(R.tp_pick({"V1.60": ["a"], "V1.6": ["b"]}, ["Archer AX55"], g), {})    # numerically equal labels

    def test_pdf_extraction_failure(self):
        with self.assertRaises(RuntimeError):
            R.pdf_bbox(b"not a pdf")
        class Net:
            def get(self, url, d):
                class Rr: status_code, text, content = 200, 'href="https://static.tp-link.com/x/EOS_List_Home - V9.pdf"', b"%PDF-broken"
                return Rr()
        refs, stats = [], {}
        err = R.RouterEol().discover_tplink(refs, stats, Net())
        self.assertIn("extraction failed", err); self.assertEqual(refs, [])

    def test_asus(self):
        html = ('<span class="eol-name">RT-AC66U_B1</span><span class="eol-name">GT6 (only EU)</span><span class="eol-name">DSL-N10 (Annex A)</span>'
                '<span class="eol-name">Lyra Voice</span>')
        self.assertEqual(R.asus_names(html), ["RT-AC66U_B1", "Lyra Voice"])    # parenthesised regional / variant notes skipped
        self.assertEqual(R.norm("RT-AC66U B1"), R.norm("RT-AC66U_B1"))
        pr = R.parse_bundle(snap("https://www.asus.com/event/network/eol-product/"), {"maker": "asus", "brand": "asus", "model": "Lyra Voice"})
        self.assertEqual([(c["key"], c["value"]) for c in pr.claims], [("sup.eol_policy", "Listed by ASUS as end-of-life")])
        self.assertNotIn("linked_from", pr.sources[0])


if __name__ == "__main__":
    unittest.main()
