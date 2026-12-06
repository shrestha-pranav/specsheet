#!/usr/bin/env python3
"""Baseus US store adapters (www.baseus.com, Shopify), categories chargers + power-banks. Owner override 2026-12-01 (source-policy 2026-12-01.1):
crawled despite the ToS automated-collection clause; honest UA through crawl.Net, robots.txt RFC 9309 + Crawl-delay on every hop, 1 req/s,
spec facts + source link only.

discover : {base}/products.json?limit=250&page=N (public Shopify catalogue; robots allow /products). Chargers = product_type 'Chargers' that
           name a single wall/desktop/travel charger (wireless pads/stands, power banks, bundles, 'N Pack', car chargers dropped).
           Power banks = product_type 'Power Banks' (bundles, '+' combos, refurbished dropped). One Ref per handle.
fetch    : product page HTML + /products/<handle>.json in one gzip JSON blob {"page","product"} (2 requests per product).
parse    : pure. The store page has NO labelled electrical spec rows: the body_html 'Specs' block is an Amazon-attribute template ('Voltage:
           volts') and is ignored; electrical specs are IMAGES (read by scripts/imgattach.py from crawler/specimages.py OCR, never here).
           This parser emits identity (+ price, colours) only; the description bullets are marketing and are not read.
Identity : (1) the model printed in the title: two letters + two digits (FC41, AM71, AR11, AH22, FE22, NH21, GP12, CR11; a trailing letter
           allowed), exactly one distinct token; (2) no title model (older lines: Adaman, Blade, GaN5 Pro): the variant SKUs that differ ONLY in a
           final two-character colour suffix share a stem (CCGP180201 / CCGP180202 -> CCGP1802; P10063801323-00 / P10063801733-00 -> P10063801), a single variant SKU is its own model; any other
           shape (several stems, capacity or model selector, no SKU) is an absence. Colour / region SKUs are mfr_sku aliases; scripts/identity.py
           already treats Baseus separators as cosmetic. The same token on several PRODUCTS (pages that share a variant SKU are one product: colour / edition pages) =
           <TOKEN>-<capacity mAh> (FC41-25000), else <TOKEN>-<rated W>W (CJ11-100W), else both, else absence; never the bare token.
"""
import gzip, hashlib, json, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import _contract as C
import _charger as G
import _powerbank as P
import _lt as L
import _run

VERSION = 3          # r18 review 12: PPS needs every read to show it, ambiguous multi-model title abstains, whole-token mAh counted per occurrence (r14: panel OCR + two-read agreement)
OCR_ID = "baseus-gallery-ocr@1"       # tesseract --psm 3 TSV on the downloaded gallery image, native resolution
DELAY = 1.0
BASE = "https://www.baseus.com"
TITLE_MODEL = re.compile(r"(?<![A-Za-z0-9])([A-Z]{2}\d{2}[A-Z]?)(?![A-Za-z0-9])")
COMBO = re.compile(r"\s\+\s|bundle|combo|\b\d[- ]?pack\b|\bset\b|gift|refurb|\bkit\b", re.I)
CHG_NOT = re.compile(r"wireless|magsafe|magnetic|\bqi2?\b|power ?bank|portable charger|stand\b|\bpad\b|\bcar\b|cable\b|retractable usb|watch|earbud|airpods", re.I)
PB_NOT = re.compile(r"power station|wireless charger|charging station", re.I)
LABEL_SKU = re.compile(r"^(.*[A-Z0-9])[- ]?(\d{2}|[A-Z]\d)$")


MAH = re.compile(r"(?<![\d.,])(\d{1,3}(?:[, ]\d{3})+|\d+)\s*mAh", re.I)       # whole numeric token: 120000mAh is 120000, never 20000


def mah_figures(text):
    """Every mAh figure printed in `text`, one entry per OCCURRENCE (a repeated headline figure counts twice); whole tokens only."""
    return [v for v in (int(re.sub(r"\D", "", x)) for x in MAH.findall(text or "")) if v >= 1000]


def title_models(title):
    """Distinct model tokens named in the title: 0 = absent, 1 = identity, >1 = ambiguous (never resolved by the SKU fallback)."""
    return {m for m in TITLE_MODEL.findall(title or "")}


def title_model(title):
    t = title_models(title)
    return next(iter(t)) if len(t) == 1 else None


