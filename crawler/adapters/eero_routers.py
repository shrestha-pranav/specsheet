#!/usr/bin/env python3
"""eero US router adapter v1 (contract ARCHITECTURE 15.5), category routers. Source = eero.com/shop/<slug> product pages (eero's own site).

discover : https://eero.com/sitemap.xml (one request; robots allows /shop/, Content-Signal search=yes ai-input=yes ai-train=no) -> /shop/<slug> pages
           (the /buy checkout variants, the plain 'eero' page (no unambiguous model name), eero Beacon (extender), eero Signal (LTE backup)
           and Ring Alarm Pro are dropped).
fetch    : the product page (Next.js SSR, ~0.3-0.45 MB) stored gzip. 1 req/s.
parse    : pure. Two layouts:
           (1) Wi-Fi 7 pages (eero 7 / Pro 7 / Max 7 / PoE 7): only the CMS record 'technicalSpecs' inside the RSC payload ({wifiTechnology, wifiSpeed,
               coverage}) plus the pack list (quantity 1/2/3); the text spec table is not on the page. wifi.generation and mesh.coverage_sqft only.
           (2) legacy pages (eero 6, Pro 6, Pro 6E, PoE 6, PoE Gateway): an SSR 'Tech Specs' accordion of label / value pairs (Wifi connectivity, Wired
               connectivity, Processor memory and storage, Dimensions or Size ...).
           mfr_model = the marketing name from the slug ('eero Pro 6E'); eero prints no model code (J010011 style) on the page.
Traps    : no per-pack SKU is on the page, so packs stay a fact in the fingerprint (specs are per node) and no configuration identifier is minted.
           'up to 3.9 Gbps' (wifiSpeed) is a combined class figure, kept unmapped. Prose coverage ('covers up to 6,000 sq. ft.') is for a pack, not mapped;
           only the CMS coverage field of Wi-Fi 7 pages is (identical across pack sizes). 'WAN and/or LAN' ports give wan_lan_configurable, not a LAN count.
"""
import gzip, html, json, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import _contract as C
import _router as R
import _nowifi as NW
import _lt as L
import _run

ID, VERSION, SOURCE = "eero_routers", 1, "eero-us-routers"
CATEGORIES = {"routers"}
ADAPTER = f"{ID}@{VERSION}"
BASE = "https://eero.com"
SITEMAP = BASE + "/sitemap.xml"
DELAY = 1.0
LOC = re.compile(r"<loc>https://eero\.com/shop/([a-z0-9-]+)</loc>")
DROP = {"eero", "eero-beacon", "eero-signal", "ring-alarm-pro"}
TECH = {"Wifi 7": "wifi7", "Wifi 6E": "wifi6e", "Wifi 6": "wifi6", "Wifi 5": "wifi5"}
LABELS = ("Wifi connectivity", "Wired connectivity", "Smart home connectivity", "Smart home hub", "Smart home hub (limited range)",
          "Processor, memory, and storage", "Processor, memory and storaga", "Security and network services", "Network security and services",
          "Required for setup", "Requirements", "Dimensions", "Size", "Wifi features", "Compatible subscription services*", "Ethernet",
          "Frequency bands", "Warranty and support")
NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "eight": 8}


def model_name(slug):
    out = ["eero"]
    for w in slug.split("-")[1:]:
        out.append("PoE" if w == "poe" else w.upper() if re.fullmatch(r"\d+e", w) else w.capitalize())
    return " ".join(out)


def tokens(h):
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", h, flags=re.S)
    return [x for x in (re.sub(r"\s+", " ", html.unescape(s)).strip() for s in re.sub(r"<[^>]+>", "\n", t).split("\n")) if x]


def tech_rows(h):
    """-> {label: value} of the 'Tech Specs' accordion (label tokens known, values are the tokens up to the next label)."""
    tk = tokens(h)
    if "Tech Specs" not in tk:
        return {}
    i, rows, cur = tk.index("Tech Specs") + 1, {}, None
    for x in tk[i:]:
        if x in LABELS:
            if x == "Warranty and support":
                break
            cur = x
            rows.setdefault(cur, [])
        elif cur:
            rows[cur].append(x)
    return {k: re.sub(r"\s*Actual size (?:and weight )?may vary by manufacturing process\.?", "", " ".join(v)).strip() for k, v in rows.items() if v}


