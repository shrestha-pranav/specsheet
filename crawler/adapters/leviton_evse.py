#!/usr/bin/env python3
"""Leviton EV charger adapter v1 (contract ARCHITECTURE 15.5), category ev-chargers: maker overlay on the ENERGY STAR EVSE records. r55.
Source = leviton.com product pages (data/source-policy.yaml `leviton.com`, maker agent; robots.txt obeyed by crawl.Net; terms: personal,
non-commercial licence only = ToS-only maker, owner override 2026-12-01). Fetch plumbing and page reader are leviton_strips' (imported
unchanged: its approved policy pins its fingerprint).
discover : Leviton concrete model numbers of the stored ENERGY STAR discovery (raw/energystar-evse/discovery.json; run that first)
           intersected with /sitemap-products.xml (1 GET, about 1 minute, so a long timeout). Exact model = URL slug; no prefix/variant match.
fetch    : the product page HTML, stored as-is.
parse    : pure. Only for a page whose breadcrumb is 'EV Chargers' and whose printed SKU equals the ref key; otherwise nothing.
           Sources on the page: the 'Technical Information' list, and this product's own description (the JSON-LD IndividualProduct
           whose product URL is exactly this model's; the related-product cards repeat OTHER chargers' descriptions and are never read).
Values   : connector 'SAE J1772' / 'NACS' (any other wording = nothing); cable length '18 ft. (5.5 m)' ('x2' = per output); enclosure as printed;
           safety mark from the 'Listing Mark' row only (a UL standards list is not a mark); supply voltage as printed ('208/240 VAC', its own
           key: ENERGY STAR's evse.input_voltage_v is the single rated figure); hardwired from 'HARDWIRED ONLY'; plug from a 'Nema' row /
           'pre-attached ... cable with NEMA 14-50P Plug'. Optional, negated or order-choice wording gives nothing (every mention is read).
           A page stating both hardwired and a plug gives neither. Positive evidence only: silence = unknown.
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


def own_description(page, model):
    """The description of the JSON-LD IndividualProduct whose product URL (additionalType / url) names exactly this model; '' when there is
    none or two disagree. A block naming another model (a suffix variant too) or no product URL is not read."""
    found, want = set(), (LS.BASE + model).lower()
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S):
        try:
            d = json.loads(block)
        except ValueError:
            continue
        if not isinstance(d, dict) or d.get("@type") != "IndividualProduct" or not d.get("description"):
            continue
        urls = {u.strip().rstrip("/").lower() for u in (d.get("additionalType"), d.get("url")) if isinstance(u, str) and "/products/" in u}
        if urls == {want}:
            found.add(re.sub(r"\s+", " ", html.unescape(str(d["description"]))).strip())
    return found.pop() if len(found) == 1 else ""


# optional, negated and order-choice wording
HEDGE = re.compile(r"\b(?:option(?:al|ally|s)?|available|not|no|non|without|excludes?|excluding|or|choice|choose|select|separately|adapter|accessor(?:y|ies)|purchased?)\b|n't\b", re.I)
AFTER = re.compile(r"\s*(?:$|[,.;](?!\s*(?:or|sold|not|optional(?:ly)?\s*(?:$|[,.;])|available|if)\b))", re.I)
# the one optional feature the pages list beside the plug; every other hedge word in the same sentence counts, before or after the mention
OTHER_OPTION = re.compile(r"\boptional RFID control\b(?=\s*(?:$|[,.;]))", re.I)
FOLLOWING = re.compile(r"[.;!?\s]*\(?\s*(?:sold|not|optional|available|requires?|purchased?)\b", re.I)
PLUG_MENTION = re.compile(r"\bNEMA[ -]?\d{1,2}-\d{2}[PR]?\b", re.I)
SUPPLIED = re.compile(r"\b(?:pre-?attached|includes|included)\b[^,;]*?\b(?:cable|cord) with (?:an? )?(NEMA (14-50|6-50)P Plug)\b", re.I)


def unabbreviated(d):
    return re.sub(r"\b(ft|in|incl)\.", r"\1", d, flags=re.I)      # '3 ft. cable' is not a sentence end


def unhedged(d, start, end):
    """No optional / negated / order-choice wording in the whole sentence around d[start:end], nor opening the next one."""
    ends = [m.end() for m in re.finditer(r"[.;!?](?=\s|$)", d)]
    a = max([e for e in ends if e <= start], default=0)
    b = min([e for e in ends if e >= end], default=len(d))
    return not HEDGE.search(OTHER_OPTION.sub("", d[a:b])) and not FOLLOWING.match(d, b)


def supplied_plugs(d):
    """-> [(plug, matched text)] only when EVERY NEMA receptacle/plug mention is an affirmative 'pre-attached ... cable with NEMA x Plug'
    statement; one optional / negated / order-choice mention gives []."""
    d = unabbreviated(d)
    good = {}
    for m in SUPPLIED.finditer(d):
        if unhedged(d, m.start(1), m.end(1)) and AFTER.match(d, m.end(1)):
            good[m.start(1)] = (m.group(2), m.group(1))
    if any(m.start() not in good for m in PLUG_MENTION.finditer(d)):
        return []
    return [("nema_" + v.replace("-", "_"), text) for v, text in good.values()]


def hardwired_only(d):
    """-> the first 'HARDWIRED ONLY' match when every such statement is affirmative, else None."""
    d = unabbreviated(d)
    found = list(re.finditer(r"\bHARDWIRED ONLY\b", d, re.I))
    ok = all(unhedged(d, m.start(), m.end()) and AFTER.match(d, m.end()) for m in found)
    return found[0] if found and ok else None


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
    d = own_description(page, model)
    hard = hardwired_only(d)
    nema, nloc = row("Nema")
    tab = re.fullmatch(r"(14-50|6-50)P", nema)
    said = supplied_plugs(d)
    # a description that mentions a plug without affirming it (optional, a choice, sold separately) also withholds the table row
    hedged = bool(PLUG_MENTION.search(d)) and not said
    plugs = sorted({p for p, _ in said} | ({"nema_" + tab.group(1).replace("-", "_")} if tab else set()))
    if len(plugs) == 1 and not hard and not hedged:
        where, raw, quote = (nloc, nema, nema) if tab else ({"description": True}, said[0][1], d)
        put("evse.installation", ["plug_in"], None, raw, where, quote)
        put("evse.input_plug", plugs, None, raw, where, quote)
        if tab:
            mapped.add("Nema")
    elif hard and not plugs:
        put("evse.installation", ["hardwired"], None, hard.group(0), {"description": True}, hard.string[max(0, hard.start() - 200):hard.end()])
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
