#!/usr/bin/env python3
"""Grizzl-E (United Chargers) EV charger adapter v1 (contract ARCHITECTURE 15.5), category ev-chargers: maker overlay on the ENERGY STAR EVSE
records. r56, modelled on leviton_evse (r55).
Source = grizzl-e.com US product pages (data/source-policy.yaml `grizzl-e.com`, maker agent; robots.txt obeyed by crawl.Net).
discover : sitemap index + its sitemaps -> /us/products/grizzl-e-* pages; keep a page for each ENERGY STAR Grizzl-E model number that is the
           'model_number' of one of THAT page's own variants (raw/energystar-evse/discovery.json; run that first). Join on the model number,
           never the SKU (they differ). Exact match only.
fetch    : the product page HTML, stored as-is.
parse    : pure. The page's one product object (Next.js payload, handle = URL slug) gives the variants and description; the rendered spec
           rows are read only for the model the table's 'Model number' row names. Related-product cards are never read.
Values   : connector from the matched variant (option / metadata), else a single-connector 'Connector' row; cable length '25ft (7.6m)';
           enclosure 'UL Type 4';
           Wi-Fi also from the description's 'Connect to Wi-Fi to manage charging from your phone' sentence (unless hedged); safety mark only from a whole description sentence stating UL listing / certification
           (a file number alone is not one); Wi-Fi (positive only); hardwired from 'Hardwire Only';
           plug from the variant's NEMA option (or a single-plug row). Any hedge word anywhere in the description, subtitle or variant
           titles of the product (leviton_evse.HEDGE), or hardwired wording next to a plug, gives no plug / installation claim. Silence = unknown.
"""
import html, json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _contract as C
import _run
import leviton_evse as LE      # HEDGE: one veto for both maker overlays

ID, VERSION, SOURCE = "grizzle_evse", 1, "grizzl-e-evse"
CATEGORIES = {"ev-chargers"}
ADAPTER = f"{ID}@{VERSION}"
ES_SOURCE = "energystar-evse"
BASE = "https://grizzl-e.com/us/products/"
SITEMAP = "https://grizzl-e.com/sitemap.xml"
DELAY = 5.0
MAX_SITEMAPS, MAX_PAGES = 15, 15

CONNECTORS = {"j1772": "j1772", "nacs": "nacs", "type 1 (sae j1772)": "j1772"}
CABLE = re.compile(r"(\d{1,3}(?:\.\d+)?) ?ft\.?(?: \([\d.]+ ?m\))?", re.I)
ENCLOSURE = re.compile(r"((?:UL )?Type \d[A-Z0-9]?)(?: Indoor/Outdoor Rating)?")
# a whole sentence stating the UL listing / certification of the unit; a file number ('UL E510712') or a part's listing is not one
UL_SAID = re.compile(r"(?:(?:It|The charger|This charger) is )?(?:(UL(?:/cUL)?) (?:Listed|Certified|Tested and Certified)|(?:Listed|Certified) by UL)[.!]?", re.I)
WIFI = re.compile(r"Wi-?Fi(?: \([\d.]+ ?GHz\))?(?:; Mobile Application)?", re.I)
# a whole description sentence about the product itself (every variant shares the description), so it needs no table binding
WIFI_SAID = re.compile(r"Connect to Wi-?Fi to manage charging from your phone(?:: [^.!?]*)?[.!]?", re.I)
NEMA = re.compile(r"NEMA (14-50|6-50)")
HARD = re.compile(r"\bhard[ -]?wir", re.I)


def es_models(path):
    """ENERGY STAR discovery.json -> the concrete (non-pattern, still listed) Grizzl-E model numbers."""
    refs = json.loads(path.read_text())["refs"]
    return sorted({h["model"].upper() for h in (r.get("hints") or {} for r in refs)
                   if h.get("brand") == "grizzl_e" and not h.get("pattern") and h.get("listing") != "delisted"})