def sku_model(skus):
    """Older lines without a title model -> (model, basis) | (None, reason)."""
    skus = sorted({s.upper() for s in skus if s and "+" not in s})
    if len(skus) == 1:
        return skus[0], "single variant SKU"
    ps = [re.match(r"^(P[0-9]{7}[0-9A-Z])[0-9A-Z]{3}-\d{2}$", s) for s in skus]
    if all(ps) and len({m[1] for m in ps}) == 1:          # P10063801323-00 / P10063801733-00: part stem + 3-char colour/variant code + -00
        return ps[0][1], "part-number stem (colour code stripped)"
    stems = {m[1] for s in skus if (m := re.match(r"^([A-Z]{2,}[A-Z0-9-]*?)(\d{2})$", s))}
    if len(stems) == 1 and all(re.match(r"^" + re.escape(next(iter(stems))) + r"\d{2}$", s) for s in skus) and len(next(iter(stems))) >= 5:
        return next(iter(stems)), "SKU stem (colour suffix stripped)"
    return None, f"variant SKUs {skus[:4]} do not share one stem"


def watts(title):
    m = re.findall(r"(\d+(?:\.\d+)?)\s*W\b", title or "")
    return m[-1] if m else None


def model_suffixes(pages):
    """{handle: suffix} for pages whose title model is shared by several PRODUCTS (pages that share a variant SKU are one product: colour/edition
    pages). Suffix '' = the token alone names the product; 'cap' / 'cap-WW' / 'WW' = the printed capacity and/or rated watts that separate the
    products; None = the token is shared and the title cannot separate the products (absence)."""
    by = {}
    for p in pages:
        m = title_model(p.get("title"))
        if m:
            by.setdefault(m, []).append(p)
    out = {}
    for m, ps in by.items():
        grp = []                                   # union pages that share a (non-bundle) variant SKU
        for p in ps:
            sk = {(v.get("sku") or "").upper() for v in p.get("variants") or [] if v.get("sku")}
            hit = [g for g in grp if g["sku"] & sk]
            if hit:
                for g in hit[1:]:
                    hit[0]["sku"] |= g["sku"]; hit[0]["pages"] += g["pages"]; grp.remove(g)
                hit[0]["sku"] |= sk; hit[0]["pages"].append(p)
            else:
                grp.append({"sku": sk, "pages": [p]})
        if len(grp) == 1:
            suf = {id(grp[0]): ""}
        else:
            key = lambda g: (capacity(g["pages"][0]["title"]), watts(g["pages"][0]["title"]))
            keys = [key(g) for g in grp]
            if len(set(k[0] for k in keys)) == len(grp) and None not in [k[0] for k in keys]:
                suf = {id(g): str(key(g)[0]) for g in grp}
            elif len(set(k[1] for k in keys)) == len(grp) and None not in [k[1] for k in keys]:
                suf = {id(g): f"{key(g)[1]}W" for g in grp}
            elif len(set(keys)) == len(grp) and None not in [x for k in keys for x in k]:
                suf = {id(g): f"{key(g)[0]}-{key(g)[1]}W" for g in grp}
            else:
                suf = {id(g): None for g in grp}
        for g in grp:
            for p in g["pages"]:
                out[p["handle"]] = suf[id(g)]
    return out


def capacity(title):
    f = mah_figures(title)
    return f[0] if len(f) == 1 else None


def _ocr(path):
    import documents as D
    try:
        lines, _ = D._ocr_tsv(path)
    except Exception:  # noqa: BLE001  a corrupt / undecodable image is an empty OCR, never a failed fetch
        return []
    return [[[w, c] for w, c in ws] for ws in lines]


MIN_CONF = 80            # every word of a phrase the gallery reader trusts must be OCR'd at >= this confidence (large headline text reads at 90+)
SINGLE = re.compile(r"\bSingle[- ]?Port\s+(\d{2,3})\s*W\s+Max(?:imum)?\b", re.I)
PPS = re.compile(r"(?<![A-Za-z0-9])PPS(?![A-Za-z0-9])")
WEIGHT = re.compile(r"(?<![\d.])(\d{1,2}(?:\.\d{1,2})?)\s*oz\b[ ,;|]+\d+(?:\.\d+)?\s*[xX×]\s*\d+(?:\.\d+)?\s*[xX×]\s*\d+(?:\.\d+)?\s*in\b")
WEIGHS = re.compile(r"\bWeighs\s+(\d{2,4})\s*g\b")
NEG = re.compile(r"\b(?:no|not|without|non|except|doesn.t|does not)\b", re.I)


