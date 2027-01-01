#!/usr/bin/env python3
"""Leviton EV charger adapter v1 (contract ARCHITECTURE 15.5), category ev-chargers: maker overlay on the ENERGY STAR EVSE records. r55.
Source = leviton.com product pages (data/source-policy.yaml `leviton.com`, maker agent; robots.txt obeyed by crawl.Net; terms: personal,
non-commercial licence only = ToS-only maker, owner override 2026-12-01). Fetch plumbing and page reader are leviton_strips' (imported
unchanged: its approved policy pins its fingerprint).
discover : Leviton concrete model numbers of the stored ENERGY STAR discovery (raw/energystar-evse/discovery.json; run that first)
           intersected with /sitemap-products.xml (1 GET, about 1 minute, so a long timeout). Exact model = URL slug; no prefix/variant match.
fetch    : the product page HTML, stored as-is.
parse    : pure. Only for a page whose breadcrumb is 'EV Chargers' and whose printed SKU equals the ref key; otherwise nothing.
           Sources on the page: the 'Technical Information' list, and this product's own description (JSON-LD IndividualProduct; the
           related-product cards repeat OTHER chargers' descriptions and are never read).
Values   : connector 'SAE J1772' / 'NACS' (any other wording = nothing); cable length '18 ft. (5.5 m)' ('x2' = per output); enclosure as printed;
           safety mark from the 'Listing Mark' row only (a UL standards list is not a mark); supply voltage as printed ('208/240 VAC', its own
           key: ENERGY STAR's evse.input_voltage_v is the single rated figure); hardwired from 'HARDWIRED ONLY'; plug from a 'Nema' row /
           'NEMA 14-50P Plug'. A page stating both hardwired and a plug gives neither. Positive evidence only: silence = unknown.
"""
import html, json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _contract as C
import _run
import leviton_strips as LS      # BASE, SITEMAP, DELAY, page_facts, num

ID, VERSION, SOURCE = "leviton_evse", 1, "leviton-evse"
CATEGORIES = {"ev-chargers"}
ADAPTER = f"{ID}@{VERSION}"
ES_SOURCE = "energystar-evse"
SITEMAP_TIMEOUT = 240


def es_models(path):
    """ENERGY STAR discovery.json -> the concrete (non-pattern, still listed) Leviton model numbers."""
    refs = json.loads(path.read_text())["refs"]
    return sorted({h["model"].upper() for h in (r.get("hints") or {} for r in refs)
                   if h.get("brand") == "leviton" and not h.get("pattern") and h.get("listing") != "delisted"})


CONNECTORS = {"sae j1772": "j1772", "nacs": "nacs"}
MARKS = {"cetlus": ["cetl", "etl"], "culus": ["cul", "ul"]}
CABLE = re.compile(r"(\d{1,3}(?:\.\d+)?) ?ft\.?(?: \([\d.]+ ?m\))?(?: x ?2)?", re.I)
ENCLOSURE = re.compile(r"(?:NEMA|UL)(?: Type)? ?\d[A-Z0-9]?", re.I)


def own_description(page):
    """This product's JSON-LD IndividualProduct description ('' when absent or when two disagree)."""
    found = set()
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S):
        try:
            d = json.loads(block)
        except ValueError:
            continue
        if isinstance(d, dict) and d.get("@type") == "IndividualProduct" and d.get("description"):
            found.add(re.sub(r"\s+", " ", html.unescape(str(d["description"]))).strip())
    return found.pop() if len(found) == 1 else ""


def connectors(raw):
    parts = [CONNECTORS.get(x.replace("\u2122", "").strip().lower()) for x in (raw or "").split(",")]
    return sorted(set(parts)) if parts and all(parts) else None


def gtin14(raw):
    g = (raw or "").strip()
    if not re.fullmatch(r"\d{12}", g) or sum(int(c) * (3 if i % 2 == 0 else 1) for i, c in enumerate(g)) % 10:
        return None
    return g.zfill(14)


