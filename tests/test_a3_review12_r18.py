"""A3-fix r18 2026-12-05 (reviews/2026-12-05-astra-review-12.md): regression fixtures for review-12 P1-2 (Baseus), P1-3 (adapter identity),
the gan_marketing negation gap and the app.js dual-bound gap (the latter is in tests/test_presets.py). Pure fixtures, no network.

  python3 -I tests/test_a3_review12_r18.py
"""
import gzip, json, sys, types, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "crawler" / "adapters")); sys.path.insert(0, str(ROOT / "crawler"))
import _contract as C  # noqa: E402
import baseus_store as B  # noqa: E402
import gan_marketing as GM  # noqa: E402
import proscenic_robovac as PR  # noqa: E402
import shopify_pwr_r13 as R13  # noqa: E402
import vtoman_stations as VT  # noqa: E402

SNAP = types.SimpleNamespace(fetched_at="2026-12-05T00:00:00Z")
PPS_ROW = "Type-C1 Output : 3.3-11V=3A; 5V=3A; 9V=3A; 20V=3.25A\n"
FIXED_ROW = "Type-C1 Output : 5V=3A; 9V=3A; 20V=3.25A\n"
PROTO = "Fast charging protocols: PD 3.0, PPS\n"


def manual(title, text, text4, cat="chargers"):
    pr = C.ParseResult(); pr.fingerprints = {}
    B.manual_claims(pr, "baseus_chargers@3", SNAP, "M", title, {"url": "x/y.pdf", "text": text, "text4": text4}, cat)
    return {c["key"]: c["value"] for c in pr.claims}, pr.fingerprints


class BaseusPps(unittest.TestCase):
    """Power-bank path (its gate does not require every port row to agree), where the review reproduced a single-read PPS."""
    T = "Baseus Power Bank 20000mAh"
    CAP = "Capacity: 20000mAh/3.7V/74Wh\n"

    def run_pb(self, a, b):
        return manual(self.T, self.CAP + a, self.CAP + b, "power-banks")

    def test_single_read_pps_row_rejected(self):
        c, fp = self.run_pb(PPS_ROW, FIXED_ROW)
        self.assertEqual(c.get("cap.energy_wh"), 74.0)
        self.assertNotIn("pd.pps", c)
        self.assertIn("manual_pps", fp)

    def test_single_read_protocol_mention_rejected(self):
        c, _ = self.run_pb(FIXED_ROW + PROTO, FIXED_ROW)
        self.assertNotIn("pd.pps", c)

    def test_agreeing_reads_accepted(self):
        c, _ = self.run_pb(PPS_ROW, PPS_ROW)
        self.assertIs(c.get("pd.pps"), True)
        c, _ = self.run_pb(FIXED_ROW + PROTO, FIXED_ROW + PROTO)
        self.assertIs(c.get("pd.pps"), True)
        c, _ = self.run_pb(PPS_ROW, FIXED_ROW + PROTO)         # one read a range row, the other the protocol list: both show PPS
        self.assertIs(c.get("pd.pps"), True)


class BaseusIdentity(unittest.TestCase):
    def test_multi_model_title_does_not_fall_back_to_sku(self):
        ad = B.BaseusChargers()
        m, basis = ad.model_of("Baseus AM71 and FC41 Fast Charger 65W", ["CCGN030001"], "")
        self.assertIsNone(m)
        self.assertIn("ambiguous", basis)

    def test_absent_title_model_still_uses_sku(self):
        ad = B.BaseusChargers()
        self.assertEqual(ad.model_of("Baseus GaN5 Pro 3 Ports Fast Charger 65W", ["CCGP180201", "CCGP180202"], None)[0], "CCGP1802")
        self.assertEqual(ad.model_of("Baseus Adaman Power Bank", ["PPAD000214"], None)[0], "PPAD000214")

    def test_single_title_model_unchanged(self):
        self.assertEqual(B.BaseusChargers().model_of("Baseus PicoGo AH22 Charger 100W", ["X1"], "")[0], "AH22")


