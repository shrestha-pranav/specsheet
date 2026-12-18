#!/usr/bin/env python3
"""CSA certified-products adapter v1 (contract ARCHITECTURE 15.5) for smart-home. Certification source for smart.matter. A2-matter r20.

Source   : https://csa-iot.org (data/source-policy.yaml: kind certification, crawl agent, free facts + source link only, no licence grant;
           robots.txt: /wp-admin/ and some spec PDFs disallowed only; no Crawl-delay; terms bar republishing, so we keep facts, never
           descriptions or images). Listing = the site's own WordPress REST (/wp-json/wp/v2/product, product_company / product_category
           terms); detail = the server-rendered /csa_product/<slug>/ certificate page. Every GET goes through crawl.Net, DELAY 1.1 s.
discover : term maps + the Matter-category listing (per_page 100). A product becomes a ref ONLY when its company maps to a brand that already
           has smart-home records (brand ids from raw/zigbee2mqtt-devices/discovery.json; COMPANY_ALIAS covers maker names that differ,
           Signify -> philips). The other ~21k products are counted in the checkpoint, never fetched.
fetch    : per ref one detail page; the page text fields are cut out and stored with the bundle together with the (brand, model) pairs of
           the existing records whose normalised model equals a maker-stated Family SKU / Family Variant SKU token of that page.
parse    : pure. A bundle with no exact SKU match gives an absence only (no record is minted: CSA titles are generic, e.g. 'Wi-Fi Switch').
           Matter = true only from a certificate id + certified date on the page (the listing). Absence of a listing stays unknown.
           Claims: smart.matter, matter.cert_id, matter.cert_date, matter.spec_version, matter.transport. mfr_model identifier
           (issuer = brand, value = the record's own model string) so the importer merges with the Zigbee2MQTT row.
Usage    : python3 -I crawler/adapters/csa_matter_products.py discover|fetch|parse|run
"""
import gzip, html as H, json, re, sys, time, unicodedata
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import _contract as C
import _run

ID, VERSION, SOURCE = "csa_matter_products", 1, "csa-matter-products"
CATEGORIES = {"smart-home"}
ADAPTER = f"{ID}@{VERSION}"
BASE = "https://csa-iot.org"
REST = BASE + "/wp-json/wp/v2/"
DELAY = 1.1
# CSA company name (brand-id prefix) -> smart-home brand id, where the certificate holder is not the consumer brand
COMPANY_ALIAS = {"signify": "philips", "inter_ikea_systems": "ikea", "lumi_united": "aqara", "ledvance": "ledvance"}
FIELDS = ("Family SKU", "Family Variant SKU", "Firmware Version", "Hardware Version", "Certificate ID", "Certified Date", "Family ID",
          "Product ID", "Vendor ID", "Specification Version", "Transport Interface", "Primary Device Type ID", "Product Type")
SKU_SPLIT = re.compile(r"\s*[,;/|]\s*|\s{2,}")


def clean(s):
    return re.sub(r"\s+", " ", str(s or "")).strip()


def brand_id(raw):
    b = unicodedata.normalize("NFKD", re.sub(r"[™®©]", "", clean(raw))).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", b).strip("_")


def norm(m):
    return re.sub(r"[\s\-_]+", "", str(m or "")).upper()


def known_models():
    """{brand: {norm(model): model}} of the existing smart-home records (Zigbee2MQTT definitions)."""
    p = C.ROOT / "raw" / "zigbee2mqtt-devices" / "discovery.json"
    out, clash = {}, set()
    if p.exists():
        for r in json.loads(p.read_text())["refs"]:
            h = r.get("hints") or {}
            if h.get("brand") and h.get("model"):
                k = norm(h["model"])
                prev = out.setdefault(h["brand"], {}).get(k)
                if prev is not None and prev != h["model"]:
                    clash.add((h["brand"], k))      # review r20 P2: two distinct models normalise alike (HS1CG-M / HS1CG_M) -> ambiguous, never matched
                out[h["brand"]][k] = h["model"]
    for b, k in clash:
        del out[b][k]
    return out


