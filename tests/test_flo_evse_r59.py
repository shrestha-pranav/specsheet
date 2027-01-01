"""r59 FLO EV charger maker overlay (crawler/adapters/flo_evse.py). Synthetic fixtures: sheet text laid out from the adapter's own recorded
labels and cells, invented part numbers.  python3 -I tests/test_flo_evse_r59.py
"""
import json, sys, tempfile, types, unittest
from pathlib import Path
from unittest import mock

import yaml

CODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE / "crawler" / "adapters"))
sys.path.insert(0, str(CODE / "scripts"))
import _contract as C  # noqa: E402
import flo_evse as A  # noqa: E402
import normalize as N  # noqa: E402
import registry as R  # noqa: E402
import source_policy as SP  # noqa: E402

HOME = A.PAGE
BASE = "https://www.flo.com/wp-content/uploads/2000/01/"
URLS = {"x6": BASE + "flo-home-x6-specsheet-en-zz.pdf", "x8": BASE + "flo-home-x8-specsheet-en-zz.pdf"}
GUIDE_URL = BASE + "FLO_FLO_Home_X6_and_X8_Installation_Guide_zz.pdf"
X6, X8 = "HOX6Z9Q1Q1", "HOX8Z9Q1Q1"
MODELS = {"x6": X6, "x8": X8}
NOTE = "NOTE: The X's are synthetic configuration variables that do not\naffect the instructions.\n"
GUIDE = """      Model Name                                Part Number
                                                HOX6Z9XXXX
      FLO Home X6
                                                HOX6Z8XXXX
                                                HOX8Z9XXXX
      FLO Home X8
                                                HOX8Z6XXXX

""" + NOTE + """
Responsible Party - U.S. Contact Information
"""


def setUpModule():
    p = mock.patch.object(A, "NOTE_HASH", A.line_hash(" ".join(NOTE.split())))
    p.start()
    unittest.addModuleCleanup(p.stop)


def sheet(kind, change=None, extra=(), title=None):
    """Lay out the sheet's recorded rows as pdftotext would: 'label    cell', wrapped lines in the value column."""
    s = A.SHEETS[kind]
    rows = dict(s["wraps"], **s["read"])
    rows.update(change or {})
    out = [f"   {title or s['title']}", "Technical speci\ufb01cations", sorted(s["headers"])[0]]
    for label, cells in rows.items():
        if cells:
            out.append(f"{label:<40}{cells[0]}")
            out += [" " * 40 + c for c in cells[1:]]
    return "\n".join(out + list(extra)) + "\n"


def parse(kind, text=None, key=None, page="default", hint=None):
    page = HOME if page == "default" else page
    ref = C.Ref(A.SOURCE, key or MODELS[kind], URLS[kind], {"kind": hint or kind, "page": page})
    return A.parse_text(C.Snapshot("sha256:x", ref, 200, "2027-01-01T00:00:00Z", URLS[kind], {}), text or sheet(kind))


def values(pr):
    return {c["key"]: c["value"] for c in pr.claims}


HOME_COMMON = {"evse.cable_length_ft": 25, "evse.enclosure_rating": "Type 4X", "cert.safety_mark": ["ul"], "conn.wifi": True}
EXPECT = {"x6": HOME_COMMON,
          "x8": dict(HOME_COMMON, **{"evse.connector": ["j1772"], "evse.installation": ["hardwired"]})}


