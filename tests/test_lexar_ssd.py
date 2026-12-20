"""A2-ssd r27 (2026-12-19): lexar_ssd reads the Nuxt payload.js of a Lexar product page. Pure fixtures.

  python3 -I tests/test_lexar_ssd.py
"""
import sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "crawler" / "adapters"))
import _contract as C  # noqa: E402
import lexar_ssd as K  # noqa: E402

# same shape as the real payload: function(a,b,..){return {data:[..]}}(args); keys unquoted, repeated strings passed as parameters
PAYLOAD = ('__NUXT_JSONP__("/products/Lexar-X", (function(a,b,c,d){return {data:[{productCode:"Lexar-X",pageBase:{name:a,'
           'sellingPoint:[{title:"3D TLC NAND"},{title:"12nm Controller"}],'
           'argsData:[{name:"Form Factor",value:"M.2 2280"},{name:"Interface",value:"PCIe Gen4x4 "},'
           '{name:"Speed",value:"512GB: Read speed up to 7,200MB\\u002Fs<sup>1</sup>, write speed up to 4400MB\\u002Fs<br> 1TB: Read speed up to 7400MB\\u002Fs, write speed up to 6500MB\\u002Fs"},'
           '{name:"TBW",value:"512GB: 500TBW, 1TB: 1000TBW"},{name:"Dram Capacity",value:"1TB: 2GB"},'
           '{name:"Warranty",value:"Five-year limited warranty"},{name:"MTBF",value:"1,500,000 Hours"},'
           '{name:"Operating Temperature",value:"0\\u00b0C to 70\\u00b0C"}],'
           'numberData:[{region:"North America",data:[{capacity:b,part:"  LX1T-RNNNU"},{capacity:c,part:" LX512G-RNNNU"}]},'
           '{region:"Global",data:[{capacity:b,part:"LX1T-RNNNG"}]}],flag:!0,none:void 0}}],fetch:{}}}'
           '("Lexar X M.2 SSD","1TB","512GB",false)));')


def snap():
    return C.Snapshot("sha256:x", C.Ref(K.SOURCE, "Lexar-X", "https://www.lexar.com/global/products/Lexar-X", {}), 200, "2026-12-19T00:00:00Z", "u", {})


