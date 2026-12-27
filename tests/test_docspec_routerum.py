#!/usr/bin/env python3
"""docspec-router-um@2 / docspec-attach-r3@4 (r43; r44 follow-bullet anchor, A2-ngdoc, 2026-12-26): per-radio rate sentences from router user manuals and the
series-document guard (r41 rulings, team/briefs/coord-2026-12-25-r41-A2-ngdoc-scoping.md). Real stored NETGEAR UM text when present
(raw/_documents/text, local only), synthetic text otherwise."""
import json, sys, unittest
from pathlib import Path

CODE = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(CODE / "scripts"), str(CODE / "crawler"), str(CODE / "crawler" / "adapters"), str(CODE / "tests")]
import _docspec_routerum as UM  # noqa: E402
import docspec_r3 as R3  # noqa: E402
from test_docspec_r3 import Attach, doc, kv  # noqa: E402
from _local_store import local_only  # noqa: E402

TEXT = CODE / "raw" / "_documents" / "text"
UM770 = TEXT / "c9f482fdfafb4a261b9d8edd5a98624361b6349c4781485370a774f7cec377f5.json"     # GDC/RBE773/RBE771_RBE770_UM.pdf
UM970 = TEXT / "7083d9a2929b13ef0c36bbee0629ff5f2c1e1eb64ab23718f0705f954f06cf98.json"     # GDC/RBE973S/RBE971_RBE970_UM.pdf

SYN = ("The Whole Home Tri-Band WiFi 7 Mesh System creates dedicated high-speed WiFi 7",
       "connections to your Internet service and provides three WiFi radios that operate",
       "simultaneously:",
       "•   One 2.4 GHz radio that supports IEEE 802.11be with 1024-QAM for a throughput",
       "    of 688 Mbps",
       "•   One 5 GHz radio that support the new IEEE 802.11be standard with 4K-QAM and a",
       "    240 MHz channel width for a throughput of 4320 Mbps",
       "•   One 6 GHz radio that supports the new IEEE 802.11be standard with 4K-QAM and",
       "    a 320 MHz channel width for a throughput of 5760 Mbps",
       "The new WiFi 7 features allow the Whole Home Tri-Band WiFi 7 Mesh System to provide",
       "a total WiFi throughput of 11000 Mbps.",
       "The Orbi router (model RBE771) connects to your modem or gateway. The Orbi satellite",
       "(model RBE770) extends the WiFi 7 signal throughout your home.")


def load(p):
    return json.loads(p.read_text())


def quad(r1, r2):
    return doc("The Whole Home Quad-Band WiFi 7 Mesh System provides four WiFi radios that operate simultaneously:",
               "  ● One 2.4 GHz radio that supports IEEE 802.11ax for a throughput of 1147 Mbps",
               f"  ● One {r1} radio that support IEEE 802.11be and a 160 MHz channel width for a throughput of 5765 Mbps",
               f"  ● One {r2} radio that support IEEE 802.11be and a 240 MHz channel width for a throughput of 8647 Mbps",
               "  ● One 6 GHz radio that supports IEEE 802.11be for a throughput of 11530 Mbps")


