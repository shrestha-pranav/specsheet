"""r25 A2-linksys: eero_routers@1 pure parse on fixtures cut from the eero.com/shop pages fetched 2026-12-19. No network."""
import sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "crawler" / "adapters"))
import _contract as C  # noqa: E402
import eero_routers as E  # noqa: E402


def snap(slug):
    return C.Snapshot("sha256:x", C.Ref(E.SOURCE, slug, "https://eero.com/shop/" + slug, {"name": E.model_name(slug)}), 200, "t", "u", {})


def page(*toks):
    return "<html><body>" + "".join(f"<div>{t}</div>" for t in toks) + "</body></html>"


E6 = page("Tech Specs", "Wifi connectivity", "Dual-band wifi radios, simultaneous 2.4 GHz &amp; 5 GHz; 2x2/2x2 MU/SU-MIMO; WMM, Tx Beamforming, OFDMA; Wi-Fi 6 (IEEE802.11a/b/g/n/ac/ax)",
          "Wired connectivity", "Dual auto-sensing gigabit ports for WAN and/or LAN connectivity", "Processor, memory, and storage",
          "1.2 GHz quad-core processor, 512MB RAM, 4GB flash storage", "Dimensions", "99.4 x 97.0 x 61.5 mm (3.91 x 3.82 x 2.42 inch)",
          "Actual size may vary by manufacturing process.", "Warranty and support", "1-year limited warranty")
PRO6E = page("Tech Specs", "Wifi connectivity", "Wi-Fi 6E Tri-band concurrent 2:2:2 (802.11ax) with support for 160 MHz channels in 5 GHz and 6 GHz",
             "Wired connectivity", "One auto-sensing 2.5 GbE and one auto-sensing Gigabit Ethernet port for WAN and/or LAN connectivity",
             "Processor, memory, and storage", "1 GHz dual-core processor, 1 GB RAM, 4 GB flash storage", "Dimensions", "139 mm x 139 mm x 55.23 mm (5.50 in x 5.50 in x 2.20 inch)",
             "Warranty and support")
POE6 = page("Tech Specs", "Wifi connectivity", "Wi-Fi 6 (IEEE 802.11a/b/g/n/ac/ax)2x2 2.4 GHz (574 Mbps peak)2x2 5 GHz (2402 Mbps peak)AX3000",
            "Ethernet", "One auto-sensing", "2.5 GbE", ", PoE-capable port One auto-sensing", "1 GbE", "port",
            "Size", "6.45 x 6.45 x 1.7 in. (163.8 x 163.8 x 43 mm) Weight: 1.04 lbs. (473 g) Actual size and weight may vary by manufacturing process.",
            "Warranty and support", "Mountable Wi-Fi 6 access point.")
GW = page("Tech Specs", "Wifi connectivity", "Not applicable", "Wifi features", "Not applicable", "Ethernet", "Two auto-sensing", "10 GbE ports", "Eight auto-sensing",
          "2.5 GbE", "PoE+ ports", "Size", "9.8 x 5.3 x 1.8 in. (250 x 134 x 45 mm)—with rubber feet 9.8 x 5.3 x 1.7 in. (250 x 134 x 43 mm)—without rubber feet Weight: 2.6 lbs. (1.2 kg)",
          "Warranty and support")
PRO7 = ('<script>self.__next_f.push([1,"{\\"publicName\\":\\"eero Pro 7\\",\\"tagline\\":\\"Wifi at the speed of life.\\",\\"productDetailsPageUrl\\":\\"/shop/eero-pro-7\\",'
        '\\"productDetailsBuyPageUrl\\":\\"/shop/eero-pro-7/buy\\",\\"technicalSpecs\\":{\\"sys\\":{\\"id\\":\\"x\\",\\"__typename\\":\\"Sys\\"},\\"categories\\":[\\"Indoor Wifi\\"],'
        '\\"wifiTechnology\\":\\"Wifi 7\\",\\"wifiSpeed\\":{\\"wifiSpeedValue\\":3.9,\\"wifiSpeedUnit\\":\\"Gbps\\",\\"__typename\\":\\"ProductWifiSpeed\\"},'
        '\\"coverage\\":{\\"coverageValue\\":2000,\\"coverageUnit\\":\\"square feet\\",\\"__typename\\":\\"ProductCoverage\\"},\\"__typename\\":\\"ProductTechnicalSpecs\\"}}"])</script>'
        '<p>Ideal for plans up to 5 Gbps with two 5 GbE ports</p>')
SIGNAL = ('<script>{\\"publicName\\":\\"eero Signal\\",\\"tagline\\":null,\\"productDetailsPageUrl\\":\\"/shop/eero-signal\\",\\"technicalSpecs\\":{\\"categories\\":[\\"Backup Internet\\"],'
          '\\"wifiTechnology\\":null,\\"wifiSpeed\\":null,\\"coverage\\":null,\\"__typename\\":\\"ProductTechnicalSpecs\\"}}</script>')


def kv(pr):
    d = {}
    for c in pr.claims:
        d.setdefault(c["key"], []).append((c.get("value"), c.get("status"), c.get("conditions")))
    return d


