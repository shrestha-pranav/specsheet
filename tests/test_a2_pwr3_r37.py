"""A2-pwr3 r37 (2026-12-25): bluetti_stations@11 in.ac_w: a combined AC + DC / solar charging row is never in.ac_w; the plain AC Input row wins.
Pure parse; rows copied verbatim from the stored Premium 100 V2 page in raw/bluetti-us-stations (python3 -I tests/test_a2_pwr3_r37.py)."""
import gzip, json, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "crawler" / "adapters"))
import _contract as C  # noqa: E402
import _powerstation as PS  # noqa: E402
import shopify_pwr_r37 as SP  # noqa: E402

sys.path.insert(0, str(ROOT / "tests")); from _local_store import local_only  # noqa: E402

RAW = ROOT / "raw" / "bluetti-us-stations"
PR100 = {"OUTPUT / AC Output": "1,800W Max., 120V, 50Hz / 60Hz", "INPUT / AC Input (Charging + Bypass)": "1,800W Max.", "INPUT / Voltage": "120VAC",
         "INPUT / DC Input": "1,000W Max., 12V-60V, 20A Max.", "INPUT / AC + DC Charging": "1,200W Max.", "INPUT / AC Charging Time": "45min to 80%, 70min to 100%"}


def run(rows):
    ad = SP.BluettiStations()
    snap = C.Snapshot("sha256:x", C.Ref("bluetti-us-stations", "k", "https://www.bluettipower.com/products/k"), 200, "2026-12-25T00:00:00Z", "u", {})
    pr = C.ParseResult()
    PS.emit_rows(pr, ad.adapter, snap, "M1", rows, "Specs")
    ad.widen(pr, snap, "M1", rows)
    ad.fix_ac_w(pr, snap, "M1", [rows])
    return [c["value"] for c in pr.claims if c["key"] == "in.ac_w"]


class T(unittest.TestCase):
    def test_version_and_registry(self):
        import registry as R
        self.assertEqual((SP.VERSION, SP.BluettiStations.version, SP.BluettiStations.id), (11, 11, "bluetti_stations"))
        self.assertEqual(R.SOURCES["bluetti-us-stations"]["module"], "shopify_pwr_r38")   # r38 A2-pwr4: live adapter is @12; this module is the frozen @11
        self.assertEqual(R.adapter_for("bluetti-us-stations").version, 12)

    def test_pins(self):
        import yaml, registry as R
        d = yaml.safe_load((ROOT / "data" / "decisions" / "policies.yaml").read_text())
        pol = {p["id"]: p for p in d["claim_policies"] + d["retired_policies"]}["claim/mfr-power-stations-structured@12"]   # retired by r38 @13
        self.assertEqual(pol["audit"]["parsers"]["bluetti_stations@11"], R.parser_fingerprint("shopify_pwr_r37"))
        self.assertIn("bluetti_stations@11", pol["match"]["extractors"])
        rel = {p["id"]: p for p in d["relation_policies"] + d["retired_policies"]}["rel/bundle-contents@12"]
        self.assertEqual(rel["audit"]["parsers"]["bluetti_stations@11"], R.parser_fingerprint("shopify_pwr_r37"))

    def test_combined_and_bypass_rows_stay_unknown(self):   # Premium 100 V2: 1,800W includes passthrough, 1,200W is AC + DC
        self.assertEqual(run(PR100), [])
        self.assertEqual(run({"INPUT / AC Input": "1,500W Max."}), [1500])

    def test_combined_only_stays_unknown(self):
        rows = {k: v for k, v in PR100.items() if "Bypass" not in k}
        self.assertEqual(run(rows), [])
        self.assertEqual(run({"INPUT / AC + Solar Charging": "2,400W Max."}), [])
        for lab in ("INPUT / AC Input (Dual Adapters)", "INPUT / AC Input (Dual AC Adapters)", "INPUT / AC Input + DC Input", "INPUT / AC and Solar Input"):
            self.assertEqual(run({lab: "1,200W Max."}), [], lab)   # Codex r37 P2

    def test_plain_rows_and_modes_unchanged(self):
        self.assertEqual(run({"INPUT / AC Input": "2,300W Max.", "INPUT / Max Input": "2,400W, with AC + Solar Input"}), [2300])
        self.assertEqual(run({"INPUT / AC Power Input (Turbo Mode)": "950W Max."}), [950])

    @local_only(RAW / "snapshots.jsonl", why="real stored BLUETTI Premium 100 V2 page in raw/bluetti-us-stations")
    def test_stored_page(self):
        snaps = {}
        for line in (RAW / "snapshots.jsonl").read_text().splitlines():
            s = json.loads(line); snaps[s["ref"]] = s
        s = snaps["bluetti-premium-100-v2-portable-power-station"]
        class B:
            def read(self, h, ext): return (RAW / "blobs" / (h.split(":")[1] + ext)).read_bytes()
        snap = C.Snapshot(s["snapshot"], C.Ref("bluetti-us-stations", s["ref"], s["url"]), 200, s["fetched_at"], s["url"], {})
        pr = SP.BluettiStations().parse(snap, B(), None)
        cl = [c for c in pr.claims if c["key"] == "in.ac_w"]
        self.assertEqual(cl, [], "Charging + Bypass and AC + DC rows are not an AC-only charging figure")


# ---- synthetic twin (CI, no store): invented SYN- pages through the full parse() (page HTML -> blocks -> identity -> claims) ----
def syn_page(rows):
    out, last = "", None
    for k, v in rows.items():
        sec, lab = k.split(" / ", 1)
        if sec != last:
            out += f'<h4 class="uk-text-600 uk-h4">{sec}</h4>'; last = sec
        out += f'<div><span class="uk-h5 uk-text-500 uk-margin-remove">{lab}</span></div><div class="uk-width-expand"><span>{v}</span></div>'
    return out


class SynBlobs:
    def __init__(self, d): self.d = d
    def read(self, h, ext): return gzip.compress(json.dumps(self.d).encode())


def syn_ac_w(rows):
    prod = {"title": "SYN Test Portable Power Station", "variants": [{"sku": "SYN9-US-BLK", "title": "Default"}]}
    snap = C.Snapshot("sha256:x", C.Ref("bluetti-us-stations", "syn-test", "https://www.bluettipower.com/products/syn-test"), 200, "2026-01-01T00:00:00Z", "u", {})
    pr = SP.BluettiStations().parse(snap, SynBlobs({"page": syn_page(rows), "product": prod}), None)
    return sorted(c["value"] for c in pr.claims if c["key"] == "in.ac_w")


class SyntheticPages(unittest.TestCase):
    def test_synthetic_pages(self):
        self.assertEqual(syn_ac_w({"INPUT / AC Input (Charging + Bypass)": "1,800W Max.", "INPUT / AC + DC Charging": "1,200W Max.",
                                   "INPUT / DC Input": "1,000W Max., 12V-60V, 20A Max."}), [])       # bypass + combined rows: unknown
        self.assertEqual(syn_ac_w({"INPUT / AC Input": "1,500W Max.", "INPUT / AC + DC Charging": "1,200W Max."}), [1500])    # plain row wins


if __name__ == "__main__":
    unittest.main()
