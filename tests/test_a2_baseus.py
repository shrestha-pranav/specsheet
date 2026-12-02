"""2026-12-01 A2-baseus (team/reports/2026-12-01-A2-baseus.md): the Baseus US store adapters (crawler/adapters/baseus_store.py): title-model /
SKU-stem identity, token-sharing suffixes, gallery OCR phrases (conf gate, negation, disagreement), policy invariants. Stored-snapshot checks
skip when raw/ is absent.

  python3 -m unittest tests.test_a2_baseus
"""
import sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "crawler" / "adapters"))
import yaml  # noqa: E402
import _contract as C  # noqa: E402
import baseus_store as B  # noqa: E402
import registry as R  # noqa: E402


def snap():
    return C.Snapshot("sha256:x", C.Ref("baseus-us-powerbanks", "k", "https://www.baseus.com/products/k"), 200, "2026-12-01T00:00:00Z", "https://www.baseus.com/products/k", {})


class Identity(unittest.TestCase):
    def test_title_model(self):
        self.assertEqual(B.title_model("Baseus EnerFill FC41 Power Bank with Cables 25000mAh 145W"), "FC41")
        self.assertEqual(B.title_model("Baseus PicoGo AH22 Digital Display 3-Port Fast Charger 100W"), "AH22")
        self.assertIsNone(B.title_model("Baseus GaN5 Pro 3 Ports Fast Charger 65W"), "GaN5 is a line name, not a model")
        self.assertIsNone(B.title_model("Baseus AM71 + FC41 bundle"), "two tokens = no model")

    def test_sku_model(self):
        self.assertEqual(B.sku_model(["CCGP180201", "CCGP180202"])[0], "CCGP1802")
        self.assertEqual(B.sku_model(["P10063801323-00", "P10063801733-00", "P10063801S13-00"])[0], "P10063801")
        self.assertEqual(B.sku_model(["PPAD000214"])[0], "PPAD000214")
        self.assertIsNone(B.sku_model(["CCGN030001", "CCGP040102"])[0], "two stems")
        self.assertIsNone(B.sku_model(["E0119800", "P10162603123-00"])[0])

    def test_suffixes(self):
        def pg(h, t, *sk):
            return {"handle": h, "title": t, "variants": [{"sku": s} for s in sk]}
        ps = [pg("a", "Baseus X FC41 PB 25000mAh 145W", "E1"), pg("b", "Baseus X FC41 PB 10000mAh 67W", "E2"),
              pg("c", "Baseus CJ11 Charger 45W", "E3"), pg("d", "Baseus CJ11 Charger 100W", "E4"),
              pg("e", "Baseus AH22 100W", "E5", "E6"), pg("f", "Baseus AH22 100W Dark Cherry Edition", "E6", "E5"),
              pg("g", "Baseus AM31 Mini 5000mAh 20W", "E7"), pg("h", "Baseus AM31 with Stand 5000mAh 20W", "E8")]
        s = B.model_suffixes(ps)
        self.assertEqual((s["a"], s["b"]), ("25000", "10000"))
        self.assertEqual((s["c"], s["d"]), ("45W", "100W"))
        self.assertEqual((s["e"], s["f"]), ("", ""), "pages that share a SKU are one product")
        self.assertEqual((s["g"], s["h"]), (None, None), "same capacity and watts: inseparable")

    def test_keep(self):
        c, p = B.BaseusChargers(), B.BaseusPowerbanks()
        self.assertTrue(c.keep({"title": "Baseus PicoGo AH11 4-Port Fast Charger 3C+U 140W", "product_type": "Chargers"}), "a port '+' is a layout")
        self.assertFalse(c.keep({"title": "Baseus GaN5 Pro 2 Pack 3-Port Fast Charger 2C+U 65W", "product_type": "Chargers"}))
        self.assertFalse(c.keep({"title": "Baseus PicoGo AF21 3-in-1 Qi2.2 Wireless Charger", "product_type": "Chargers"}))
        self.assertFalse(c.keep({"title": "Baseus GaN 2 in 1 Power Bank 45W 10000mAh", "product_type": "Chargers"}))
        self.assertFalse(c.keep({"title": "Baseus Dual USB-C Car Charger 60W", "product_type": "Car Chargers"}))
        self.assertTrue(p.keep({"title": "Baseus EnerFill FC41 Power Bank 20000mAh 100W", "product_type": "Power Banks"}))
        self.assertFalse(p.keep({"title": "Baseus AM52 Power Bank + PicoGo AH11 Charger Bundle", "product_type": "Power Banks"}))


