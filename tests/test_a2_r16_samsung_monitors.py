"""A2-sam r16 (2026-12-01): samsung_monitors@1 (spec API bundle of a www.samsung.com /us/monitors page). Pure fixtures, no network."""
import sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "crawler" / "adapters"))
import _contract as C  # noqa: E402
import samsung_monitors as S  # noqa: E402
import registry  # noqa: E402


def run(rows, code="LS27TEST1XZA"):
    snap = C.Snapshot("sha256:x", C.Ref("samsung-us-monitors", code, "https://www.samsung.com/us/monitors/x/y-sku-ls27test1xza/"), 200, "2026-12-01T00:00:00Z", "u", {})
    groups = {}
    for g, n, v in rows:
        groups.setdefault(g, []).append({"name": n, "value": v})
    b = {"group_id": "1", "specs": [{"modelCode": code, "fullSpecs": [{"groupName": g, "specList": l} for g, l in groups.items()]}]}
    return S.parse_bundle(snap, b)


def vals(pr):
    return {c["key"]: c["value"] for c in pr.claims}


BASE = [("Display", "Resolution", "QHD (2,560 x 1,440)"), ("Display", "Panel Type", "IPS"), ("Display", "Frame Rate", "Max 165Hz")]


class T(unittest.TestCase):
    def test_basic(self):
        v = vals(run(BASE))
        self.assertEqual((v["res.native"], v["res.refresh_max"], v["panel.technology"]), ("2560x1440", 165, "IPS"))

    def test_registry(self):
        self.assertEqual(registry.SOURCES["samsung-us-monitors"]["category"], "monitors")

    def test_accessory_page_writes_nothing(self):
        pr = run([("Rolling Stand", "Color", "White")])
        self.assertFalse(pr.claims)

    def test_oled_and_conflicting_refresh(self):
        v = vals(run([("Display", "Resolution", "1920 x 1080"), ("Display", "Panel Type", "OLED"), ("Display", "Frame Rate", "Max 144Hz"), ("Display", "Refresh Rate", "Max 240Hz")]))
        self.assertNotIn("panel.technology", v)
        self.assertNotIn("res.refresh_max", v)

    def test_mini_led_hdr_pd_vrr_flicker(self):
        v = vals(run(BASE + [("Display", "Panel Type", "VA"), ("Display", "Mini LED Local Dimming", "Yes (1,196 zones)"),
                              ("Display", "HDR(High Dynamic Range)", "VESA DisplayHDR True Black 400"), ("Interface", "USB-C Charging Power", "90 W"),
                              ("General Feature", "FreeSync", "FreeSync Premium"), ("General Feature", "G-Sync", "No"), ("General Feature", "Flicker Free", "Yes")]))
        self.assertEqual(v["panel.technology"], "Mini-LED IPS")      # first Panel Type row (IPS) + Mini LED row Yes
        self.assertEqual((v["hdr.vesa_tier"], v["usb.usbc_pd_w"], v["res.vrr_types"], v["flk.pwm"]), ("DisplayHDR True Black 400", 90, ["FreeSync"], "none"))

    def test_hdr_yes_and_pd_no(self):
        v = vals(run(BASE + [("Display", "HDR", "Yes"), ("Interface", "USB-C Charging Power", "No")]))
        self.assertNotIn("hdr.marketed_label", v); self.assertNotIn("usb.usbc_pd_w", v)


if __name__ == "__main__":
    unittest.main()
