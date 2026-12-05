#!/usr/bin/env python3
"""eufy (Anker) robot-vacuum adapter v1 (contract ARCHITECTURE 15.5), category robot-vacuums. A2-browser r17 2026-12-04. Source = us.eufy.com.

Host     : us.eufy.com (source-policy: kind maker, crawl agent since 2026-12-01.2; browsers are redirected to www.eufy.com, listed 2026-12-04.3).
           robots.txt `Disallow: /*.json` is binding: no products.json, no .json endpoint, and the page's own graphql.json XHRs are never called by us.
           The per-page comparison table exists only after client-side rendering, so pages are rendered in the headless browser (crawler/browser.py:
           policy + robots per page and on the redirect target, honest UA, >= 1 s, third parties blocked; run under .venv-browser/bin/python).
discover : /collections/robot-vacuums (plain crawl.Net GET): /products/<handle> links, bundles (handle starts 'bundle-') dropped.
fetch    : one snapshot per product = gzip JSON {page_url, html (RENDERED page)}.
parse    : pure. Identity = the page's own title (before ' | ', brand and 'Robot Vacuum' words removed -> 'Omni S2 Pro'); the SKU printed in the handle
           (T210T111) is an alias. Comparison table (div.specs-sku-node-wrap headers + div.specs-product-node-wrap rows): a column is bound ONLY when
           its header names exactly one model AND that model is this page's own model. Other columns (the compared sibling) are never read. A row
           whose cell count differs from the column count (merged cell) is skipped. Disagreement rule: when the page's own prose (everything outside
           the table and site navigation) states suction figures and none equals the table cell, the key is dropped.
Keys     : clean.suction_pa, phys.robot_dimensions (+height), phys.dock_dimensions (the 'Robot/Station' row's labelled halves), nav.obstacle_sensors,
           mop.type. Everything else in the table is recorded in fingerprints.unmapped.
"""
import gzip, json, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import _contract as C
import _robovac as RV
import _run

ID, VERSION, SOURCE = "eufy_robovac", 1, "eufy-us-robovac"
CATEGORIES = {"robot-vacuums"}
ADAPTER = f"{ID}@{VERSION}"
HOST = "us.eufy.com"
LISTING = f"https://{HOST}/collections/robot-vacuums"


def model_of(title):
    """'eufy Robot Vacuum Omni E35 | eufy US' -> 'Omni E35'; 'Anker eufy Omni S2 Pro | Robot Vacuum and Mop ...' -> 'Omni S2 Pro'; non-robot -> None."""
    head = re.sub(r"\s+[-–]\s+(?:eufy\s+)?US$", "", RV.text(title).split("|")[0].strip())
    if not re.search(r"(?i)robot vacuum|\bomni\b", head) or re.search(r"(?i)mower|camera|cam\b|doorbell|pump", head):
        return None
    n = re.sub(r"(?i)\b(anker|eufy|robot vacuum)\b", " ", head)
    n = re.sub(r"\s+", " ", n).strip()
    return n or None


def page_title(html):
    m = re.search(r"<title>(.*?)</title>", html or "", re.S)
    return m[1] if m else ""


def sku_of(url):
    h = url.split("/products/")[-1].split("?")[0]
    m = re.match(r"([a-z]\d[0-9a-z]{6,8})(?:-|$)", h)
    return m[1].upper() if m else None


def table(html):
    """-> (columns [header text], rows {label: [cell, ...]}, outside_text). Header = first <div title> of each specs-sku-node-wrap (the selected
    product; the dropdown repeats the alternatives)."""
    h = html or ""
    s = h.find("specs-wrapper")
    if s < 0:
        return [], {}, RV.text(h)
    e = h.find("FAQ", s)
    seg = h[s:e if e > s else len(h)]
    heads = [RV.text(x) for x in re.findall(r'specs-sku-node-wrap.*?<div[^>]*title="([^"]*)"', seg, re.S)]
    rows = {}
    for lab, body in re.findall(r'specs-product-node-title[^>]*>(.*?)</h3>(.*?)(?=specs-product-node-wrap|$)', seg, re.S):
        cells = [RV.text(c) for c in re.findall(r'specs-normal-node-text[^>]*>(.*?)</p>', body, re.S)]
        rows.setdefault(RV.text(lab), cells)
    return heads, rows, RV.text(h[:s] + h[e:] if e > s else h[:s])


def own_prose_pa(outside):
    """Suction figures in the page's own prose, excluding the site navigation promo ('C Series 35,000 Pa, early bird')."""
    t = re.sub(r"(?i)C Series \d[\d,]* ?Pa, early bird.*?Learn More", " ", outside)
    t = re.sub(r"(?i)Omni C\d+\W+Dual Rotating Pads.*?\d[\d,]*Pa", " ", t)
    return {int(x.replace(",", "")) for x in re.findall(r"(\d[\d,]*)\s?Pa\b", t)}


def split_halves(v):
    robot = dock = None
    for m in re.finditer(r"(?i)(robot|station|dock)\s*[:：]\s*(.*?)(?=(?:robot|station|dock)\s*[:：]|$)", v or ""):
        if m[1].lower() == "robot":
            robot = robot or m[2].strip()
        else:
            dock = dock or m[2].strip()
    return robot, dock


