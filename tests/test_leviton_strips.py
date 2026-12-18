"""A2-strip r20 (2026-12-06): leviton_strips reads the Technical Information list of leviton.com strip pages. Pure fixtures.

  python3 -I tests/test_leviton_strips.py
"""
import sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "crawler" / "adapters"))
import _contract as C  # noqa: E402
import leviton_strips as L  # noqa: E402


def page(sku, title, desc, rows, discontinued=False, crumb="power-strips"):
    lis = "".join("<li class=\"leviton-product-tech-specs-item\"><p>%s</p>%s</li>" % (s, "".join("<p>%s : %s</p>" % kv for kv in r)) for s, r in rows)
    return ('<ul><li class="cmp-breadcrumb__item"><a class="cmp-breadcrumb__item-link" href="https://leviton.com/products/commercial/%s">Power Strips </a></li></ul>'
            '<h1 class="cmp-title__text">%s</h1><div class="leviton-pd-skuid"><div class="cmp-title"><h2 class="cmp-title__text">%s</h2></div></div>%s'
            '<div id="leviton-product-description" class="x"><p>%s</p></div><ul class="leviton-product-tech-specs">%s</ul>'
            % (crumb, title, sku, '<span class="leviton-product-discontinued-text">DISCONTINUED</span>' if discontinued else "", desc, lis))


IPS = page("5100-IPS", "15 Amp, 125 Volt, Surge Protected 6-Outlet Strip w/Switch", "125 Volt 15 Amp Surge Protected, 6-Outlet Strip w/Switch, 1890 Joules, 6 Feet 14-3 SJT Cord Length",
           [("General Information", [("UPC", "078477243442")]),
            ("Electrical Specifications", [("Amperage", "15 A"), ("Cord Length", "6 Foot"), ("Number of Receptacles", "6"), ("Surge Protection", "Yes"), ("Voltage", "125 VAC")]),
            ("Performance Data", [("Joules Rating", "1,890"), ("MCOV", "150V"), ("Maximum Surge Current", "45kA"),
                                  ("Noise Filtering", "-5 to -25dB (&#64;500K - 100 MHz)"),
                                  ("Voltage Protection Rating (VPR) L-N, L-G, N-G", "500V, 600V, 700V")]),
            ("Standards and Certifications", [("UL1449 3rd Edition", "cULus Listed")])])
STUB = page("5300-S15", "Strip No Switch", "Surge Protected 6-Outlet Strip w/Switch, 1620 Joules, 330V Impulse Clamping, 15 Feet 14-3 SJT Cord Length", [("General Information", [("UPC", "078477840306")])], True)
PLAIN = page("5306M-1N5", "Medical Grade Power Strip", "Medical", [("Electrical Specifications", [("Number of Receptacles", "6"), ("Surge Protection", "No")]),
             ("Performance Data", [("Maximum Surge Current, Per Mode (L-N)", "27kA")])])


class T(unittest.TestCase):
    def parse(self, html, key="X"):
        ref = C.Ref(L.SOURCE, key, "https://leviton.com/products/" + key.lower(), {})
        return L.parse_text(C.Snapshot("sha256:x", ref, 200, "2026-12-06T00:00:00Z", ref.url, {}), html)

    def got(self, pr):
        return {c["key"]: c["value"] for c in pr.claims}

    def test_table_values_and_vpr_modes(self):
        g = self.got(self.parse(IPS))
        self.assertEqual((g["surge.vpr_ln"], g["surge.vpr_lg"], g["surge.vpr_ng"], g["surge.vpr_max"]), (500, 600, 700, 700))
        self.assertEqual((g["surge.joules"], g["surge.max_surge_current"], g["load.voltage"], g["cord.length_ft"]), (1890, 45000, 125, 6))
        self.assertEqual((g["type.ul1449_listed"], g["type.ul1449_edition"], g["type.kind"], g["surge.emi_rfi"]), (True, "3rd", "surge_protector", True))
        self.assertNotIn("outlets.switch", g)

    def test_identity_and_gtin(self):
        ids = {(i["scheme"], i["value"]) for i in self.parse(IPS).identifiers}
        self.assertEqual(ids, {("mfr_model", "5100-IPS"), ("gtin", "00078477243442")})

    def test_stub_uses_description_only_for_listed_keys(self):
        pr = self.parse(STUB)
        g = self.got(pr)
        self.assertEqual((g["surge.joules"], g["surge.clamping_v"], g["outlets.count"], g["cord.length_ft"]), (1620, 330, 6, 15))
        self.assertNotIn("surge.vpr_max", g)               # a clamping voltage is never a VPR
        self.assertNotIn("outlets.switch", g)               # title 'No Switch' vs description 'w/Switch'
        self.assertEqual(pr.fingerprints["status"], "DISCONTINUED")

    def test_plain_strip_and_per_mode_current(self):
        pr = self.parse(PLAIN)
        g = self.got(pr)
        self.assertEqual(g["type.kind"], "plain_power_strip")
        self.assertNotIn("surge.max_surge_current", g)
        self.assertIn("Maximum Surge Current, Per Mode (L-N)", pr.fingerprints["unmapped"])

    def test_non_strip_page_writes_nothing(self):
        pr = self.parse(page("5100P9W", "Plug", "x", [], crumb="pin-sleeve"))
        self.assertEqual((pr.claims, pr.identifiers), ([], []))

    def test_families(self):
        self.assertTrue(all(L.FAMILIES.match(s) for s in ("5100-ips", "5306m-1s5", "s2000-ptc", "5300-h15")))
        self.assertFalse(any(L.FAMILIES.match(s) for s in ("5100p9w", "5300m-bkt", "ps110-7fw")))


if __name__ == "__main__":
    unittest.main()