class Parse(unittest.TestCase):
    def test_each_sheet_yields_only_its_own_facts(self):
        for kind, want in EXPECT.items():
            pr = parse(kind)
            self.assertEqual(values(pr), want, kind)
            self.assertEqual([(i["scheme"], i["value"], i["issuer"]) for i in pr.identifiers], [("mfr_model", MODELS[kind], "flo")])

    def test_model_kind_and_page_must_agree(self):
        self.assertEqual(parse("x8", key=X6).claims, [])
        self.assertEqual(parse("x6", page=None).claims, [])
        for name in ("CoRe+", "CoRe+ Max", "Core+V2PS"):
            self.assertEqual(parse("x8", key=name).claims, [])
        # the X8 sheet is not the X6 sheet
        self.assertEqual(parse("x6", sheet("x8")).claims, [])
        self.assertEqual(parse("x8", sheet("x8", title="FLO Home X6")).claims, [])


    def test_any_changed_or_missing_read_cell_drops_the_sheet(self):
        for kind, s in A.SHEETS.items():
            for label, cells in s["read"].items():
                for said in (cells[:-1] + (cells[-1] + " (optional)",), cells + ("(optional)",), cells + ("[1]",), ()):
                    self.assertEqual(parse(kind, sheet(kind, {label: said})).claims, [], (kind, label, said))

    def test_unplaceable_line_drops_the_sheet(self):
        for kind, s in A.SHEETS.items():
            label = next(iter(s["read"]))
            for extra in (("(optional)",), (" " * 24 + "[1]",), ("Adapter                                 sold separately",),
                          (f"{label:<40}anything",), ("A    B    C",), (" " * 40 + "on some models",),
                          (sorted(s["headers"])[0], " " * 40 + "(optional)")):
                self.assertEqual(parse(kind, sheet(kind, extra=extra)).claims, [], (kind, extra))

    def test_unread_rows(self):
        self.assertEqual(values(parse("x8", sheet("x8", extra=("Impact rating                           IK10",)))), EXPECT["x8"])
        for said in ("IK10*", "IK10 (optional)", "IK10 on select models"):
            self.assertEqual(parse("x8", sheet("x8", extra=(f"{'Impact rating':<40}{said}",))).claims, [], said)
        self.assertEqual(parse("x8", sheet("x8", {"Mounting": ("Wall mount", "Pedestal mount", "Ceiling mount")})).claims, [])

    def test_footnote_only_by_exact_line(self):
        note = "* synthetic footnote"
        with mock.patch.object(A, "FOOTNOTES", {A.line_hash(note)}):
            self.assertEqual(values(parse("x6", sheet("x6", extra=(note,)))), EXPECT["x6"])
            self.assertEqual(parse("x6", sheet("x6", extra=(note + " extended",))).claims, [])


class Join(unittest.TestCase):
    def test_guide_patterns(self):
        p = A.patterns(GUIDE)
        self.assertEqual(p, {"HOX6Z9": "x6", "HOX6Z8": "x6", "HOX8Z9": "x8", "HOX8Z6": "x8"})
        self.assertEqual([A.kind_of(m, p) for m in (X6, X8, "HOX8Z8Q1Q1", "HOX6Z9Q1Q", "HOX6Z9Q1Q1X", "CoRe+", "CoRe+ Max")],
                         ["x6", "x8", None, None, None, None, None])
        self.assertIsNone(A.kind_of(X6, None))

    def test_unreadable_guide_table(self):
        for bad in (GUIDE.replace("HOX6Z8XXXX", "HOX6Z8XXXX (optional)"), GUIDE.replace("      FLO Home X8\n", ""),
                    GUIDE.replace("HOX6Z8XXXX", "HOX6Z9XXXX"), GUIDE.split("NOTE:")[0], GUIDE + GUIDE):
            self.assertIsNone(A.patterns(bad), bad)

    def test_names_are_bound_to_their_own_patterns(self):
        swapped = GUIDE.replace("Home X6", "Home X0").replace("Home X8", "Home X6").replace("Home X0", "Home X8")
        for bad in (swapped, GUIDE.replace("HOX6Z8", "HOX8Z8"),                       # mismatched generation inside a group
                    GUIDE.replace("                                                HOX8Z6XXXX\n", ""),       # off-centre grouping
                    GUIDE.replace("      FLO Home X8", "      FLO Home X6")):
            self.assertIsNone(A.patterns(bad), bad)

    def test_note_must_be_complete_and_exact(self):
        for extra in (" only for suffix Z9Z9", "\nonly for suffix Z9Z9", "\n\nonly for suffix Z9Z9"):
            bad = GUIDE.replace("the instructions.\n", f"the instructions.{extra}\n")
            self.assertNotEqual(bad, GUIDE)
            self.assertIsNone(A.patterns(bad), extra)
        self.assertIsNone(A.patterns(GUIDE.replace("Responsible Party", "Other Party")))


