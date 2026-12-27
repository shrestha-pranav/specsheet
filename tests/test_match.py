"""scripts/match.py title matcher: precision/recall on the real-title sets (raw/_tests/match_titles*.jsonl, local store only: real deal-listing
titles are not committed), a synthetic CI twin (hand-written titles against a tiny invented catalogue) and the lookalike rules.
The real-data and lookalike tests read the built dataset (docs/api/v1); release.sh runs the tests after build.py.

  python3 -m unittest tests.test_match        # python3 tests/test_match.py -v prints the scores
"""
import json, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import match as M  # noqa: E402
from _local_store import local_only  # noqa: E402

BUILT = (ROOT / "docs" / "api" / "v1" / "chargers" / "index.json").exists()
TITLES = ROOT / "raw" / "_tests" / "match_titles.jsonl"
HELDOUT = ROOT / "raw" / "_tests" / "match_titles_heldout.jsonl"
INDEX = ROOT / "docs" / "api" / "v1" / "chargers" / "index.json"


def score(path, api=None):
    tp = fp = fn = tn = 0
    wrong = []
    for ln in path.read_text().splitlines():
        if not ln.strip():
            continue
        x = json.loads(ln)
        r = M.match(x["title"], api=api)
        # consumer contract (bf-deals, API): a candidate carrying evidence.conflict is never a match
        got = r[0]["id"] if r and not (r[0].get("evidence") or {}).get("conflict") else None
        if x["expect"] and got == x["expect"]:
            tp += 1
        elif got:
            fp += 1; wrong.append((x["title"], x["expect"], got))
        elif x["expect"]:
            fn += 1
        else:
            tn += 1
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "precision": tp / max(1, tp + fp), "recall": tp / max(1, tp + fn), "wrong": wrong}


class Scores(unittest.TestCase):
    @local_only(TITLES, INDEX, why="needs the real title set in raw/_tests and the built dataset")
    def test_tuning_set(self):
        s = score(TITLES)
        self.assertGreaterEqual(s["tp"] + s["fp"] + s["fn"] + s["tn"], 60)
        self.assertGreaterEqual(s["precision"], 0.97, s["wrong"])
        self.assertGreaterEqual(s["recall"], 0.85)

    @local_only(HELDOUT, INDEX, why="needs the real held-out title set in raw/_tests and the built dataset")
    def test_heldout_set(self):
        s = score(HELDOUT)
        self.assertGreaterEqual(s["precision"], 0.9, s["wrong"])
        self.assertGreaterEqual(s["recall"], 0.8)


