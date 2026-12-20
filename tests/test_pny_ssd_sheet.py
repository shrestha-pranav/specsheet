"""A2 r29 (2026-12-20): pny_ssd_sheet reads pdftotext -layout text of PNY sell sheets. Pure fixtures (tests/fixtures/pny_sheet).

  python3 -I tests/test_pny_ssd_sheet.py
"""
import sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "crawler" / "adapters"))
import _contract as C  # noqa: E402
import pny_ssd_sheet as P  # noqa: E402

FX = ROOT / "tests" / "fixtures" / "pny_sheet"


def run(name):
    snap = C.Snapshot("sha256:x", C.Ref(P.SOURCE, name, "u", {}), 200, "2026-12-20T00:00:00Z", "u", {})
    pr = P.parse_text(snap, (FX / f"{name}.txt").read_text())
    by = {}
    for c in pr.claims:
        by.setdefault(c["locator"]["sku"], {})[c["key"]] = c["value"]
    return pr, by


class T(unittest.TestCase):
    def test_table_rows_per_capacity(self):
        pr, by = run("cs2140")
        self.assertEqual(sorted(by), ["M280CS2140-1TB-RB", "M280CS2140-2TB-RB", "M280CS2140-500-RB"])
        self.assertEqual((by["M280CS2140-500-RB"]["gen.capacity"], by["M280CS2140-500-RB"]["perf.seq_write"]), (500, 2300))
        self.assertEqual((by["M280CS2140-2TB-RB"]["perf.seq_read"], by["M280CS2140-2TB-RB"]["perf.seq_write"]), (3300, 3000))
        self.assertEqual(by["M280CS2140-1TB-RB"]["if.pcie_gen"], 4)
        self.assertNotIn("end.warranty_years", by["M280CS2140-1TB-RB"])      # '5-Year Limited Warranty or TBW' is conditional
        self.assertNotIn("end.tbw", by["M280CS2140-1TB-RB"])

    def test_prose_speed_rows_and_dram_cache(self):
        pr, by = run("cs3140")
        self.assertEqual((by["M280CS3140-1TB-RB"]["perf.seq_read"], by["M280CS3140-1TB-RB"]["perf.seq_write"]), (7500, 5650))
        self.assertEqual(by["M280CS3140-4TB-RB"]["perf.seq_write"], 6850)
        self.assertEqual(by["M280CS3140-2TB-RB"]["hw.dram_type"], "dram")
        self.assertEqual(by["M280CS3140-1TB-RB"]["if.pcie_gen"], 4)           # the stray 'PCIe Gen5' bullet is not the Interface row

    def test_single_value_row_not_spread_over_capacities(self):
        pr, by = run("cs2342")
        self.assertEqual(sorted(by), ["M230CS2342-1TB-TB", "M230CS2342-2TB-TB"])
        for v in by.values():
            self.assertNotIn("perf.seq_read", v)                              # one 'Max Sequential Read 7,300' row, two capacities
            self.assertEqual((v["hw.dram_type"], v["gen.form_factor"]), ("dramless_hmb", "m2_2230"))

    def test_single_sku_sheet_takes_the_single_row(self):
        pr, by = run("cs2243")
        self.assertEqual(list(by), ["M280CS2243-1TB-TB"])
        self.assertEqual((by["M280CS2243-1TB-TB"]["perf.seq_read"], by["M280CS2243-1TB-TB"]["perf.seq_write"]), (4700, 4200))

    def test_usb_sheet(self):
        pr, by = run("elitex")
        self.assertEqual(sorted(by), ["PSD0CS2260-1TB-RB", "PSD0CS2260-2TB-RB", "PSD0CS2260-4TB-RB", "PSD0CS2260-500-RB"])
        v = by["PSD0CS2260-500-RB"]
        self.assertEqual((v["gen.capacity"], v["perf.seq_read"], v["perf.seq_write"]), (500, 1500, 900))
        self.assertEqual((v["if.usb_standard"], v["gen.device_class"], v["if.protocol"]), ("usb_3_2_gen2x2", "portable_usb", "usb"))
        self.assertNotIn("gen.form_factor", v)
        self.assertEqual({i["value"] for i in pr.identifiers if i["scheme"] == "mfr_model"}, {"PSD0CS2260"})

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


if __name__ == "__main__":
    unittest.main()