def company_brand(name, brands):
    b = brand_id(name)
    for k, v in COMPANY_ALIAS.items():
        if b == k or b.startswith(k + "_"):
            return v if v in brands else None
    best = None
    for k in brands:
        if b == k or b.startswith(k + "_"):
            if best is None or len(k) > len(best):
                best = k
    return best


def terms(net, tax):
    out, p = {}, 1
    while True:
        r = net.get(f"{REST}{tax}?per_page=100&page={p}&_fields=id,name,slug", DELAY)
        if not hasattr(r, "status_code") or r.status_code != 200:
            raise RuntimeError(f"{tax}: {getattr(r, 'status_code', r)}")
        for t in r.json():
            out[t["id"]] = t["name"]
        print(f"[csa] {tax} page {p}", file=sys.stderr, flush=True)
        if p >= int(r.headers.get("X-WP-TotalPages", 1)):
            return out
        p += 1


def page_fields(htm):
    """Label/value pairs of the 'Product Details' block, from the page text."""
    t = re.sub(r"(?s)<(script|style).*?</\1>", "", htm)
    t = H.unescape(re.sub(r"<[^>]+>", "\n", t))
    lines = [clean(x) for x in t.split("\n") if clean(x)]
    out = {}
    for i, ln in enumerate(lines):
        if ln in FIELDS and ln not in out and i + 1 < len(lines):
            v = lines[i + 1]
            out[ln] = "" if v in FIELDS else v
    return out


def sku_tokens(fields):
    toks = []
    for k in ("Family SKU", "Family Variant SKU"):
        for t in SKU_SPLIT.split(fields.get(k) or ""):
            t = clean(t)
            if t and t not in toks:
                toks.append(t)
    return toks


class CsaMatter:
    id, version, source_id, categories = ID, VERSION, SOURCE, CATEGORIES

    def __init__(self):
        self.store = C.BlobStore(SOURCE)

    def discover(self, checkpoint, net):
        brands = known_models()
        try:
            cats = terms(net, "product_category")
            comps = terms(net, "product_company")
            mid = next((i for i, n in cats.items() if n.strip().lower() == "matter"), None)
            if mid is None:
                return C.Discovery([], False, "no Matter category term", {})
            refs, seen, stats, p = [], set(), {"matter_products": 0, "candidate_brands": {}, "other_brand": 0}, 1
            while True:
                r = net.get(f"{REST}product?product_category={mid}&per_page=100&page={p}&_fields=id,slug,link,title,product_company", DELAY)
                if not hasattr(r, "status_code") or r.status_code != 200:
                    raise RuntimeError(f"product listing page {p}: {getattr(r, 'status_code', r)}")
                print(f"[csa] listing page {p}", file=sys.stderr, flush=True)
                for pr in r.json():
                    stats["matter_products"] += 1
                    cn = next((comps[c] for c in pr.get("product_company") or [] if c in comps), "")
                    br = company_brand(cn, brands)
                    if not br:
                        stats["other_brand"] += 1
                        continue
                    if pr["id"] in seen:
                        continue
                    seen.add(pr["id"])
                    stats["candidate_brands"][br] = stats["candidate_brands"].get(br, 0) + 1
                    refs.append(C.Ref(SOURCE, str(pr["id"]), pr["link"], {"brand": br, "company": cn, "slug": pr["slug"]}))
                if p >= int(r.headers.get("X-WP-TotalPages", 1)):
                    break
                p += 1
        except RuntimeError as e:
            return C.Discovery([], False, str(e), {})
        return C.Discovery(refs, True, None, stats)

    def fetch(self, ref, prior, net):
        now = time.strftime("%FT%TZ", time.gmtime())
        r = net.get(ref.url, DELAY)
        if not hasattr(r, "status_code") or r.status_code != 200:
            s = C.Snapshot("sha256:", ref, getattr(r, "status_code", r) or "breaker", now, ref.url, {})
            self.store.append(s, ADAPTER, ".json.gz")
            return s
        f = page_fields(r.text)
        known = known_models().get(ref.hints.get("brand"), {})
        matches = sorted({known[norm(t)] for t in sku_tokens(f) if norm(t) in known})
        body = {"fields": f, "brand": ref.hints.get("brand"), "company": ref.hints.get("company"), "matches": matches}
        blob = gzip.compress(json.dumps(body, sort_keys=True).encode(), 6, mtime=0)
        s = C.Snapshot(self.store.put(blob, ".json.gz"), ref, 200, now, r.url, {"etag": None, "last_modified": None})
        self.store.append(s, ADAPTER, ".json.gz")
        return s

    def parse(self, snap, blobs, profile):
        return parse_bundle(snap, json.loads(gzip.decompress(blobs.read(snap.snapshot, ".json.gz"))))


