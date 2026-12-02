#!/usr/bin/env python3
"""LG US gram laptops adapter v1 (contract ARCHITECTURE 15.5), category laptops (A2-dev 2026-12-01; www.lg.com crawl agent since
source-policy 2026-12-01.2). Source = www.lg.com/us product pages.

discover : https://www.lg.com/us/sitemap.xml (one request; robots `User-agent: *` Allow /) -> /us/laptops/lg-<slug> product pages. The category
           pages (/us/laptops, /us/laptops/discontinued) are dropped. 1 req/s.
fetch    : the SSR product page, stored gzip. Same page family as lg_us.py / lg_tvs.py: __NEXT_DATA__ props.pageProps.productData.product
           {sku = orderable model e.g. 16Z90R-K.AAB7U1, modelCode, productIdentifier = UPC} and .allInfo[].tableData[] = [{term, description}].
parse    : pure; labelled rows only, raw literal kept. One page = one orderable configuration (sku) of a platform (the part before the dash,
           16Z90R-K / 16Z90R); both identifiers are emitted, configuration under model via `parent`.
"""
import gzip, json, re, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _contract as C
import _lt as L
import _run

ID, VERSION, SOURCE = "lg_laptops", 1, "lg-us-laptops"
CATEGORIES = {"laptops"}
ADAPTER = f"{ID}@{VERSION}"
SITEMAP = "https://www.lg.com/us/sitemap.xml"
DELAY = 1.0


def next_data(html):
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    try:
        return json.loads(m.group(1)) if m else None
    except ValueError:
        return None


class LgLaptops:
    id, version, source_id, categories = ID, VERSION, SOURCE, CATEGORIES

    def __init__(self):
        self.store = C.BlobStore(SOURCE)

    def discover(self, checkpoint, net):
        r = net.get(SITEMAP, DELAY)
        if not hasattr(r, "status_code") or r.status_code != 200:
            return C.Discovery([], False, f"sitemap {getattr(r, 'status_code', r)}", checkpoint or {})
        urls = sorted(set(re.findall(r"<loc>(https://www\.lg\.com/us/laptops/lg-[^<]+)</loc>", r.text)))
        refs = [C.Ref(SOURCE, u.rsplit("/", 1)[1], u, {"slug": u.rsplit("/", 1)[1]}) for u in urls]
        return C.Discovery(refs, True, None, {"laptop_urls": len(refs)})

    def fetch(self, ref, prior, net):
        r = net.get(ref.url, DELAY)
        now = time.strftime("%FT%TZ", time.gmtime())
        if r is None or isinstance(r, str) or r.status_code != 200:
            st = r if (r is None or isinstance(r, str)) else r.status_code
            s = C.Snapshot("sha256:", ref, st or "breaker", now, ref.url, {})
            self.store.append(s, ADAPTER, ".html.gz")
            return s
        sha = self.store.put(gzip.compress(r.content, 6, mtime=0), ".html.gz")
        s = C.Snapshot(sha, ref, 200, now, r.url, {"etag": r.headers.get("ETag"), "last_modified": r.headers.get("Last-Modified")})
        self.store.append(s, ADAPTER, ".html.gz")
        return s

    def parse(self, snap, blobs, profile):
        html = gzip.decompress(blobs.read(snap.snapshot, ".html.gz")).decode("utf-8", "replace")
        return parse_html(snap, html)