class Gallery(unittest.TestCase):
    def run_(self, lines, conf=95):
        pr = C.ParseResult()
        im = {"src": "https://cdn.shopify.com/s/files/x/FC41_12.jpg", "lines": [[[w, conf] for w in l.split()] for l in lines]}
        B.gallery_claims(pr, "baseus_powerbanks@2", snap(), "FC41", [im])
        return {c["key"]: c for c in pr.claims}

    def test_phrases(self):
        c = self.run_(["Single-Port 140W Max", "PD 3.1 PPS", "18.2 oz 2.95 x 1.02 x 6.50 in"])
        self.assertEqual(c["out.max_single_port_w"]["value"], 140.0)
        self.assertIs(c["pd.pps"]["value"], True)
        self.assertAlmostEqual(c["phys.weight"]["value"], 516.0, 1)
        self.assertEqual(len(c), 3, "dimensions axis order is not read")

    def test_gates(self):
        self.assertEqual(self.run_(["Single-Port 140W Max"], conf=70), {}, "low-confidence words are never read")
        self.assertEqual(self.run_(["No PPS support"]), {}, "negation")
        self.assertEqual(self.run_(["Single-Port 140W"]), {}, "needs 'Max'")

    def test_disagreement(self):
        pr = C.ParseResult()
        mk = lambda t: {"src": "https://cdn.shopify.com/a.jpg", "lines": [[[w, 95] for w in t.split()]]}
        B.gallery_claims(pr, "x@1", snap(), "FC41", [mk("Single-Port 140W Max"), mk("Single-Port 100W Max")])
        self.assertEqual([c["status"] for c in pr.claims], ["unknown"])


class TitleFigure(unittest.TestCase):
    """Coordinator ruling 2026-12-01: title headline figure accepted only with exactly one figure of the unit."""
    def claims(self, cls, title):
        ad = cls()
        pr = C.ParseResult()
        ad.title_claims(pr, snap(), "M", title)
        return {c["key"]: c for c in pr.claims}

    def test_charger_single_w(self):
        c = self.claims(B.BaseusChargers, "Baseus PicoGo AH11 4-Port Fast Charger 3C+U 140W")
        self.assertEqual(c["out.max_total_w"]["value"], 140.0)
        self.assertEqual(c["out.max_total_w"]["raw"], "140W", "value_raw is the literal figure")
        self.assertEqual(self.claims(B.BaseusChargers, "Baseus Charger 65W USB-C 100W"), {}, "two W figures: nothing")
        self.assertEqual(self.claims(B.BaseusChargers, "Baseus Fast Charger"), {})

    def test_powerbank_single_mah(self):
        c = self.claims(B.BaseusPowerbanks, "Baseus EnerFill FC41 Power Bank 20000mAh 100W")
        self.assertEqual(c["cap.cell_mah"]["value"], 20000)
        self.assertEqual(c["cap.cell_mah"]["raw"], "20000mAh")
        self.assertNotIn("out.max_total_w", c, "W in a power-bank title is never read")
        self.assertEqual(self.claims(B.BaseusPowerbanks, "Baseus Power Bank 10000mAh 5000mAh"), {}, "two mAh figures: nothing")
        self.assertEqual(self.claims(B.BaseusPowerbanks, "Baseus Power Bank 20W"), {})


class Stored(unittest.TestCase):
    def test_stored(self):
        for cls in (B.BaseusChargers, B.BaseusPowerbanks):
            ad = cls()
            latest = ad.store.latest()
            if not latest:
                self.skipTest("no stored baseus snapshots")
            models = {}
            for key, s in latest.items():
                sn = C.Snapshot(s["snapshot"], C.Ref(ad.source_id, key, s["url"]), 200, s["fetched_at"], s["final_url"], {})
                pr = ad.parse(sn, ad.store, None)
                m = [i["value"] for i in pr.identifiers if i["scheme"] == "mfr_model"]
                self.assertLessEqual(len(m), 1)
                if m:
                    models.setdefault(m[0], []).append(key)
            self.assertTrue(models)


class Policy(unittest.TestCase):
    def test_pending_and_pinned(self):
        d = yaml.safe_load((ROOT / "data" / "decisions" / "policies.yaml").read_text())
        act = {x["id"]: x for x in d["claim_policies"]}
        self.assertNotIn("claim/mfr-baseus@1", act, "split into one policy per extractor; @1 is retired")
        for pid, src, ext in (("claim/mfr-baseus-chargers@3", "baseus-us-chargers", "baseus_chargers@2"),
                              ("claim/mfr-baseus-powerbanks@3", "baseus-us-powerbanks", "baseus_powerbanks@2")):
            p = act[pid]
            ap = p["approval"]
            self.assertTrue(ap["state"] == "pending" or (ap.get("by") and ap.get("at")), "pending, or approved with by + at")
            self.assertEqual(p["audit"]["parsers"][ext], R.parser_fingerprint("baseus_store"))
            self.assertEqual(p["match"]["extractors"], [ext])
            self.assertEqual(set(p["match"]["keys"]), {src})
            self.assertFalse(set(p["match"]["keys"][src]) & {"out.usb_c_count", "out.usb_a_count", "out.port_count", "id.msrp_us"},
                             "port counts and msrp stay preview")
            self.assertFalse([k for k in p["match"]["keys"][src] if k.startswith("pd.") and k not in ("pd.pps", "pd.max_fixed_voltage")])
            self.assertIn("out.max_total_w" if src.endswith("chargers") else "cap.cell_mah", p["match"]["keys"][src])
            self.assertEqual(R.SOURCES[src]["module"], "baseus_store")


if __name__ == "__main__":
    unittest.main()
