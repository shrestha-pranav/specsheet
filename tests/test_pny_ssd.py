"""A2-ssd3 r28 (2026-12-20): pny_ssd reads a PNY product page (Features table / SKU line). Pure fixtures.

  python3 -I tests/test_pny_ssd.py
"""
import sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "crawler" / "adapters"))
import _contract as C  # noqa: E402
import pny_ssd as P  # noqa: E402


def page(sku, h2, rows="", prose=""):
    body = "".join(f"<tr><td><strong>{k}</strong></td><td class='h-colorGrey'>{v}</td></tr>" for k, v in rows) if rows else ""
    tb = f"<table><tbody>{body}</tbody></table>" if rows else ""
    return (f'<h1 itemprop="name">X</h1><h2 class="h-h6">{h2}</h2><ul><li><strong>SKU: </strong>{sku}</li></ul>{prose}{tb}')


def snap(key):
    return C.Snapshot("sha256:x", C.Ref(P.SOURCE, key, "https://www.pny.com/" + key, {}), 200, "2026-12-20T00:00:00Z", "u", {})


def claims(html, key="x"):
    pr = P.parse_html(snap(key), html)
    return pr, {c["key"]: c["value"] for c in pr.claims}


NVME = [("Capacity", "4TB"), ("Part Number", "M280CS3140HS-4TB-RB"), ("Form Factor", "M.2"), ("Interface", "PCIe Gen4 x4"),
        ("Max Sequential Read Speed", "7,500 MB/s"), ("Max Sequential Write Speed", "6,850 MB/s"), ("NAND Components", "3D Flash Memory")]


