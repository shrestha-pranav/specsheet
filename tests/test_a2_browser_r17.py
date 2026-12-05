"""A2-browser r17 2026-12-04: eufy rendered comparison table. Pure fixtures, no network.

  python3 -m unittest tests.test_a2_browser_r17
"""
import sys, unittest
from pathlib import Path

CODE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CODE / "crawler" / "adapters"))
import _contract as C  # noqa: E402
import eufy_robovac as E  # noqa: E402
import yaml  # noqa: E402

URL = "https://us.eufy.com/products/t210t111-eufy-robot-vacuum-omni-s2-pro"


def snap(url=URL):
    return C.Snapshot("sha256:" + "0" * 64, C.Ref("eufy-us-robovac", "k", url, {}), 200, "2026-12-04T00:00:00Z", url, {})


def page(title, heads, rows, prose=""):
    h = f"<html><title>{title}</title><body>{prose}<div class=\"specs-wrapper w-full\">"
    h += "".join(f'<div class="specs-sku-node-wrap"><div title="{x}">{x}</div><div title="alt">alt</div></div>' for x in heads)
    for lab, cells in rows:
        h += f'<div class="specs-product-node-wrap"><h3 class="specs-product-node-title">{lab}</h3><div class="specs-product-node-body">'
        h += "".join(f'<div><p class="specs-normal-node-text">{c}</p></div>' for c in cells) + "</div></div>"
    return h + "FAQ</div></body></html>"


HEADS = ["eufy Robot Vacuum Omni S2 Pro", "eufy Robot Vacuum Omni S2"]
ROWS = [("Suction Power", ["40,000 Pa AeroTurbo", "30,000 Pa AeroTurbo"]),
        ("Robot/Station", ["Robot: 12.83 × 14.09 × 3.86 in\nStation: 15.24 × 18.74 × 26.38 in", "Robot: 12.79 × 13.66 × 3.78 in\nStation: 15.08 × 18.39 × 26.38 in"]),
        ("Clean Types", ["Vacuum and Mop"]), ("Wi-Fi", ["✅", "✅"])]
TITLE = "Anker eufy Omni S2 Pro | Robot Vacuum and Mop with UV-C | eufy US"


def val(pr, key):
    return [c.get("value") for c in pr.claims if c["key"] == key]


class Eufy(unittest.TestCase):
    def test_own_column_only(self):
        pr = E.parse_bundle(snap(), {"html": page(TITLE, HEADS, ROWS, "40,000 Pa Peak Suction"), "page_url": URL + "?variant=1"})
        self.assertEqual(val(pr, "clean.suction_pa"), [40000])
        self.assertEqual(val(pr, "phys.robot_dimensions"), [{"length": 325.9, "width": 357.9, "height": 98.0}])
        self.assertEqual(val(pr, "phys.dock_dimensions"), [{"length": 387.1, "width": 476.0, "height": 670.1}])
        key = [i for i in pr.identifiers if i["role"] == "key"]
        self.assertEqual([(i["scheme"], i["value"]) for i in key], [("mfr_model", "Omni S2 Pro")])
        self.assertIn(("mfr_sku", "T210T111"), [(i["scheme"], i["value"]) for i in pr.identifiers])

    def test_sibling_column_never_bound(self):
        pr = E.parse_bundle(snap(), {"html": page(TITLE, HEADS, ROWS)})
        self.assertNotIn(30000, val(pr, "clean.suction_pa"))

    def test_header_not_naming_this_model_binds_nothing(self):
        pr = E.parse_bundle(snap(), {"html": page(TITLE, ["eufy Robot Vacuum Omni S2", "eufy Robot Vacuum Omni S1"], ROWS)})
        self.assertEqual(pr.claims, [])
        self.assertEqual(pr.absences[0]["key"], "*")

    def test_duplicate_headers_bind_nothing(self):
        pr = E.parse_bundle(snap(), {"html": page(TITLE, [HEADS[0], HEADS[0]], ROWS)})
        self.assertEqual(pr.claims, [])

    def test_prose_disagreement_drops_key(self):
        pr = E.parse_bundle(snap(), {"html": page(TITLE, HEADS, ROWS, "Go beyond clean with 35,000 Pa peak suction")})
        self.assertEqual(val(pr, "clean.suction_pa"), [])
        self.assertEqual(pr.fingerprints["dropped_disagreement"][0]["table"], 40000)
        self.assertEqual(val(pr, "phys.robot_height_mm"), [98.0])

    def test_merged_cell_row_skipped(self):
        pr = E.parse_bundle(snap(), {"html": page(TITLE, HEADS, [("Suction Power", ["40,000 Pa"])])})
        self.assertEqual(val(pr, "clean.suction_pa"), [])

    def test_navigation_promo_is_not_page_prose(self):
        prose = "C Series 35,000 Pa, early bird 270off Learn More 40,000 Pa Peak Suction"
        pr = E.parse_bundle(snap(), {"html": page(TITLE, HEADS, ROWS, prose)})
        self.assertEqual(val(pr, "clean.suction_pa"), [40000])

    def test_non_robot_page_is_absence(self):
        pr = E.parse_bundle(snap(), {"html": page("eufy SoloCam S340 Outdoor Security Camera | eufy US", HEADS, ROWS)})
        self.assertEqual((pr.claims, pr.identifiers), ([], []))

    def test_title_suffix_forms(self):
        self.assertEqual(E.model_of("eufy Robot Vacuum Omni E35 - eufy US"), "Omni E35")
        self.assertEqual(E.model_of("eufy Robot Vacuum Omni C28 | HydroJet System | eufy US"), "Omni C28")
        self.assertIsNone(E.model_of("eufy Robot Lawn Mower E15 Gen 2 | eufy US"))


class Policy(unittest.TestCase):
    def test_policy_pending_or_approved_with_by_at(self):
        ps = yaml.safe_load((CODE / "data" / "decisions" / "policies.yaml").read_text())
        pols = ps["claim_policies"]
        p = next(x for x in pols if x["id"] == "claim/mfr-robovac-eufy@1")
        a = p["approval"]
        self.assertTrue(a["state"] == "pending" or (a["state"] == "approved" and a.get("by") and a.get("at")))
        self.assertEqual(p["match"]["source_ids"], ["eufy-us-robovac"])


if __name__ == "__main__":
    unittest.main()
