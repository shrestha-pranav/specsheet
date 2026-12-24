"""r30 guard: a source with stored snapshots but no discovery.json ref for them used to import 0 observations silently
(r25 eero, r29 PNY sell sheets). registry._iter_observations now counts them (stats["undiscovered_refs"]) and
scripts/import.py exits non-zero when a source yields 0 observations with undiscovered_refs > 0. Pure fixtures, no network.

  python3 -I tests/test_import_discovery_guard.py
"""
import gzip, json, sys, tempfile, unittest
from pathlib import Path

CODE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CODE / "crawler" / "adapters"))
sys.path.insert(0, str(CODE / "crawler"))
import _contract as C  # noqa: E402
import csa_matter_products as M  # noqa: E402
import registry as R  # noqa: E402

PAGE = "<html><body><h1>Matter Switch</h1><div>Certificate ID</div><div>CSA-X</div></body></html>"


class T(unittest.TestCase):
    def _store(self, td, discovery):
        st = C.BlobStore(M.SOURCE)
        b = {"fields": M.page_fields(PAGE), "brand": "acme", "categories": ["matter"], "matches": ["AC100"]}
        sh = st.put(gzip.compress(json.dumps(b).encode()), ".json.gz")
        r = C.Ref(M.SOURCE, "a", "https://csa-iot.org/csa_product/a/", {})
        st.append(C.Snapshot(sh, r, 200, "2026-12-05T00:00:00Z", r.url, {}), M.ADAPTER, ".json.gz")
        if discovery is not None:
            (st.dir / "discovery.json").write_text(json.dumps({"refs": discovery}))
        return st

    def _run(self, discovery):
        with tempfile.TemporaryDirectory() as td:
            old, C.ROOT = C.ROOT, Path(td)
            try:
                self._store(td, discovery)
                stats = {}
                n = sum(1 for _ in R._iter_observations(M.SOURCE, stats=stats))
                return n, stats
            finally:
                C.ROOT = old

    def test_missing_discovery_counted(self):
        n, stats = self._run(None)
        self.assertEqual(n, 0)
        self.assertEqual(stats.get("undiscovered_refs"), 1)

    def test_unlisted_ref_counted(self):
        n, stats = self._run([{"key": "other", "url": "https://csa-iot.org/csa_product/other/"}])
        self.assertEqual(n, 0)
        self.assertEqual(stats.get("undiscovered_refs"), 1)

    def test_listed_ref_not_counted(self):
        n, stats = self._run([{"key": "a", "url": "https://csa-iot.org/csa_product/a/"}])
        self.assertEqual(n, 1)
        self.assertNotIn("undiscovered_refs", stats)

    def test_import_guard_present(self):   # the exit lives in main()'s source loop; keep it from being dropped silently
        src = (CODE / "scripts" / "import.py").read_text()
        self.assertIn('if n == 0 and cstats.get("undiscovered_refs"):', src)


if __name__ == "__main__":
    unittest.main()