def gallery_claims(pr, adapter, snap, model, images):
    """Phrases read from the product's own gallery images (fetch-time OCR, `lines` = [[word, conf]]). Three exact headline phrases only, each with every
    word at conf >= MIN_CONF and no negation on the line: 'Single-Port 140W Max' -> out.max_single_port_w; a standalone 'PPS' token -> pd.pps true
    (affirmative only, never false); '18.2 oz 2.95 x 1.02 x 6.50 in' -> phys.weight (the dimension triple is not read: axis order unproven).
    Two images that disagree on one key -> unresolved (unknown), never a pick. The image is part of the maker's page: source stays s1."""
    found = {}
    for im in images:
        for ws in im.get("lines") or []:
            text = " ".join(w for w, _ in ws)
            low = min([c for _, c in ws] or [0])
            if low < MIN_CONF or NEG.search(text):
                continue
            q = f"gallery image {im['src'].rsplit('/', 1)[-1]} OCR: {text}"
            if m := SINGLE.search(text):
                found.setdefault("out.max_single_port_w", []).append((float(m[1]), text, q))
            if PPS.search(text):
                found.setdefault("pd.pps", []).append((True, text, q))
            if m := WEIGHS.search(text):
                found.setdefault("phys.weight", []).append((float(m[1]), text, q))
            if m := WEIGHT.search(text):
                found.setdefault("phys.weight", []).append((round(float(m[1]) * 28.3495, 1), text, q))
    for key, hits in sorted(found.items()):
        vals = {h[0] for h in hits}
        if len(vals) > 1:
            P.emit(pr, adapter, snap, key, P.Unresolved(f"gallery images disagree: {sorted(vals)}"), hits[0][1], "gallery image", model)
        else:
            P.emit(pr, adapter, snap, key, hits[0][0], hits[0][1], "gallery image", model, quote=hits[0][2])


# ---- user manuals (r14 A2-docs): panel-aware OCR (crawler/manualocr.py, two layout passes psm 6 + psm 4) read by a two-read-agreement parser.
PORT_LABEL = re.compile(r"^\W*((?:Type-?\s?C|USB-?\s?C|USB-?\s?A|USB|iP|Micro)[^\d\n:;=]{0,6}[A-Za-z0-9/ ()\-]{0,40}?)\s*(Output|Input)?\b", re.I)
FIRST_V = re.compile(r"(?<![A-Za-z0-9.])\d+(?:\.\d+)?\s*(?:-\s*\d+(?:\.\d+)?\s*)?V\b")
CHUNK = re.compile(r"^(\d+(?:\.\d+)?)(?:\s*[-~]\s*(\d+(?:\.\d+)?))?\s*V((?:\s*/\s*\d+(?:\.\d+)?\s*V)*)\s*[=\-–—~:]{1,3}\s*(\d+(?:\.\d+)?)\s*A\s*(?:\(\s*SCP\s*[)}\]]?)?$", re.I)
PPS_PROTO = re.compile(r"(?i)\b(?:PD\s*3\.[01]|QC\s*\d(?:\.\d)?)[^.\n]{0,40}[,/]\s*PPS\b|\bsupports?\s+PPS\b")
PORT_ID = r"(?:typec|usbc|usba|usb|ip|micro)\d?"
LABEL_OK = re.compile(r"^" + PORT_ID + r"(?:/" + PORT_ID + r")*$")
TIER_W = re.compile(r"\d\s*W\b", re.I)


def _norm_label(lab):
    t = re.sub(r"(?i)\b(?:output|input)\b|\(.*?\)|cable", "", lab)
    t = re.sub(r"[^A-Za-z0-9/+]", "", t).lower()
    t = re.sub(r"(typec|usb[ac]?)([li])(?=/|\+|$)", r"\g<1>1", t)            # Type-Cl / USBI = Type-C1 / USB1 (OCR l / I for 1)
    return t


def _port_count(norm):
    """Distinct ports a row label names ('typec1/typec2' = 2, 'usb1/usb2' = 2, 'usba' = 1)."""
    return len([x for x in norm.split("/") if x])