class T(unittest.TestCase):
    def test_table_page(self):
        pr, c = claims(page("M280CS3140HS-4TB-RB", "CS3140 M.2 NVMe 4TB SSD with Heatsink", NVME))
        self.assertEqual((c["gen.capacity"], c["perf.seq_read"], c["perf.seq_write"]), (4000, 7500, 6850))
        self.assertEqual((c["if.protocol"], c["if.pcie_gen"], c["if.pcie_lanes"]), ("nvme", 4, 4))
        self.assertNotIn("gen.form_factor", c)          # bare 'M.2' names no length
        self.assertNotIn("hw.nand_type", c)             # '3D Flash Memory' names no cell type
        self.assertFalse(any(k.startswith("hw.dram") for k in c))      # DRAM never inferred from silence
        ids = {(i["kind"], i["value"]) for i in pr.identifiers} if all("kind" in i for i in pr.identifiers) else set()
        self.assertTrue(any("M280CS3140HS-4TB-RB" in str(i) for i in pr.identifiers))

    def test_sku_table_mismatch_yields_nothing(self):
        rows = [("Capacity", "2TB"), ("Part Number", "M280CSLX2030-2TB-RB")]
        pr, c = claims(page("M280LX2030-2TB-RB", "LX2030 2TB", rows))
        self.assertEqual(c, {})
        self.assertTrue(pr.absences)

    def test_portable_usb_generation_and_th_labels(self):
        rows = [("Capacity", "1TB"), ("Part Number", "PSD0CS2160-1TB-RB"), ("Drive Type", "USB 3.2 Gen 2x1"),
                ("Max Sequential Read Speed", "Up to 1,100 MB/s")]
        _, c = claims(page("PSD0CS2160-1TB-RB", "x", rows))
        self.assertEqual((c["if.usb_standard"], c["gen.device_class"], c["perf.seq_read"]), ("usb_3_2_gen2", "portable_usb", 1100))
        self.assertNotIn("gen.form_factor", c)
        h = page("M280CS3140HS-4TB-RB", "x", NVME).replace("<td><strong>", "<th>").replace("</strong></td>", "</th>")
        self.assertEqual(claims(h)[1]["gen.capacity"], 4000)

    def test_sata_nand_warranty_mtbf(self):
        rows = [("Capacity", "2TB"), ("Part Number", "SSD7CS1311-2TB-RB"), ("Form Factor", "2.5 inch"), ("Interface", "SATA-III 6Gb/s; backwards compatible with SATA-II 3Gb/s"),
                ("NAND Type", "TLC"), ("MTBF", "2,000,000 Hours"), ("Warranty", "3-Year Limited Warranty**"), ("IOPS Read", "201,000")]
        pr, c = claims(page("SSD7CS1311-2TB-RB", "x", rows))
        self.assertEqual((c["gen.form_factor"], c["if.protocol"], c["hw.nand_type"], c["end.mtbf"], c["end.warranty_years"]), ("sata_2_5", "sata_ahci", "tlc", 2000000, 3))
        self.assertNotIn("perf.iops_read", c)
        self.assertIn("IOPS Read", pr.fingerprints["unmapped"])

    def test_prose_warranty_or_tbw_not_mapped_and_no_table_page(self):
        prose = "<p>The NVMe PCIe Gen5 x4 interface delivers 9,200MB/s</p><p>Backed by a 5-Year Limited Warranty or TBW</p>"
        _, c = claims(page("M280CS2150-4TB-TB", "CS2150 4TB Gen5 NVMe M.2 2280 SSD", None, prose))
        self.assertEqual((c["gen.capacity"], c["gen.form_factor"], c["if.pcie_gen"]), (4000, "m2_2280", 5))
        self.assertNotIn("end.warranty_years", c)
        self.assertNotIn("perf.seq_read", c)           # a speed in free prose (not a spec row) is not mapped

    def test_standard_tbw_only(self):
        rows = [("Capacity", "2TB"), ("Part Number", "M280CSLX2030-2TB-RB&nbsp;"), ("Chia Plotting TBW", "10,000"), ("Standard TBW", "3,000")]
        _, c = claims(page("M280CSLX2030-2TB-RB", "x", rows))
        self.assertEqual(c["end.tbw"], 3000)

    def div_page(self, sku, h2, pairs):
        div = "".join(f'<div class="row"><div class="column med-10 productTools-specification">{k}</div><div class="column med-14">{v}</div></div>' for k, v in pairs)
        return page(sku, h2, None, f'<div class="productTools-specifications">{div}</div>')

    def test_div_spec_rows(self):
        h = self.div_page("PSD0CS3060-2TB-RB", "RP60 USB 3.2 Gen 2x2 Type-C Portable SSD",
                          [("Capacity:", "2TB&sup1;"), ("Interface:", "USB 3.2 Gen 2x2"), ("Read Speed:", "2,000MB/s&sup2;"), ("Write Speed:", "1,800MB/s&sup2;")])
        _, c = claims(h)
        self.assertEqual((c["gen.capacity"], c["perf.seq_read"], c["perf.seq_write"], c["if.usb_standard"]), (2000, 2000, 1800, "usb_3_2_gen2x2"))
        h = self.div_page("M230CS2342-2TB-TB", "CS2342 2TB", [("Capacity:", "2TB"), ("Form Factor:", "M.2 2230"), ("Interface:", "NVMe Gen4 x4"),
                                                              ("Max Seq. Read:", "7,300MB/s"), ("Max Seq. Write:", "6,000MB/s"), ("MTBF:", "1.5 Million Hours"),
                                                              ("Warranty:", "5-Year Limited Warranty or TBW")])
        _, c = claims(h + "<p>NVMe PCIe Gen4 x4 interface</p>")
        self.assertEqual((c["gen.form_factor"], c["perf.seq_read"], c["if.pcie_gen"], c["end.mtbf"]), ("m2_2230", 7300, 4, 1500000))
        self.assertNotIn("end.warranty_years", c)
        _, c = claims(self.div_page("SSD7CS900-8TB-RB", "CS900 8TB", [("Capacity:", "8TB"), ("Form Factor:", '2.5"'), ("Interface:", "SATA III")]))
        self.assertEqual((c["gen.form_factor"], c["if.protocol"]), ("sata_2_5", "sata_ahci"))

    def test_bare_usb_3_2_names_no_generation(self):
        rows = [("Capacity", "1TB"), ("Part Number", "PSD0X-1TB-RB"), ("Drive Type", "USB 3.2")]
        _, c = claims(page("PSD0X-1TB-RB", "x", rows))
        self.assertNotIn("if.usb_standard", c)
        self.assertEqual((c["if.protocol"], c["gen.device_class"]), ("usb", "portable_usb"))

    def test_discover_filter(self):
        self.assertTrue(P.KEEP.search("cs3140-m2-nvme-ssd") and P.DROP.search("pny-xlr8-ps5-nvme-ssd-cover-with-integrated-heatsink"))


if __name__ == "__main__":
    unittest.main()
