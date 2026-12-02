#!/usr/bin/env python3
"""Smart-bulb maker-page adapters v1 (contract ARCHITECTURE 15.5), category light-bulbs. A2-home2 2026-12-01 (one module, one class per maker).

Sources  : govee-us-bulbs (us.govee.com), kasa-us-bulbs (www.kasasmart.com/us), wyze-us-bulbs (www.wyze.com). data/source-policy.yaml: kind maker,
           crawl agent since 2026-12-01.2. robots.txt read through crawl.Net first (Govee: Disallow admin/cart/account/search only; Kasa: allow all;
           Wyze: ClaudeBot group Allow /). Every GET goes through crawl.Net (robots + Crawl-delay per hop), DELAY 1.5 s, one request per page.
discover : Govee = /sitemap/products/N.xml, single-locale /products/<slug> whose slug names a bulb (string lights, night lights, bundles dropped);
           Kasa = /us/products/smart-lighting listing, links kasa-smart-light-bulb-*; Wyze = /products.json, Smart Lighting / Connected Home products
           titled 'Wyze Bulb Color...' (refurbished, Cam, accessory bulbs dropped).
fetch    : the product page HTML (gzip). parse is pure over it.
parse    : the page's own labelled spec rows only: Govee <div id=product_specification> label/value divs, Kasa .specification-item-title/-description,
           Wyze the 'Tech specs' tab <h3>label</h3><ul><li>value</li></ul>. Never marketing prose.
Identity : Govee = the 'Model' row (H6006), Kasa = the KLnnn model in the page title, Wyze = the variant SKU stem with the retail 'SVB-' prefix and pack
           suffix removed (SVB-WLPA19C2PK -> WLPA19C; the refurbished listing prints WLPA19C-RF, which corroborates the stem). Page title = alias.
Rules    : light.lumens = the page's WHITE / typical / plain lumen figure with lumens_basis (Govee 'White Brightness' maker_rated > 'Lumens' maker_rated
           > 'Light Output Maximum' maker_max; Kasa 'Typical Lumen Output' maker_rated; Wyze 'Lumens' '30-1100' = a range -> its top as maker_max).
           light.lumens_color_max ONLY from a row whose label names colour output; none of these pages prints one. A single 'Color Temperature'
           value on a colour (RGB / multicolor) bulb is not a CCT (it is the white point of the app) and is not written; ranges become min/max.
           CRI only a plain number ('90+', '>=90' = bound -> no value). smart.connected true for every page (all are Wi-Fi / Bluetooth bulbs).
"""
import gzip, html as H, json, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import _contract as C
import _run

VERSION = 1
DELAY = 1.5
STAGE = "html_table"
CATEGORIES = {"light-bulbs"}
SHAPES = {"a19", "a21", "a23", "a15", "br30", "br40", "br20", "r20", "par16", "par20", "par30", "par30s", "par30l", "par38", "mr16", "g25", "g40",
          "b10", "b11", "b13", "ba10", "c7", "c9", "st19", "st64", "t8"}
BASES = {"e26", "e12", "e17", "e11", "gu10", "gu24", "g9", "gx53"}


def clean(s):
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", str(s or "")))).strip()


def number(v, unit=None):
    """A plain 'N' or 'N unit' (unit alternatives given as a regex)."""
    m = re.fullmatch(r"\s*(\d[\d,]*(?:\.\d+)?)\s*(?:" + (unit or r"(?!x)x") + r")?\s*", v or "", re.I)
    if not m:
        return None
    f = float(m[1].replace(",", ""))
    return int(f) if f == int(f) else f


def protocols(t):
    t = (t or "").lower()
    return sorted({n for n, rx in (("wifi", r"wi-?fi|802\.11"), ("bluetooth", "bluetooth"), ("zigbee", "zigbee"), ("thread", r"\bthread\b"), ("matter", r"\bmatter\b")) if re.search(rx, t)})