class Extractor(unittest.TestCase):
    def test_synthetic_um_rates(self):
        """CI twin of test_stored_manuals: invented UM text (SYN- models, invented rates) for the tri-band and quad-band shapes."""
        tri = doc("The SYN Tri-Band WiFi 7 Mesh System provides three WiFi radios that operate simultaneously:",
                  "•   One 2.4 GHz radio that supports IEEE 802.11be for a throughput of 500 Mbps",
                  "•   One 5 GHz radio that supports IEEE 802.11be for a throughput of 3000 Mbps",
                  "•   One 6 GHz radio that supports IEEE 802.11be for a throughput of 4000 Mbps",
                  "The SYN router (model SYN100) connects to your modem. The total WiFi throughput is 7500 Mbps.")
        got = UM.rates(tri)
        self.assertEqual(kv(got), {"wifi.rate_24_mbps": 500, "wifi.rate_5_mbps": 3000, "wifi.rate_6_mbps": 4000})
        self.assertNotIn(7500, [f["value"] for f in got])
        self.assertEqual(kv(UM.rates(quad("5 GHz-1", "5 GHz-2"))),      # first-listed 5 GHz radio = rate_5 (ruling 2)
                         {"wifi.rate_24_mbps": 1147, "wifi.rate_5_mbps": 5765, "wifi.rate_5_2_mbps": 8647, "wifi.rate_6_mbps": 11530})

    @local_only(UM770, UM970, why="stored NETGEAR UM text (raw/_documents/text)")
    def test_stored_manuals(self):
        self.assertEqual(kv(UM.rates(load(UM770))), {"wifi.rate_24_mbps": 688, "wifi.rate_5_mbps": 4320, "wifi.rate_6_mbps": 5760})
        self.assertEqual(kv(UM.rates(load(UM970))), {"wifi.rate_24_mbps": 1147, "wifi.rate_5_mbps": 5765, "wifi.rate_5_2_mbps": 8647,
                                                     "wifi.rate_6_mbps": 11530})   # first-listed 5 GHz radio = rate_5 (ruling 2)

    def test_synthetic_and_total_not_read(self):
        got = UM.rates(doc(*SYN))
        self.assertEqual(kv(got), {"wifi.rate_24_mbps": 688, "wifi.rate_5_mbps": 4320, "wifi.rate_6_mbps": 5760})
        self.assertNotIn(11000, [f["value"] for f in got])
        self.assertTrue(all("throughput of" in f["quote"] for f in got))

    def test_radio_order(self):
        self.assertEqual(kv(UM.rates(quad("5 GHz-2", "5 GHz-1")))["wifi.rate_5_mbps"], 8647)           # labels decide over order
        got = kv(UM.rates(quad("5 GHz-1", "5 GHz")))                                                 # mixed labels: ambiguous
        self.assertNotIn("wifi.rate_5_mbps", got)
        self.assertNotIn("wifi.rate_5_2_mbps", got)
        self.assertEqual(got, {"wifi.rate_24_mbps": 1147, "wifi.rate_6_mbps": 11530})
        self.assertNotIn("wifi.rate_5_mbps", kv(UM.rates(quad("5 GHz-1", "5 GHz-1"))))

    def test_fails_closed(self):
        sat = [ln.replace("The Whole Home Tri-Band WiFi 7 Mesh System creates", "The Orbi satellite creates") for ln in SYN]
        self.assertEqual(UM.rates(doc(*sat)), [])                                                    # satellite section: not read
        self.assertEqual(UM.rates(doc(*[ln.replace("three WiFi", "four WiFi") for ln in SYN])), [])   # count mismatch: incomplete
        bad = [ln.replace("for a throughput", "for a speed") if "688" in ln or "1024-QAM" in ln else ln for ln in SYN]
        self.assertEqual(UM.rates(doc(*bad)), [])                                                    # one unreadable item voids the list
        self.assertEqual(UM.rates(doc("The router delivers a throughput of 5765 Mbps on 5 GHz.")), [])
        extra = list(SYN[:9]) + ["•   One 5 GHz radio delivers 9999 Mbps."] + list(SYN[9:])     # Codex r43 P2-2: radio-shaped, unreadable
        self.assertEqual(UM.rates(doc(*extra)), [])
        more = list(SYN[:9]) + ["•   An additional 5 GHz radio that supports 802.11be for a throughput of 1 Mbps."] + list(SYN[9:])
        self.assertEqual(UM.rates(doc(*more)), [])                                                   # r44: radio item at bullet start still voids
        for lead in ("A second", "One more", "The other", "Another dedicated", "An independent", "One dedicated backhaul", "Independent", "A second, dedicated", "Dedicated wireless backhaul", "For backhaul, a fourth", "Additional"):   # Codex r44-r44d P2
            more = list(SYN[:9]) + [f"•   {lead} 5 GHz radio delivers 9999 Mbps."] + list(SYN[9:])
            self.assertEqual(UM.rates(doc(*more)), [], lead)

    def test_trailing_prose_bullet_does_not_void(self):                                              # r44 (Codex r43b P2)
        for line in ("To change the 5 GHz radio settings, open Wireless Settings.", "Note: The 6 GHz radio requires a WiFi 7 client."):
            tail = list(SYN[:9]) + [f"•   {line}"] + list(SYN[9:])
            self.assertEqual(kv(UM.rates(doc(*tail))), {"wifi.rate_24_mbps": 688, "wifi.rate_5_mbps": 4320, "wifi.rate_6_mbps": 5760}, line)
        extra = list(SYN[:9]) + ["•   Additional 5 GHz wireless radio dedicated to backhaul."] + list(SYN[9:])   # Codex r44e P2
        self.assertEqual(UM.rates(doc(*extra)), [])
        extra = list(SYN[:9]) + ["•   A fourth wireless transceiver dedicated to backhaul."] + list(SYN[9:])     # Codex r44f P2
        self.assertEqual(UM.rates(doc(*extra)), [])
        rate = list(SYN[:9]) + ["•   To add backhaul, a 5 GHz radio provides 2400 Mbps."] + list(SYN[9:])
        self.assertEqual(UM.rates(doc(*rate)), [])                                                   # prose opener but states a rate: voids