class BaseusCapacity(unittest.TestCase):
    def test_whole_token_numbers(self):
        self.assertEqual(B.mah_figures("Baseus 120000mAh Power Station"), [120000])
        self.assertEqual(B.mah_figures("Baseus 20,000mAh and 10 000 mAh and 5000mAh"), [20000, 10000, 5000])
        self.assertEqual(B.mah_figures("1.20000mAh"), [], "a decimal fragment is not a whole token")
        self.assertEqual(B.capacity("Baseus Power Bank 20000mAh"), 20000)

    def title_claims(self, title):
        pr = C.ParseResult(); pr.fingerprints = {}
        B.BaseusPowerbanks().title_claims(pr, types.SimpleNamespace(fetched_at="2026-12-05T00:00:00Z", snapshot="sha256:x", ref=types.SimpleNamespace(url="u", key="k")), "M", title)
        return {c["key"]: c["value"] for c in pr.claims}

    def test_truncated_capacity_not_published(self):
        self.assertEqual(self.title_claims("Baseus Power Bank 120000mAh").get("cap.cell_mah"), 120000)       # never 20000
        self.assertNotEqual(self.title_claims("Baseus Power Bank 120000mAh").get("cap.cell_mah"), 20000)

    def test_repeated_headline_figure_rejected(self):
        self.assertEqual(self.title_claims("Baseus Power Bank 20000mAh (20000mAh Pro)"), {})
        self.assertEqual(self.title_claims("Baseus Power Bank 20000mAh").get("cap.cell_mah"), 20000)

    def test_repeated_figure_blocks_manual_gate(self):
        pb = "Capacity: 20000mAh/3.7V/74Wh\nType-C Output: 5V=3A; 20V=3A\n"
        c, fp = manual("Baseus Power Bank 20000mAh 20000mAh", pb, pb, "power-banks")
        self.assertEqual(c, {})
        c, _ = manual("Baseus Power Bank 20000mAh", pb, pb, "power-banks")
        self.assertEqual(c.get("cap.energy_wh"), 74.0)

    def test_repeated_title_watts_blocks_single_port(self):
        t = "Baseus Charger 65W (65W)"
        c, _ = manual(t, "Type-C1 Output : 5V=3A; 20V=3.25A\n", "Type-C1 Output : 5V=3A; 20V=3.25A\n")
        self.assertNotIn("out.max_single_port_w", c)


# ---- Proscenic -----------------------------------------------------------------------------------------------------------------------------
def pro_html(cols, labels=("Navigation Type", "Battery Capacity", "Suction Power")):
    h = '<div class="product-comparison-list product-comparison-list-title">' + "".join(f'<div class="list-item-label">{x}</div>' for x in labels) + "</div>"
    for i, (model, url, cells) in enumerate(cols):
        h += (f'<div class="product-comparison-list product-comparison-list-{i}"><select><option value="{model}" selected data-url="{url}"></option></select>'
              + "".join(f'<div class="list-item-label">{c}</div>' for c in cells) + "</div>")
    return h


def pro_prod(handle, title):
    return {"handle": handle, "title": title, "variants": [{"sku": "880-1", "title": "x"}]}


def pro_parse(html, handle="proscenic-q20-plus", title="Proscenic Q20 Plus Robot Vacuum"):
    url = f"https://www.proscenic.com/products/{handle}"
    snap = C.Snapshot("sha256:x", C.Ref("proscenic-us-robovac", handle, url, {}), 200, "2026-12-05T00:00:00Z", url, {})
    pr = PR.parse_bundle(snap, {"html": html, "products": [pro_prod(handle, title)]})
    return {c["key"]: c["value"] for c in pr.claims}, pr


class Proscenic(unittest.TestCase):
    Q10 = ("Q10", "/products/updated-version-proscenic-q10", ["LiDAR", "5200mAh", "4000Pa"])
    Q20 = ("Q20 Plus", "/products/proscenic-q20-plus", ["LiDAR", "5200 mAh", "6000 Pa"])

    def test_own_column_read(self):
        c, _ = pro_parse(pro_html([self.Q10, self.Q20]))
        self.assertEqual(c.get("clean.suction_pa"), 6000)

    def test_label_names_other_model_abstains(self):
        bad = ("Q20 Plus", "/products/proscenic-q20-plus", ["LiDAR", "5200mAh", "4000Pa"])           # column labelled Q20 Plus, Q10 numbers
        mislabelled = ("Q10", "/products/proscenic-q20-plus", ["LiDAR", "5200mAh", "4000Pa"])         # Q20 Plus page URL under the Q10 label
        c, pr = pro_parse(pro_html([mislabelled, self.Q20]))
        self.assertEqual(c, {})
        self.assertTrue(any("another model" in a["reason"] or "columns" in a["reason"] for a in pr.absences))

    def test_url_not_unique_abstains(self):
        dup = ("Q20 Plus", "/products/proscenic-q20-plus", ["LiDAR", "1mAh", "1Pa"])
        c, pr = pro_parse(pro_html([self.Q20, dup]))
        self.assertEqual(c, {})

    def test_q20_label_pointing_at_q10_url_emits_no_q10_values(self):
        col = ("Q20 Plus", "/products/updated-version-proscenic-q10", ["LiDAR", "5200mAh", "4000Pa"])     # the review's reproduction
        c, _ = pro_parse(pro_html([col]), handle="proscenic-q20-plus")
        self.assertEqual(c, {})


