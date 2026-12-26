"""A2-monref r40 (2026-12-25): samsung_monitors@2 res.refresh_native only from plain 'N Hz' refresh rows. Pure parse; row values are copied verbatim
from the stored Samsung spec bundles in raw/samsung-us-monitors (python3 -I tests/test_a2_monref_r40.py). test_stored_pages reads the committed
trimmed copy tests/fixtures/samsung_monitors/refresh_bundles.jsonl (raw/ is gitignored, so CI has no store); regenerate it with
tests/fixtures/samsung_monitors/regen.py when the store or the parser's inputs change."""
import json, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "crawler" / "adapters"))
import _contract as C  # noqa: E402
import samsung_monitors as S1  # noqa: E402
import samsung_monitors_r40 as S  # noqa: E402
import registry  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "samsung_monitors" / "refresh_bundles.jsonl"
BASE = [("Display", "Resolution", "FHD (1,920 x 1,080)"), ("Display", "Panel Type", "VA")]


def run(rows, code="LC27FG70FQNXZA"):
    snap = C.Snapshot("sha256:x", C.Ref("samsung-us-monitors", code, "https://www.samsung.com/us/monitors/x/y-sku-lc27fg70fqnxza/"), 200, "2026-12-25T00:00:00Z", "u", {})
    groups = {}
    for g, n, v in BASE + rows:
        groups.setdefault(g, []).append({"name": n, "value": v})
    b = {"group_id": "1", "specs": [{"modelCode": code, "fullSpecs": [{"groupName": g, "specList": l} for g, l in groups.items()]}]}
    return S.parse_bundle(snap, b)


def vals(pr):
    return {c["key"]: c["value"] for c in pr.claims}


class T(unittest.TestCase):
    def test_version_registry(self):
        self.assertEqual((S.SamsungMonitors.version, S.SamsungMonitors.id), (2, "samsung_monitors"))
        self.assertEqual(registry.SOURCES["samsung-us-monitors"]["module"], "samsung_monitors_r40")

    def test_plain_figure_native(self):
        pr = run([("Display", "Frame Rate", "144Hz")])
        v = vals(pr)
        self.assertEqual((v["res.refresh_native"], v["res.refresh_max"]), (144, 144))
        self.assertTrue(all(c["method"]["extractor"] == "samsung_monitors@2" for c in pr.claims))

    def test_plain_agreeing_rows(self):
        self.assertEqual(vals(run([("Display", "Frame Rate", "75Hz"), ("Features", "Refresh Rate", "75 Hz")]))["res.refresh_native"], 75)

    def test_max_wording_no_native(self):
        for v in ("Max 144Hz", "Max 60 Hz"):
            self.assertNotIn("res.refresh_native", vals(run([("Display", "Frame Rate", v)])))

    def test_split_and_oc_negative(self):
        for v in ("60Hz (DP : Max 120Hz)", "DisplayPort Max 180Hz / HDMI Max 144Hz", "Max 4K 165Hz / FHD 330 Hz", "144Hz (OC 165Hz)", "144Hz OC"):
            self.assertNotIn("res.refresh_native", vals(run([("Display", "Frame Rate", v)])), v)

    def test_disagreeing_rows(self):
        self.assertNotIn("res.refresh_native", vals(run([("Display", "Frame Rate", "60Hz"), ("Features", "Refresh Rate", "Max 75Hz")])))

    def test_page_wide_oc_guard(self):
        # Codex r40 P2: OC / overclock wording or an extra refresh row anywhere in the spec rows withholds native.
        base = [("Display", "Frame Rate", "144Hz")]
        for extra in (("Features", "Overclock", "Yes"), ("Features", "Game Mode", "OC 165Hz"), ("Display", "Refresh Rate (OC)", "165Hz"),
                      ("Features", "Max Refresh Rate", "165Hz")):
            self.assertNotIn("res.refresh_native", vals(run(base + [extra])), extra)
        self.assertIn("res.refresh_native", vals(run(base + [("Features", "Eye Saver Mode", "Yes")])))
        self.assertIn("res.refresh_native", vals(run(base + [("Features", "Refresh Rate Optimizor", "Yes")])))

    def test_v1_claims_unchanged(self):
        rows = [("Display", "Frame Rate", "144Hz")]
        a = {c["key"]: c["value"] for c in S1.parse_bundle(C.Snapshot("sha256:x", C.Ref("samsung-us-monitors", "LC27FG70FQNXZA", "https://www.samsung.com/us/monitors/x/y-sku-lc27fg70fqnxza/"), 200, "2026-12-25T00:00:00Z", "u", {}),
             {"group_id": "1", "specs": [{"modelCode": "LC27FG70FQNXZA", "fullSpecs": [{"groupName": "Display", "specList": [{"name": n, "value": v} for g, n, v in BASE + rows]}]}]}).claims}
        b = vals(run(rows))
        self.assertTrue(all(b[k] == v for k, v in a.items()))

    def test_stored_pages(self):
        got = {}
        for line in FIXTURE.read_text().splitlines():
            b = json.loads(line)
            for m in b["specs"] if isinstance(b["specs"], list) else []:
                code = m["modelCode"].upper()
                snap = C.Snapshot("sha256:x", C.Ref("samsung-us-monitors", code, "https://www.samsung.com/us/monitors/x/y-sku-%s/" % code.lower()), 200, "2026-12-25T00:00:00Z", "u", {})
                for c in S.parse_bundle(snap, b).claims:
                    if c["key"] == "res.refresh_native":
                        got[code] = c
        self.assertEqual(len(got), 10)
        for code, c in got.items():
            self.assertRegex(c["quote"], r"^(?:(?:Frame Rate|Refresh Rate(?: \(Hz\))?): \d{2,3}Hz(?:; )?)+$", code)
            self.assertNotRegex(c["quote"], r"(?i)max|oc\b|overclock|up to")


if __name__ == "__main__":
    unittest.main()