TITLES = {"RBE770": "Orbi 770 Add-On Satellite in white — Add Up to 2,750 sq ft to your Mesh Router",     # stored page titles
          "RBE771": "Orbi 770 Mesh Router System RBE771",                                              # synthetic: router named exactly
          "RBE772": "Orbi 770 Series Tri-Band WiFi 7 Mesh System 2 Pack RBE772 - NETGEAR",
          "RBE773": "Orbi 770 3-Pack Tri-Band WiFi 7 Mesh System — Up to 11Gbps, 8,000 sq. ft.",
          "RBE776": "Orbi 770 Tri-Band WiFi 7",                                                       # synthetic: role undetermined
          "RBE373": "Orbi 370 3-Pack Dual-Band WiFi 7 Mesh System — Up to 5Gbps, 6,000 sq. ft.",
          "RBE370": "Orbi 370 Add-On Satellite in white — Add Up to 2,000 sq ft to your Mesh Router"}


class SeriesAttach(Attach):
    def world(self, cat, models, corroborate):
        w, ents = super().world(cat, models, corroborate)
        for m, e in ents.items():
            e.name = TITLES.get(m)
        return w, ents

    def manual(self, d, refs):
        tmp = self.store("routers", d, refs)
        disc = tmp / "discovery.json"
        disc.write_text(disc.read_text().replace('"spec_sheet"', '"manual"'))
        return tmp

    def mine(self, ents, m):
        return {c["key"]: c for c, ob in ents[m].claims if ob[0] == R3.SOURCE_ID}

    def test_kit_attaches_via_series(self):
        d = load(UM770) if UM770.exists() else doc(*SYN)
        w, ents = self.world("routers", ["RBE770", "RBE771", "RBE772", "RBE773", "RBE776"], ("wifi.band_count", 3))
        st = R3.apply({"routers": w}, [], {}, root=self.manual(d, ["rbe770", "rbe771", "rbe772", "rbe773", "rbe776"]))
        for kit in ("RBE772", "RBE773"):
            got = self.mine(ents, kit)
            self.assertEqual({k: c["value"] for k, c in got.items()}, {"wifi.rate_24_mbps": 688, "wifi.rate_5_mbps": 4320, "wifi.rate_6_mbps": 5760})
            c = got["wifi.rate_5_mbps"]
            self.assertEqual(c["conditions"]["identity"], "series_document")
            self.assertEqual(c["conditions"]["identity_variant"], "series")
            self.assertEqual(c["locator"]["identifiers"], ["RBE770", "RBE771"])
            self.assertEqual(c["locator"]["linked_from"], f"https://acme.example/{kit.lower()}")
            self.assertEqual(c["method"]["extractor"], "docspec-router-um@2")
        own = self.mine(ents, "RBE771")["wifi.rate_5_mbps"]                   # system named exactly: identity as @2
        self.assertEqual((own["conditions"]["identity"], own["conditions"]["identity_variant"]), ("text_layer", "exact"))
        self.assertFalse(self.mine(ents, "RBE770"))                           # add-on satellite page: a system radio list is not per-unit
        self.assertFalse(self.mine(ents, "RBE776"))                           # role not determinable from its own title: nothing
        self.assertEqual((st["r3_um_role_satellite"], st["r3_um_role_unknown"], st["r3_attached"]), (1, 1, 3))
        self.assertFalse(any(k.startswith("wifi.generation") or k.startswith("port.") for k in self.mine(ents, "RBE772")))

    def test_role(self):
        e = type("E", (), {})()
        for t, r in [(TITLES["RBE770"], "satellite"), ("Orbi 970 Add-On Satellite in Black — Add Up to 3,300 sq ft to your Mesh Router", "satellite"),
                     ("Orbi 970 WiFi 7 Mesh Router System RBE971 - Exclusive", "system"), (TITLES["RBE773"], "system"),
                     ("Orbi 970 2-Pack Quad-Band WiFi 7 Mesh System, — Up to 27Gbps", "system"), (TITLES["RBE776"], None), (None, None)]:
            e.name = t
            self.assertEqual(R3.unit_role(e), r, t)

    def test_out_of_series_token_blocks(self):
        d = doc(*SYN, "This manual also covers the Orbi RBE371 router.")                         # same-brand prefix, other stem
        w, ents = self.world("routers", ["RBE770", "RBE772", "RBE370"], ("wifi.band_count", 3))
        st = R3.apply({"routers": w}, [], {}, root=self.manual(d, ["rbe770", "rbe772"]))
        self.assertFalse(self.mine(ents, "RBE772") or self.mine(ents, "RBE770"))
        self.assertEqual(st["r3_um_not_series"], 1)

    def test_out_of_series_token_any_case_or_prefixed_blocks(self):
        for line in ("This manual also covers the Orbi rbe371 router.", "See model-RBE371 for the router.", "Model:RBE371"):   # Codex r43 P2-1
            with self.subTest(line=line):
                w, ents = self.world("routers", ["RBE772", "RBE370"], ("wifi.band_count", 3))
                st = R3.apply({"routers": w}, [], {}, root=self.manual(doc(*SYN, line), ["rbe772"]))
                self.assertFalse(self.mine(ents, "RBE772"))
                self.assertEqual(st["r3_um_not_series"], 1)

    def test_other_series_kit_linked_does_not_attach(self):
        w, ents = self.world("routers", ["RBE772", "RBE373"], ("wifi.band_count", 3))
        st = R3.apply({"routers": w}, [], {}, root=self.manual(doc(*SYN), ["rbe772", "rbe373"]))
        self.assertFalse(self.mine(ents, "RBE373"))                           # RBE37 is not the RBE77 series the text names
        self.assertTrue(self.mine(ents, "RBE772"))
        self.assertEqual(st["r3_um_not_series"], 1)

    def test_unlinked_catalogued_series_model_blocks(self):
        w, ents = self.world("routers", ["RBE770", "RBE772"], ("wifi.band_count", 3))
        st = R3.apply({"routers": w}, [], {}, root=self.manual(doc(*SYN), ["rbe772"]))             # RBE770 named, its page does not link
        self.assertFalse(self.mine(ents, "RBE772"))
        self.assertEqual(st["r3_proposal_multi_model"], 1)

    def test_datasheet_series_not_widened(self):
        w, ents = self.world("routers", ["RBE770", "RBE772"], ("wifi.band_count", 3))
        self.store_d = self.store("routers", doc("Model: RBE770", "WiFi Standard        WiFi 7 (802.11be)"), ["rbe770", "rbe772"])
        R3.apply({"routers": w}, [], {}, root=self.store_d)
        self.assertFalse(self.mine(ents, "RBE772"))                           # spec sheets keep the @2 exact / base-SKU guard
        self.assertTrue(self.mine(ents, "RBE770"))


del Attach

if __name__ == "__main__":
    unittest.main()
