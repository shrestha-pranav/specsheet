#!/usr/bin/env python3
"""Leviton power-strip / surge-strip adapter v1 (contract ARCHITECTURE 15.5), category power-strips. A2-strip r20, 2026-12-06.
Source = leviton.com product pages (policy 2026-12-05.14 `leviton.com`, maker agent, pending). robots.txt (read 2026-12-06): User-agent *
disallows /docs/*, /es/*, /fr/*, /images/lc/* and a few CMS paths; no Crawl-delay for *; this adapter never touches those paths and links no PDF.
Terms: personal, non-commercial licence only (ToS-only maker, owner override 2026-12-01).
discover : /sitemap-products.xml (1 GET) -> /products/<slug> where slug matches the Leviton strip families (5100-*, 5300-*, 5304M-*, 5306M-*,
           S1000-*, S2000-*); the page decides: a page whose breadcrumb is not under /power-strips (e.g. 5100P9W pin-and-sleeve plugs) parses
           to nothing. One Ref per SKU.
fetch    : the product page HTML, stored as-is.
parse    : pure. The 'Technical Information' list (ul.leviton-product-tech-specs: <p>Label : value</p>) -> claims; the hero description
           (one sentence the maker writes) only fills a key the table leaves empty and only for: joules, outlet count, cord length,
           cord gauge/jacket, printed clamping voltage. NEVER outlets.switch (5300-PS title says 'No Switch', its description 'w/Switch').
Values   : VPR 'L-N, L-G, N-G : 500V, 600V, 600V' -> surge.vpr_ln / vpr_lg / vpr_ng per the label order, vpr_max = highest of the three
           (derived, raw keeps the literal). 'Clamping Voltage' is NOT a VPR (surge.clamping_v, description only: '330V Impulse Clamping').
           Medical 'Maximum Surge Current, Per Mode (L-N)' is a per-mode figure: left unmapped, never the peak.
Lifecycle: the page's DISCONTINUED badge -> fingerprints.status DISCONTINUED (import.py do_strip reads it).
"""
import html, re, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _contract as C
import _run

ID, VERSION, SOURCE = "leviton_strips", 1, "leviton"
CATEGORIES = {"power-strips"}
ADAPTER = f"{ID}@{VERSION}"
BASE = "https://leviton.com/products/"
SITEMAP = "https://leviton.com/sitemap-products.xml"
DELAY = 2.0
FAMILIES = re.compile(r"^(5100-|5300-|5304m-|5306m-|s1000-|s2000-)", re.I)