# ---- VTOMAN ----------------------------------------------------------------------------------------------------------------------------------
class Vtoman(unittest.TestCase):
    def ident(self, sku, name, title="VTOMAN Jump 600X V-BEYOND Portable Power Station"):
        ad = VT.VtomanStations()
        prod = {"title": title, "variants": [{"sku": sku, "title": "Default"}]}
        return ad.identity(prod, "", [("Specs", {"__product_name__": name})])

    def test_jump600_vs_600x_abstains(self):
        stem, why, _, _ = self.ident("A-US-JUMP600", "VTOMAN Jump 600X", title="VTOMAN Jump 600 Portable Power Station")
        self.assertIsNone(stem); self.assertIn("same model", why)
        stem, why, _, _ = self.ident("A-US-JUMP600X-NEW", "VTOMAN Jump 600", title="VTOMAN Jump 600X Portable Power Station")
        self.assertIsNone(stem)

    def test_consistent_model_accepted(self):
        self.assertEqual(self.ident("A-US-JUMP600X-NEW", "VTOMAN Jump 600X")[0], "JUMP600X")
        self.assertEqual(self.ident("A-US-FlashSpeed Pro 3600", "VTOMAN FlashSpeed Pro 3600", title="VTOMAN FlashSpeed Pro 3600 V-BEYOND Portable Power Station")[0], "FlashSpeed Pro 3600")
        self.assertEqual(self.ident("A-US-JUMP300", "JUMP 300 Power Station", title="VTOMAN Jump 300 V-BEYOND Portable Power Station")[0], "JUMP300")

    def test_title_disagreement_abstains(self):
        stem, why, _, _ = self.ident("A-US-JUMP600X-NEW", "VTOMAN Jump 600X", title="VTOMAN Jump 1800 Portable Power Station")
        self.assertIsNone(stem); self.assertIn("title", why)


# ---- Dabbsson (shopify_pwr_r13) ---------------------------------------------------------------------------------------------------------------
class Dabbsson(unittest.TestCase):
    def ident(self, sku, printed):
        ad = R13.DabbssonStations()
        prod = {"title": "Dabbsson X", "variants": [{"sku": sku, "title": "Default"}]}
        return ad.identity(prod, "", [("Specs", {"General / Model": printed})])

    def test_printed_vs_sku_mismatch_abstains(self):
        model, why, _, _ = self.ident("USOWDBS2000PRO-B-US001", "DBS1000 PRO")
        self.assertIsNone(model); self.assertIn("SKU stem", why)

    def test_consistent_accepted(self):
        self.assertEqual(self.ident("USOWDBS1000PRO-B-US001", "DBS1000 Pro")[0], "DBS1000 PRO")
        self.assertEqual(self.ident("USOWDBS600L-B-US002", "600L")[0], "600L")
        self.assertEqual(self.ident("USOWDBS2300-BPL-US001", "DBS2300 Plus")[0], "DBS2300 PLUS")
        self.assertEqual(self.ident("USOWDBSTURBO12000-B-US001", "TURBO12000")[0], "TURBO12000")

    def test_plus_printed_with_non_plus_sku_abstains(self):
        self.assertIsNone(self.ident("USOWDBS2300-BP-US001", "DBS2300 Plus")[0])

    def test_version_split(self):
        self.assertEqual((R13.DabbssonStations.version, R13.FossibotStations.version, R13.OtterboxChargers.version), (2, 1, 1))


class GanNegation(unittest.TestCase):
    def test_negations_block(self):
        for t in ("No support for GaN", "does not use GaN", "Charger without any GaN", "non-GaN charger", "GaN-free 65W charger", "lacks GaN", "doesn't have GaN"):
            self.assertIsNone(GM.gan_phrase(t), t)

    def test_affirmative_kept(self):
        for t, ph in (("Anker 65W GaN Charger", "GaN"), ("Nano II GaN II 45W", "GaN II"), ("Charger, no cable, GaNPrime", "GaNPrime"), ("100W GaN charger with no cable", "GaN")):
            self.assertEqual(GM.gan_phrase(t), ph, t)


if __name__ == "__main__":
    unittest.main()
