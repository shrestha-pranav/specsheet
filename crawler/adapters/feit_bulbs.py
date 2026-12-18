#!/usr/bin/env python3
"""Feit Electric US light-bulb adapter v2 (contract ARCHITECTURE 15.5), category light-bulbs. A2-home2 2026-12-01.

Host     : www.feit.com (Shopify; data/source-policy.yaml kind maker, crawl agent since 2026-12-01.2; robots.txt allows /products*, ClaudeBot /
           Claude-Web groups only Disallow cart/admin/checkout/account/policies paths). Every GET goes through crawl.Net (robots + Crawl-delay per hop).
discover : /products.json?limit=250&page=N. Kept: products tagged 'Product Category:BULBS' (the maker's own tag; fixtures, string lights, cameras
           dropped). A multi-pack whose single-pack SKU is also listed is not a separate entity (dropped, counted); a pack with no listed single stays
           (identity = the pack SKU, gen.pack_count says so). Ref key = lower-case handle; hints carry the catalogue record (tags as a LIST).
fetch    : no request: the blob is the product record products.json returned during discover (tags, SKU, title; gzip JSON). Source link = the
           product page URL.
parse    : pure over the stored blob. The maker's own structured tags ('Brightness (Lumens):450', 'Energy Used (Wattage):5', ...), never prose.
Identity : mfr_model = the variant SKU (A1940CLRGBWFIL/AG/RP; ENERGY STAR files Feit as OM60/927CA/AG, so the same string merges by key);
           title = marketing alias. 'Salsify Id' (UPC + SKU) gives the UPC as a package alias.
Rules    :
  - light.lumens = 'Brightness (Lumens)' with lumens_basis maker_rated (+ cct_k only when 'Color Temperature' names exactly one CCT). For colour
    bulbs the tag is the WHITE output (Feit prints no colour-mode lumens anywhere: 0 of the bulb pages); light.lumens_color_max is never written.
  - 'Color Temperature' '2700-6500' / '3000|4500|6500' -> light.cct_min_k / light.cct_max_k; one value -> light.cct_k.
  - smart.* only for products the maker files under a Wi-Fi / smart / IntelliBulb product type or tags 'Smart'; smart.color: title says colour
    changing / RGB -> full_color, a CCT range on a smart bulb -> tunable_white, else fixed_white. smart.protocols from the 'Connectivity' tag.
  - Tag values that are bounds ('80+') or ranges where a number is required write nothing.
"""
import gzip, json, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import _contract as C
import _run

ID, VERSION, SOURCE = "feit_bulbs", 2, "feit-us-bulbs"
CATEGORIES = {"light-bulbs"}
ADAPTER = f"{ID}@{VERSION}"
BASE = "https://www.feit.com"
DELAY = 1.5
STAGE = "feed"          # products.json (the maker's catalogue feed) is the source; the claim-stage enum has no "tags"
SHAPES = {"a19", "a21", "a23", "a15", "br30", "br40", "br20", "r20", "par16", "par20", "par30", "par30s", "par30l", "par38", "mr16", "g25", "g40",
          "b10", "b11", "b13", "ba10", "c7", "c9", "st19", "st64", "t8"}
BASES = {"e26", "e12", "e17", "e11", "gu10", "gu24", "g9", "gx53"}
TECH = {"led": "led", "cfl": "cfl", "halogen": "halogen", "incandescent": "incandescent"}


def tag_map(tags):
    """{label: value} from 'Label:value' tags (first wins); list input only."""
    out = {}
    for t in tags or []:
        if ":" in t:
            k, v = t.split(":", 1)
            out.setdefault(k.strip(), v.strip())
    return out


def pack_of(tm):
    v = tm.get("Pack Quantity", "")
    return int(v) if v.isdigit() and int(v) >= 1 else 1


def single_sku(sku):
    """The SKU of the 1-pack a multi-pack SKU names ('OM60/RGBW/CA/AG/4' -> 'OM60/RGBW/CA/AG'), or None."""
    m = re.fullmatch(r"(.+?)[/-](\d{1,2})", sku or "")
    return m[1] if m else None


def num(v):
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*", v or "")
    if not m:
        return None
    f = float(m[1])
    return int(f) if f == int(f) else f


def ccts(v):
    """[K, ...] from '2700-6500', '3000|4500|6500', '3000'; [] when not plain numbers."""
    parts = re.split(r"\s*[|,/]\s*", (v or "").strip())
    out = []
    for p in parts:
        m = re.fullmatch(r"(\d{4,5})(?:\s*-\s*(\d{4,5}))?\s*k?", p, re.I)
        if not m:
            return []
        out += [int(m[1])] + ([int(m[2])] if m[2] else [])
    return out


