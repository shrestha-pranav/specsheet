"""Fixture hygiene (owner rule 2026-12-27): committed test fixtures never contain verbatim source responses from sources without licence_grant;
CI uses synthetic data, real-data checks run on roxy at release (tests/_local_store.py). Checks every file under tests/fixtures/ that git would
commit: (1) declared in tests/fixtures/PROVENANCE.yaml; (2) 'licensed' entries name a host whose source policy has licence_grant: true;
(3) no 'pending' entry gains files beyond the ones frozen here; (4) no real-source fetch metadata (blob hashes, sha256 digests, store keys).
(python3 -I tests/test_fixture_hygiene.py)"""
import fnmatch, json, re, subprocess, sys, unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures"
sys.path.insert(0, str(ROOT / "scripts"))
import source_policy  # noqa: E402

# Files committed before the rule, awaiting an owner ruling. This list may only shrink.
PENDING_FROZEN = {
    "documents/a2667-manual.json", "match_titles.jsonl", "match_titles_heldout.jsonl",
    "pny_sheet/cs2140.txt", "pny_sheet/cs2243.txt", "pny_sheet/cs2342.txt", "pny_sheet/cs3140.txt", "pny_sheet/elitex.txt",
}
HEX64 = re.compile(r"\b[0-9a-f]{64}\b")
DIGEST = re.compile(r"sha256:[0-9a-f]{12,}")
META_KEY = re.compile(r"""["']?\b(blob|blobs|group_id|page_url|fetched_at|fetch_time|etag|last_modified|snapshot|snapshot_id|response_headers)\b["']?\s*[:=]""", re.I)


def fixture_files():
    r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z", "-co", "--exclude-standard", "--", "tests/fixtures"], capture_output=True)
    if r.returncode != 0:      # scripts/ci-parity.sh copy (no .git): it already holds only what git would commit
        return sorted(str(p.relative_to(FIX)) for p in FIX.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    return sorted(str(Path(p).relative_to("tests/fixtures")) for p in r.stdout.decode().split("\0") if p and (ROOT / p).is_file())


def origin_of(rel, entries):
    for e in entries:
        if fnmatch.fnmatch(rel, e["glob"]) or (e["glob"].endswith("/**") and rel.startswith(e["glob"][:-2])):
            return e
    return None


class Hygiene(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries = yaml.safe_load((FIX / "PROVENANCE.yaml").read_text())["files"]
        cls.files = fixture_files()

    def test_every_file_declared(self):
        undeclared = [f for f in self.files if origin_of(f, self.entries) is None]
        self.assertEqual(undeclared, [], "declare each fixture in tests/fixtures/PROVENANCE.yaml (synthetic / licensed / pending)")
        for e in self.entries:
            self.assertIn(e["origin"], ("synthetic", "licensed", "pending"), e)

    def test_licensed_hosts_grant(self):
        pol = source_policy.load()
        for e in self.entries:
            if e["origin"] == "licensed":
                ent = pol.entry(e["host"])
                self.assertTrue(ent and ent.get("licence_grant") is True, f"{e['glob']}: {e.get('host')} has no licence_grant; use synthetic data")

    def test_pending_frozen(self):
        pend = {f for f in self.files if origin_of(f, self.entries)["origin"] == "pending"}
        self.assertLessEqual(pend, PENDING_FROZEN, "no new 'pending' fixtures: write synthetic data instead")

    def test_no_fetch_metadata(self):
        bad = []
        for f in self.files:
            if f == "PROVENANCE.yaml":
                continue
            t = (FIX / f).read_text(errors="replace")
            for rx in (HEX64, DIGEST, META_KEY):
                m = rx.search(t)
                if m:
                    bad.append(f"{f}: {m.group(0)[:40]!r}")
        self.assertEqual(bad, [], "real-source fetch metadata in committed fixtures")

    def test_detects_metadata(self):
        for s in ('{"blob": "x"}', '{"group_id":"581571"}', "0" * 64, "sha256:019a6f8a311b3c50"):
            self.assertTrue(any(rx.search(s) for rx in (HEX64, DIGEST, META_KEY)), s)
        self.assertFalse(any(rx.search('{"name": "Frame Rate", "value": "144Hz"}') for rx in (HEX64, DIGEST, META_KEY)))


if __name__ == "__main__":
    unittest.main()