class EufyRobovac:
    id, version, source_id, categories = ID, VERSION, SOURCE, CATEGORIES

    def __init__(self):
        self.store = C.BlobStore(SOURCE)
        self._b = None

    def discover(self, checkpoint, net):
        r = net.get(LISTING, 1.0)
        if not hasattr(r, "status_code") or r.status_code != 200:
            return C.Discovery([], False, f"listing: {getattr(r, 'status_code', r)}", {})
        hs = []
        for h in re.findall(r'href="/products/([^"?#]+)', r.text):
            if h not in hs and not h.startswith("bundle-"):
                hs.append(h)
        refs = [C.Ref(SOURCE, re.sub(r"[^a-z0-9]+", "-", h.lower()).strip("-"), f"https://{HOST}/products/{h}", {"handle": h}) for h in hs]
        return C.Discovery(refs, bool(refs), None if refs else "no products on the robot-vacuum collection page", {"handles": len(refs)})

    def fetch(self, ref, prior, net):
        if self._b is None:
            sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
            from crawler.browser import Browser     # playwright: .venv-browser only
            self._b = Browser(net)
        now = time.strftime("%FT%TZ", time.gmtime())
        status, final, html = self._b.render(ref.url, wait_ms=7000)
        if status != 200 or not html:
            s = C.Snapshot("sha256:", ref, status if isinstance(status, int) and status else "refused", now, ref.url, {})
            self.store.append(s, ADAPTER, ".json.gz")
            return s
        blob = gzip.compress(json.dumps({"page_url": final, "html": html}, sort_keys=True).encode(), 6, mtime=0)
        s = C.Snapshot(self.store.put(blob, ".json.gz"), ref, 200, now, final, {})
        self.store.append(s, ADAPTER, ".json.gz")
        return s

    def parse(self, snap, blobs, profile):
        return parse_bundle(snap, RV.read_bundle(blobs, snap))


def _norm(s):
    return re.sub(r"[^a-z0-9]", "", (model_of("eufy Robot Vacuum " + s) or s).lower().replace("robotvacuum", ""))


def parse_bundle(snap, b):
    pr = C.ParseResult()
    pr.sources = [{"id": "s1", "url": snap.ref.url, "snapshot": snap.snapshot, "tier": "manufacturer", "title": "eufy US product page " + snap.ref.key}]
    html = b.get("html") or ""
    name = model_of(page_title(html))
    if not name:
        pr.absences.append({"key": "*", "reason": "page title names no robot vacuum", "source": "s1"})
        return pr
    pr.identifiers.append(RV.ident("mfr_model", RV.plus(name), "model", "anker", raw=re.sub(r"\s+[-–]\s+(?:eufy\s+)?US$", "", RV.text(page_title(html)).split("|")[0].strip())))
    sku = sku_of(b.get("page_url") or snap.ref.url) or sku_of(snap.ref.url)
    if sku:
        pr.identifiers.append(RV.ident("mfr_sku", sku, "configuration", "anker", role="alias", parent=RV.plus(name)))
    pr.aliases.append({"text": "eufy " + name, "kind": "marketing_name"})
    heads, rows, outside = table(html)
    own = [i for i, h in enumerate(heads) if _norm(h) == _norm(name) and len({_norm(x) for x in heads if _norm(x) == _norm(name)}) == 1]
    dropped = []
    col = own[0] if len(own) == 1 and len(set(heads)) == len(heads) else None
    if col is None:
        pr.absences.append({"key": "*", "reason": "no comparison-table column whose header names exactly this page's model", "source": "s1"})
    cells = {lab: c[col] for lab, c in rows.items() if col is not None and len(c) == len(heads)}

    def add(k, v, raw, label, cond=None):
        RV.add(pr, ADAPTER, snap, name, k, v, raw, label, cond)
    prose = own_prose_pa(outside)
    for lab, v in cells.items():
        l = lab.lower()
        if l == "suction power":
            pa = RV.pa(v)
            if pa and prose and pa not in prose:
                dropped.append({"key": "clean.suction_pa", "table": pa, "page_prose": sorted(prose)})
                continue
            add("clean.suction_pa", pa, v, lab, {"claim_basis": "mfr_unstated"})
        elif l == "robot/station":
            robot, dock = split_halves(v)
            d = RV.robot_dims(RV.dims_mm(robot)) if robot else None
            if d:
                add("phys.robot_dimensions", d, robot, lab); add("phys.robot_height_mm", RV.robot_height(d), robot, lab)
            if dock and (dd := RV.dims_mm(dock)):
                add("phys.dock_dimensions", dd, dock, lab)
        elif l == "obstacle avoidance":
            add("nav.obstacle_sensors", RV.obstacle_sensors(v), v, lab)
        elif l == "mop type":
            add("mop.type", RV.mop_type(v), v, lab)
    read = ("suction power", "robot/station", "obstacle avoidance", "mop type")
    pr.fingerprints = {"raw": snap.snapshot, "columns": heads, "bound_column": col, "labels": list(rows), "dropped_disagreement": dropped,
                       "unmapped": {k: v[:100] for k, v in cells.items() if k.lower() not in read}}
    return pr


if __name__ == "__main__":
    _run.main(EufyRobovac())
