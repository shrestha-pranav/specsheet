#!/usr/bin/env python3
"""CSA certified-products adapter v1 (contract ARCHITECTURE 15.5) for smart-home. Certification source for smart.matter. A2-matter r20.

Source   : https://csa-iot.org (data/source-policy.yaml: kind certification, crawl agent, free facts + source link only, no licence grant;
           robots.txt: /wp-admin/ and some spec PDFs disallowed only; no Crawl-delay; terms bar republishing, so we keep facts, never
           descriptions or images). Listing = the site's own WordPress REST (/wp-json/wp/v2/product, product_company / product_category
           terms); detail = the server-rendered /csa_product/<slug>/ certificate page. Every GET goes through crawl.Net, DELAY 1.1 s.
discover : r21: the sitemap.xml (one request; the REST listing ignores page/filters, see discover()). A csa_product slug becomes a ref ONLY
           when it starts with a brand that already has smart-home records (brand ids from raw/zigbee2mqtt-devices/discovery.json;
           COMPANY_ALIAS covers maker names that differ, Signify -> philips). Others are counted in the checkpoint, never fetched.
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


def sitemap_refs(xml, brands):
    """(refs, stats) from a sitemap.xml text: csa_product URLs whose slug starts with a known brand id (or alias). Pure."""
    refs, seen, stats = [], set(), {"sitemap_products": 0, "candidate_brands": {}, "other_brand": 0}
    for url in re.findall(r"<loc>\s*(https://csa-iot\.org/csa_product/[^<\s]+)\s*</loc>", xml):
        slug = url.rstrip("/").rsplit("/", 1)[1]
        if slug in seen:
            continue
        seen.add(slug)
        stats["sitemap_products"] += 1
        br = company_brand(slug.replace("-", "_"), brands)
        if not br:
            stats["other_brand"] += 1
            continue
        stats["candidate_brands"][br] = stats["candidate_brands"].get(br, 0) + 1
        refs.append(C.Ref(SOURCE, slug, url, {"brand": br, "slug": slug}))
    return refs, stats


class CsaMatter:
    id, version, source_id, categories = ID, VERSION, SOURCE, CATEGORIES

    def __init__(self):
        self.store = C.BlobStore(SOURCE)

    def discover(self, checkpoint, net):
        """r21: the REST listing cannot be walked (every ?query URL 301-redirects to the bare path, so per_page/page/product_category/
        product_company are all stripped and page N returns page 1 again; r20's walk looped on that). Discovery = the site's own sitemap
        (robots.txt Sitemap: line): one request, csa_product slugs (the recent ~3k of the 21.5k products). A slug becomes a ref when it begins with
        a known brand id / COMPANY_ALIAS key; the page's own category class (product_category-matter) is checked at fetch time."""
        brands = known_models()
        r = net.get(BASE + "/sitemap.xml", DELAY)
        if not hasattr(r, "status_code") or r.status_code != 200:
            return C.Discovery([], False, f"sitemap: {getattr(r, 'status_code', r)}", {})
        refs, stats = sitemap_refs(r.text, brands)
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
        cats = sorted(set(re.findall(r"product_category-([a-z0-9-]+)", r.text)))
        body = {"fields": f, "categories": cats, "brand": ref.hints.get("brand"), "company": ref.hints.get("company"), "matches": matches}
        blob = gzip.compress(json.dumps(body, sort_keys=True).encode(), 6, mtime=0)
        s = C.Snapshot(self.store.put(blob, ".json.gz"), ref, 200, now, r.url, {"etag": None, "last_modified": None})
        self.store.append(s, ADAPTER, ".json.gz")
        return s

    def parse(self, snap, blobs, profile):
        b = json.loads(gzip.decompress(blobs.read(snap.snapshot, ".json.gz")))
        return parse_bundle(snap, b, self._siblings(blobs, b))

    def _siblings(self, blobs, b):
        """Every stored Matter bundle (status 200, latest per ref) with the same single matched model: r21 ruling, a model with several
        certificates must not get conflicting cert_id / cert_date claims."""
        ms = b.get("matches") or []
        out, p = [], self.store.dir / "snapshots.jsonl"
        if len(ms) != 1 or not p.exists():
            return out
        last = {}
        for ln in p.read_text().splitlines():
            r = json.loads(ln)
            if r.get("status") == 200:
                last[r["ref"]] = r["snapshot"]
        for sh in last.values():
            o = json.loads(gzip.decompress(blobs.read(sh, ".json.gz")))
            if o.get("matches") == ms and o.get("brand") == b.get("brand") and "matter" in (o.get("categories") or []):
                out.append(o)
        return out


def spec_version(v):
    m = re.match(r"\s*(\d+)\.(\d+)", v or "")
    return f"{m.group(1)}.{m.group(2)}" if m else None


TRANSPORT = {"wi-fi": "wifi", "wifi": "wifi", "thread": "thread", "bluetooth": "bluetooth", "ethernet": "ethernet"}


def parse_bundle(snap, b, siblings=None):
    pr = C.ParseResult()
    f = b.get("fields") or {}
    pr.sources = [{"id": "s1", "url": snap.ref.url, "snapshot": snap.snapshot, "tier": "certifier", "source_id": SOURCE,
                   "title": "CSA certified product " + clean(f.get("Certificate ID"))}]
    brand = b.get("brand")
    toks = {norm(t) for t in sku_tokens(f)}
    ok = [m for m in b.get("matches") or [] if norm(m) in toks]       # exact SKU match re-checked on the stored page
    cert, date = clean(f.get("Certificate ID")), clean(f.get("Certified Date"))
    if "matter" not in (b.get("categories") or []):
        pr.absences.append({"key": "*", "reason": "certificate page is not in the CSA Matter category", "source": "s1"})
        pr.fingerprints = {"raw": snap.snapshot, "matched": False, "categories": b.get("categories")}
        return pr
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
    sibs = siblings or [b]
    multi = len({clean((o.get("fields") or {}).get("Certificate ID")) for o in sibs} - {""}) > 1
    if multi:     # r21 ruling: smart.matter always; spec_version / transport only when identical across the certificates; no cert id / date
        sv_all = {spec_version((o.get("fields") or {}).get("Specification Version")) for o in sibs}
        tr_all = {tuple(TRANSPORT[x] for x in (clean(t).lower() for t in re.split(",", (o.get("fields") or {}).get("Transport Interface") or "")) if x in TRANSPORT) for o in sibs}
        sv = next(iter(sv_all)) if len(sv_all) == 1 else None
        tr = list(next(iter(tr_all))) if len(tr_all) == 1 else []
    for model in ok:
        pr.identifiers.append({"scheme": "mfr_model", "value": model, "value_raw": model, "issuer": brand, "market": None,
                               "package_level": "model", "role": "key", "sources": ["s1"]})
        loc = {"model_code": model, "csa_post": snap.ref.key}
        if cert and iso:
            q = f"CSA certificate {cert} certified {iso}; Family SKU {clean(f.get('Family SKU'))}; Matter {f.get('Specification Version') or '?'}"
            pr.claims.append(C.claim(model, "smart.matter", True, None, f"CSA certified products list: certificate {cert}", "s1", ADAPTER, "adapter",
                                     snap.fetched_at, locator=loc, quote=q))
            if not multi:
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
