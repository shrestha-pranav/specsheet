"""r61 Modern Forms ceiling-fan maker overlay (crawler/adapters/modernforms_fans.py). Synthetic fixtures: page text laid out from the
adapter's own recorded labels, invented model codes and figures.  python3 -I tests/test_modernforms_fans_r61.py
"""
import json, sys, tempfile, types, unittest
from pathlib import Path
from unittest import mock

import yaml

CODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE / "crawler" / "adapters"))
sys.path.insert(0, str(CODE / "scripts"))
import _contract as C  # noqa: E402
import modernforms_fans as A  # noqa: E402
import normalize as N  # noqa: E402
import registry as R  # noqa: E402
import source_policy as SP  # noqa: E402

MODEL = "FR-W0000-48L"
PAGE = A.BASE + "product/wynd-52/"
URL = A.BASE + "images/products/SPECSHEET_PDF/FR-W0000-48_SPSHT.pdf"
SERIES = "WYND"     # a recorded title; codes and figures stay invented
FEATURES = [A.SPEEDS, A.DC, "Includes BT remote control", "Compatible with Modern Forms app"]
AIR = ["Weighted-Average/High Airflow CFM: 1111/2222", "Weighted-Average/High Energy Use (W): 11/22",
       "Estimated Yearly Energy Cost ($): 3", "Weighted-Average/High Efficiency (CFM/W): 111/112", "Max RPM: 99"]
SPEC = ["Construction: Aluminum, ABS", "Blade: 13º Pitch, 48” sweep", 'Downrod: .75"W x 4.5"H included', "Mounting Slope: Up to 30°",
        "Wire: 80”", "Hanging Weight: 12 lbs", "Total Power: 33W", "Standards: UL/cUL Wet Location listed, Title 24 JA8-2016",
        "Compliant, Title 20, Energy Star rated", "Motor Type: 100 x 10 sensorless DC motor"]
EXPECT = {"fan.blade_span_in": 48, "fan.airflow_cfm_weighted": 1111, "fan.airflow_cfm_high": 2222, "fan.motor_type": "dc",
          "fan.speed_count": 6, "fan.remote_included": True, "fan.location_rating": "wet"}


def texts(model=MODEL, size="48", features=FEATURES, air=AIR, spec=SPEC):
    full = f"{SERIES}\n{model}\n{size}” Ceiling Fan\n   7a”   12”  \"\n{A.HEADER_END}\n"
    left = ["PRODUCT DESCRIPTION", "synthetic prose", "FEATURES", *("•   " + f for f in features), "AIRFLOW/ENERGY EFFICIENCY", *air,
            "ORDER NUMBER", "anything"]
    right = ["SPECIFICATIONS", *spec, "WIRELESS PERFORMANCE", "anything"]
    return full, "\n".join(left) + "\n", "\n".join(right) + "\n"


def parse(t=None, key=MODEL, page=PAGE):
    ref = C.Ref(A.SOURCE, key, URL, {"page": page})
    return A.parse_text(C.Snapshot("sha256:x", ref, 200, "2027-01-01T00:00:00Z", URL, {}), t or texts())


def values(pr):
    return {c["key"]: c["value"] for c in pr.claims}


def swap(lines, start, new):
    return [new if line.startswith(start) else line for line in lines]