class T(unittest.TestCase):
    def setUp(self):
        self.pr = K.parse_payload(snap(), PAYLOAD)
        self.by = {}
        for c in self.pr.claims:
            self.by.setdefault(c["locator"]["sku"], {})[c["key"]] = c["value"]

    def test_js_payload_substitutes_parameters(self):
        page = K.js_payload(PAYLOAD)[0]["pageBase"]
        self.assertEqual(page["name"], "Lexar X M.2 SSD")
        self.assertEqual(page["numberData"][0]["data"][0]["capacity"], "1TB")

    def test_part_numbers_are_configurations(self):
        skus = {i["value"] for i in self.pr.identifiers if i["scheme"] == "mfr_sku"}
        self.assertEqual(skus, {"LX1T-RNNNU", "LX512G-RNNNU", "LX1T-RNNNG"})

    def test_per_capacity_blocks_not_spread(self):
        self.assertEqual((self.by["LX512G-RNNNU"]["perf.seq_read"], self.by["LX512G-RNNNU"]["perf.seq_write"]), (7200, 4400))
        self.assertEqual((self.by["LX1T-RNNNG"]["perf.seq_read"], self.by["LX1T-RNNNG"]["perf.seq_write"]), (7400, 6500))
        self.assertEqual((self.by["LX512G-RNNNU"]["end.tbw"], self.by["LX1T-RNNNU"]["end.tbw"]), (500, 1000))
        self.assertEqual(self.by["LX1T-RNNNU"]["gen.capacity"], 1000)

    def test_dram_only_where_printed(self):
        self.assertEqual(self.by["LX1T-RNNNU"]["hw.dram_type"], "dram")
        self.assertEqual(self.by["LX1T-RNNNU"]["hw.dram_size"], 2)
        self.assertNotIn("hw.dram_type", self.by["LX512G-RNNNU"])          # no 512GB entry in the Dram Capacity row: silence, no claim
        self.assertNotIn("hw.hmb_support", {c["key"] for c in self.pr.claims})

    def test_shared_fields(self):
        v = self.by["LX512G-RNNNU"]
        self.assertEqual((v["if.pcie_gen"], v["if.pcie_lanes"], v["gen.form_factor"], v["end.warranty_years"], v["end.mtbf"], v["hw.nand_type"]),
                         (4, 4, "m2_2280", 5, 1500000, "tlc"))

    def one(self, args, parts):
        rows = ",".join('{capacity:"%s",part:"%s"}' % (c, p) for c, p in parts)
        pay = ('__NUXT_JSONP__("/p", (function(a){return {data:[{pageBase:{name:a,argsData:[' + args + '],numberData:[{region:"G",data:[' + rows +
               ']}]}}]}}("Lexar Y")));')
        pr = K.parse_payload(snap(), pay)
        by = {}
        for c in pr.claims:
            by.setdefault(c["locator"]["sku"], {})[c["key"]] = c["value"]
        return pr, by

    def test_warranty_accessory_vs_ssd(self):
        _, by = self.one('{name:"Warranty",value:"Magnetic Set \\uff1a3-year limited <br>Portable SSD\\uff1a5-year limited"}', [("1TB", "LS1T-X")])
        self.assertEqual(by["LS1T-X"]["end.warranty_years"], 5)
        _, by = self.one('{name:"Warranty",value:"Magnetic Set: 3-year; Cable: 1-year"}', [("1TB", "LS1T-X")])
        self.assertNotIn("end.warranty_years", by["LS1T-X"])
        _, by = self.one('{name:"Warranty",value:"3 year limited warranty"}', [("1TB", "LS1T-X")])
        self.assertEqual(by["LS1T-X"]["end.warranty_years"], 3)

    def test_form_factor_list_is_ambiguous(self):
        _, by = self.one('{name:"Form Factor",value:"M.2 2030, M.2 2230, M.2 2280"}', [("1TB", "LP1T-X")])
        self.assertNotIn("gen.form_factor", by["LP1T-X"])
        _, by = self.one('{name:"Form Factor",value:"M.2 2280"}', [("1TB", "LP1T-X")])
        self.assertEqual(by["LP1T-X"]["gen.form_factor"], "m2_2280")

    def test_bare_usb_31_has_no_generation(self):
        _, by = self.one('{name:"Interface",value:"USB 3.1 Type-C"}', [("1TB", "LS1T-X")])
        self.assertNotIn("if.usb_standard", by["LS1T-X"])
        self.assertEqual(by["LS1T-X"]["if.protocol"], "usb")
        _, by = self.one('{name:"Interface",value:"USB 3.2 Gen 2"}', [("1TB", "LS1T-X")])
        self.assertEqual(by["LS1T-X"]["if.usb_standard"], "usb_3_2_gen2")

    def test_legacy_part_numbers_share_a_model(self):
        pr, _ = self.one('{name:"Interface",value:"SATA III"}', [("512GB", "LNM100-512RBNA"), ("256GB", "LNM100-256RB"), ("1TB", "LNS100-1TRBJP")])
        models = {i["value"] for i in pr.identifiers if i["scheme"] == "mfr_model"}
        self.assertEqual(models, {"LNM100", "LNS100"})

    def test_tbw_in_tb_or_bare_within_tbw_row(self):
        _, by = self.one('{name:"TBW",value:"512 GB: 256 TB, 256 GB: 128 TB"}', [("512GB", "LA512G-X"), ("256GB", "LA256G-X")])
        self.assertEqual((by["LA512G-X"]["end.tbw"], by["LA256G-X"]["end.tbw"]), (256, 128))
        _, by = self.one('{name:"TBW",value:"600TB"}', [("1TB", "LA1T-X")])
        self.assertEqual(by["LA1T-X"]["end.tbw"], 600)

    def test_speed_pair_forms(self):
        self.assertEqual(K.speed_pair("Up to 390MB/s read, up to 400MB/s write 2"), (390, 400))
        self.assertEqual(K.speed_pair("Sequential read speed/write up to 11000/10000MB/s, random"), (11000, 10000))
        self.assertEqual(K.speed_pair("sequential read up to 3500MB/s, write up to 1300MB/s IOPS: up to 92/240K"), (3500, 1300))
        self.assertEqual(K.speed_pair("read up to 3300MB/s"), (3300, None))

    def test_range_block_is_not_a_capacity_block(self):
        self.assertEqual(K.split_caps("128 GB – 512 GB sequential read up to 550 MB/s"), {"128GB": ""})

    def test_unparseable_payload_is_an_absence(self):
        pr = K.parse_payload(snap(), "__NUXT_JSONP__('x', 1)")
        self.assertFalse(pr.claims)
        self.assertEqual(pr.absences[0]["key"], "*")


if __name__ == "__main__":
    unittest.main()