def parse_text(snap, page, observed=None):
    pr = C.ParseResult()
    observed = observed or snap.fetched_at
    f = LS.page_facts(page)
    model = (f["sku"] or "").strip().upper()
    crumbs = [t for t, _ in f["crumbs"]]
    if "EV Chargers" not in crumbs or model != snap.ref.key.upper():
        pr.fingerprints = {"raw": snap.snapshot, "skipped": "not an EV charger page for this model", "sku": model, "crumbs": crumbs}
        return pr
    pr.sources = [{"id": "s1", "url": snap.ref.url, "label": "Leviton product page", "source_id": SOURCE, "tier": "manufacturer",
                   "retrieved_at": observed, "snapshot": snap.snapshot}]
    pr.identifiers.append({"scheme": "mfr_model", "value": model, "value_raw": f["sku"].strip(), "issuer": "leviton", "market": "US"})
    if f["title"]:
        pr.aliases.append({"text": f"{model} {f['title']}", "kind": "marketing_name", "source": "s1", "observed_at": observed})
    flat = {}
    for sec, rows in f["tech"].items():
        for lab, val in rows.items():
            flat.setdefault(lab, (sec, val))
    mapped = set()

    def put(key, value, unit, raw, where, quote=None):
        pr.claims.append(C.claim(model, key, value, unit, raw, "s1", ADAPTER, "table" if where.get("label") else "text", observed, where,
                                 quote or raw))

    def row(label):
        sec, raw = flat.get(label, (None, ""))
        return raw.strip(), {"section": sec, "label": label}

    g = gtin14(row("UPC")[0])
    if g:
        pr.identifiers.append({"scheme": "gtin", "value": g, "value_raw": row("UPC")[0], "issuer": "GS1", "market": None})
        mapped.add("UPC")
    raw, loc = row("Charge Connector Cord")
    if connectors(raw):
        put("evse.connector", connectors(raw), None, raw, loc); mapped.add(loc["label"])
    raw, loc = row("Cable Length")
    m = CABLE.fullmatch(raw)
    if m and float(m.group(1)) > 0:
        put("evse.cable_length_ft", LS.num(m.group(1)), "ft", raw, loc); mapped.add(loc["label"])
    raw, loc = row("Enclosure Rating")
    if ENCLOSURE.fullmatch(raw):
        put("evse.enclosure_rating", raw, None, raw, loc); mapped.add(loc["label"])
    raw, loc = row("Listing Mark")
    if raw.lower() in MARKS:
        put("cert.safety_mark", MARKS[raw.lower()], None, raw, loc); mapped.add(loc["label"])
    raw, loc = row("Voltage")
    m = re.fullmatch(r"(120|208|240)(?:/(208|240))? ?V(?:AC)?", raw)
    if m:
        put("evse.supply_voltage", [f"{v}v" for v in m.groups() if v], None, raw, loc); mapped.add(loc["label"])
    d = own_description(page)
    hard = re.search(r"\bHARDWIRED ONLY\b", d, re.I)
    nema, nloc = row("Nema")
    tab = re.fullmatch(r"(14-50|6-50)P", nema)
    txt = re.search(r"\bNEMA (14-50|6-50)P? Plug\b", d, re.I)
    plugs = sorted({"nema_" + x.group(1).replace("-", "_") for x in (tab, txt) if x})
    if plugs and not hard and len(plugs) == 1:
        where, raw, quote = (nloc, nema, nema) if tab else ({"description": True}, txt.group(0), d)
        put("evse.installation", ["plug_in"], None, raw, where, quote)
        put("evse.input_plug", plugs, None, raw, where, quote)
        if tab:
            mapped.add("Nema")
    elif hard and not plugs:
        put("evse.installation", ["hardwired"], None, hard.group(0), {"description": True}, d[max(0, hard.start() - 200):hard.end()])
    pr.fingerprints = {"raw": snap.snapshot, "model": model, "unmapped": {k: v for k, (_, v) in flat.items() if k not in mapped},
                       "status": "DISCONTINUED" if f["discontinued"] else "CURRENT", "title": f["title"]}
    if not f["tech"]:
        pr.absences.append({"key": "*", "reason": "page has no Technical Information list", "source": "s1"})
    return pr


class LevitonEvse:
    id, version, source_id, categories = ID, VERSION, SOURCE, CATEGORIES

    def __init__(self):
        self.store = C.BlobStore(SOURCE)

    def discover(self, checkpoint, net):
        es = C.ROOT / "raw" / ES_SOURCE / "discovery.json"
        if not es.exists():
            return C.Discovery([], False, "no ENERGY STAR discovery (run energystar_evse discover first)", {})
        models = es_models(es)
        # crawl.Net.get has a 40 s timeout and retries; the sitemap is slower than that, so one paced GET on its session (which still
        # refuses by policy / robots)
        if not net.allowed(LS.SITEMAP):
            return C.Discovery([], False, "robots", {})
        try:
            r = net.s.get(LS.SITEMAP, timeout=SITEMAP_TIMEOUT)
        except Exception as e:  # noqa: BLE001
            return C.Discovery([], False, f"sitemap: {e!r}"[:200], {})
        if r.status_code != 200:
            return C.Discovery([], False, f"sitemap status {r.status_code}", {})
        slugs = {s.upper(): s for s in re.findall(r"<loc>https://leviton\.com/products/([^<]+)</loc>", r.text)}
        if not slugs:
            return C.Discovery([], False, "sitemap has no product URLs", {})
        refs = [C.Ref(SOURCE, m, LS.BASE + slugs[m], {"slug": slugs[m]}) for m in models if m in slugs]
        return C.Discovery(refs, True, None, {"es_models": len(models), "matched": len(refs), "missing": [m for m in models if m not in slugs]})

    def fetch(self, ref, prior, net):
        snap, _ = C.http_snapshot(self.store, ref, ref.url, LS.DELAY, ".html", ADAPTER)
        return snap

    def parse(self, snap, blobs, profile):
        return parse_text(snap, blobs.path(snap.snapshot, ".html").read_text(errors="replace"))


if __name__ == "__main__":
    _run.main(LevitonEvse())