class Parse(unittest.TestCase):
    def test_facts_and_identity(self):
        pr = parse()
        self.assertEqual(values(pr), EXPECT)
        self.assertEqual([(i["scheme"], i["value"], i["issuer"]) for i in pr.identifiers], [("mfr_model", MODEL, "modern_forms")])
        self.assertEqual({c["key"] for c in pr.claims if c.get("conditions")}, {"fan.airflow_cfm_weighted", "fan.airflow_cfm_high"})

    def test_header_must_name_this_model_and_one_size(self):
        self.assertEqual(parse(key="FR-W0000-60L").claims, [])
        self.assertEqual(parse(page=None).claims, [])
        self.assertEqual(parse(texts(model=MODEL + "L")).claims, [])
        self.assertEqual(parse(texts(size="48” / 60")).claims, [])
        self.assertEqual(parse(texts(size="60")).claims, [])       # heading and sweep disagree

    def test_whole_header_block(self):
        full, left, right = texts()
        for extra in ("(optional)", "FR-W9999-48L", A.TEMPLATE_GHOST, MODEL, "60” Ceiling Fan", "12” optional"):
            bad = full.replace(A.HEADER_END, f"{extra}\n{A.HEADER_END}")
            self.assertEqual(parse((bad, left, right)).claims, [], extra)
        for title in (f"{SERIES} (optional)", f"{SERIES} REMOTE SOLD SEPARATELY", f"{SERIES} UL WET RATING PENDING", "ZORVEX"):
            self.assertEqual(parse((full.replace(SERIES, title, 1), left, right)).claims, [], title)
        self.assertEqual(parse((full.replace(A.HEADER_END, ""), left, right)).claims, [])

    def test_template_label_is_never_the_model_and_is_skipped_once(self):
        ghost = A.TEMPLATE_GHOST
        self.assertEqual(parse(texts(model=ghost), key=ghost).claims, [])
        self.assertEqual(parse(texts(model=f"{ghost}\n{MODEL}"), key=ghost).claims, [])
        self.assertEqual(parse(texts(spec=SPEC + [ghost, ghost])).claims, [])

    def test_qualified_remote_line_cancels_included(self):
        for said in ("Optional remote control sold separately", "Additional remote control with wall cradle sold separately"):
            got = values(parse(texts(features=FEATURES + [said])))
            self.assertEqual(got, {k: v for k, v in EXPECT.items() if k != "fan.remote_included"}, said)

    def test_any_unknown_line_drops_the_sheet(self):
        for bad in (texts(features=FEATURES + ["Includes remote control on select models"]), texts(air=AIR + ["(optional)"]),
                    texts(air=swap(AIR, "Weighted-Average/High Airflow", "Weighted-Average/High Airflow CFM: 1111/2222**")),
                    texts(air=AIR + ["Max RPM: 98"]), texts(spec=SPEC + ["Light: 1"]),
                    texts(spec=swap(SPEC, "Standards", "Standards: UL/cUL Wet Location listed (pending), Title 24 JA8-2016")),
                    texts(spec=swap(SPEC, "Wire", "Wire: 80” FR-W9999-48L")), texts(spec=SPEC + ["FR-W9999-48L"])):
            self.assertEqual(parse(bad).claims, [], bad)
        full, left, right = texts()
        self.assertEqual(parse((full, left.replace("ORDER NUMBER", "ORDER"), right)).claims, [])
        self.assertEqual(parse((full, left, right + "SPECIFICATIONS\n")).claims, [])

    def test_drawing_labels(self):
        for spec in (swap(SPEC, "Wire", "Wire: 80” " + MODEL), SPEC + ["FR-W0000-48"], SPEC + [A.TEMPLATE_GHOST]):
            self.assertEqual(values(parse(texts(spec=spec))), EXPECT, spec)

    def test_positive_only_and_as_printed(self):
        for said in ("Optional remote control sold separately", "Additional remote control with wall cradle sold separately"):
            got = values(parse(texts(features=[A.SPEEDS, A.DC, said])))
            self.assertNotIn("fan.remote_included", got)
        self.assertNotIn("fan.motor_type", values(parse(texts(features=[A.SPEEDS]))))
        etl = swap(SPEC, "Standards", "Standards: ETL/cETL Wet Location listed, Title 24 JA8-2016")
        self.assertNotIn("fan.location_rating", values(parse(texts(spec=etl))))
        damp = swap(SPEC, "Standards", "Standards: UL/cUL Damp Location listed, Title 24 JA8-2016")
        self.assertEqual(values(parse(texts(spec=damp)))["fan.location_rating"], "damp")
        swapped = swap(AIR, "Weighted-Average/High Airflow", "Weighted-Average/High Airflow CFM: 2222/1111")
        self.assertEqual(set(values(parse(texts(air=swapped)))), set(EXPECT) - {"fan.airflow_cfm_weighted", "fan.airflow_cfm_high"})