def parse_ports(text):
    """-> [(label_norm, status, pairs, raw)] one per output port row read in `text` (psm pass). status 'ok' = every chunk parsed, else 'bad'.
    pairs = frozenset of (v_lo, v_hi, amps) per fixed / PPS-range chunk. Rows naming a combination ('Type-C1+Type-C2'), a power tier ('Type-C 30W'),
    an input, a 'Total' row or no port are not port capability rows and are skipped."""
    out, section = [], None
    for ln in text.splitlines():
        ln = ln.strip()
        if not ln:
            continue
        mh = re.match(r"(?i)^\W*(input|output)\W*$", ln)
        if mh:
            section = mh[1].lower()
            continue
        mv = FIRST_V.search(ln)
        ml = PORT_LABEL.match(ln)
        if not (mv and ml) or re.match(r"(?i)^\W*total\b", ln):
            continue
        label = ln[:mv.start()]
        lab = ml[1]
        direction = (ml[2] or ("output" if re.search(r"(?i)\boutput\b", label) else "") or (section or "")).lower()
        if re.search(r"(?i)\binput\b", label) or direction != "output":
            continue
        pre = re.split(r"(?i)\boutput\b", label)[0]            # a '+' after the word Output is OCR noise from the CJK caption ('Type-C1 Output /H470 + 5V')
        if "+" in pre or TIER_W.search(pre) or re.search(r"(?i)wireless|total", label):
            continue
        norm = _norm_label(re.split(r"(?i)\boutput\b", label)[0] or lab)
        if not LABEL_OK.match(norm):            # prose ('USB port, maximum output is 60W'), other-language rows ('Type-C Entree') and the like are not port rows
            continue
        val = ln[mv.start():].replace("|", ";").strip().rstrip(" .|;,")      # a | inside the value is an OCR table-border mark between two pairs
        chunks = [c.strip() for c in re.split(r"[;,]", val) if c.strip()]
        pairs, ok = set(), bool(chunks)
        for c in chunks:
            m = CHUNK.match(c)
            if not m:
                ok = False
                break
            lo, hi, more, amps = float(m[1]), (float(m[2]) if m[2] else None), m[3], float(m[4])
            if hi:                                     # a 3.3-11V range = a PPS span
                pairs.add((lo, hi, amps))
            else:
                for v in [lo] + [float(x) for x in re.findall(r"\d+(?:\.\d+)?", more)]:
                    pairs.add((v, v, amps))
        out.append((norm, "ok" if ok else "bad", frozenset(pairs) if ok else frozenset(), re.sub(r"\s+", " ", ln)[:200]))
    return out


def _agree(reads):
    """>= 2 independent reads (passes x language copies) and all equal -> the value, else None."""
    return reads[0] if len(reads) >= 2 and all(r == reads[0] for r in reads) else None


def _capline(text):
    """-> [(mAh, Wh)] pairs printed on 'Capacity:' lines ('10000mAh/3.7V/37Wh', '5000mAh/14.8V/74Wh(20000mAh/3.7V)', '10000MAh 3.85V 38.5Wh')."""
    out = []
    for m in re.finditer(r"(?im)^\W*(?:Battery\s+)?Capacity\s*[:：]\s*(.+)$", text):
        ln = m[1]
        wh = re.findall(r"(\d+(?:\.\d+)?)\s*Wh\b", ln, re.I)
        mah = mah_figures(ln)
        if len(wh) == 1:
            out.append((tuple(mah), float(wh[0]), ln.strip()))
    return out


def _weight(text):
    out = []
    for m in re.finditer(r"(?im)^\W*(?:Product\s+|Net\s+)?Weight\s*[:：]\s*(?:About\s+|~|=)?\s*(\d{2,4}(?:\.\d)?)\s*g\b(.*)$", text):
        if re.search(r"\d\s*W\s*\)", m[2]):            # '301g (240W)': a weight of another power variant
            continue
        out.append((float(m[1]), m[0].strip()))
    return out


def title_ports(title):
    """Port count the maker's title states ('3 Ports', 'Dual Port', '2C+U'), else None."""
    m = re.search(r"\b(\d)\s*[- ]?ports?\b", title, re.I)
    if m:
        return int(m[1])
    if re.search(r"\bdual[- ]ports?\b", title, re.I):
        return 2
    m = re.search(r"\b(\d)C\s*\+\s*(\d)?U\b", title)
    return int(m[1]) + int(m[2] or 1) if m else None


