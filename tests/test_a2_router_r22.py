"""A2-router r22: router EOL/EOS adapter, pure parsers. No network.  python3 -m unittest tests.test_a2_router_r22"""
import sys, unittest
from pathlib import Path

CODE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CODE / "crawler" / "adapters"))
import _contract as C  # noqa: E402
import router_eol as R  # noqa: E402

GL = """<tr><td><a href="/x">GL-MT1300</a></td><td>4.3.25</td><td>Native OpenWrt</td><td>22.03.4</td><td class="td-status">Maintenance</td>
<td>June 9, 2026</td><td>June 8, 2028</td></tr>
<tr><td><a>GL-AR750</a></td><td>4.3.25</td><td>x</td><td>22.03.4</td><td class="td-status">Ended</td><td>N/A</td><td>N/A</td></tr>
<tr><td><a>GL-MT3000</a></td><td>4.9</td><td>x</td><td>21</td><td class="td-status">Active</td><td>N/A</td><td>N/A</td></tr>"""
CSV = """item_number,item_status,model,eos_date,comments
RAX120-100NAS,OBS,RAX120 V2,05-01-2026,The product reached EOS on 01-MAY-2026.  We encourage you
MK73-100NAS,OBS,MK73 V1,01-01-2031,The product is scheduled to reach EOS on 01-JAN-2031. We
RAX5-100PAS,ACT,RAX5 V1,,The product you searched has not yet reached the Last Sale Date
BAD-1,OBS,X,03-04-2026,The product reached EOS on 01-MAY-2026.
"""


def snap(url="https://x/doc"):
    return C.Snapshot("sha256:ab", C.Ref("router-eol", "k", url, {}), 200, "2026-12-18T00:00:00Z", url, {})


class T(unittest.TestCase):
    def test_gl_rows(self):
        r = R.gl_rows(GL)
        self.assertEqual(r[0], ("GL-MT1300", "Maintenance", "2026-06-09", "2028-06-08"))
        self.assertEqual(r[1][2:], (None, None))
        self.assertEqual(len(r), 3)

    def test_gl_claims(self):
        pr = R.parse_bundle(snap(), {"maker": "glinet", "brand": "gl_inet", "model": "GL-MT1300", "rows": [list(R.gl_rows(GL)[0])]})
        self.assertEqual({c["key"]: c["value"] for c in pr.claims}["sup.security_updates_until"], "2028-06-08")
        pr = R.parse_bundle(snap(), {"maker": "glinet", "brand": "gl_inet", "model": "GL-AR750", "rows": [list(R.gl_rows(GL)[1])]})
        self.assertEqual([c["key"] for c in pr.claims], ["sup.eol_policy"])      # Ended, no date: policy text only, never a date

    def test_ng_rows(self):
        r = R.ng_rows(CSV)
        self.assertEqual(r["RAX120-100NAS"][1], "2026-05-01")      # MM-DD-YYYY column cross-checked with the comment
        self.assertEqual(r["MK73-100NAS"][1], "2031-01-01")
        self.assertIsNone(r["RAX5-100PAS"][1])
        self.assertIsNone(r["BAD-1"][1])                              # column and comment disagree: dropped

    def test_ng_claims(self):
        h = {"maker": "netgear", "brand": "netgear", "model": "MK73", "rows": {"MK73-100NAS": ["OBS", "2031-01-01"]}}
        pr = R.parse_bundle(snap(), h)
        self.assertEqual({c["key"]: c["value"] for c in pr.claims}["sup.security_updates_until"], "2031-01-01")
        h["rows"]["MK73-100PAS"] = ["OBS", "2030-01-01"]               # SKUs disagree: nothing written
        self.assertEqual(R.parse_bundle(snap(), h).claims, [])
        h["rows"]["MK73-100PAS"] = ["ACT", None]                      # dated + undated SKU: abstain
        self.assertEqual(R.parse_bundle(snap(), h).claims, [])
        h["rows"]["MK73-100PAS"] = ["OBS", None]                      # dated + invalid date (dropped to None): abstain
        self.assertEqual(R.parse_bundle(snap(), h).claims, [])
        h["rows"]["MK73-100PAS"] = ["OBS", "2031-01-01"]              # all agree: written
        self.assertEqual(len(R.parse_bundle(snap(), h).claims), 2)

    def test_ng_linked_from_and_url_free(self):
        h = {"maker": "netgear", "brand": "netgear", "model": "MK73", "rows": {"MK73-100NAS": ["OBS", "2031-01-01"]}}
        pr = R.parse_bundle(snap(), h)
        self.assertEqual(pr.sources[0]["linked_from"], R.NG_PAGE)
        for c in pr.claims:
            self.assertNotIn("http", str(c.get("value")) + c["raw"])
        self.assertNotIn("linked_from", R.parse_bundle(snap(), {"maker": "glinet", "brand": "gl_inet", "model": "GL-AR750", "rows": [list(R.gl_rows(GL)[1])]}).sources[0])

    def test_add_src_keeps_linked_from(self):      # r23 root cause: import.add_src dropped sources[].linked_from -> no source_links row -> withheld
        import importlib.util
        sp = importlib.util.spec_from_file_location("imp_r23", CODE / "scripts" / "import.py")
        m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
        class E: srcs = {}
        rec = {"snapshot": "sha256:ab", "url": "https://x/doc", "fetched_at": "t"}
        pr = {"sources": [{"id": "s1", "url": "https://x/doc", "tier": "manufacturer", "linked_from": R.NG_PAGE}]}
        e = E(); e.srcs = {}; m.add_src(e, pr, rec)
        self.assertEqual(e.srcs["sha256:ab"]["linked_from"], R.NG_PAGE)
        e2 = E(); e2.srcs = {}; m.add_src(e2, {"sources": [{"id": "s1", "url": "https://x/doc"}]}, rec)
        self.assertNotIn("linked_from", e2.srcs["sha256:ab"])


if __name__ == "__main__":
    unittest.main()