class Discover(unittest.TestCase):
    def test_only_concrete_es_models_and_each_document_once(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        p = mock.patch.object(C, "ROOT", Path(tmp.name)); p.start(); self.addCleanup(p.stop)
        d = Path(tmp.name) / "raw" / A.ES_SOURCE; d.mkdir(parents=True)
        hints = [{"brand": "modern_forms", "model": m, "pattern": False} for m in (MODEL, "FR-W0000-60L")]
        hints += [{"brand": "modern_forms", "model": "FR-W0000-72L-**", "pattern": True}, {"brand": "zorvex", "model": "FR-W0000-80L"}]
        (d / "discovery.json").write_text(json.dumps({"refs": [{"key": h["model"], "hints": h} for h in hints]}))
        sheets = {URL: MODEL, URL.replace("48", "72"): "FR-W0000-72L-AB", URL.replace("48", "80"): "FR-W0000-80L"}
        bodies = {A.SITEMAP: f"<loc>{PAGE}</loc><loc>{A.BASE}product/some-sconce/</loc>",
                  PAGE: "".join(f'<a href="{u[len(A.BASE) - 1:]}">x</a>' for u in sheets)}
        bodies.update({u: f"%PDF {m}" for u, m in sheets.items()})
        net = mock.Mock()
        net.get.side_effect = lambda u, delay: types.SimpleNamespace(status_code=200, content=bodies[u].encode())
        ad = A.ModernFormsFans()
        ad.text = lambda path: texts(model=Path(path).read_bytes().decode().split()[1])
        for _ in range(2):
            out = ad.discover(None, net)
            self.assertEqual([(r.key, r.url) for r in out.refs], [(MODEL, URL)])
            self.assertEqual((out.complete, out.checkpoint["missing"]), (True, ["FR-W0000-60L"]))
        self.assertEqual(len(net.get.call_args_list), len(bodies))
        self.assertEqual({c.args[1] for c in net.get.call_args_list}, {A.DELAY})
        self.assertEqual(ad.store.snapshots(), [])      # cached documents are not model snapshots
        ref = out.refs[0]
        self.assertEqual(values(ad.parse(ad.fetch(ref, None, net), ad.store, None)), EXPECT)
        self.assertEqual([s["ref"] for s in ad.store.snapshots()], [MODEL])
        net.get.side_effect = lambda u, delay: "robots"
        (ad.store.dir / "documents.jsonl").unlink()
        self.assertEqual((ad.discover(None, net).refs, ad.discover(None, net).complete), ([], False))


class Wiring(unittest.TestCase):
    def test_maker_disposition(self):
        d = SP.load().disposition(URL, PAGE)
        self.assertEqual((d["free"], d["paid"], d["licence_grant"]), (True, False, False))

    def test_profile_and_policy(self):
        prof = yaml.safe_load((CODE / "research" / "ceiling-fans" / "spec-profile.yaml").read_text())
        specs = {s["key"]: s for s in prof["specs"]}
        emitted = parse().claims
        for c in emitted:
            self.assertTrue(N.normalise(specs[c["key"]], c, N.units(prof))[0], c["key"])
            if "enum" in specs[c["key"]]:
                self.assertIn(c["value"], specs[c["key"]]["enum"], c["key"])
        pol = {p["id"]: p for p in yaml.safe_load((CODE / "data" / "decisions" / "policies.yaml").read_text())["claim_policies"]}
        p = pol["claim/mfr-fan-modernforms@1"]
        self.assertEqual(set(p["match"]["keys"][A.SOURCE]), {c["key"] for c in emitted})
        self.assertEqual(p["audit"]["parsers"], {A.ADAPTER: R.parser_info(A.SOURCE)["fingerprint"]})
        a = p["approval"]
        self.assertTrue(a == {"state": "pending"} or (a.get("state") == "approved" and a.get("by") and a.get("at")))


if __name__ == "__main__":
    unittest.main()