class _Maker:
    id = source_id = brand = label = None
    force_colour = False
    version, categories = VERSION, CATEGORIES

    def __init__(self):
        self.store = C.BlobStore(self.source_id)

    @property
    def adapter(self):
        return f"{self.id}@{self.version}"

    def fetch(self, ref, prior, net):
        r = net.get(ref.url, DELAY)
        now = time.strftime("%FT%TZ", time.gmtime())
        if r is None or isinstance(r, str) or r.status_code != 200:
            st = r if (r is None or isinstance(r, str)) else r.status_code
            s = C.Snapshot("sha256:", ref, st or "breaker", now, ref.url, {})
            self.store.append(s, self.adapter, ".html.gz")
            return s
        sha = self.store.put(gzip.compress(r.content, 6, mtime=0), ".html.gz")
        s = C.Snapshot(sha, ref, 200, now, r.url, {"etag": r.headers.get("ETag"), "last_modified": r.headers.get("Last-Modified")})
        self.store.append(s, self.adapter, ".html.gz")
        return s

    def parse(self, snap, blobs, profile):
        page = gzip.decompress(blobs.read(snap.snapshot, ".html.gz")).decode("utf-8", "replace")
        return self.parse_page(snap, page)

    # --- subclass hooks: rows(page) -> [(label, value)], model(page, rows, ref) -> str|None, title(page)
    def parse_page(self, snap, page):
        pr, obs = C.ParseResult(), snap.fetched_at
        rows = self.rows(page)
        model = self.model(page, rows, snap.ref)
        if not rows or not model:
            pr.absences.append({"key": "*", "reason": "no spec rows or no model number on the page", "source": "s1"})
            pr.fingerprints = {"rows": len(rows), "model": model}
            return pr
        rd = {}
        for lab, v in rows:
            rd.setdefault(lab.lower(), v)
        model = model.upper().replace(" ", "")
        pr.sources = [{"id": "s1", "url": snap.ref.url, "label": f"{self.label} product page {model}", "source_id": self.source_id, "tier": "manufacturer",
                       "retrieved_at": obs, "snapshot": snap.snapshot}]
        pr.identifiers.append({"scheme": "mfr_model", "value": model, "value_raw": model, "issuer": self.brand, "market": "US", "package_level": "model",
                               "role": "key", "sources": ["s1"]})
        t = self.title(page)
        if t:
            pr.aliases.append({"text": t[:120], "kind": "marketing_name", "source": "s1", "observed_at": obs})
        loc = {"page": snap.ref.url, "model": model}
        used, seen = set(), set()

        def emit(key, value, unit, lab, cond=None):
            if value is None or (key, json.dumps(value)) in seen:
                return
            seen.add((key, json.dumps(value)))
            used.add(lab)
            raw = f"{lab}: {rd[lab]}" if lab in rd else lab
            pr.claims.append(C.claim(model, key, value, unit, raw, "s1", self.adapter, STAGE, obs, dict(loc, row=lab), raw, conditions=cond))

        colour = self.force_colour or bool(re.search(r"multicolou?r|rgb|colou?r[- ]chang", " ".join(rd.values()) + " " + (t or ""), re.I))
        self.map(rd, emit, colour)
        have = {k for k, _ in seen}
        if colour:
            emit("smart.color", "full_color", None, "product page")
        elif "light.cct_min_k" in have and "light.cct_max_k" in have:
            emit("smart.color", "tunable_white", None, "product page")
        elif "light.cct_k" in have:
            emit("smart.color", "fixed_white", None, "product page")
        emit("smart.connected", True, None, "product page")
        pr.fingerprints = {"raw": snap.snapshot, "model": model, "rows": [lab for lab, _ in rows],
                           "unmapped": {k: v[:80] for k, v in rd.items() if k not in used and re.search(r"lumen|bright|colou?r|output", k)}}
        return pr

    def common(self, rd, emit, colour, lum_rows, cct_lab, cri_lab, watt_lab, equiv_lab, shape_lab, base_lab, life_lab, proto_lab, beam_lab=None, dim_lab=None):
        for lab, basis in lum_rows:       # first present row wins (priority order)
            if lab in rd:
                m = re.fullmatch(r"\s*(?:(\d[\d,]*)\s*(?:lm|lumens?)?\s*-\s*)?(\d[\d,]*)\s*(?:lm|lumens?)?\s*", rd[lab], re.I)
                if m:
                    emit("light.lumens", int(m[2].replace(",", "")), "lm", lab, {"lumens_basis": "maker_max" if m[1] else basis})
                    break
        for lab in rd:
            if re.search(r"colou?r(ed)? (brightness|lumens?|output)", lab):
                if (n := number(rd[lab], r"lm|lumens?")) is not None:
                    emit("light.lumens_color_max", n, "lm", lab, {"lumens_basis": "maker_rated"})
        if cct_lab in rd:
            m = re.fullmatch(r"\s*(\d{4,5})\s*k?(?:elvin)?\s*[-~–]\s*(\d{4,5})\s*k?(?:elvin)?(?:\s*\(.*\))?\s*", rd[cct_lab], re.I)
            if m:
                emit("light.cct_min_k", int(m[1]), "K", cct_lab)
                emit("light.cct_max_k", int(m[2]), "K", cct_lab)
            elif not colour and (n := number(rd[cct_lab], r"k|kelvin")) is not None:
                emit("light.cct_k", n, "K", cct_lab)
        if cri_lab in rd and (n := number(rd[cri_lab])) is not None:
            emit("light.cri", n, None, cri_lab)
        for lab, key in ((watt_lab, "power.watts"), (equiv_lab, "power.equiv_watts")):
            if lab in rd and (n := number(rd[lab], r"w|watts?")) is not None:
                emit(key, n, "W", lab)
        if shape_lab in rd and (s := rd[shape_lab].lower().replace(" ", "")) in SHAPES:
            emit("form.shape", s, None, shape_lab)
        if base_lab in rd and (b := rd[base_lab].lower().replace(" ", "")) in BASES:
            emit("form.base", b, None, base_lab)
        if life_lab in rd and (n := number(rd[life_lab], r"h|hours?")) is not None:
            emit("life.rated_h", n, "h", life_lab)
        if beam_lab and beam_lab in rd and (n := number(rd[beam_lab], r"deg(?:rees?)?|°")) is not None:
            emit("light.beam_angle_deg", n, "deg", beam_lab)
        if proto_lab in rd and (p := protocols(rd[proto_lab])):
            emit("smart.protocols", p, None, proto_lab)
