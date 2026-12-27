"""A2 r29 (2026-12-20): pny_ssd_sheet reads pdftotext -layout text of PNY sell sheets.

CI uses hand-written synthetic sheet text (invented SYN model codes, invented wording, example.invalid-style hosts); the real stored sheets
(raw/pny-us-ssd-sheet, gitignored) are checked on roxy at release (tests/_local_store.py).

  python3 -I tests/test_pny_ssd_sheet.py
"""
import json, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "crawler" / "adapters"))
sys.path.insert(0, str(ROOT / "tests"))
import _contract as C  # noqa: E402
import pny_ssd_sheet as P  # noqa: E402
from _local_store import local_only  # noqa: E402

STORE = ROOT / "raw" / "pny-us-ssd-sheet"
URL = "https://sheets.example/pny/"

# --- synthetic pdftotext -layout style sheets (hand-written; no real sheet text) ---
SYN_TABLE = """                    SYN1111 Solid State Drive

SYN1111 DRIVES                                                        SPEC TABLE
Invented intro prose for a pretend drive line.                        Media                         Pretend Flash
                                                                      Interface                     PCIe Gen4 x4
More invented prose here.                                             Form Factor                   M.2 2280
                                                                      SPEED (PEAK SEQUENTIAL)
                                                                      500GB                         3,500 MB/s (Read), 2,200 MB/s (Write)
                                                                      1TB                           3,500 MB/s (Read), 3,100 MB/s (Write)
                                                                      2TB                           3,300 MB/s (Read), 2,900 MB/s (Write)
                                                                      Support Term                  5-Year Limited Warranty or TBW*
                                                                      Sellable Sizes                500GB, 1TB, 2TB
                                                                                                    500GB: M280SYN1111-500-RB
                                                                      Part Number                   1TB: M280SYN1111-1TB-RB
                                                                                                    2TB: M280SYN1111-2TB-RB
                                                                                                    500GB: 000000000001
                                                                      Barcode                       1TB: 000000000002
"""

SYN_PROSE = """                    SYN3333 Solid State Drive
  Extreme  DRAM Cache
  * Invented bullet: the pretend PCIe Gen5 x4 link is mentioned in marketing copy only.
                                                                      SPEC TABLE
                                                                      Interface                     PCIe Gen4 x4
                                                                      Form Factor                   M.2 2280
                                                                      Read and Write Speeds         1TB: Up to 7,400MB/s read,
                                                                                                    Up to 5,500MB/s write2
                                                                                                    2TB: Up to 7,400MB/s read,
                                                                                                    Up to 6,700MB/s write2
                                                                                                    4TB: Up to 7,400MB/s read,
                                                                                                    Up to 6,700MB/s write2
                                                                      PNY Part Number               1TB: M280SYN3333-1TB-RB
                                                                      Fits M.2 2280 devices         2TB: M280SYN3333-2TB-RB
                                                                                                    4TB: M280SYN3333-4TB-RB
"""

SYN_SINGLE_ROW = """  SYN4444 Solid State Drive
                                                                      Interface                     PCIe Gen4 x4
                                                                      Form Factor                   M.2 2230
                                                                      Max Sequential Read Speed     7,100 MB/s1
                                                                      Max Sequential Write Speed    5,900 MB/s1
                                                                      Performance Optimization      Host Memory Buffer (HMB)
                                                                      PNY Part Number               1TB: M230SYN4444-1TB-TB
                                                                                                    2TB: M230SYN4444-2TB-TB
"""

SYN_ONE_SKU = """  SYN5555 Solid State Drive
                                                                      Interface                     PCIe Gen4 x4
                                                                      Form Factor                   M.2 2280
                                                                      Read and Write Speeds         Up to 4,500MB/s read, Up to 4,000MB/s write2
                                                                      PNY Part Number               M280SYN5555-1TB-TB
"""

SYN_USB = """  Pretend-X USB 3.2 Gen 2x2 Portable SSD
Invented blurb about the Pretend-X drive and its fast USB 3.2 Gen 2x2 link.
                                                                      Interface                     USB 3.2 Gen 2x2
                                                                      Form Factor                   Portable
                                                                      TRANSFER SPEED
                                                                      500GB                         1,400 MB/s (Read) 800 MB/s (Write)
                                                                      1TB                           1,400 MB/s (Read) 1,300 MB/s (Write)
                                                                      2TB                           1,500 MB/s (Read) 1,400 MB/s (Write)
                                                                      4TB                           1,500 MB/s (Read) 1,400 MB/s (Write)
FEATURES                                                              500GB: PSD0SYN2222-500-RB
                                                                      1TB: PSD0SYN2222-1TB-RB
                                                                      PNY Part Number
                                                                      2TB: PSD0SYN2222-2TB-RB
                                                                      4TB: PSD0SYN2222-4TB-RB
"""

