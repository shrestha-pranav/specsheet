#!/usr/bin/env python3
"""A3-slim r13: detail/2 (and detail/1) encoding of published details (scripts/detail_codec.py) is lossless, fails closed, and the three decoders agree."""
import json, tempfile, re, shutil, subprocess, sys, unittest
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
        self.assertEqual(c["specs"]["a.b"], {"value": 1, "sources": ["s1"]})
        self.assertEqual(c["specs"]["c.d"], {"value": None, "unit": "W", "status": "unknown", "sources": ["s1"], "kind": None,
                                             "confidence": "low", "source_scope": "none"})
        self.assertNotIn("notes", c); self.assertNotIn("identity_caveat", c)
        self.assertEqual(DC.expand(c), DC.strip_claims(d))
        self.assertEqual(d["specs"]["a.b"]["status"], "known", "compact() must not mutate its input")

    def test_preview_keeps_record_fields(self):
        d = rec("preview")
        c = DC.compact(d)
        self.assertEqual(c["notes"], "PREVIEW")
        self.assertNotIn("identity_caveat", DC.expand(c))
        self.assertEqual(DC.expand(c), DC.strip_claims(d))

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
        self.assertEqual(DC.expand(DC.compact(d)), DC.strip_claims(d))

    def test_detail1_still_read(self):
        old = {"defaults": "detail/1", "review_scope": "preview", "specs": {"a": {"value": 1, "claims": ["c_1"]}}}
        self.assertEqual(DC.expand(old)["specs"]["a"]["claims"], ["c_1"])

    def test_static_file_drops_claims_pack_keeps_them(self):
        import tempfile
        import build_r2 as B2
        import v1_publish as P
        with tempfile.TemporaryDirectory() as t:
            path = Path(t) / "cat" / "products" / "x-1.json"
            d, claim_map = rec(), {}
            P.write_detail(path, d, claim_map)
            self.assertNotIn("claims", json.loads(path.read_text())["specs"]["a.b"])
            self.assertEqual(B2.load_detail(t, str(path), claim_map), d)
            self.assertEqual(d["specs"]["a.b"]["claims"], ["c_1"], "input not mutated")
            for bad in ({}, {"cat/products/x-1.json": {"sha256": "0", "claims": {}}}):
                with self.assertRaises(SystemExit):
                    B2.load_detail(t, str(path), bad)

    def test_sidecar_bound_to_manifest_digest(self):
        """Codex r50 P2: same static bytes, different claim ids (stale run) or emptied claims must fail; the digest catches both."""
        import build_r2 as B2
        good = {"cat/products/x-1.json": {"sha256": "ab", "claims": {"a.b": ["c_1"]}}}
        man = {"release": {"claims_sha256": DC.claims_digest(good)}}
        self.assertIs(B2.verified_claims(man, good), good)
        for bad in ({"cat/products/x-1.json": {"sha256": "ab", "claims": {"a.b": ["c_2"]}}},
                    {"cat/products/x-1.json": {"sha256": "ab", "claims": {}}}, {}):
            with self.assertRaises(SystemExit):
                B2.verified_claims(man, bad)
        self.assertIsNone(B2.verified_claims({"release": {}}, good))
        with tempfile.TemporaryDirectory() as t:
            path = Path(t) / "cat" / "products" / "x-1.json"
            import v1_publish as P
            P.write_detail(path, rec(), {})
            with self.assertRaises(SystemExit):
                B2.load_detail(t, str(path), None)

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
        for k, v in json.loads(man.read_text())["detail_defaults"].items():     # a tree built before r50 lists detail/1 only
            self.assertEqual(v, DC.TABLE[k])
        n = 0
        for p in sorted(API.glob("*/products/*.json"))[:3000]:
            d = json.loads(p.read_text())
            if p.parts[-3] == "power-strips-demo":
                self.assertNotIn("defaults", d); continue
            self.assertIn(d.get("defaults"), DC.TABLE, p)
            if d["defaults"] == DC.ID:
                self.assertEqual(DC.compact(DC.expand(d)), d, f"{p}: not canonical")
            n += 1
        self.assertGreater(n, 0)


if __name__ == "__main__":
    unittest.main()