# ------------------------------------------------------------------------------------------------ Govee
class GoveeBulbs(_Maker):
    id, source_id, brand, label = "govee_bulbs", "govee-us-bulbs", "govee", "Govee US"
    BASE = "https://us.govee.com"
    KEEP = re.compile(r"bulb", re.I)
    DROP = re.compile(r"string|night|bundle|strip|lamp-with|vase|filter", re.I)

    def discover(self, checkpoint, net):
        urls = []
        for n in range(1, 9):
            r = net.get(f"{self.BASE}/sitemap/products/{n}.xml", DELAY)
            if not hasattr(r, "status_code"):
                return C.Discovery([], False, f"sitemap {n}: {r}", {})
            if r.status_code != 200:
                break
            urls += re.findall(r"<loc>\s*(https://us\.govee\.com/products/[^<\s]+)\s*</loc>", r.text)
        kept = sorted({u for u in urls if self.KEEP.search(u) and not self.DROP.search(u)})
        refs = [C.Ref(self.source_id, u.rsplit("/", 1)[1], u, {}) for u in kept]
        return C.Discovery(refs, True, None, {"product_urls": len(urls), "bulb_pages": len(refs)})

    def rows(self, page):
        i = page.find('id="product_specification"')
        seg = page[i:i + 60000] if i >= 0 else ""
        return [(clean(a), clean(b)) for a, b in re.findall(r'font-normal">([^<]{1,70})</div><div class="w-\[50%\] md:w-\[70%\][^"]*">([^<]*)</div>', seg)]

    def model(self, page, rows, ref):
        m = next((v for k, v in rows if k.lower() == "model"), "")
        return m if re.fullmatch(r"[HB]\d[A-Z0-9]{3,6}", m.strip()) else None

    def title(self, page):
        m = re.search(r"<title>(.*?)</title>", page, re.S)
        return re.sub(r"\s*\|\s*Govee.*$", "", clean(m[1])) if m else None

    def map(self, rd, emit, colour):
        self.common(rd, emit, colour, [("white brightness", "maker_rated"), ("lumens", "maker_rated"), ("light output maximum", "maker_max")],
                    "color temperature", "color rendering index" if "color rendering index" in rd else "cri", "wattage", "incandescent equivalent wattage",
                    "bulb shape size", "bulb base", "light source operating life", "connectivity protocol" if "connectivity protocol" in rd else "connectivity technology",
                    "beam angle")


