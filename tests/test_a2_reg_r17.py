"""r17 A2-reg (team/reports/2026-12-04-A2-reg-r17.md): gen.gan from the maker's own product title (gan_marketing@2, policy claim/mfr-gan-marketing@1),
source-policy entries for catalog.data.gov and baseus-cn.com. Synthetic fixtures only.

  python3 -m unittest tests.test_a2_reg_r17
"""
import sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "crawler" / "adapters"))
import yaml  # noqa: E402
import gan_marketing as G  # noqa: E402
import registry as R  # noqa: E402


def page(title, keys=1, extra_alias=()):
    return {"identifiers": [{"scheme": "mfr_model", "value": f"M{i}", "role": "key"} for i in range(keys)] + [{"scheme": "gtin", "value": "1", "role": "alias"}],
            "aliases": [{"text": title, "kind": "marketing_name"}] + [{"text": t, "kind": "marketing_name"} for t in extra_alias],
            "claims": [{"key": "x", "observed_at": "2026-12-04T00:00:00Z", "method": {"extractor": "other@1"}}]}


def gan(res):
    return [c for c in res["claims"] if c["key"] == "gen.gan"]


class Phrase(unittest.TestCase):
    def test_accepted(self):
        for t, ph in [("Anker 735 Charger (GaNPrime 65W)", "GaNPrime"), ("Baseus 65W GaN Charger", "GaN"), ("Baseus GaN II 100W", "GaN II"),
                      ("Brand 120W GaN III Wall Charger", "GaN III"), ("Brand 120W GaNIII Wall Charger", "GaNIII"), ("Brand GaN-Powered Charger", "GaN")]:
            self.assertEqual(G.gan_phrase(t), ph, t)

    def test_refused(self):
        for t in ["Brand Silicon Charger 65W", "Baseus GaN5 Pro 65W", "Brand GaNFast 65W", "Brand non-GaN charger", "Brand without GaN", "Brand GaN-free adapter",
                  "Brand No GaN here", "Brand aGaNx", "", None]:
            self.assertIsNone(G.gan_phrase(t), t)


class Overlay(unittest.TestCase):
    def test_single_model_literal_phrase(self):
        r = G.apply(page("Baseus GaN II 100W Charger"))
        c = gan(r)
        self.assertEqual(len(c), 1)
        self.assertIs(c[0]["value"], True)
        self.assertEqual(c[0]["raw"], "GaN II")
        self.assertEqual(c[0]["method"]["extractor"], "gan_marketing@2")
        self.assertEqual(c[0]["locator"]["model_code"], "M0")

    def test_multi_or_no_model_mints_nothing(self):
        self.assertEqual(gan(G.apply(page("Brand GaN Charger", keys=2))), [])
        self.assertEqual(gan(G.apply(page("Brand GaN Charger", keys=0))), [])

    def test_never_false_and_idempotent(self):
        self.assertEqual(gan(G.apply(page("Brand Silicon Charger"))), [])
        r = G.apply(G.apply(page("Brand GaN Charger")))
        self.assertEqual(len(gan(r)), 1)

    def test_only_marketing_name_alias(self):
        r = page("Brand Charger 65W")
        r["aliases"].append({"text": "Brand GaN", "kind": "label_model"})
        self.assertEqual(gan(G.apply(r)), [])

    def test_applies_to_maker_stores_only(self):
        S = R.SOURCES
        self.assertTrue(G.applies("anker-us-chargers", S["anker-us-chargers"]))
        self.assertTrue(G.applies("baseus-us-powerbanks", S["baseus-us-powerbanks"]))
        self.assertFalse(G.applies("belkin-us-support", S["belkin-us-support"]))
        self.assertFalse(G.applies("cpsc-recalls-chargers", S["cpsc-recalls-chargers"]))
        self.assertFalse(G.applies("lenovo-psref", S["lenovo-psref"]))


class Policies(unittest.TestCase):
    def test_claim_policy(self):
        d = yaml.safe_load((ROOT / "data" / "decisions" / "policies.yaml").read_text())
        p = next(x for x in d["claim_policies"] if x["id"] == "claim/mfr-gan-marketing@2")
        ap = p["approval"]
        self.assertTrue(ap["state"] == "pending" or (ap["state"] == "approved" and ap.get("by") and ap.get("at")))
        self.assertEqual(p["audit"]["parsers"], {"gan_marketing@2": R.parser_fingerprint("gan_marketing")})
        self.assertEqual(p["match"]["extractors"], ["gan_marketing@2"])
        self.assertEqual({k for ks in p["match"]["keys"].values() for k in ks}, {"gen.gan"})
        self.assertEqual(set(p["match"]["source_ids"]), {s for s, m in R.SOURCES.items() if G.applies(s, m)})
        self.assertIn("gan_marketing@2", R.supplement_parsers())

    def test_source_policy_entries(self):
        d = yaml.safe_load((ROOT / "data" / "source-policy.yaml").read_text())
        by = {x["domain"]: x for x in d["sources"]}
        b = by["baseus-cn.com"]
        self.assertEqual((b["kind"], b["crawl"], b["free"], b["paid"], b["licence_grant"]), ("retail_or_review", "none", False, False, False))
        c = by["catalog.data.gov"]
        self.assertEqual((c["kind"], c["crawl"], c["paid"], c["licence_grant"]), ("government", "agent", False, False))
        self.assertEqual(by["regulations.doe.gov"]["crawl"], "human_only")


if __name__ == "__main__":
    unittest.main()
