"""A2-mon3 r19 (2026-12-05): philips_monitors@1 parse rules (pure fixtures, no network) + the Philips monitor/TV vs Hue brand-name split."""
import sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "crawler" / "adapters"))
sys.path.insert(0, str(ROOT / "scripts"))
import _contract as C  # noqa: E402
import philips_monitors as P  # noqa: E402
import registry  # noqa: E402


def run(rows, code="346B1C"):
    snap = C.Snapshot("sha256:x", C.Ref("philips-us-monitors", code, f"https://www.usa.philips.com/c-p/{code}_27/lcd-monitor"), 200, "2026-12-05T00:00:00Z", "u", {})
    return P.parse_rows(snap, {"code": code, "title": "LCD monitor " + code + "/27 | Philips", "rows": [[n, [v]] for n, v in rows]})


def vals(pr):
    return {c["key"]: c["value"] for c in pr.claims}


BASE = [("Panel Size", "34 inch / 86.36 cm"), ("LCD panel type", "VA LCD"), ("Maximum resolution", "3440 x 1440 @ 100 Hz*"),
        ("Scanning Frequency", "30 - 160 kHz (H) / 48 - 100 Hz (V)"), ("USB-C max. power delivery", "Up to 90W (5V/3A; 20V/4.5A)")]


class T(unittest.TestCase):
    def test_basic(self):
        v = vals(run(BASE))
        self.assertEqual((v["res.refresh_max"], v["res.refresh_native"], v["usb.usbc_pd_w"], v["gen.viewable_diag"], v["panel.technology"]), (100, 100, 90, 34, "VA"))

    def test_oc_paren_splits_native_and_max(self):
        v = vals(run([("Panel Size", "21.5"), ("Maximum resolution", "1920x1080 @ 100 Hz (OC 120Hz)")]))
        self.assertEqual((v["res.refresh_native"], v["res.refresh_max"]), (100, 120))
        self.assertNotIn("gen.viewable_diag", v)           # bare '21.5' has no cm to confirm a diagonal

    def test_overclock_only_gives_max(self):
        v = vals(run([("Panel Size", "21.5 inch / 54.6 cm"), ("Maximum resolution", "1920 x 1080 @ 120 Hz (Overclock)*")]))
        self.assertEqual(v["res.refresh_max"], 120)
        self.assertNotIn("res.refresh_native", v)

    def test_scan_range_above_row_withholds(self):
        v = vals(run([("Panel Size", "27 inch / 68.6 cm"), ("Maximum resolution", "1920 x 1080 @ 75 Hz"), ("Scanning Frequency", "30 - 140 kHz (H) / 48 - 120 Hz (V)")]))
        self.assertNotIn("res.refresh_max", v)
        self.assertNotIn("res.refresh_native", v)

    def test_portable_usbc_input_output_never_pd(self):
        v = vals(run([("Panel Size", "15.6 inch / 39.6 cm"), ("USB-C (input)", "Up to 90 W"), ("USB-C (output)", "Up to 65 W")]))
        self.assertNotIn("usb.usbc_pd_w", v)

    def test_non_monitor_and_retired_write_nothing(self):
        self.assertFalse(run([("Colour", "Black")]).claims)
        snap = C.Snapshot("sha256:x", C.Ref("philips-us-monitors", "10BDL5051T", "u"), 200, "2026-12-05T00:00:00Z", "u", {})
        pr = P.parse_rows(snap, {"code": "10BDL5051T", "rows": [], "retired_redirect_to": "https://www.usa.philips.com/"})
        self.assertFalse(pr.claims or pr.identifiers)

    def test_identity_and_registry(self):
        pr = run(BASE)
        self.assertEqual([(i["scheme"], i["value"], i["issuer"]) for i in pr.identifiers], [("mfr_model", "346B1C", "philips")])
        self.assertEqual(registry.SOURCES["philips-us-monitors"]["category"], "monitors")
        self.assertEqual(registry.SOURCES["philips-us-monitors"]["brand"], "philips")

    def test_brand_names_split(self):
        import catmeta
        for cat, name in (("monitors", "Philips (MMD)"), ("tvs", "Philips (TP Vision)")):
            n = catmeta.load(cat)["brand_names"]["philips"] if hasattr(catmeta, "load") else None
            if n is not None:
                self.assertNotIn("Hue", n)
                self.assertEqual(n, name)
        self.assertIn("Hue", registry.SOURCES["philips-hue-us-bulbs"]["brand_name"])


if __name__ == "__main__":
    unittest.main()