def cms_specs(h, slug):
    """-> (technicalSpecs dict, [pack quantities]) of the page's own product record in the RSC payload."""
    u = h.replace('\\"', '"').replace("\\u0026", "&")
    m = re.search(r'"publicName":"[^"]+","tagline":(?:null|"[^"]*"),"productDetailsPageUrl":"/shop/' + re.escape(slug) + r'"[^{}]*?"technicalSpecs":(\{.*?"__typename":"ProductTechnicalSpecs"\})', u, re.S)
    if not m:
        return None, []
    try:
        spec = json.loads(m[1])
    except ValueError:
        return None, []
    packs = sorted({int(q) for q in re.findall(r'"quantity":(\d+),"product":\{"sys":\{[^{}]*\},"publicName":"[^"]+","tagline":(?:null|"[^"]*"),"productDetailsPageUrl":"/shop/' + re.escape(slug), u)})
    return spec, packs


class EeroRouters:
    id, version, source_id, categories = ID, VERSION, SOURCE, CATEGORIES

    def __init__(self):
        self.store = C.BlobStore(SOURCE)

    def discover(self, checkpoint, net):
        r = net.get(SITEMAP, DELAY)
        if not hasattr(r, "status_code") or r.status_code != 200:
            return C.Discovery([], False, f"sitemap {getattr(r, 'status_code', r)}", checkpoint or {})
        slugs = sorted({s for s in LOC.findall(r.text) if s not in DROP and s.startswith("eero")})
        refs = [C.Ref(SOURCE, s, f"{BASE}/shop/{s}", {"name": model_name(s)}) for s in slugs]
        return C.Discovery(refs, True, None, {"models": len(refs)})

    def fetch(self, ref, prior, net):
        now = time.strftime("%FT%TZ", time.gmtime())
        r = net.get(ref.url, DELAY)
        if r is None or isinstance(r, str) or r.status_code != 200:
            st = r if (r is None or isinstance(r, str)) else r.status_code
            s = C.Snapshot("sha256:", ref, st or "breaker", now, ref.url, {})
            self.store.append(s, ADAPTER, ".html.gz")
            return s
        s = C.Snapshot(self.store.put(gzip.compress(r.content, 6, mtime=0), ".html.gz"), ref, 200, now, r.url,
                       {"etag": r.headers.get("ETag"), "last_modified": r.headers.get("Last-Modified")})
        self.store.append(s, ADAPTER, ".html.gz")
        return s

    def parse(self, snap, blobs, profile):
        return parse_html(snap, gzip.decompress(blobs.read(snap.snapshot, ".html.gz")).decode("utf-8", "replace"))


def _count(w):
    return int(w) if w.isdigit() else NUM.get(w.lower())