# ---- synthetic CI twin: invented brands/models (SYN prefix), hand-written titles, expected ids asserted explicitly
SYN_ROWS = {
    "chargers": [
        ("zentra-syn100", "Zentra", "zentra", "Zentra Volt Cube 100W GaN Charger SYN-C100", ["mfr_model:SYN-C100"]),
        ("zentra-syn65a", "Zentra", "zentra", "Zentra Volt Slim II 65W Charger", ["mfr_model:SYN-C65A"]),
        ("zentra-syn65b", "Zentra", "zentra", "Zentra Volt Mini II 65W Charger", ["mfr_model:SYN-C65B"]),
        ("zentra-syn160", "Zentra", "zentra", "Zentra Volt Max 160W Charger SYN-C160", ["mfr_model:SYN-C160"]),
    ],
    "routers": [
        ("quillon-synr50", "Quillon", "quillon", "Quillon Orbit R50 WiFi 6 Router", ["mfr_model:SYN-R50"]),
        ("quillon-synr50-pro", "Quillon", "quillon", "Quillon Orbit R50 Pro WiFi 6 Router", ["mfr_model:SYN-R50P"]),
    ],
    "ssds": [
        ("marlow-syns1", "Marlow", "marlow", "Marlow Drift 1TB NVMe SSD", ["mfr_model:SYN-S1T0"]),
        ("marlow-syns2", "Marlow", "marlow", "Marlow Drift 2TB NVMe SSD", ["mfr_model:SYN-S2T0"]),
    ],
}
SYN_ALIASES = {"volt slim 65w": ["zentra-syn65a"], "volt mini 65w": ["zentra-syn65b"], "orbit r50": ["quillon-synr50"]}
SYN_CASES = [  # (title, expected id or None, why)
    ("Zentra Volt Cube 100W GaN charger SYN-C100, brand new", "zentra-syn100", "model number with brand"),
    ("SYNC100 compact travel charger", "zentra-syn100", "model number, separators ignored, brand not named"),
    ("Zentra 100W Volt Cube charger (SYN-C100) with two ports", "zentra-syn100", "model number inside parentheses"),
    ("Marlow Drift 2TB NVMe drive SYN-S2T0 for laptops", "marlow-syns2", "SKU picks the 2TB, not the 1TB sibling"),
    ("Marlow Drift 1TB internal NVMe SSD", "marlow-syns1", "no model number; name phrase with capacity"),
    ("Quillon Orbit R50 Pro WiFi 6 router SYN-R50P", "quillon-synr50-pro", "Pro model number"),
    ("Quillon SYN-R50 router, dual band", "quillon-synr50", "base model number"),
    ("Quillon SYN-R50 Pro dual band router", None, "SYN-R50 followed by Pro: a variant the base model lacks"),
    ("Zentra Volt Slim 65W USB-C charger", "zentra-syn65a", "alias phrase reordered"),
    ("Zentra Volt Mini 65W wall charger", "zentra-syn65b", "alias phrase of the twin"),
    ("Zentra 65W wall charger", None, "ambiguous: two 65W models, no number"),
    ("Zentra Volt Max 100W charger SYN-C160", None, "model number but the title wattage contradicts the model"),
    ("Orbit R50 router", "quillon-synr50", "alias phrase alone, no brand named"),
    ("Vexa Gale AX55 WiFi 6 router", None, "brand not in catalogue"),
    ("Zentra Volt Cube 100W SSD", None, "category the title names is not the product's"),
    ("Zentra Volt Cube 100W Charger, 2 Pack", None, "a multipack is a package, not the model"),
    ("Zentra charger", None, "too generic"),
    ("Marlow Drift NVMe SSD", None, "ambiguous capacity: both Drift sizes tie"),
]


class CleanTitle(unittest.TestCase):
    """Price / discount / retailer-tail / deal-word stripping (hand-written titles; covers what the real title sets exercise)."""
    CASES = [
        ("Zentra SYN-R50 65W Charger $12.34 at Walmart", "Zentra SYN-R50 65W Charger"),
        ("Quillon SYN-Q20 Power Bank 20000mAh 30% off", "Quillon SYN-Q20 Power Bank 20000mAh"),
        ("Marlow SYN-M7 Charger save $15 via Best Buy + free shipping", "Marlow SYN-M7 Charger"),
        ("Zentra SYN-R50 Charger lowest price, w/ code", "Zentra SYN-R50 Charger ,"),
        ("Zentra SYN-R50 Charger $1,299.00 @ B&H Photo", "Zentra SYN-R50 Charger"),
    ]

    def test_strips(self):
        for raw, want in self.CASES:
            self.assertEqual(" ".join(M.clean_title(raw).split()), want, raw)

    def test_keeps_model_and_specs(self):
        self.assertEqual(M.tokens(M.clean_title("Zentra SYN-R50 65W 3-Port $9.99 at Target")), ["zentra", "syn", "r50", "65w", "3port"])