LABELMAP = {
    "Operating System": "sw.os", "Processor": "cpu.model", "Processor (Base/Turbo Clock)": "cpu.model", "Graphics": "gpu.model", "RAM": "mem.size",
    "Total Memory": "mem.size", "Storage": "stor.size", "Resolution": "disp.resolution", "Screen Size": "disp.size", "Display Type": "disp.panel_type",
    "Color gamut": "disp.gamut", "Wireless": "wl.wifi", "Bluetooth": "wl.bluetooth", "Webcam Resolution": "in.webcam", "Speakers": "in.speakers",
    "Fingerprint ID": "in.fingerprint", "Backlit Keyboard": "in.kb_backlit", "Back-lit Keyboard": "in.kb_backlit", "Weight": "phys.weight",
    "Dimensions (WxHxD)": "phys.dimensions", "Material": "phys.material", "Limited Warranty": "sw.warranty", "Color": "gen.color",
    "Model Year": "gen.release_year", "USB-C": "port.usbc_list", "Adapter": "pwr.charger_w", "Touchscreen LCD": "disp.touch",
    "Battery": "pwr.battery_wh", "RJ45 Ethernet": "port.ethernet",
}
IGNORED = {"UPC", "Model", "Shipping Dimensions (WxHxD)", "Shipping Weight", "Country of origin", "Reader Mode", "*", "Interface", "Type",
           "Battery Cell Type", "Battery Weight (in grams)", "Lithium Battery Voltage", "Lithium Battery Energy Content (in Watt Hours)"}


def parse_html(snap, html):
    pr, obs, a = C.ParseResult(), snap.fetched_at, ADAPTER
    nd = next_data(html)
    try:
        pd = nd["props"]["pageProps"]["productData"]
        p = pd["product"]
        sku = p["sku"].strip().upper()
    except (TypeError, KeyError, AttributeError):
        pr.absences.append({"key": "*", "reason": "no __NEXT_DATA__ productData/sku (not a product page)", "source": "s1", "status": "not_published"})
        return pr
    if not re.fullmatch(r"[0-9A-Z][0-9A-Z.-]{5,30}", sku) or re.sub(r"[^a-z0-9]", "", sku.lower()) not in re.sub(r"[^a-z0-9]", "", snap.ref.key.lower().replace("lg-", "", 1)):
        pr.absences.append({"key": "*", "reason": f"page sku {sku} does not match the URL slug {snap.ref.key}", "source": "s1", "status": "not_published"})
        return pr
    pr.sources = [L.source(snap, "LG US product page " + sku)]
    plat = sku.split(".")[0]
    model_id = L.ident("mfr_model", plat, "model", "lg")
    pr.identifiers.append(model_id)
    if plat != sku:
        pr.identifiers.append(L.ident("mfr_sku", sku, "configuration", "lg", parent=plat))
    if p.get("modelCode"):
        pr.identifiers.append({"scheme": "x_lg_material_code", "value": p["modelCode"], "value_raw": p["modelCode"], "issuer": "lg", "sources": ["s1"]})
    pi = p.get("productIdentifier") or {}
    if pi.get("type") == "UPC" and re.fullmatch(r"\d{11,14}", pi.get("value") or ""):
        pr.identifiers.append({"scheme": "gtin", "value": pi["value"].zfill(14), "value_raw": pi["value"], "issuer": "GS1", "package_level": "package",
                               "role": "alias", "sources": ["s1"]})
    if p.get("title"):
        pr.aliases.append({"text": re.sub(r"\s+", " ", p["title"].replace("\xa0", " ")).strip(), "kind": "marketing_name", "source": "s1", "observed_at": obs})
    kind, loc = ("sku", sku) if plat != sku else ("model_code", plat)
    rows = {}
    for g in pd.get("allInfo") or []:
        for r in g.get("tableData") or []:
            rows.setdefault(str(r["term"]).strip(), str(r["description"]).replace("\xa0", " ").strip())
    unmapped = {}
    for term, v in rows.items():
        if not v:
            continue
        if term in LABELMAP:
            L.mapped(pr, a, snap, LABELMAP, term, [v], kind, loc)
        elif term not in IGNORED:
            unmapped[term] = v[:80]
    st = p.get("modelStatus")
    pr.fingerprints = {"raw": snap.snapshot, "model_status": st, "terms": len(rows), "unmapped_labels": unmapped}
    return pr


if __name__ == "__main__":
    _run.main(LgLaptops())