def parse_html(snap, h):
    pr = C.ParseResult()
    pr.sources = [L.source(snap, "eero US product page " + snap.ref.key)]
    slug = snap.ref.key
    model = (snap.ref.hints or {}).get("name") or model_name(slug)
    rows = tech_rows(h)
    spec, packs = cms_specs(h, slug)
    if not rows and not spec:
        pr.absences.append({"key": "*", "reason": "no Tech Specs table / CMS technicalSpecs (not a router spec page)", "source": "s1"})
        return pr
    if spec is not None and not spec.get("wifiTechnology"):
        pr.absences.append({"key": "*", "reason": "technicalSpecs names no Wi-Fi technology (not a router)", "source": "s1"})
        return pr
    pr.identifiers.append(L.ident("mfr_model", model, "model", "eero", series=slug))

    def add(k, v, raw, label):
        L.add(pr, ADAPTER, snap, k, v, raw, "model_code", model, label)

    unmapped = {}
    if spec:
        add("wifi.generation", TECH.get(spec.get("wifiTechnology")), spec.get("wifiTechnology"), "technicalSpecs.wifiTechnology")
        cov = spec.get("coverage") or {}
        if cov.get("coverageUnit") == "square feet" and isinstance(cov.get("coverageValue"), (int, float)):
            add("mesh.coverage_sqft", cov["coverageValue"], f"{cov['coverageValue']} {cov['coverageUnit']}", "technicalSpecs.coverage")
        ws = spec.get("wifiSpeed") or {}
        unmapped["wifiSpeed"] = f"{ws.get('wifiSpeedValue')} {ws.get('wifiSpeedUnit')}"
        unmapped["categories"] = spec.get("categories")
    wc = rows.get("Wifi connectivity")
    if wc and not re.fullmatch(r"Not applicable", wc, re.I):
        gen = R.generation(wc)
        if gen is None and (m := re.search(r"802\.11\s*([a-z/]+)", wc)):
            gen = {"be": "wifi7", "ax": "wifi6", "ac": "wifi5", "n": "wifi4"}.get(m[1].split("/")[-1])
        add("wifi.generation", gen, wc, "Wifi connectivity")
        n = R.bands(wc)
        add("wifi.band_count", n, wc, "Wifi connectivity")
        R.add_6ghz(pr, ADAPTER, snap, R.band_enum(wc, n), wc, "model_code", model, "Wifi connectivity")
        add("wifi.marketing_class", R.marketing_class(wc), wc, "Wifi connectivity")
        for streams, band, rate in re.findall(r"(\d)\s*x\s*\1\s*(2\.4|5)\s*GHz\s*\((\d[\d,]*)\s*Mbps\b", wc):    # PoE 6: '2x2 2.4 GHz (574 Mbps peak)'
            b = "24" if band == "2.4" else "5"
            add(f"wifi.rate_{b}_mbps", int(rate.replace(",", "")), wc, "Wifi connectivity")
            add(f"wifi.streams_{b}", int(streams), wc, "Wifi connectivity")
    elif wc and rows.get("Wifi features", "").lower() == "not applicable" and slug.endswith("gateway"):
        NW.add_no_wifi(pr, ADAPTER, snap, f"Wifi connectivity: {wc} | Wifi features: Not applicable", "model_code", model, "Wifi connectivity (Not applicable)")
    wired = " ".join(rows.get(k, "") for k in ("Wired connectivity", "Ethernet")).strip()
    if wired:
        if re.search(r"WAN and/or LAN", wired, re.I):      # every port named is WAN-capable: the fastest is the maximum WAN speed
            sp = [int(float(g) * 1000) for g in re.findall(r"(\d+(?:\.\d+)?)\s*GbE", wired, re.I)] + [1000] * bool(re.search(r"gigabit", wired, re.I))
            add("port.wan_speed_mbps", max(sp) if sp else None, wired, "Wired connectivity")
        if re.search(r"WAN and/or LAN", wired, re.I):
            add("port.wan_lan_configurable", True, wired, "Wired connectivity")
        mg = sum(_count(n) or 0 for n, g in re.findall(r"\b(One|Two|Three|Four|Five|Six|Eight|\d+)\s+(?:auto-sensing\s+)?(\d+(?:\.\d+)?)\s*GbE", wired, re.I) if float(g) >= 2.5)
        add("port.multigig_count", mg or None, wired, "Wired connectivity / Ethernet")
    proc = rows.get("Processor, memory, and storage") or rows.get("Processor, memory and storaga")
    if proc:
        cores, ghz = R.cpu(proc)
        if ghz is None and (mh := re.search(r"(\d{3,4})\s*MHz", proc, re.I)):
            ghz = round(int(mh[1]) / 1000, 3)
        add("hw.cpu_cores", cores, proc, "Processor, memory, and storage")
        add("hw.cpu_ghz", ghz, proc, "Processor, memory, and storage")
        fl, ra = R.memory(proc)
        add("hw.ram_mb", ra, proc, "Processor, memory, and storage")
        add("hw.flash_mb", fl, proc, "Processor, memory, and storage")
    size = rows.get("Dimensions") or rows.get("Size") or ""
    if size and not re.search(r"without", size, re.I):          # PoE Gateway prints two heights (with / without rubber feet): not mapped
        add("phys.dimensions", R.dims_mm(size), size, "Dimensions")
    if (w := re.search(r"Weight:\s*[\d.]+\s*lbs?\.?\s*\((\d+(?:\.\d+)?)\s*(kg|g)\)", size, re.I)):
        add("phys.weight", float(w[1]) * (1000 if w[2].lower() == "kg" else 1), size, "Dimensions")
    plain = html.unescape(h.replace('\\"', '"'))
    if re.search(r"[Mm]ountable (?:Tri-band |Dual-band )?(?:Wi-Fi \d\w? )?(?:Wi-Fi \d\w? )?access point", plain):      # PoE 6 tagline, PoE 7 highlight
        add("gen.device_type", "access_point", "Mountable ... access point", "page text")
    pr.fingerprints = {"raw": snap.snapshot, "layout": "tech_specs" if rows else "cms", "packs": packs,
                       "labels": list(rows), "unmapped": dict(unmapped, **{k: v[:100] for k, v in rows.items()
                                                                           if k in ("Smart home connectivity", "Smart home hub", "Requirements", "Security and network services",
                                                                                    "Network security and services", "Frequency bands")})}
    return pr


if __name__ == "__main__":
    _run.main(EeroRouters())