class Eero(unittest.TestCase):
    def test_names(self):
        self.assertEqual([E.model_name(s) for s in ("eero-6", "eero-pro-6e", "eero-poe-gateway", "eero-max-7", "eero-poe-7")],
                         ["eero 6", "eero Pro 6E", "eero PoE Gateway", "eero Max 7", "eero PoE 7"])

    def test_legacy_wifi6(self):
        pr = E.parse_html(snap("eero-6"), E6)
        d = kv(pr)
        self.assertEqual(d["wifi.generation"], [("wifi6", "known", None)])
        self.assertEqual(d["wifi.band_count"][0][0], 2)
        self.assertEqual(d["wifi.has_6ghz"], [(False, "known", {"basis": "complete_enumeration"})])
        self.assertEqual(d["port.wan_speed_mbps"][0][0], 1000)
        self.assertIs(d["port.wan_lan_configurable"][0][0], True)
        self.assertEqual((d["hw.cpu_cores"][0][0], d["hw.cpu_ghz"][0][0], d["hw.ram_mb"][0][0], d["hw.flash_mb"][0][0]), (4, 1.2, 512, 4096))
        self.assertEqual(d["phys.dimensions"][0][0], {"length": 99.4, "width": 97.0, "height": 61.5})
        self.assertNotIn("port.lan_count", d)                     # WAN and/or LAN ports: no LAN count
        self.assertEqual(pr.identifiers[0]["value"], "eero 6")

    def test_pro6e_has_6ghz_and_mixed_ports(self):
        d = kv(E.parse_html(snap("eero-pro-6e"), PRO6E))
        self.assertEqual(d["wifi.generation"][0][0], "wifi6e")
        self.assertEqual(d["wifi.band_count"][0][0], 3)
        self.assertEqual(d["wifi.has_6ghz"], [(True, "known", None)])
        self.assertEqual(d["port.multigig_count"][0][0], 1)
        self.assertEqual(d["port.wan_speed_mbps"][0][0], 2500)   # fastest explicitly WAN-capable port (2.5 GbE WAN/LAN)
        self.assertEqual((d["hw.ram_mb"][0][0], d["hw.cpu_cores"][0][0]), (1024, 2))
        self.assertNotIn("phys.dimensions", d)                    # 'mm x mm x mm' layout: not guessed

    def test_poe6_per_band_and_ap(self):
        d = kv(E.parse_html(snap("eero-poe-6"), POE6))
        self.assertEqual((d["wifi.rate_24_mbps"][0][0], d["wifi.rate_5_mbps"][0][0], d["wifi.streams_5"][0][0]), (574, 2402, 2))
        self.assertEqual(d["wifi.marketing_class"][0][0], "AX3000")
        self.assertEqual(d["port.multigig_count"][0][0], 1)
        self.assertEqual(d["phys.weight"][0][0], 473)
        self.assertEqual(d["gen.device_type"][0][0], "access_point")
        self.assertEqual(d["phys.dimensions"][0][0]["height"], 43.0)

    def test_gateway_no_wifi(self):
        d = kv(E.parse_html(snap("eero-poe-gateway"), GW))
        for k in ("wifi.generation", "wifi.band_count", "wifi.has_6ghz", "wifi.rate_24_mbps", "wifi.rate_5_mbps", "wifi.rate_6_mbps"):
            self.assertEqual(d[k], [(None, "not_applicable", {"basis": "complete_enumeration"})])
        self.assertEqual(d["port.multigig_count"][0][0], 10)
        self.assertEqual(d["phys.weight"][0][0], 1200)
        self.assertNotIn("phys.dimensions", d)                    # with / without rubber feet: two heights

    def test_wifi7_cms_only(self):
        pr = E.parse_html(snap("eero-pro-7"), PRO7)
        d = kv(pr)
        self.assertEqual(sorted(d), ["mesh.coverage_sqft", "wifi.generation"])
        self.assertEqual((d["wifi.generation"][0][0], d["mesh.coverage_sqft"][0][0]), ("wifi7", 2000))
        self.assertEqual(pr.fingerprints["unmapped"]["wifiSpeed"], "3.9 Gbps")
        self.assertNotIn("port.wan_speed_mbps", d)                # prose '5 GbE ports' is not a spec row

    def test_packs_nested_sys(self):
        frag = ('{\\"productsCollection\\":{\\"items\\":[{\\"sys\\":{\\"id\\":\\"a\\",\\"__typename\\":\\"Sys\\"},\\"quantity\\":3,\\"product\\":{\\"sys\\":{\\"id\\":\\"b\\",\\"__typename\\":\\"Sys\\"},'
                '\\"publicName\\":\\"eero Pro 7\\",\\"tagline\\":null,\\"productDetailsPageUrl\\":\\"/shop/eero-pro-7\\",\\"technicalSpecs\\":{\\"wifiTechnology\\":\\"Wifi 7\\",\\"wifiSpeed\\":null,\\"coverage\\":null,'
                '\\"__typename\\":\\"ProductTechnicalSpecs\\"}}}]}}')
        spec, packs = E.cms_specs(frag, "eero-pro-7")
        self.assertEqual(packs, [3]); self.assertEqual(spec["wifiTechnology"], "Wifi 7")

    def test_not_a_router(self):
        pr = E.parse_html(snap("eero-signal"), SIGNAL)
        self.assertEqual(pr.claims, []); self.assertEqual(pr.identifiers, []); self.assertEqual(pr.absences[0]["key"], "*")
        pr = E.parse_html(snap("eero-6-plus"), "<html></html>")
        self.assertEqual(pr.claims, [])

    def test_discover_filters(self):
        xml = "".join(f"<loc>https://eero.com/shop/{s}</loc>" for s in ("eero", "eero-7", "eero-7/buy", "eero-beacon", "eero-signal", "ring-alarm-pro", "eero-pro-6e", "eero-outdoor-7"))
        class Net:
            def get(self, url, d):
                class R: status_code, text = 200, xml
                return R()
        d = E.EeroRouters().discover(None, Net())
        self.assertEqual([r.key for r in d.refs], ["eero-7", "eero-outdoor-7", "eero-pro-6e"])
        class Bad:
            def get(self, url, d):
                class R: status_code, text = 403, ""
                return R()
        self.assertFalse(E.EeroRouters().discover(None, Bad()).complete)


if __name__ == "__main__":
    unittest.main()