def manual_claims(pr, adapter, snap, model, title, man, category):
    """Facts from the maker's user-manual 'Product Parameter' block (fetch-time panel-aware OCR of the PDF, crawler/manualocr.py: two layout
    passes, psm 6 + psm 4). The file-name SKU is only a pointer to the PDF; the content must pass an identity gate and every value needs TWO
    independent reads (pass x repeated language copy) that agree. Conflicting or single reads = unresolved, nothing emitted.
    Gate, power banks: a Capacity line carrying the title mAh whose Wh is a cell-level figure (3.4-4.0 Wh per Ah; a 10000mAh/7.4V/74Wh print is
    inconsistent and rejects the manual). Chargers: no capacity line, so the title must carry exactly one W figure, the best port read must equal
    it, and a port count in the title (N Ports, Dual Port, NC+MU) must equal the ports the manual names.
    Per output port row ('Type-C1/Type-C2 Output: 5V/9V/12V/15V=3A; 20V=3.25A', separators the OCR reads as = - ~ accepted): max W = the largest
    V x A; out.max_single_port_w = the largest port, only when EVERY port row is resolved and it equals the title headline W (a title W that is
    a total never matches a smaller port); pd.max_fixed_voltage = highest fixed voltage over the resolved Type-C rows (same gates, best port is a
    Type-C row); pd.pps true only when a port row prints a 3.3-xV range or the protocol list names PPS in >= 2 reads (never false: a fixed list
    omits PPS, the Belkin leaflet rule). Weight ('Product Weight: About 480g'): agreeing reads, never a '(240W)' variant weight."""
    if not man or not (man.get("text") or man.get("text4")):
        return
    texts = [t for t in (man.get("text"), man.get("text4")) if t]
    ms = mah_figures(title)
    src = f"user manual {man['url'].rsplit('/', 1)[-1]} OCR"
    hl = [float(x) for x in re.findall(r"(?<![\d.])(\d+(?:\.\d+)?)\s*W\b", title)]      # one entry per occurrence: a repeated headline figure is not "one figure"

    def add(k, v, raw):
        P.emit(pr, adapter, snap, k, v, raw, "user manual", model, quote=f"{src}: {raw}"[:290])
    rows = [r for t in texts for r in parse_ports(t)]
    by = {}
    for norm, st, pairs, raw in rows:
        by.setdefault(norm, []).append((st, pairs, raw))
    resolved, bad = {}, []
    for norm, copies in by.items():
        good = [c for c in copies if c[0] == "ok"]
        pset = _agree([c[1] for c in good])
        if pset is None or len({c[1] for c in good}) > 1:
            bad.append(norm)
        else:
            resolved[norm] = (pset, good[0][2])
    wmax = {n: round(max(hi * a for lo, hi, a in ps), 1) for n, (ps, _) in resolved.items()}
    best = max(wmax.values()) if wmax else None
    complete = bool(resolved) and not bad
    if category == "power-banks":
        if len(ms) != 1:
            pr.fingerprints["manual"] = "rejected: the title has no single mAh figure (one occurrence required)"
            return
        mah = ms[0]
        caps = [(wh, ln) for mahs, wh, ln in _capline(man.get("text") or "") if mah in mahs and 3.4 * mah / 1000 <= wh <= 4.0 * mah / 1000]
        caps4 = [(wh, ln) for mahs, wh, ln in _capline(man.get("text4") or "") if mah in mahs and 3.4 * mah / 1000 <= wh <= 4.0 * mah / 1000]
        wh = _agree([c[0] for c in caps + caps4])
        if wh is None:
            pr.fingerprints["manual"] = "rejected: no agreeing Capacity line with the title mAh and a cell-level Wh"
            return
        add("cap.energy_wh", wh, (caps + caps4)[0][1])
        gate = True
    else:
        np_ = title_ports(title)
        names = sum(_port_count(n) for n in resolved)
        gate = len(hl) == 1 and not re.search(r"\b\d+\s*W\b.*\b\d+\s*W\b", title) and complete and best == hl[0] and (np_ is None or np_ == names)
        if not gate:
            pr.fingerprints["manual"] = f"rejected: charger gate (title W {sorted(hl)}, best port {best}, ports {names} vs title {np_}, unresolved {bad})"
            return
    if complete and len(hl) == 1 and best == hl[0]:
        raw = " ; ".join(r[1] for r in resolved.values())
        add("out.max_single_port_w", best, raw)
        tc = {n: v for n, v in resolved.items() if n.startswith(("typec", "usbc"))}
        if tc and max(wmax[n] for n in tc) == best:
            vmax = max(lo for ps, _ in tc.values() for lo, hi, a in ps if lo == hi)
            add("pd.max_fixed_voltage", vmax, " ; ".join(v[1] for v in tc.values()))
    else:
        pr.fingerprints["manual_single_port"] = f"not emitted: ports {wmax} unresolved {bad} vs title W {sorted(hl)}"
    # PPS needs agreeing evidence: EVERY read (>= 2 layout passes) must show it, as a 3.3-xV range row or a protocol-list mention
    ev = []
    for t in texts:
        rr = [r for r in parse_ports(t) if r[1] == "ok" and any(lo != hi for lo, hi, a in r[2])]
        ev.append(rr[0][3] if rr else (PPS_PROTO.search(t) or [None])[0])
    if len(ev) >= 2 and all(ev):
        add("pd.pps", True, ev[0])
    elif any(ev):
        pr.fingerprints["manual_pps"] = "not emitted: PPS shown in only one of the OCR reads"
    w = _agree([x[0] for t in texts for x in _weight(t)])
    if w is not None:
        add("phys.weight", w, next(x[1] for t in texts for x in _weight(t)))


