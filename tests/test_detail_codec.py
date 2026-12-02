#!/usr/bin/env python3
"""A3-slim r13: detail/1 encoding of published details (scripts/detail_codec.py) is lossless, fails closed, and the three decoders agree."""
import json, re, shutil, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import detail_codec as DC  # noqa: E402

API = ROOT / "docs" / "api" / "v1"


def spec(**kw):
    s = {"value": 1, "unit": None, "status": "known", "sources": ["s1"], "claims": ["c_1"], "kind": "official", "confidence": None, "source_scope": "field"}
    s.update(kw)
    return s


def rec(scope="trusted", **specs):
    d = {"record_format": "specsheet.record/1", "review_scope": scope, "id": "x-1", "specs": specs or {"a.b": spec()}}
    if scope == "trusted":
        d.update(notes=DC.RECORD["notes"], identity_caveat=DC.RECORD["identity_caveat"])
    else:
        d["notes"] = "PREVIEW"
    return d


class Codec(unittest.TestCase):
    def test_round_trip_and_omission(self):
        d = rec(**{"a.b": spec(), "c.d": spec(value=None, status="unknown", kind=None, unit="W", source_scope="none", confidence="low")})
        c = DC.compact(d)
        self.assertEqual(c["defaults"], DC.ID)
        self.assertEqual(c["specs"]["a.b"], {"value": 1, "sources": ["s1"], "claims": ["c_1"]})
        self.assertEqual(c["specs"]["c.d"], {"value": None, "unit": "W", "status": "unknown", "sources": ["s1"], "claims": ["c_1"], "kind": None,
                                             "confidence": "low", "source_scope": "none"})
        self.assertNotIn("notes", c); self.assertNotIn("identity_caveat", c)
        self.assertEqual(DC.expand(c), d)
        self.assertEqual(d["specs"]["a.b"]["status"], "known", "compact() must not mutate its input")

    def test_preview_keeps_record_fields(self):
        d = rec("preview")
        c = DC.compact(d)
        self.assertEqual(c["notes"], "PREVIEW")
        self.assertNotIn("identity_caveat", DC.expand(c))
        self.assertEqual(DC.expand(c), d)

    def test_fails_closed(self):
        s = spec(); del s["unit"]
        with self.assertRaises(ValueError):
            DC.compact(rec(**{"a.b": s}))                  # absent unit would decode as null
        d = rec(); del d["identity_caveat"]
        with self.assertRaises(ValueError):
            DC.compact(d)
        with self.assertRaises(ValueError):
            DC.expand({"defaults": "detail/99", "specs": {}})
        with self.assertRaises(ValueError):
            DC.compact(DC.compact(rec()))

    def test_type_strict(self):
        d = rec(**{"a.b": spec(confidence=False, unit="")})       # falsy non-defaults stay
        self.assertEqual(DC.compact(d)["specs"]["a.b"]["confidence"], False)
        self.assertEqual(DC.compact(d)["specs"]["a.b"]["unit"], "")
        self.assertEqual(DC.expand(DC.compact(d)), d)

    def test_unencoded_passthrough(self):
        legacy = {"id": "demo", "specs": {"a": {"value": 1, "sources": []}}}
        self.assertIs(DC.expand(legacy), legacy)

    def test_app_table_matches(self):
        if not shutil.which("node"):
            self.skipTest("node not installed")
        src = (ROOT / "docs" / "app.js").read_text()
        m = re.search(r"const DETAIL_DEFAULTS = (\{.*?\}\}\});", src, re.S)
        self.assertIsNotNone(m, "DETAIL_DEFAULTS literal not found in docs/app.js")
        out = subprocess.run(["node", "-e", f"process.stdout.write(JSON.stringify({m.group(1)}))"], capture_output=True, text=True, check=True).stdout
        self.assertEqual(json.loads(out), DC.TABLE)

    def test_published_tree(self):
        man = API / "manifest.json"
        if not man.exists() or "detail_defaults" not in json.loads(man.read_text()):
            self.skipTest("docs/api/v1 not built with detail/1")
        self.assertEqual(json.loads(man.read_text())["detail_defaults"], DC.TABLE)
        n = 0
        for p in sorted(API.glob("*/products/*.json"))[:3000]:
            d = json.loads(p.read_text())
            if p.parts[-3] == "power-strips-demo":
                self.assertNotIn("defaults", d); continue
            self.assertEqual(d.get("defaults"), DC.ID, p)
            self.assertEqual(DC.compact(DC.expand(d)), d, f"{p}: not canonical")
            n += 1
        self.assertGreater(n, 0)


if __name__ == "__main__":
    unittest.main()
