"""A2-monref r40 (2026-12-25): samsung_monitors@2 res.refresh_native only from plain 'N Hz' refresh rows. Pure parse; row values are copied verbatim
from the stored Samsung spec bundles in raw/samsung-us-monitors (python3 -I tests/test_a2_monref_r40.py). Model codes in the synthetic cases are
invented. test_stored_pages reads the real store (roxy, release); SyntheticPages is its CI twin (owner 2026-12-27: no verbatim source copies in
committed fixtures, see tests/_local_store.py)."""
import json, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "crawler" / "adapters"))
import _contract as C  # noqa: E402
import samsung_monitors as S1  # noqa: E402
import samsung_monitors_r40 as S  # noqa: E402
import registry  # noqa: E402
sys.path.insert(0, str(ROOT / "tests"))
from _local_store import local_only  # noqa: E402

BLOBS = ROOT / "raw" / "samsung-us-monitors" / "blobs"
BASE = [("Display", "Resolution", "FHD (1,920 x 1,080)"), ("Display", "Panel Type", "VA")]


def run(rows, code="LS27SYN144NXZA"):
    snap = C.Snapshot("sha256:x", C.Ref("samsung-us-monitors", code, "https://www.samsung.com/us/monitors/x/y-sku-ls27syn144nxza/"), 200, "2026-12-25T00:00:00Z", "u", {})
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
        a = {c["key"]: c["value"] for c in S1.parse_bundle(C.Snapshot("sha256:x", C.Ref("samsung-us-monitors", "LS27SYN144NXZA", "https://www.samsung.com/us/monitors/x/y-sku-ls27syn144nxza/"), 200, "2026-12-25T00:00:00Z", "u", {}),
             {"group_id": "1", "specs": [{"modelCode": "LS27SYN144NXZA", "fullSpecs": [{"groupName": "Display", "specList": [{"name": n, "value": v} for g, n, v in BASE + rows]}]}]}).claims}
        b = vals(run(rows))
        self.assertTrue(all(b[k] == v for k, v in a.items()))

    @local_only(BLOBS, why="stored Samsung spec bundles")
    def test_stored_pages(self):
        got = {}
        for f in BLOBS.glob("*.json"):
            b = json.loads(f.read_text())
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


def bundle(code, rows, display=True):
    """Synthetic spec API bundle (invented model code; shape of the /us/gapi Specs response, no fetch metadata)."""
    groups = {}
    for g, n, v in (BASE if display else []) + rows:
        groups.setdefault(g, []).append({"name": n, "value": v})
    return {"group_id": "0", "specs": [{"modelCode": code, "fullSpecs": [{"groupName": g, "specList": l} for g, l in groups.items()]}]}


# (model code, rows, expected res.refresh_native or None). Covers what test_stored_pages asserts over the real store: plain figures under each
# label read; 'Max' / 'up to' / ranges / split ports / OC / overclock / extra refresh rows / disagreeing rows withheld; non-monitor bundle silent.
SYNTHETIC = [
    ("LS24SYN060", [("Display", "Frame Rate", "60Hz")], 60),
    ("LS27SYN075", [("Display", "Refresh Rate (Hz)", "75 Hz")], 75),
    ("LS27SYN100", [("Display", "Refresh Rate", "100Hz")], 100),
    ("LS27SYN144", [("Display", "Frame Rate", "144Hz"), ("Features", "Refresh Rate", "144 Hz")], 144),
    ("LS27SYN165", [("Display", "Frame Rate", "165Hz"), ("Features", "Refresh Rate Optimizor", "Yes")], 165),
    ("LS32SYN240", [("Display", "Frame Rate", "240Hz")], 240),
    ("LS27SYNBR2", [("Display", "Frame Rate", "144Hz<br>165Hz")], None),
    ("LS27SYNMAX", [("Display", "Frame Rate", "Max 144Hz")], None),
    ("LS27SYNUPT", [("Display", "Frame Rate", "Up to 180Hz")], None),
    ("LS27SYNRNG", [("Display", "Frame Rate", "48~144Hz")], None),
    ("LS27SYNSPL", [("Display", "Frame Rate", "60Hz (DP : Max 120Hz)")], None),
    ("LS27SYNOC1", [("Display", "Frame Rate", "144Hz (OC 165Hz)")], None),
    ("LS27SYNOC2", [("Display", "Frame Rate", "144Hz"), ("Features", "Overclock", "Yes")], None),
    ("LS27SYNXRR", [("Display", "Frame Rate", "144Hz"), ("Features", "Max Refresh Rate", "165Hz")], None),
    ("LS27SYNDIS", [("Display", "Frame Rate", "60Hz"), ("Features", "Refresh Rate", "75Hz")], None),
    ("LS27SYNNOR", [("Display", "Response Time", "1ms")], None),
    ("LS00SYNACC", [("General", "Frame Rate", "60Hz")], None),
]


class SyntheticPages(unittest.TestCase):
    """CI twin of T.test_stored_pages over hand-written bundles with explicit expectations."""

    def test_expected_native(self):
        got = {}
        for code, rows, want in SYNTHETIC:
            snap = C.Snapshot("sha256:x", C.Ref("samsung-us-monitors", code, "https://www.samsung.com/us/monitors/x/y-sku-%s/" % code.lower()), 200, "2026-12-25T00:00:00Z", "u", {})
            cs = [c for c in S.parse_bundle(snap, bundle(code, rows, display=not code.startswith("LS00"))).claims if c["key"] == "res.refresh_native"]
            self.assertEqual([c["value"] for c in cs], [] if want is None else [want], code)
            if cs:
                got[code] = cs[0]
        self.assertEqual(len(got), sum(1 for x in SYNTHETIC if x[2] is not None))
        for code, c in got.items():
            self.assertRegex(c["quote"], r"^(?:(?:Frame Rate|Refresh Rate(?: \(Hz\))?): \d{2,3} ?Hz(?:; )?)+$", code)
            self.assertNotRegex(c["quote"], r"(?i)max|oc\b|overclock|up to")


if __name__ == "__main__":
    unittest.main()