def spec_version(v):
    m = re.match(r"\s*(\d+)\.(\d+)", v or "")
    return f"{m.group(1)}.{m.group(2)}" if m else None


TRANSPORT = {"wi-fi": "wifi", "wifi": "wifi", "thread": "thread", "bluetooth": "bluetooth", "ethernet": "ethernet"}


def parse_bundle(snap, b):
    pr = C.ParseResult()
    f = b.get("fields") or {}
    pr.sources = [{"id": "s1", "url": snap.ref.url, "snapshot": snap.snapshot, "tier": "certifier", "source_id": SOURCE,
                   "title": "CSA certified product " + clean(f.get("Certificate ID"))}]
    brand = b.get("brand")
    toks = {norm(t) for t in sku_tokens(f)}
    ok = [m for m in b.get("matches") or [] if norm(m) in toks]       # exact SKU match re-checked on the stored page
    cert, date = clean(f.get("Certificate ID")), clean(f.get("Certified Date"))
    if not brand or not ok:
        pr.absences.append({"key": "*", "reason": "no existing record's model equals a maker-stated Family SKU on this certificate", "source": "s1"})
        pr.fingerprints = {"raw": snap.snapshot, "matched": False}
        return pr
    if len(set(ok)) > 1:     # review r20 P2: do_model takes one primary model; several matched models would alias onto the first -> skip, never guess
        pr.absences.append({"key": "*", "reason": "certificate matches several existing models; one-model importer cannot own them", "source": "s1"})
        pr.fingerprints = {"raw": snap.snapshot, "matched": False, "ambiguous": sorted(set(ok))}
        return pr
    iso = None
    m = re.match(r"(\d\d)/(\d\d)/(\d{4})$", date)
    if m:
        iso = f"{m.group(3)}-{m.group(1)}-{m.group(2)}"
    tr = [TRANSPORT[x] for x in (clean(t).lower() for t in re.split(r",", f.get("Transport Interface") or "")) if x in TRANSPORT]
    sv = spec_version(f.get("Specification Version"))
    for model in ok:
        pr.identifiers.append({"scheme": "mfr_model", "value": model, "value_raw": model, "issuer": brand, "market": None,
                               "package_level": "model", "role": "key", "sources": ["s1"]})
        loc = {"model_code": model, "csa_post": snap.ref.key}
        if cert and iso:
            q = f"CSA certificate {cert} certified {iso}; Family SKU {clean(f.get('Family SKU'))}; Matter {f.get('Specification Version') or '?'}"
            pr.claims.append(C.claim(model, "smart.matter", True, None, f"CSA certified products list: certificate {cert}", "s1", ADAPTER, "adapter",
                                     snap.fetched_at, locator=loc, quote=q))
            pr.claims.append(C.claim(model, "matter.cert_id", cert, None, cert, "s1", ADAPTER, "adapter", snap.fetched_at, locator=loc, quote=q))
            pr.claims.append(C.claim(model, "matter.cert_date", iso, None, date, "s1", ADAPTER, "adapter", snap.fetched_at, locator=loc, quote=q))
            if sv:
                pr.claims.append(C.claim(model, "matter.spec_version", sv, None, f.get("Specification Version"), "s1", ADAPTER, "adapter",
                                         snap.fetched_at, locator=loc, quote=q))
            if tr:
                pr.claims.append(C.claim(model, "matter.transport", tr, None, f.get("Transport Interface"), "s1", ADAPTER, "adapter",
                                         snap.fetched_at, locator=loc, quote=q))
        else:
            pr.absences.append({"key": "smart.matter", "reason": "page lists no certificate id / date", "source": "s1"})
    pr.fingerprints = {"raw": snap.snapshot, "matched": True, "models": ok, "cert": cert}
    return pr


if __name__ == "__main__":
    _run.main(CsaMatter())