class SyntheticCatalogue(unittest.TestCase):
    """The matcher on an invented API tree passed through match(api=...). Covers the cases the real title sets exercise: model numbers,
    reordered aliases, variant words, wattage and category contradictions, multipacks, ambiguity, unknown brands."""

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        api = Path(cls._tmp.name)
        (api / "lookup").mkdir()
        cats, ident = [], {}
        for cat, rows in SYN_ROWS.items():
            (api / cat).mkdir()
            out = []
            for i, brand, bid, name, ids in rows:
                out.append({"id": i, "kind": "model", "brand": brand, "brand_id": bid, "name": name, "ids": ids})
                for k in ids:
                    ident.setdefault(f"{k.split(':')[0]}:{k.split(':')[1].replace('-', '').upper()}", []).append(i)
            (api / cat / "index.json").write_text(json.dumps(out))
            cats.append({"id": cat, "index": [f"{cat}/index.json"]})
        (api / "categories.json").write_text(json.dumps(cats))
        (api / "lookup" / "identifiers.json").write_text(json.dumps(ident))
        (api / "lookup" / "aliases.json").write_text(json.dumps({"format": "specsheet.aliases/1", "aliases": SYN_ALIASES}))
        cls.api = api

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()
        M.catalogue.cache_clear()

    def got(self, title):
        r = M.match(title, api=self.api)
        return r[0]["id"] if r and not (r[0].get("evidence") or {}).get("conflict") else None

    def test_each_case(self):
        for title, want, why in SYN_CASES:
            with self.subTest(title=title, why=why):
                self.assertEqual(self.got(title), want)

    def test_basis_and_confidence(self):
        r = M.match("Zentra Volt Cube 100W charger SYN-C100", api=self.api)
        self.assertEqual((r[0]["id"], r[0]["basis"]), ("zentra-syn100", "exact_model_number"))
        self.assertGreater(r[0]["confidence"], 0.9)
        self.assertEqual(M.match("Zentra Volt Cube 100W charger SYN-C100", category="routers", api=self.api), [])
        r = M.match("Zentra Volt Slim 65W USB-C charger", api=self.api)
        self.assertEqual((r[0]["id"], r[0]["basis"]), ("zentra-syn65a", "exact_alias"))

    def test_wattage_conflict_is_flagged_not_dropped(self):
        r = M.match("Zentra Volt Max 100W charger SYN-C160", api=self.api)
        self.assertEqual(r[0]["id"], "zentra-syn160")
        self.assertIn("conflict", r[0]["evidence"])


@unittest.skipUnless(BUILT, "dataset not built")
class Lookalikes(unittest.TestCase):
    def ids(self, t, **kw):
        return [r["id"] for r in M.match(t, **kw)]

    def test_735_vs_737_and_nano_generations(self):
        self.assertEqual(self.ids("Anker 735 Charger (Nano II 65W)"), ["anker-a2667"])
        self.assertEqual(self.ids("Anker 737 Charger (GaNPrime 120W)"), [])
        self.assertEqual(self.ids("Anker Nano II 65W Charger"), [], "715 and 735 are both Nano II 65W")
        self.assertEqual(self.ids("Anker 711 Charger (Nano II 30W)"), [], "Nano II 30W is not the Nano 3 / Nano 30W A2147")
        self.assertEqual(self.ids("Anker 511 Charger (Nano 3) 30W"), ["anker-a2147"])

    def test_basis_and_api(self):
        r = M.match("Belkin BoostCharge Pro 108W WCH010 GaN charger $49 at Amazon")
        self.assertEqual((r[0]["id"], r[0]["basis"]), ("belkin-wch010", "exact_model_number"))
        self.assertGreater(r[0]["confidence"], 0.9)
        self.assertEqual(self.ids("Belkin BoostCharge Pro 108W WCH010", category="tvs"), [])
        self.assertEqual(self.ids("Anker 30W Nano USB-C Charger, 2 Pack"), [], "a multipack listing is a package, not the model")

    def test_cli_json(self):
        import subprocess
        out = subprocess.run([sys.executable, "-I", str(ROOT / "scripts" / "match.py"), "Anker 735 Charger (Nano II 65W) 3-port GaN, new", "--json"],
                             capture_output=True, text=True, check=True).stdout
        self.assertEqual(json.loads(out)["candidates"][0]["id"], "anker-a2667")


if __name__ == "__main__":
    if "-v" in sys.argv and BUILT:
        for f in (TITLES, HELDOUT):
            if not f.exists():
                continue
            s = score(f)
            print(f.name, {k: (round(v, 3) if isinstance(v, float) else v) for k, v in s.items() if k != "wrong"}, s["wrong"])
    unittest.main()