def is_smart(p, tm):
    pt = (p.get("product_type") or "").upper()
    # v2 (r20): 'LED INTELLIBULB' is Feit's switch / timer / motion / selectable-white line, NOT a connected bulb (no radio, no app); v1 mislabelled 60 of them smart.
    tags = p.get("_tags") or []
    # review r20: a Connectivity tag counts only when it names a radio (empty / 'None' / 'No' must not make a bulb smart)
    return bool(re.search(r"SMART|WI-FI", pt)) or "Smart" in tags or "Smart:Yes" in tags or bool(radios(tm.get("Connectivity")))


RADIOS = (("wifi", r"wi-?fi"), ("bluetooth", r"bluetooth"), ("zigbee", "zigbee"), ("thread", r"\bthread\b"), ("matter", r"\bmatter\b"))


def radios(conn):
    """Sorted protocol names a Connectivity value states; [] for empty / None / No."""
    c = (conn or "").lower()
    return sorted({n for n, rx in RADIOS if re.search(rx, c)})


class FeitBulbs:
    id, version, source_id, categories = ID, VERSION, SOURCE, CATEGORIES

    def __init__(self):
        self.store = C.BlobStore(SOURCE)

    def discover(self, checkpoint, net):
        ps, page = [], 1
        while page <= 12:
            r = net.get(f"{BASE}/products.json?limit=250&page={page}", DELAY)
            if not hasattr(r, "status_code") or r.status_code != 200:
                return C.Discovery([], False, f"products.json page {page}: {getattr(r, 'status_code', r)}", {"page": page})
            got = r.json().get("products") or []
            if not got:
                break
            ps += got
            page += 1
        bulbs = [p for p in ps if "Product Category:BULBS" in (p.get("tags") or []) and p.get("variants") and (p["variants"][0].get("sku") or "").strip()]
        skus = {p["variants"][0]["sku"].strip().upper() for p in bulbs}
        refs, packs = [], 0
        for p in bulbs:
            sku = p["variants"][0]["sku"].strip()
            tm = tag_map(p["tags"])
            s1 = single_sku(sku)
            if pack_of(tm) > 1 and s1 and s1.upper() in skus:
                packs += 1
                continue
            rec = {"id": p["id"], "handle": p["handle"], "title": p.get("title"), "product_type": p.get("product_type"), "tags": p["tags"],
                   "updated_at": p.get("updated_at"), "variants": [{"sku": v.get("sku"), "grams": v.get("grams")} for v in p["variants"][:1]]}
            refs.append(C.Ref(SOURCE, p["handle"].lower(), f"{BASE}/products/{p['handle']}", {"sku": sku, "record": rec}))
        return C.Discovery(refs, True, None, {"products": len(ps), "bulbs": len(bulbs), "refs": len(refs), "pack_dropped": packs})

    def fetch(self, ref, prior, net):
        """No request: the catalogue page that listed the product (products.json, already fetched through crawl.Net during discover) carries the
        maker's structured tags and SKU, so the snapshot blob is that product record. 1,700 per-product requests would add nothing."""
        now = time.strftime("%FT%TZ", time.gmtime())
        rec = ref.hints.get("record")
        if not rec:
            s = C.Snapshot("sha256:", ref, "no catalogue record", now, ref.url, {})
            self.store.append(s, ADAPTER, ".json.gz")
            return s
        blob = gzip.compress(json.dumps({"product": rec, "tags": rec["tags"], "via": "products.json"}, sort_keys=True).encode(), 6, mtime=0)
        s = C.Snapshot(self.store.put(blob, ".json.gz"), ref, 200, now, ref.url, {"etag": None, "last_modified": None})
        self.store.append(s, ADAPTER, ".json.gz")
        return s

    def parse(self, snap, blobs, profile):
        b = json.loads(gzip.decompress(blobs.read(snap.snapshot, ".json.gz")))
        return parse_bundle(snap, b)


