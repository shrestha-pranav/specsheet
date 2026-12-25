"""A2-philips2 r33 (2026-12-25): philips_monitors@2 usb.usbc_inputs + flk.pwm (pure parse; rows copied from stored pages in raw/philips-us-monitors)."""
import sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "crawler" / "adapters"))
import _contract as C  # noqa: E402
import philips_monitors as P  # noqa: E402


def run(rows, code="27M1N5500ZA"):
    snap = C.Snapshot("sha256:x", C.Ref("philips-us-monitors", code, f"https://www.usa.philips.com/c-p/{code}_27/lcd-monitor"), 200, "2026-12-25T00:00:00Z", "u", {})
    return {c["key"]: c["value"] for c in P.parse_rows(snap, {"code": code, "title": "t", "rows": [[n, [v]] for n, v in rows]}).claims}


def sig(v, *more):
    return run([("Panel Size", "27 inch / 68.6 cm"), ("Signal Input", v), *more])


class T(unittest.TestCase):
    def test_version(self):
        self.assertEqual(P.VERSION, 2)

    def test_usbc_dp_alt_counts(self):
        self.assertEqual(sig("HDMI 2.0 x 2, DisplayPort 1.4 x 1, USB-C x 1 (upstream, DP Alt mode, Data, PD up to 90W)")["usb.usbc_inputs"], 1)
        self.assertEqual(sig("HDMI 2.1 TMDS x2, DisplayPort 1.4 x 1, USB-C x 2 (upstream, DP Alt mode, Data, PD up to 140W)")["usb.usbc_inputs"], 2)
        self.assertEqual(sig("USB-C x 1 (DisplayPort 1.4 Alt mode and DisplayLink)")["usb.usbc_inputs"], 1)
        self.assertEqual(sig("HDMI 2.0 x 2, DisplayPort 1.4 x 1, mini DisplayPort 1.4 x 1, USB-C (DP Alt mode)")["usb.usbc_inputs"], 1)

    def test_unstated_or_non_video_role_writes_nothing(self):
        for s in ("DisplayPort 1.4 x 1, HDMI 2.0 x 2, USB-C x 1",
                  "DisplayPort 1.4 x 1, HDMI 2.0 x 2, USB-C 3.2 Gen 2 x 1 (upstream, power delivery up to 90 W)",
                  "DisplayPort 1.2, HDMI 2.0 x 1, USB-C (PD up to 65 W)",
                  "VGA (Analog), DisplayPort 1.2, HDMI 2.0 x 1, USB-C 3.1 Gen 1 x 1, USB 3.1 Gen 1 x 2 (downstream, w/fast charging BC 1.2)*",
                  "HDMI 2.0 x 1, USB-C x 1 (DP Alt mode), USB-C x 1"):
            self.assertNotIn("usb.usbc_inputs", sig(s), s)

    def test_downstream_never_counts_and_no_zero(self):
        self.assertEqual(sig("USB-C x 1 (DP Alt mode, PD), USB-C x 2 (downstream)")["usb.usbc_inputs"], 1)
        self.assertNotIn("usb.usbc_inputs", sig("VGA (Analog ), DVI-D (digital, HDCP), HDMI 1.4"))

    def test_flicker_free_yes(self):
        self.assertEqual(sig("VGA", ("Flicker-free", "Yes"))["flk.pwm"], "none")
        self.assertNotIn("flk.pwm", sig("VGA", ("Flicker-free", "No")))
        self.assertNotIn("flk.pwm", sig("VGA"))

    def test_tuv_flicker_free_certified(self):
        r = ("Regulatory Approvals", "CB, CE Mark, FCC Class B, TUV Eyesafe certified, TUV Flicker Free certified, CU-EAC")
        self.assertEqual(sig("VGA", r)["flk.pwm"], "none")
        self.assertNotIn("flk.pwm", sig("VGA", ("Regulatory Approvals", "CE Mark, TUV Low Blue Light certified")))
        # explicit maker row wins over the certification fallback (Codex r33 P2)
        self.assertNotIn("flk.pwm", sig("VGA", ("Flicker-free", "No"), r))

    def test_v1_claims_unchanged(self):
        v = sig("USB-C x 1 (DP Alt mode)", ("LCD panel type", "IPS"), ("USB-C max. power delivery", "Up to 90W"))
        self.assertEqual((v["panel.technology"], v["usb.usbc_pd_w"], v["gen.viewable_diag"]), ("IPS", 90, 27))


if __name__ == "__main__":
    unittest.main()