class Discover(unittest.TestCase):
    def test_only_es_keyed_models_and_one_download(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        p = mock.patch.object(C, "ROOT", Path(tmp.name)); p.start(); self.addCleanup(p.stop)
        d = Path(tmp.name) / "raw" / A.ES_SOURCE; d.mkdir(parents=True)
        # CoRe+ and CoRe+ Max are filed rows the ES adapter makes no ref (no entity) for: they must get no record from the maker side
        hints = [{"brand": "flo", "model": m, "pattern": False} for m in (X6, X8, "Core+V2PS", "HOX8Z7Q1Q1")]
        hints += [{"brand": "zorvex", "model": "HOX6Z9Z9Z9", "pattern": False}]
        (d / "discovery.json").write_text(json.dumps({"refs": [{"key": h["model"], "hints": h} for h in hints]}))
        pages = {HOME: "".join(f'<a href="{u}">x</a>' for u in (URLS["x6"], URLS["x8"], GUIDE_URL))}
        bodies = {u: f"%PDF {k}" for k, u in URLS.items()}
        bodies[GUIDE_URL] = "%PDF guide"
        net = mock.Mock()
        net.get.side_effect = lambda u, delay: types.SimpleNamespace(
            status_code=200, text=pages.get(u, ""), content=(pages.get(u) or bodies[u]).encode())
        ad = A.FloEvse()

        def text(path, first=None, last=None):
            kind = Path(path).read_bytes().decode().split()[1]
            return GUIDE if kind == "guide" else sheet(kind)
        ad.text = text
        out = ad.discover(None, net)
        self.assertEqual({r.key: r.url for r in out.refs},
                         {X6: URLS["x6"], X8: URLS["x8"]})
        self.assertEqual((out.complete, out.checkpoint["missing"]), (True, ["Core+V2PS", "HOX8Z7Q1Q1"]))
        for ref in out.refs:
            self.assertEqual(values(ad.parse(ad.fetch(ref, None, net), ad.store, None)), EXPECT[ref.hints["kind"]], ref.key)
        calls = [c.args for c in net.get.call_args_list]
        self.assertEqual(len(calls), len({c[0] for c in calls}))
        self.assertEqual({c[1] for c in calls}, {10.0})
        pages[HOME] += f'<a href="{BASE}flo-home-x8-specsheet-en-yy.pdf">x</a>'
        again = ad.discover(None, net)
        self.assertEqual((again.complete, X8 in {r.key for r in again.refs}), (False, False))
        net.get.side_effect = lambda u, delay: "robots"
        self.assertEqual(ad.discover(None, net).refs, [])


class Wiring(unittest.TestCase):
    def test_maker_disposition(self):
        d = SP.load().disposition(URLS["x8"], HOME)
        self.assertEqual((d["free"], d["paid"], d["licence_grant"]), (True, False, False))

    def test_profile_and_policy(self):
        prof = yaml.safe_load((CODE / "research" / "ev-chargers" / "spec-profile.yaml").read_text())
        specs = {s["key"]: s for s in prof["specs"]}
        emitted = [c for kind in A.SHEETS for c in parse(kind).claims]
        for c in emitted:
            self.assertTrue(N.normalise(specs[c["key"]], c, N.units(prof))[0], c["key"])
            for v in c["value"] if isinstance(c["value"], list) else []:
                self.assertIn(v, specs[c["key"]]["enum"], c["key"])
        pol = {p["id"]: p for p in yaml.safe_load((CODE / "data" / "decisions" / "policies.yaml").read_text())["claim_policies"]}
        p = pol["claim/mfr-evse-flo@1"]
        self.assertEqual(set(p["match"]["keys"][A.SOURCE]), {c["key"] for c in emitted})
        self.assertEqual(p["audit"]["parsers"], {A.ADAPTER: R.parser_info(A.SOURCE)["fingerprint"]})
        a = p["approval"]
        self.assertTrue(a == {"state": "pending"} or (a.get("state") == "approved" and a.get("by") and a.get("at")))


if __name__ == "__main__":
    unittest.main()