def product(page):
    """The page's own product object from the Next.js flight payload; None unless exactly one distinct one."""
    try:
        s = "".join(json.loads('"' + m + '"') for m in re.findall(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)', page))
        found = [json.JSONDecoder().raw_decode(s, m.end())[0] for m in re.finditer(r'"product":(?=\{"id":"prod_)', s)]
    except ValueError:
        return None
    return found[0] if found and all(p.get("id") == found[0].get("id") for p in found) else None


def model_of(variant):
    return str((variant.get("metadata") or {}).get("model_number") or "").strip().upper()


def spec_rows(page):
    """Rendered spec table -> {label: value}; a label printed with two different values ('Type') is dropped."""
    out = {}
    for lab, val in re.findall(r'data-testid="spec-row"><span[^>]*>([^<]*)</span><span[^>]*>([^<]*)</span>', page):
        out.setdefault(html.unescape(lab).strip(), set()).add(html.unescape(val).strip())
    return {k: v.pop() for k, v in out.items() if len(v) == 1}


def option_values(variant):
    return [str(o.get("value") or "").strip() for o in variant.get("options") or []]


def variant_connectors(variant):
    said = option_values(variant) + [str((variant.get("metadata") or {}).get("connector") or "")]
    return sorted({CONNECTORS[x.lower()] for x in said if x.lower() in CONNECTORS})


def parse_text(snap, page, observed=None):
    pr = C.ParseResult()
    observed = observed or snap.fetched_at
    p = product(page) or {}
    model = snap.ref.key.upper()
    slug = snap.ref.url.rstrip("/").rsplit("/", 1)[-1]
    variants = [v for v in p.get("variants") or [] if model_of(v) == model]
    if not variants or p.get("handle") != slug:
        pr.fingerprints = {"raw": snap.snapshot, "skipped": "no variant with this model number on the page's product", "model": model}
        return pr
    printed = spec_rows(page)
    # the rendered table describes the one variant its 'Model number' row names; another variant of the product takes nothing from it
    rows = printed if printed.get("Model number", "").upper() == model else {}
    pr.sources = [{"id": "s1", "url": snap.ref.url, "label": "Grizzl-E product page", "source_id": SOURCE, "tier": "manufacturer",
                   "retrieved_at": observed, "snapshot": snap.snapshot}]
    pr.identifiers.append({"scheme": "mfr_model", "value": model, "value_raw": model, "issuer": "grizzl_e", "market": "US"})
    if p.get("title"):
        pr.aliases.append({"text": f"{model} {p['title']}", "kind": "marketing_name", "source": "s1", "observed_at": observed})
    mapped = set()

    def put(key, value, unit, raw, where, quote=None):
        pr.claims.append(C.claim(model, key, value, unit, raw, "s1", ADAPTER, "table" if where.get("label") else "text", observed, where,
                                 quote or raw))
        mapped.add(where.get("label"))

    def row(label):
        return rows.get(label, ""), {"section": "specifications", "label": label}

    raw, loc = row("Connector")
    per = [variant_connectors(v) for v in variants]
    if all(per) and all(x == per[0] for x in per):
        said = ", ".join(x.upper() for x in per[0])
        put("evse.connector", per[0], None, said, {"variant": model}, f"{variants[0].get('title')}: {said}")
    elif not any(per) and raw.lower() in CONNECTORS:
        put("evse.connector", [CONNECTORS[raw.lower()]], None, raw, loc)
    raw, loc = row("Output cable length")
    m = CABLE.fullmatch(raw)
    if m and float(m.group(1)) > 0:
        n = float(m.group(1))
        put("evse.cable_length_ft", int(n) if n.is_integer() else n, "ft", raw, loc)
    raw, loc = row("Protection")
    m = ENCLOSURE.fullmatch(raw)
    if m:
        put("evse.enclosure_rating", m.group(1), None, raw, loc)
    raw, loc = row("Smart function")
    if WIFI.fullmatch(raw):
        put("conn.wifi", True, None, raw, loc)

    d = str(p.get("description") or "").strip()
    text = "\n".join([d, str(p.get("subtitle") or "")] + [str(v.get("title") or "") for v in variants])
    said_ul = [m for s in re.split(r"(?<=[.!?])\s+|\n", "\n".join([d, str(p.get("subtitle") or "")])) for m in [UL_SAID.fullmatch(s.strip())] if m]
    if said_ul:
        marks = ["cul", "ul"] if any("/" in (m.group(1) or "") for m in said_ul) else ["ul"]
        put("cert.safety_mark", marks, None, said_ul[0].group(0), {"description": True})
    raw, loc = row("Plug type")
    # a hedge in ANY variant title of the product vetoes; values and mentions are still read for this model only
    hedged = LE.HEDGE.search("\n".join([text] + [str(v.get("title") or "") for v in p.get("variants") or []]))
    hard = HARD.search("\n".join([text] + [o for v in variants for o in option_values(v)]))
    said_wifi = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n", d) if WIFI_SAID.fullmatch(s.strip())]
    if said_wifi and not hedged and not any(c["key"] == "conn.wifi" for c in pr.claims):
        put("conn.wifi", True, None, said_wifi[0], {"description": True})
    if d and raw and not hedged:
        mentioned = {"nema_" + m.replace("-", "_") for m in re.findall(r"\bNEMA[ -]?(\d{1,2}-\d{2})", text, re.I)}
        chosen = [{m.group(1) for m in map(NEMA.fullmatch, option_values(v)) if m} for v in variants]
        listed = NEMA.findall(raw) if re.fullmatch(r"NEMA (?:14-50|6-50)(?:, NEMA (?:14-50|6-50))*", raw) else []
        plug = None
        if all(len(c) == 1 and c == chosen[0] for c in chosen) and chosen[0] <= set(listed):
            plug = next(iter(chosen[0]))
        elif not any(chosen) and len(listed) == 1:
            plug = listed[0]
        if plug and not hard:      # hardwired and a plug stated together = neither
            v = "nema_" + plug.replace("-", "_")
            if mentioned <= {v}:
                put("evse.installation", ["plug_in"], None, raw, loc)
                put("evse.input_plug", [v], None, f"NEMA {plug}", loc, raw)
        elif not plug and raw == "Hardwire Only" and not any(chosen) and not mentioned:
            put("evse.installation", ["hardwired"], None, raw, loc)
    pr.fingerprints = {"raw": snap.snapshot, "model": model, "unmapped": {k: v for k, v in printed.items() if k not in mapped},
                       "title": p.get("title")}
    if not printed:
        pr.absences.append({"key": "*", "reason": "page has no specification rows", "source": "s1"})
    return pr


class GrizzleEvse:
    id, version, source_id, categories = ID, VERSION, SOURCE, CATEGORIES

    def __init__(self):
        self.store = C.BlobStore(SOURCE)

    def discover(self, checkpoint, net):
        es = C.ROOT / "raw" / ES_SOURCE / "discovery.json"
        if not es.exists():
            return C.Discovery([], False, "no ENERGY STAR discovery (run energystar_evse discover first)", {})
        models = es_models(es)
        errors = []

        def get(url):
            r = net.get(url, DELAY)
            if r is None or isinstance(r, str) or r.status_code != 200:
                errors.append(f"{url}: {getattr(r, 'status_code', r)}")
                return ""
            return r.text

        maps = re.findall(r"<loc>(https://grizzl-e\.com/sitemap/\d+\.xml)</loc>", get(SITEMAP))
        pages = sorted({u for m in maps[:MAX_SITEMAPS] for u in re.findall(r"<loc>(%sgrizzl-e-[a-z0-9-]+)</loc>" % re.escape(BASE), get(m))})
        if not pages:
            return C.Discovery([], False, ("no product URLs " + "; ".join(errors))[:200], {})
        refs = {}
        for url in pages[:MAX_PAGES]:
            p = product(get(url)) or {}
            if p.get("handle") != url.rsplit("/", 1)[-1]:
                continue
            for m in sorted({model_of(v) for v in p.get("variants") or []} & set(models)):
                refs.setdefault(m, C.Ref(SOURCE, m, url, {"slug": p["handle"]}))
        complete = not errors and len(maps) <= MAX_SITEMAPS and len(pages) <= MAX_PAGES
        return C.Discovery([refs[m] for m in sorted(refs)], complete, "; ".join(errors)[:200] or None,
                           {"es_models": len(models), "matched": len(refs), "missing": [m for m in models if m not in refs]})

    def fetch(self, ref, prior, net):
        snap, _ = C.http_snapshot(self.store, ref, ref.url, DELAY, ".html", ADAPTER)
        return snap

    def parse(self, snap, blobs, profile):
        return parse_text(snap, blobs.path(snap.snapshot, ".html").read_text(errors="replace"))


if __name__ == "__main__":
    _run.main(GrizzleEvse())