class _Baseus:
    id = source_id = category = None
    version, categories = VERSION, None
    brand, brand_name, base = "baseus", "Baseus", BASE
    taken = None         # {model: n pages} filled by discover/parse via the discovery hints (see model_of)

    def __init__(self):
        self.store = C.BlobStore(self.source_id)
        self.adapter = f"{self.id}@{self.version}"

    def keep(self, p):
        return False

    def discover(self, checkpoint, net):
        refs, page, n = [], 1, 0
        while page <= 10:
            r = net.get(f"{self.base}/products.json?limit=250&page={page}", DELAY)
            if not hasattr(r, "status_code") or r.status_code != 200:
                return C.Discovery(refs, False, f"products.json page {page}: {getattr(r, 'status_code', r)}", {"page": page})
            ps = r.json().get("products") or []
            if not ps:
                break
            n += len(ps)
            kept = [p for p in ps if self.keep(p)]
            suf = model_suffixes(kept)
            for p in kept:
                refs.append(C.Ref(self.source_id, p["handle"], f"{self.base}/products/{p['handle']}", {"title": p.get("title"), "model_suffix": suf.get(p["handle"])}))
            page += 1
        return C.Discovery(refs, True, None, {"catalogue": n, "products": len(refs)})

    def fetch(self, ref, prior, net):
        now = time.strftime("%FT%TZ", time.gmtime())
        r = net.get(ref.url, DELAY)
        if r is None or isinstance(r, str) or r.status_code != 200:
            st = r if (r is None or isinstance(r, str)) else r.status_code
            s = C.Snapshot("sha256:", ref, st or "breaker", now, ref.url, {})
            self.store.append(s, self.adapter, ".json.gz")
            return s
        j = net.get(ref.url + ".json", DELAY)
        prod = j.json().get("product") if (hasattr(j, "status_code") and j.status_code == 200) else None
        images = self.gallery(prod, net)
        man = self.manual(prod, net)
        body = json.dumps({"page": r.text, "product": prod, "images": images, "manual": man}).encode()
        s = C.Snapshot(self.store.put(gzip.compress(body, 6, mtime=0), ".json.gz"), ref, 200, now, r.url,
                       {"etag": r.headers.get("ETag"), "last_modified": r.headers.get("Last-Modified")})
        self.store.append(s, self.adapter, ".json.gz")
        return s

    _manuals = None

    def manual_map(self, net):
        """{SKU: pdf url} from the maker's own download-center page (www.baseus.com/pages/download-center; one request per run). The file names
        start with the SKU(s) the manual covers (PPJL000001_PPJL000002_Baseus_Elf..., CCJD-03_0G-Baseus_...: a short token inherits the previous one's stem)."""
        if self._manuals is None:
            self._manuals = {}
            r = net.get(f"{self.base}/pages/download-center", DELAY)
            if hasattr(r, "status_code") and r.status_code == 200:
                for u in set(re.findall(r"https://cdn\.shopify\.com/[^\"'\s<>]+?\.pdf", r.text)):
                    stem = re.split(r"[-_]Baseus", u.rsplit("/", 1)[-1], 1)[0]
                    prev = ""
                    for t in stem.split("_"):
                        t = t.upper()
                        if prev and len(t) < 4:
                            t = prev[:len(prev) - len(t)] + t
                        if t:
                            self._manuals[t] = u
                            prev = t
        return self._manuals

    def manual(self, prod, net):
        """The PDF manual whose file-name SKU is one of the product's variant SKUs, OCR'd at fetch (crawler/manualocr.py: panel-aware, ~500 dpi,
        tesseract psm 6 and psm 4, first two pages): {url, sha256, text, text4}. The file name is only a pointer: parse() accepts the manual's content only when it also names this
        product's capacity (Baseus files the 20000mAh PPADM30 manual under the 10000mAh Adaman2 SKU)."""
        import tempfile
        mm = self.manual_map(net)
        for v in (prod or {}).get("variants") or []:
            u = mm.get((v.get("sku") or "").upper())
            if u:
                break
        else:
            return None
        r = net.get(u, DELAY)
        if not hasattr(r, "status_code") or r.status_code != 200 or not r.content[:4] == b"%PDF":
            return {"url": u, "status": getattr(r, "status_code", str(r))}
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        import manualocr as MO
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "m.pdf"
            f.write_bytes(r.content)
            res = MO.ocr_pdf(f, max_pages=2)
        pages = res["page_texts"]
        return {"url": u, "status": 200, "sha256": hashlib.sha256(r.content).hexdigest(), "ocr_id": "baseus-manual-ocr@2 (" + MO.EXTRACTOR + ")",
                "text": "\n".join(p["passes"].get("psm6", "") for p in pages), "text4": "\n".join(p["passes"].get("psm4", "") for p in pages),
                "panels": [p["panels"] for p in pages], "dpi": [p["dpi"] for p in pages]}

    def gallery(self, prod, net):
        """The product's own gallery images (Shopify product JSON `images`, cdn.shopify.com, same crawl.Net path: robots + 1 req/s), each OCR'd
        once at fetch (tesseract TSV, native resolution, no preprocessing: id OCR_ID) and stored as sha256 + word/confidence lines. The bytes
        are not kept (rebuildable by a re-fetch); parse() stays a pure function of the blob."""
        import tempfile
        from concurrent.futures import ThreadPoolExecutor
        import documents as D
        out, jobs = [], []
        with ThreadPoolExecutor(3) as ex, tempfile.TemporaryDirectory() as td:
            for i, im in enumerate((prod or {}).get("images") or []):
                u = (im.get("src") or "").split("?")[0]
                if not u.startswith("https://cdn.shopify.com/") or (im.get("width") or 9999) < 600:
                    continue
                r = net.get(u, DELAY)
                if not hasattr(r, "status_code") or r.status_code != 200 or not r.content:
                    out.append({"src": u, "status": getattr(r, "status_code", str(r))}); continue
                f = Path(td) / f"{i}.img"
                f.write_bytes(r.content)
                rec = {"src": u, "status": 200, "sha256": hashlib.sha256(r.content).hexdigest(), "ocr_id": OCR_ID}
                out.append(rec)
                jobs.append((rec, ex.submit(_ocr, f)))
            for rec, fut in jobs:
                rec["lines"] = fut.result()
        return out

    def model_of(self, title, skus, suffix):
        ts = title_models(title)
        if len(ts) > 1:
            return None, f"title names several models {sorted(ts)}: ambiguous, the SKU fallback is not used"
        m = next(iter(ts), None)
        if m:
            if suffix is None:
                return None, f"title model {m} is shared by several products that the title cannot separate"
            return (f"{m}-{suffix}" if suffix else m), "title model" + (" + capacity/watts" if suffix else "")
        return sku_model(skus)

    def parse(self, snap, blobs, profile):
        d = json.loads(gzip.decompress(blobs.read(snap.snapshot, ".json.gz")))
        prod = d.get("product") or {}
        pr, key = C.ParseResult(), snap.ref.key
        pr.sources = [G.source(snap, f"Baseus US store page {key}")]
        title = P.clean(prod.get("title")) or snap.ref.hints.get("title") or key
        skus = [(v.get("sku") or "").strip() for v in prod.get("variants") or [] if (v.get("sku") or "").strip()]
        pr.fingerprints = {"raw": snap.snapshot, "title": title, "skus": skus}
        if not prod:
            pr.absences.append({"key": "*", "reason": "no product JSON", "source": "s1"})
            return pr
        model, basis = self.model_of(title, skus, snap.ref.hints.get("model_suffix"))
        if not model:
            pr.absences.append({"key": "*", "reason": f"no model ({basis})", "source": "s1"})
            return pr
        kind = G.charger_kind(title + " " + key.replace("-", " ")) if self.category == "chargers" else None
        if self.category == "chargers" and kind is None:
            pr.absences.append({"key": "*", "reason": f"not a single charger model page ({title[:60]})", "source": "s1"})
            return pr
        gt = [str(v["barcode"]) for v in prod.get("variants") or [] if v.get("barcode") and re.fullmatch(r"\d{12,14}", str(v["barcode"]))]
        pr.identifiers.append(L.ident("mfr_model", model, "model", self.brand))
        pr.aliases.append({"text": title, "kind": "marketing_name"})
        for v in prod.get("variants") or []:
            s = (v.get("sku") or "").strip().upper()
            if s and "+" not in s and s != model.upper():
                pr.identifiers.append(L.ident("mfr_sku", s, "configuration", self.brand, role="alias", variant=v.get("title")))
        for g in dict.fromkeys(gt):
            pr.identifiers.append(L.ident("gtin", g, "package", "GS1", role="alias"))
        v0 = next((v for v in prod.get("variants") or [] if v.get("price")), None)
        if v0 and self.category == "chargers":
            G.emit(pr, self.adapter, snap, model, "id.msrp_us", float(v0["price"]), f"${v0['price']} ({v0.get('sku')}) at fetch", "variant price")
        pr.fingerprints.update({"model_basis": basis, "kind": kind})
        self.title_claims(pr, snap, model, title)
        gallery_claims(pr, self.adapter, snap, model, d.get("images") or [])
        manual_claims(pr, self.adapter, snap, model, title, d.get("manual"), self.category)
        return pr

    def title_claims(self, pr, snap, model, title):
        """Headline figures in the maker's own title: accepted only for out.max_total_w (chargers) and cap.cell_mah (power banks) under claim/mfr-baseus-*@2 (coordinator ruling 2026-12-01): single-model page, exactly one figure of the unit; port counts stay preview."""
        ws = set(re.findall(r"(?<![\d.])(\d+(?:\.\d+)?)\s*W\b", title))
        if self.category == "power-banks":
            ms = mah_figures(title)
            if len(ms) == 1:
                lit = MAH.search(title)[0]
                P.emit(pr, self.adapter, snap, "cap.cell_mah", ms[0], lit, "title", model, quote=f"the one mAh figure in the maker's product title: {title}")
        elif len(ws) == 1 and not re.search(r"\b\d+\s*W\b.*\b\d+\s*W\b", title):
            lit = re.search(r"(?<![\d.])\d+(?:\.\d+)?\s*W\b", title)[0]
            P.emit(pr, self.adapter, snap, "out.max_total_w", P.fnum(next(iter(ws))), lit, "title", model, quote=f"the one W figure in the maker's product title: {title}")
            m = re.search(r"\b(\d)C\s*\+\s*(\d)?U\b|\b(\d)C\b(?!\s*\+)", title)
            if m and not re.search(r"cable|retractable", title, re.I):
                c, a = int(m[1] or m[3]), (int(m[2] or 1) if m[1] else 0)
                for k, v in (("out.usb_c_count", c), ("out.usb_a_count", a), ("out.port_count", c + a)):
                    P.emit(pr, self.adapter, snap, k, v, title, "title", model, quote="port code in the product title (NC+MU = N USB-C + M USB-A)")


class BaseusChargers(_Baseus):
    id, source_id, category, categories = "baseus_chargers", "baseus-us-chargers", "chargers", {"chargers"}

    def keep(self, p):
        t = p.get("title") or ""
        return p.get("product_type") == "Chargers" and not COMBO.search(t) and not CHG_NOT.search(t)


class BaseusPowerbanks(_Baseus):
    id, source_id, category, categories = "baseus_powerbanks", "baseus-us-powerbanks", "power-banks", {"power-banks"}

    def keep(self, p):
        t = p.get("title") or ""
        return p.get("product_type") == "Power Banks" and not COMBO.search(t) and not PB_NOT.search(t)


CLASSES = (BaseusChargers, BaseusPowerbanks)

if __name__ == "__main__":
    which = {c.source_id: c for c in CLASSES}
    if len(sys.argv) < 2 or sys.argv[1] not in which:
        raise SystemExit("usage: baseus_store.py <" + "|".join(which) + "> discover|fetch|parse|run")
    _run.main(which[sys.argv.pop(1)]())