def parse_bundle(snap, b):
    pr, obs = C.ParseResult(), snap.fetched_at
    p, tags = b.get("product") or {}, b.get("tags") or []
    tm = tag_map(tags)
    var = (p.get("variants") or [{}])[0]
    sku = (var.get("sku") or "").strip()
    if not sku or "Product Category:BULBS" not in tags:
        pr.absences.append({"key": "*", "reason": "not a bulb product with a SKU", "source": "s1"})
        return pr
    p["_tags"] = tags
    pr.sources = [{"id": "s1", "url": snap.ref.url, "label": "Feit Electric product page " + sku, "source_id": SOURCE, "tier": "manufacturer",
                   "retrieved_at": obs, "snapshot": snap.snapshot}]
    model = sku.upper().replace(" ", "")
    pr.identifiers.append({"scheme": "mfr_model", "value": model, "value_raw": sku, "issuer": "feit_electric", "market": "US",
                           "package_level": "model", "role": "key", "sources": ["s1"]})
    sal = tm.get("Salsify Id", "")
    m = re.match(r"(\d{12,14})", sal)
    if m:
        pr.identifiers.append({"scheme": "gtin", "value": m[1].zfill(14), "value_raw": m[1], "issuer": "GS1", "package_level": "package", "role": "alias",
                               "sources": ["s1"]})
    if p.get("title"):
        pr.aliases.append({"text": p["title"][:120], "kind": "marketing_name", "source": "s1", "observed_at": obs})
    loc = {"page": snap.ref.url, "sku": sku}
    seen, used = set(), set()

    def emit(key, value, unit, raw, cond=None, lab=None):
        if value is None or (key, json.dumps(value)) in seen:
            return
        seen.add((key, json.dumps(value)))
        if lab:
            used.add(lab)
        pr.claims.append(C.claim(model, key, value, unit, raw, "s1", ADAPTER, STAGE, obs, dict(loc, tag=lab or key), raw, conditions=cond))

    pack = pack_of(tm)
    if pack > 1:
        emit("gen.pack_count", pack, None, f"Pack Quantity:{pack}", None, "Pack Quantity")
    ks = ccts(tm.get("Color Temperature", ""))
    if v := num(tm.get("Brightness (Lumens)")):
        cond = {"lumens_basis": "maker_rated"}
        if len(set(ks)) == 1:
            cond["cct_k"] = ks[0]
        emit("light.lumens", v, "lm", f"Brightness (Lumens):{tm['Brightness (Lumens)']}", cond, "Brightness (Lumens)")
    if ks:
        raw = "Color Temperature:" + tm["Color Temperature"]
        if len(set(ks)) == 1:
            emit("light.cct_k", ks[0], "K", raw, None, "Color Temperature")
        else:
            emit("light.cct_min_k", min(ks), "K", raw, None, "Color Temperature")
            emit("light.cct_max_k", max(ks), "K", raw, None, "Color Temperature")
    for lab, key, unit in (("Color Accuracy (CRI)", "light.cri", None), ("Energy Used (Wattage)", "power.watts", "W"),
                           ("Wattage Equivalent", "power.equiv_watts", "W"), ("Life Hours", "life.rated_h", "h"), ("Beam Angle", "light.beam_angle_deg", "deg")):
        if (v := num(tm.get(lab))) is not None:
            emit(key, v, unit, f"{lab}:{tm[lab]}", None, lab)
    shape = (tm.get("Bulb Shape") or "").lower().replace(" ", "")
    if shape in SHAPES:
        emit("form.shape", shape, None, "Bulb Shape:" + tm["Bulb Shape"], None, "Bulb Shape")
    base = (tm.get("Bulb Base Type") or tm.get("Bulb Base") or "").lower().replace(" ", "")
    if base in BASES:
        emit("form.base", base, None, "Bulb Base:" + base, None, "Bulb Base Type")
    if tm.get("Dimmable") in ("Yes", "No"):
        emit("ctl.dimmable", tm["Dimmable"] == "Yes", None, "Dimmable:" + tm["Dimmable"], None, "Dimmable")
    tech = TECH.get((tm.get("Technology") or "").lower()) or ("led" if tm.get("LED") in ("Yes", "LED") or re.match(r"LED", p.get("product_type") or "") else None)
    emit("gen.technology", tech, None, f"Technology:{tm.get('Technology') or p.get('product_type')}", None, "Technology")
    if is_smart(p, tm):
        emit("smart.connected", True, None, f"product type: {p.get('product_type')}", None, "Product Family")
        prot = radios(tm.get("Connectivity"))
        if prot:
            emit("smart.protocols", prot, None, "Connectivity:" + tm["Connectivity"], None, "Connectivity")
        elif re.search(r"WI-FI", (p.get("product_type") or "").upper()):
            emit("smart.protocols", ["wifi"], None, f"product type: {p.get('product_type')}", None, "Product Family")  # v2: the maker's own family name
        t = (p.get("title") or "").lower()
        if re.search(r"colou?r[- ]changing|\brgb|multi-?colou?r|color-chasing", t):
            emit("smart.color", "full_color", None, "title: " + p["title"], None)
        elif len(set(ks)) > 1:
            emit("smart.color", "tunable_white", None, "Color Temperature:" + tm["Color Temperature"], None, "Color Temperature")
        elif ks:
            emit("smart.color", "fixed_white", None, "Color Temperature:" + tm["Color Temperature"], None, "Color Temperature")
    pr.fingerprints = {"raw": snap.snapshot, "model": model, "product_type": p.get("product_type"), "pack": pack,
                       "unmapped": {k: v[:60] for k, v in tm.items() if k not in used and re.search(r"lumen|bright|colou?r|watt|life", k, re.I)}}
    return pr


if __name__ == "__main__":
    _run.main(FeitBulbs())