SYN = {"syn1111": SYN_TABLE, "syn3333": SYN_PROSE, "syn4444": SYN_SINGLE_ROW, "syn5555": SYN_ONE_SKU, "syn2222": SYN_USB}


def claims_by_sku(pr):
    by = {}
    for c in pr.claims:
        by.setdefault(c["locator"]["sku"], {})[c["key"]] = c["value"]
    return by


def run(name):
    snap = C.Snapshot("sha256:x", C.Ref(P.SOURCE, name, URL + name, {}), 200, "2026-12-20T00:00:00Z", URL + name, {})
    pr = P.parse_text(snap, SYN[name])
    return pr, claims_by_sku(pr)


class T(unittest.TestCase):
    def test_table_rows_per_capacity(self):
        pr, by = run("syn1111")
        self.assertEqual(sorted(by), ["M280SYN1111-1TB-RB", "M280SYN1111-2TB-RB", "M280SYN1111-500-RB"])
        self.assertEqual((by["M280SYN1111-500-RB"]["gen.capacity"], by["M280SYN1111-500-RB"]["perf.seq_write"]), (500, 2200))
        self.assertEqual((by["M280SYN1111-2TB-RB"]["perf.seq_read"], by["M280SYN1111-2TB-RB"]["perf.seq_write"]), (3300, 2900))
        self.assertEqual(by["M280SYN1111-1TB-RB"]["if.pcie_gen"], 4)
        self.assertNotIn("end.warranty_years", by["M280SYN1111-1TB-RB"])      # '5-Year Limited Warranty or TBW' is conditional
        self.assertNotIn("end.tbw", by["M280SYN1111-1TB-RB"])

    def test_prose_speed_rows_and_dram_cache(self):
        pr, by = run("syn3333")
        self.assertEqual((by["M280SYN3333-1TB-RB"]["perf.seq_read"], by["M280SYN3333-1TB-RB"]["perf.seq_write"]), (7400, 5500))
        self.assertEqual(by["M280SYN3333-4TB-RB"]["perf.seq_write"], 6700)
        self.assertEqual(by["M280SYN3333-2TB-RB"]["hw.dram_type"], "dram")
        self.assertEqual(by["M280SYN3333-1TB-RB"]["if.pcie_gen"], 4)           # the stray 'PCIe Gen5' bullet is not the Interface row

    def test_single_value_row_not_spread_over_capacities(self):
        pr, by = run("syn4444")
        self.assertEqual(sorted(by), ["M230SYN4444-1TB-TB", "M230SYN4444-2TB-TB"])
        for v in by.values():
            self.assertNotIn("perf.seq_read", v)                              # one 'Max Sequential Read' row, two capacities
            self.assertEqual((v["hw.dram_type"], v["gen.form_factor"]), ("dramless_hmb", "m2_2230"))

    def test_single_sku_sheet_takes_the_single_row(self):
        pr, by = run("syn5555")
        self.assertEqual(list(by), ["M280SYN5555-1TB-TB"])
        self.assertEqual((by["M280SYN5555-1TB-TB"]["perf.seq_read"], by["M280SYN5555-1TB-TB"]["perf.seq_write"]), (4500, 4000))

    def test_usb_sheet(self):
        pr, by = run("syn2222")
        self.assertEqual(sorted(by), ["PSD0SYN2222-1TB-RB", "PSD0SYN2222-2TB-RB", "PSD0SYN2222-4TB-RB", "PSD0SYN2222-500-RB"])
        v = by["PSD0SYN2222-500-RB"]
        self.assertEqual((v["gen.capacity"], v["perf.seq_read"], v["perf.seq_write"]), (500, 1400, 800))
        self.assertEqual((v["if.usb_standard"], v["gen.device_class"], v["if.protocol"]), ("usb_3_2_gen2x2", "portable_usb", "usb"))
        self.assertNotIn("gen.form_factor", v)
        self.assertEqual({i["value"] for i in pr.identifiers if i["scheme"] == "mfr_model"}, {"PSD0SYN2222"})

    def test_no_parts_no_records(self):
        snap = C.Snapshot("sha256:x", C.Ref(P.SOURCE, "x", "u", {}), 200, "t", "u", {})
        pr = P.parse_text(snap, "nothing here 1TB: 751492650944")
        self.assertEqual((pr.claims, len(pr.absences)), ([], 1))

    def _inline(self, body):
        snap = C.Snapshot("sha256:x", C.Ref(P.SOURCE, "x", "u", {}), 200, "t", "u", {})
        pr = P.parse_text(snap, body)
        by = {}
        for c in pr.claims:
            by.setdefault(c["locator"]["sku"], {})[c["key"]] = c["value"]
        return by

    def test_missing_write_does_not_borrow_next_capacity(self):
        by = self._inline("PNY Part Number  1TB: M280CS9999-1TB-RB\n 2TB: M280CS9999-2TB-RB\n"
                          "Read and Write Speeds  1TB: Up to 3,300MB/s read,\n 2TB: Up to 3,400MB/s read,\n  Up to 2,700MB/s write\n")
        self.assertNotIn("perf.seq_read", by["M280CS9999-1TB-RB"])
        self.assertNotIn("perf.seq_write", by["M280CS9999-1TB-RB"])
        self.assertEqual((by["M280CS9999-2TB-RB"]["perf.seq_read"], by["M280CS9999-2TB-RB"]["perf.seq_write"]), (3400, 2700))

    def test_negated_dram_cache_not_claimed(self):
        for s in ("No DRAM Cache", "Non-DRAM Cache", "DRAM Cache: None", "without DRAM Cache"):
            by = self._inline(f"PNY Part Number  1TB: M280CS9999-1TB-RB\n  {s}\n")
            self.assertNotIn("hw.dram_type", by["M280CS9999-1TB-RB"], s)
        by = self._inline("PNY Part Number  1TB: M280CS9999-1TB-RB\n  Extreme  DRAM Cache\n")
        self.assertEqual(by["M280CS9999-1TB-RB"]["hw.dram_type"], "dram")