def _text(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def page_facts(page):
    """-> dict(title, sku, desc, crumbs[(text, href)], discontinued, tech{section: {label: value}}); pure over the HTML."""
    h1 = re.search(r'<h1 class="cmp-title__text">(.*?)</h1>', page, re.S)
    sku = re.search(r'leviton-pd-skuid">.*?<h2 class="cmp-title__text">\s*(.*?)\s*</h2>', page, re.S)
    desc = re.search(r'id="leviton-product-description"[^>]*>\s*<p>(.*?)</p>', page, re.S)
    crumbs = [(_text(a), b) for b, a in re.findall(r'cmp-breadcrumb__item-link" href="([^"]*)">([^<]*)<', page)]
    tech = {}
    ul = re.search(r'<ul class="leviton-product-tech-specs">(.*?)</ul>', page, re.S)
    for li in re.findall(r"<li[^>]*>(.*?)</li>", ul.group(1) if ul else "", re.S):
        ps = [_text(p) for p in re.findall(r"<p>(.*?)</p>", li, re.S)]
        if not ps:
            continue
        sec = tech.setdefault(ps[0], {})
        for p in ps[1:]:
            lab, sep, val = p.partition(" : ")
            if sep:
                sec[lab.strip()] = val.strip()
    return {"title": _text(h1.group(1)) if h1 else None, "sku": _text(sku.group(1)) if sku else None,
            "desc": _text(desc.group(1)) if desc else "", "crumbs": crumbs,
            "discontinued": "leviton-product-discontinued-text" in page, "tech": tech}


def num(s):
    m = re.search(r"-?\d[\d,]*\.?\d*", s or "")
    if not m:
        return None
    v = float(m.group(0).replace(",", ""))
    return int(v) if v == int(v) else v


def _kv(a):
    return int(float(a) * 1000)


def parse_text(snap, page, observed=None):
    pr = C.ParseResult()
    observed = observed or snap.fetched_at
    f = page_facts(page)
    sku = (f["sku"] or snap.ref.key).strip()
    if not any("/power-strips" in h for _, h in f["crumbs"]):
        pr.fingerprints = {"raw": snap.snapshot, "skipped": "breadcrumb is not under power-strips", "crumbs": [t for t, _ in f["crumbs"]]}
        return pr
    model = sku.upper()
    pr.sources = [{"id": "s1", "url": snap.ref.url, "label": "Leviton product page", "source_id": SOURCE, "tier": "manufacturer",
                   "retrieved_at": observed, "snapshot": snap.snapshot}]
    pr.identifiers.append({"scheme": "mfr_model", "value": model, "value_raw": sku, "issuer": "leviton", "market": "US"})
    if f["title"]:
        pr.aliases.append({"text": f["title"], "kind": "marketing_name", "source": "s1", "observed_at": observed})
    flat = {}
    for sec, rows in f["tech"].items():
        for lab, val in rows.items():
            flat.setdefault(lab, (sec, val))
    seen = set()

    def put(key, value, unit, raw, where, quote=None, status="known"):
        if key in seen or value is None:
            return
        seen.add(key)
        pr.claims.append(C.claim(model, key, value, unit, raw, "s1", ADAPTER, "table" if where.get("label") else "text", observed, where,
                                 quote or raw))

    mapped = set()
    for lab, (sec, raw) in flat.items():
        loc = {"section": sec, "label": lab}
        if lab == "UPC":
            g = re.sub(r"\D", "", raw)
            if len(g) == 12:
                pr.identifiers.append({"scheme": "gtin", "value": g.zfill(14), "value_raw": raw, "issuer": "GS1", "market": None})
            mapped.add(lab)
        elif lab == "Amperage" and num(raw) is not None:
            put("load.max_amps", num(raw), "A", raw, loc); mapped.add(lab)
        elif lab == "Voltage" and num(raw) is not None and "-" not in raw:
            put("load.voltage", num(raw), "V", raw, loc); mapped.add(lab)
        elif lab == "Cord Length" and num(raw) is not None and re.search(r"foot|feet|ft", raw, re.I):
            put("cord.length_ft", num(raw), "ft", raw, loc); mapped.add(lab)
        elif lab == "Number of Receptacles" and num(raw) is not None:
            put("outlets.count", int(num(raw)), None, raw, loc); mapped.add(lab)
        elif lab == "Joules Rating" and num(raw) is not None:
            put("surge.joules", num(raw), "J", raw, loc); mapped.add(lab)
        elif lab == "MCOV" and num(raw) is not None:
            put("surge.mcov", num(raw), "V", raw, loc); mapped.add(lab)
        elif lab in ("Maximum Surge Current", "Maximum Surge Current Rating"):
            m = re.fullmatch(r"([\d.]+)\s*kA", raw)
            if m:
                put("surge.max_surge_current", _kv(m.group(1)), "A", raw, loc); mapped.add(lab)
        elif lab.startswith("Voltage Protection Rating"):
            m = re.search(r"\(VPR\)\s*(.*)$", lab)
            modes = [x.strip().upper() for x in (m.group(1) if m else "").split(",")]
            vals = [int(x) for x in re.findall(r"(\d{3,4})\s*V", raw)]
            if modes and len(modes) == len(vals) and all(x in ("L-N", "L-G", "N-G") for x in modes):
                for mode, v in zip(modes, vals):
                    put({"L-N": "surge.vpr_ln", "L-G": "surge.vpr_lg", "N-G": "surge.vpr_ng"}[mode], v, "V", raw, dict(loc, mode=mode))
                put("surge.vpr_max", max(vals), "V", raw, dict(loc, derived="max of the stated modes"))
                mapped.add(lab)
        elif lab == "Noise Filtering" and re.search(r"\d\s*dB", raw):
            put("surge.emi_rfi", True, None, raw, loc); mapped.add(lab)
        elif lab == "Alarm" and raw:
            put("safety.led_details", raw, None, raw, loc); mapped.add(lab)
        elif lab == "Warranty" and raw:
            put("cert.warranty_years", raw, None, raw, loc); mapped.add(lab)
        elif lab.endswith("Plug Configuration") and re.fullmatch(r"NEMA 5-(15|20)P", raw):
            put("cord.plug_type", raw, None, raw, loc); mapped.add(lab)
        elif lab == "Line Cord":
            m = re.match(r"#?(\d{2})/3\s*(SJT|SJTW|SJ|SO)\b", raw)
            if m:
                put("cord.gauge_awg", int(m.group(1)), "AWG", raw, loc); put("cord.jacket", m.group(2), None, raw, loc); mapped.add(lab)
        elif sec == "Standards and Certifications":
            if re.match(r"UL ?1449", lab):
                put("type.ul1449_listed", True, None, f"{lab} : {raw}", loc)
                ed = re.search(r"(\d)(?:st|nd|rd|th)\s*Ed", lab)
                if ed and ed.group(1) in ("3", "4", "5"):
                    put("type.ul1449_edition", {"3": "3rd", "4": "4th", "5": "5th"}[ed.group(1)], None, f"{lab} : {raw}", loc)
                mapped.add(lab)
            if re.match(r"UL ?1363", lab):
                put("type.ul1363_listed", True, None, f"{lab} : {raw}", loc); mapped.add(lab)
    sp = flat.get("Surge Protection", (None, ""))[1].strip().lower()
    if sp in ("yes", "no"):
        sec, raw = flat["Surge Protection"]
        put("type.kind", "surge_protector" if sp == "yes" else "plain_power_strip", None, f"Surge Protection : {raw}",
            {"section": sec, "label": "Surge Protection"}); mapped.add("Surge Protection")
    # hero description: only fills a key the table did not give
    d = f["desc"]
    dl = {"description": True}
    m = re.search(r"([\d,]+)\s*Joules", d, re.I)
    if m:
        put("surge.joules", num(m.group(1)), "J", m.group(0), dl, d)
    m = re.search(r"\b(\d{1,2})-Outlet", d, re.I)
    if m:
        put("outlets.count", int(m.group(1)), None, m.group(0), dl, d)
    m = re.search(r"(\d{1,2})\s*(?:Feet|Foot|ft|FT)\b[^.,]*?Cord", d)
    if m:
        put("cord.length_ft", int(m.group(1)), "ft", m.group(0), dl, d)
    m = re.search(r"\b(\d{2})-3\s*(SJT|SJTW|SO)\b", d)
    if m:
        put("cord.gauge_awg", int(m.group(1)), "AWG", m.group(0), dl, d)
        put("cord.jacket", m.group(2), None, m.group(0), dl, d)
    m = re.search(r"\b(\d{3})V\s+Impulse Clamping", d, re.I)
    if m:
        put("surge.clamping_v", int(m.group(1)), "V", m.group(0), dl, d)
    unmapped = {lab: v for lab, (sec, v) in flat.items() if lab not in mapped}
    pr.fingerprints = {"raw": snap.snapshot, "model": model, "unmapped": unmapped, "sections": list(f["tech"]),
                       "status": "DISCONTINUED" if f["discontinued"] else "CURRENT", "title": f["title"]}
    if not f["tech"]:
        pr.absences.append({"key": "*", "reason": "page has no Technical Information list (stub / discontinued)", "source": "s1"})
    return pr


class LevitonStrips:
    id, version, source_id, categories = ID, VERSION, SOURCE, CATEGORIES

    def __init__(self):
        self.store = C.BlobStore(SOURCE)

    def discover(self, checkpoint, net):
        r = net.get(SITEMAP, DELAY)
        if r is None or isinstance(r, str) or r.status_code != 200:
            return C.Discovery([], False, None, {"error": str(getattr(r, "status_code", r))})
        slugs = sorted({m for m in re.findall(r"<loc>https://leviton\.com/products/([^<]+)</loc>", r.text) if FAMILIES.match(m)})
        refs = [C.Ref(SOURCE, s.upper(), BASE + s, {"slug": s}) for s in slugs]
        return C.Discovery(refs, True, None, {"candidates": len(refs)})

    def fetch(self, ref, prior, net):
        snap, _ = C.http_snapshot(self.store, ref, ref.url, DELAY, ".html", ADAPTER)
        return snap

    def parse(self, snap, blobs, profile):
        return parse_text(snap, blobs.path(snap.snapshot, ".html").read_text(errors="replace"))


if __name__ == "__main__":
    _run.main(LevitonStrips())
