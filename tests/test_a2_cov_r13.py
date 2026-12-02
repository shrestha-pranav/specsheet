"""A2-cov r13: ENERGY STAR sibling coverage under the strict-letter wildcard (scripts/escover_strict.py) + EcoFlow EFD310 identity. No network.

  python3 -m unittest tests.test_a2_cov_r13
"""
import collections, json, sys, unittest
from pathlib import Path

CODE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CODE / "scripts"))
import escover as EC  # noqa: E402
import escover_strict as ECS  # noqa: E402
import yaml  # noqa: E402

POLICY = "rel/appliances-siblings-es-pattern-coverage@1"


class Ent:
    def __init__(self, brand, scheme, value, aliases=None):
        self.kind, self.brand, self.aliases, self.extra, self.claims = "model", brand, aliases or {}, {}, []
        self.idents = {(scheme, value.upper()): {"value": value.upper(), "value_raw": value, "role": "key"}}
        self.id = f"{brand}-{value}"


class World:
    def __init__(self, ents):
        self.ents, self.meta = ents, {}


class Dec:
    def relation_state(self, frm, typ, to, method, parser):
        return ("approved", "fixture") if method in ECS.METHODS_APPROVABLE else ("proposed", None)


class Strict(unittest.TestCase):
    def run_world(self, ents):
        w, st = World(ents), collections.Counter()
        ECS.apply(w, st, "energystar_siblings@1")
        EC.finalize(w, Dec())
        return {e.id: e.extra.get("certifications") for e in ents}, st

    def test_methods(self):
        P = EC.PATTERN_SCHEME
        a = Ent("lg", P, "WM4000H*A")                       # one pattern: letter matches strict, digit matches loose only
        b1, b2 = Ent("ge", P, "GFD55ES*N"), Ent("ge", P, "GFD55E**N")   # GFD55ESAN: strict hit on b1 and b2, loose 2 -> ambiguous
        l = Ent("whirlpool", P, "WED5605M*", {"WED5605MW": "model_variant"})
        u = Ent("samsung", P, "DVE45Txxx")
        c = {n: Ent(b, "mfr_model", n) for b, n in (("lg", "WM4000HWA"), ("lg", "WM4000H1A"), ("ge", "GFD55ESAN"), ("whirlpool", "WED5605MW"),
                                                     ("samsung", "DVE45TABC"))}
        c["ge"] = Ent("ge", "mfr_model", "WM4000HWA")            # same string, other brand
        out, st = self.run_world([a, b1, b2, l, u] + list(c.values()))
        m = lambda n: sorted((x["record"], x["method"], x["status"]) for x in out[c[n].id] or [])
        self.assertEqual(m("WM4000HWA"), [(a.id, "es-pattern:strict-unique", "approved")])
        self.assertEqual(m("WM4000H1A"), [(a.id, "es-pattern:loose-only", "proposed")], "digit where the dataset says letter")
        self.assertEqual(m("GFD55ESAN"), sorted([(b1.id, "es-pattern:ambiguous", "proposed"), (b2.id, "es-pattern:ambiguous", "proposed")]))
        self.assertEqual(m("WED5605MW"), [(l.id, "es-pattern:listed", "approved")], "listed wins; no duplicate wildcard edge")
        self.assertEqual(m("DVE45TABC"), [(u.id, "es-pattern:undocumented-token", "proposed")])
        self.assertEqual([x for x in out[c["ge"].id] or []], [], "other brand's pattern: no edge")
        self.assertTrue(all(not e.claims for e in c.values()), "no claim transfer")

    def test_strict_unique_requires_loose_uniqueness(self):
        """Strict single hit is not enough: a second pattern matching only under the loose reading makes it ambiguous."""
        P = EC.PATTERN_SCHEME
        p1, p3 = Ent("lg", P, "DLEX*900W"), Ent("lg", P, "DLEX#900W")     # DLEX3900W: p3 strict ('#' = digit), p1 loose only ('*' = '3')
        c = Ent("lg", "mfr_model", "DLEX3900W")
        out, _ = self.run_world([p1, p3, c])
        self.assertEqual(sorted((x["record"], x["method"]) for x in out[c.id]),
                         sorted([(p1.id, "es-pattern:ambiguous"), (p3.id, "es-pattern:ambiguous")]), "one strict hit, two loose hits")

    def test_listed_strict_unique_are_the_only_policy_methods(self):
        pol = yaml.safe_load((CODE / "data" / "decisions" / "policies.yaml").read_text())
        p = next(x for x in pol["relation_policies"] if x["id"] == POLICY)
        self.assertEqual(sorted(r["method"] for r in p["rules"]), sorted(ECS.METHODS_APPROVABLE))
        self.assertTrue(all(r["parsers"] == ["energystar_siblings@1+escover_strict@1"] for r in p["rules"]))
        self.assertEqual(p["audit"]["parsers"]["escover_strict@1"], ECS.fingerprint())
        ap = p.get("approval") or {}
        self.assertTrue(ap.get("state") == "pending" or (ap.get("by") and ap.get("at")), "pending, or approved with by + at")

    def test_categories_wired(self):
        for cat in ("freezers", "clothes-washers", "clothes-dryers"):
            meta = yaml.safe_load((CODE / "research" / cat / "category.yaml").read_text())
            self.assertEqual(meta["es_patterns"].get("wildcard"), "strict_letter", cat)
        for cat in ("refrigerators", "dishwashers"):         # approved escover@1 categories stay on the loose reading
            meta = yaml.safe_load((CODE / "research" / cat / "category.yaml").read_text())
            self.assertIsNone(meta["es_patterns"].get("wildcard"), cat)

    def test_escover_v1_untouched(self):
        pol = yaml.safe_load((CODE / "data" / "decisions" / "policies.yaml").read_text())
        p = next(x for x in pol["relation_policies"] if x["id"] == "rel/appliances-es-pattern-coverage@2")
        self.assertEqual(p["audit"]["parsers"]["escover@1"], EC.fingerprint())


class EcoFlowIdentity(unittest.TestCase):
    def test_efd310_not_merged_with_delta2max(self):
        reg = CODE / "data" / "_ids" / "registry.jsonl"
        if not reg.exists():
            self.skipTest("no registry")
        rows = [json.loads(x) for x in reg.read_text().splitlines() if x.strip()]
        ids = {r["id"]: r for r in rows if r.get("category") == "power-stations"}
        if "ecoflow-efd310" not in ids:
            self.skipTest("recall-only record not minted")
        a = ids["ecoflow-efd310"]["anchors"]
        self.assertTrue(all("EFD310" in x for x in a), "EFD310 record carries only its own anchor")
        if "ecoflow-efdelta2max" in ids:
            self.assertFalse(any("EFD310" in x for x in ids["ecoflow-efdelta2max"]["anchors"]))


if __name__ == "__main__":
    unittest.main()