def real_sheet(ref):
    """pdftotext of the stored PDF for a snapshot ref (raw/pny-us-ssd-sheet)."""
    for line in (STORE / "snapshots.jsonl").read_text().splitlines():
        d = json.loads(line)
        if d["ref"] == ref:
            snap = C.Snapshot(d["snapshot"], C.Ref(P.SOURCE, ref, "u", {}), 200, "2026-12-20T00:00:00Z", "u", {})
            pr = P.parse_text(snap, P.pdf_to_text(STORE / d["blob"]))
            return pr, claims_by_sku(pr)
    raise AssertionError(f"no stored snapshot for {ref}")


class RealStore(unittest.TestCase):
    @local_only(STORE / "snapshots.jsonl", why="needs the stored PNY sell-sheet PDFs (raw/pny-us-ssd-sheet)")
    def test_real_sheets(self):
        pr, by = real_sheet("pny-ssd-cs2140-sell-sheet")
        self.assertEqual(sorted(by), ["M280CS2140-1TB-RB", "M280CS2140-2TB-RB", "M280CS2140-500-RB"])
        self.assertEqual((by["M280CS2140-500-RB"]["perf.seq_read"], by["M280CS2140-500-RB"]["perf.seq_write"]), (3600, 2300))
        self.assertEqual(by["M280CS2140-1TB-RB"]["if.pcie_gen"], 4)
        self.assertNotIn("end.tbw", by["M280CS2140-1TB-RB"])
        pr, by = real_sheet("xlr8-ssd-cs3140-sell-sheet")
        self.assertEqual((by["M280CS3140-1TB-RB"]["perf.seq_read"], by["M280CS3140-1TB-RB"]["perf.seq_write"]), (7500, 5650))
        self.assertEqual(by["M280CS3140-4TB-RB"]["perf.seq_write"], 6850)
        self.assertEqual(by["M280CS3140-2TB-RB"]["hw.dram_type"], "dram")
        self.assertEqual(by["M280CS3140-1TB-RB"]["if.pcie_gen"], 4)
        pr, by = real_sheet("pny-ssd-cs2342-sell-sheet")
        self.assertEqual(sorted(by), ["M230CS2342-1TB-TB", "M230CS2342-2TB-TB"])
        for v in by.values():
            self.assertNotIn("perf.seq_read", v)
            self.assertEqual((v["hw.dram_type"], v["gen.form_factor"]), ("dramless_hmb", "m2_2230"))
        pr, by = real_sheet("pny-ssd-cs2243-sell-sheet--1-")
        self.assertEqual(list(by), ["M280CS2243-1TB-TB"])
        self.assertEqual((by["M280CS2243-1TB-TB"]["perf.seq_read"], by["M280CS2243-1TB-TB"]["perf.seq_write"]), (4700, 4200))
        pr, by = real_sheet("pny-pssd-sell-sheets_elitex-pro")
        self.assertEqual(sorted(by), ["PSD0CS2260-1TB-RB", "PSD0CS2260-2TB-RB", "PSD0CS2260-4TB-RB", "PSD0CS2260-500-RB"])
        v = by["PSD0CS2260-500-RB"]
        self.assertEqual((v["gen.capacity"], v["perf.seq_read"], v["perf.seq_write"]), (500, 1500, 900))
        self.assertEqual((v["if.usb_standard"], v["gen.device_class"], v["if.protocol"]), ("usb_3_2_gen2x2", "portable_usb", "usb"))


if __name__ == "__main__":
    unittest.main()
