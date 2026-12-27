"""A2-pwr4 r38 (2026-12-25): bluetti_stations@12 in.ac_w: a figure printed only for a station paired with an expansion battery is not in.ac_w.
Pure parse; AC240 / AC180T rows copied verbatim from the stored pages in raw/bluetti-us-stations (python3 -I tests/test_a2_pwr4_r38.py)."""
import gzip, json, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "crawler" / "adapters"))
import _contract as C  # noqa: E402
import _powerstation as PS  # noqa: E402
import shopify_pwr_r38 as SP  # noqa: E402

sys.path.insert(0, str(ROOT / "tests")); from _local_store import local_only  # noqa: E402

RAW = ROOT / "raw" / "bluetti-us-stations"
AC240 = "0-80％ in 45 min ; 2,200W Max. ; (Pair with B210 for 2,400W Max.)"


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
        self.assertEqual((SP.VERSION, SP.BluettiStations.version, SP.BluettiStations.id), (12, 12, "bluetti_stations"))
        self.assertEqual(R.SOURCES["bluetti-us-stations"]["module"], "shopify_pwr_r38")
        self.assertEqual(R.adapter_for("bluetti-us-stations").version, 12)

    def test_pins(self):
        import yaml, registry as R
        d = yaml.safe_load((ROOT / "data" / "decisions" / "policies.yaml").read_text())
        pol = {p["id"]: p for p in d["claim_policies"] + d["retired_policies"]}["claim/mfr-power-stations-structured@13"]      # retired by r39 @14
        self.assertEqual(pol["audit"]["parsers"]["bluetti_stations@12"], R.parser_fingerprint("shopify_pwr_r38"))
        self.assertIn("bluetti_stations@12", pol["match"]["extractors"])
        self.assertEqual(pol["approval"]["state"], "approved")
        rel = {p["id"]: p for p in d["relation_policies"] + d["retired_policies"]}["rel/bundle-contents@13"]      # retired by r39 @14
        self.assertEqual(rel["audit"]["parsers"]["bluetti_stations@12"], R.parser_fingerprint("shopify_pwr_r38"))
        self.assertEqual(rel["approval"]["state"], "approved")
        old = {p["id"]: p for p in d["retired_policies"]}
        self.assertEqual(old["claim/mfr-power-stations-structured@12"]["retired"]["superseded_by"], "claim/mfr-power-stations-structured@13")
        self.assertEqual(old["rel/bundle-contents@12"]["retired"]["superseded_by"], "rel/bundle-contents@13")

    def test_pair_with_figure_dropped_base_kept(self):
        self.assertEqual(run({"INPUT / AC Charging": AC240}), [2200])

    def test_only_paired_figure_stays_unknown(self):
        self.assertEqual(run({"INPUT / AC Input": "1,440W Max (w/2 batteries)"}), [1440])   # AC180T own B70 packs, not expansion (coordinator r38)
        self.assertEqual(run({"INPUT / AC Input": "Pair with B300K for 3,000W Max."}), [])

    def test_unpaired_and_modes_unchanged(self):
        self.assertEqual(run({"INPUT / AC Input": "2,300W Max."}), [2300])
        self.assertEqual(run({"INPUT / AC Power Input (Turbo Mode)": "950W Max."}), [950])
        self.assertEqual(run({"INPUT / AC Input": "1,000W Max. (Standard) ; 1,440W Max. (Turbo)"}), [1000, 1440])

    @local_only(RAW / "snapshots.jsonl", why="real stored BLUETTI AC240 / AC180T / AC70P pages in raw/bluetti-us-stations")
    def test_stored_pages(self):
        snaps = {}
        for line in (RAW / "snapshots.jsonl").read_text().splitlines():
            s = json.loads(line); snaps[s["ref"]] = s
        class B:
            def read(self, h, ext): return (RAW / "blobs" / (h.split(":")[1] + ext)).read_bytes()
        def ac_w(ref):
            s = snaps[ref]
            snap = C.Snapshot(s["snapshot"], C.Ref("bluetti-us-stations", s["ref"], s["url"]), 200, s["fetched_at"], s["url"], {})
            return sorted(c["value"] for c in SP.BluettiStations().parse(snap, B(), None).claims if c["key"] == "in.ac_w")
        self.assertEqual(ac_w("ac240"), [2200])
        self.assertEqual(ac_w("ac180t"), [1440])
        self.assertEqual(ac_w("bluetti-ac70p"), [950])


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
        self.assertEqual(syn_ac_w({"INPUT / AC Charging": "0-80% in 45 min ; 2,200W Max. ; (Pair with SYN-B1 for 2,400W Max.)"}), [2200])   # base kept, paired dropped
        self.assertEqual(syn_ac_w({"INPUT / AC Input": "1,440W Max (w/2 batteries)"}), [1440])                                   # own packs, not a pairing clause
        self.assertEqual(syn_ac_w({"INPUT / AC Power Input (Turbo Mode)": "950W Max."}), [950])                                  # turbo-mode row read
        self.assertEqual(syn_ac_w({"INPUT / AC Input": "Pair with SYN-B3 for 3,000W Max."}), [])                                  # only paired: unknown


if __name__ == "__main__":
    unittest.main()