# ------------------------------------------------------------------------------------------------ Kasa
class KasaBulbs(_Maker):
    id, source_id, brand, label = "kasa_bulbs", "kasa-us-bulbs", "kasa", "Kasa US"
    LIST = "https://www.kasasmart.com/us/products/smart-lighting"

    def discover(self, checkpoint, net):
        r = net.get(self.LIST, DELAY)
        if not hasattr(r, "status_code") or r.status_code != 200:
            return C.Discovery([], False, f"listing {getattr(r, 'status_code', r)}", {})
        urls = sorted(set(re.findall(r'href="(?:https://www\.kasasmart\.com)?(/us/products/smart-lighting/kasa-smart-light-bulb-[^"#?]+)"', r.text)))
        refs = [C.Ref(self.source_id, u.rsplit("/", 1)[1], "https://www.kasasmart.com" + u, {}) for u in urls]
        return C.Discovery(refs, True, None, {"bulb_pages": len(refs)})

    def rows(self, page):
        return [(clean(a), clean(b)) for a, b in re.findall(r'specification-item-title">(.*?)</div>\s*<div class="specification-item-description">(.*?)</div>', page, re.S)]

    def model(self, page, rows, ref):
        m = re.search(r"<title>(.*?)</title>", page, re.S)
        mm = re.search(r"\bKL\d{3}[A-Z]?\b", clean(m[1]) if m else "") or re.search(r"-(kl\d{3}[a-z]?)$", ref.url, re.I)
        return mm[1] if mm and mm.lastindex else (mm[0] if mm else None)

    def title(self, page):
        m = re.search(r"<title>(.*?)</title>", page, re.S)
        return re.sub(r"\s*[|–-]\s*Kasa.*$", "", clean(m[1])) if m else None

    def map(self, rd, emit, colour):
        self.common(rd, emit, colour, [("typical lumen output", "maker_rated")], "color temperature", "typical color rendering index",
                    "input power (actual power draw in watts)", "equivalent wattage", "-", "lamp base", "-", "wifi protocol", "beam angle")
        if (n := number(rd.get("beam angle", ""), r"degrees?")) is not None:
            emit("light.beam_angle_deg", n, "deg", "beam angle")


# ------------------------------------------------------------------------------------------------ Wyze
class WyzeBulbs(_Maker):
    id, source_id, brand, label = "wyze_bulbs", "wyze-us-bulbs", "wyze", "Wyze US"
    force_colour = True        # discovery keeps only 'Wyze Bulb Color' pages (the maker's own product name says colour)
    BASE = "https://www.wyze.com"

    def discover(self, checkpoint, net):
        r = net.get(f"{self.BASE}/products.json?limit=250&page=1", DELAY)
        if not hasattr(r, "status_code") or r.status_code != 200:
            return C.Discovery([], False, f"products.json {getattr(r, 'status_code', r)}", {})
        ps = r.json().get("products") or []
        keep = [p for p in ps if re.match(r"(?i)wyze bulb (color|white)", p["title"]) and not re.search(r"(?i)cam|refurb|accessory", p["title"] + p["handle"])
                and p.get("product_type") in ("Smart Lighting", "Connected Home")]
        refs = [C.Ref(self.source_id, p["handle"], f"{self.BASE}/products/{p['handle']}",
                      {"skus": [v["sku"] for v in p["variants"] if v.get("sku")]}) for p in keep]
        return C.Discovery(refs, True, None, {"products": len(ps), "bulb_pages": len(refs)})

    def rows(self, page):
        out = []
        for blk in re.findall(r'<div class="metafield-rich_text_field">(.*?)</div>', page, re.S):
            for h3, ul in re.findall(r"<h[3-6]>([^<]*)</h[3-6]>\s*<ul>(.*?)</ul>", blk, re.S):
                v = "; ".join(clean(x) for x in re.findall(r"<li>(.*?)</li>", ul, re.S))
                if clean(h3) and v:
                    out.append((clean(h3), v))
        return out

    def model(self, page, rows, ref):
        skus = []
        for hint in (ref.hints or {}).get("skus", []):
            s = re.sub(r"^SVB-", "", hint)
            while (t := re.sub(r"(?i)(-?\d+PK|-X\d+|-\d)$", "", s)) != s:
                s = t
            if re.fullmatch(r"WLP[A-Z0-9]+", s):
                skus.append(s)
        return sorted(set(skus))[0] if len(set(skus)) == 1 else None

    def title(self, page):
        m = re.search(r"<title>(.*?)</title>", page, re.S)
        return re.sub(r"\s*[|–-]\s*Wyze.*$", "", clean(m[1])) if m else None

    def map(self, rd, emit, colour):
        self.common(rd, emit, colour, [("lumens", "maker_rated")], "color temperature", "color rendering index", "power", "-", "bulb shape", "base type",
                    "life expectancy", "connectivity & compatibility")


if __name__ == "__main__":
    which = sys.argv.pop(1)
    _run.main({"govee": GoveeBulbs, "kasa": KasaBulbs, "wyze": WyzeBulbs}[which]())
