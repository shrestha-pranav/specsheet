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

VERSION = 1
OCR_ID = "baseus-gallery-ocr@1"       # tesseract --psm 3 TSV on the downloaded gallery image, native resolution
DELAY = 1.0
BASE = "https://www.baseus.com"
TITLE_MODEL = re.compile(r"(?<![A-Za-z0-9])([A-Z]{2}\d{2}[A-Z]?)(?![A-Za-z0-9])")
COMBO = re.compile(r"\s\+\s|bundle|combo|\b\d[- ]?pack\b|\bset\b|gift|refurb|\bkit\b", re.I)
CHG_NOT = re.compile(r"wireless|magsafe|magnetic|\bqi2?\b|power ?bank|portable charger|stand\b|\bpad\b|\bcar\b|cable\b|retractable usb|watch|earbud|airpods", re.I)
PB_NOT = re.compile(r"power station|wireless charger|charging station", re.I)
LABEL_SKU = re.compile(r"^(.*[A-Z0-9])[- ]?(\d{2}|[A-Z]\d)$")


def title_model(title):
    t = {m for m in TITLE_MODEL.findall(title or "")}
    return t.pop() if len(t) == 1 else None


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
    m = re.search(r"(\d{1,2}[, ]?\d{3})\s*mAh", title or "", re.I)
    return int(re.sub(r"\D", "", m[1])) if m else None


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


VOLT_AMP = re.compile(r"(\d+(?:\.\d+)?)\s*V\s*=\s*(\d+(?:\.\d+)?)\s*A", re.I)
PPS_RANGE = re.compile(r"\b3\.3\s*[-~]\s*\d+(?:\.\d+)?\s*V\s*[=⎓-]+\s*\d+(?:\.\d+)?\s*A|\bPPS\b")


def manual_claims(pr, adapter, snap, model, title, man):
    """Facts from the maker's user-manual 'Product Specification' block (fetch-time OCR of the PDF). Gate: the manual must carry the page title's
    capacity ('10000mAh/7.4V/74Wh' on the Capacity line, the same mAh as the title; a title without one reads nothing) -- file-name SKU alone is
    never identity. Per output port ('Type-C Output: 5V=3A; 9V=3A; 20V=1.5A') the port's max W = the largest V x A pair; out.max_single_port_w =
    the largest port; pd.pps true only when a port line prints a 3.3-xV range or 'PPS' (never false). Capacity line -> cap.cell_mah / cap.energy_wh;
    weight line ('About 480g') -> phys.weight. Anything unparsable is silently not read."""
    if not man or not man.get("text"):
        return
    ms = {int(re.sub(r"\D", "", x)) for x in re.findall(r"(\d{1,2}[, ]?\d{3})\s*mAh", title, re.I)}
    text = man["text"]
    cap = re.search(r"(?im)^\s*(?:Battery\s+)?Capacity\s*[:：]\s*(\d{1,2}[, ]?\d{3})\s*mAh\s*/\s*(\d+(?:\.\d+)?)\s*V\s*/\s*(\d+(?:\.\d+)?)\s*Wh", text)
    if len(ms) != 1 or not cap or int(re.sub(r"\D", "", cap[1])) not in ms:
        pr.fingerprints["manual"] = "rejected: capacity line missing or different from the title"
        return
    src = f"user manual {man['url'].rsplit('/', 1)[-1]} OCR"
    def add(k, v, raw):
        P.emit(pr, adapter, snap, k, v, raw, "user manual", model, quote=f"{src}: {raw}"[:290])
    mah, volt, wh = int(re.sub(r"\D", "", cap[1])), float(cap[2]), float(cap[3])
    if abs(volt * mah / 1000 - wh) <= 0.06 * wh:                # the printed Wh must equal V x Ah (OCR digit guard)
        if volt < 5:                                   # a series pack ('10000mAh/7.4V/74Wh' = 2S) is not a 3.6 V cell figure (the Anker A1657 rule): Wh only
            add("cap.cell_mah", mah, cap[0].strip())
        add("cap.energy_wh", wh, cap[0].strip())
    ports = []
    for m in re.finditer(r"(?im)^\s*((?:Type-?C|USB-?C|USB-?A|USB\s?\d?)[^:\n]{0,12})\s*Output\s*[:：]\s*(.+)$", text):
        chunks = [c.strip() for c in re.split(r"[;,]", m[2].rstrip(". ")) if c.strip()]
        pairs = [VOLT_AMP.fullmatch(c) for c in chunks]
        pps = bool(PPS_RANGE.search(m[2]))
        if not chunks or not all(pairs):          # one misread chunk ('5 Ve3A', '12V-2.5A') = the whole line is unreadable: fail closed
            ports.append((m[0].strip(), None, pps))
        else:
            ports.append((m[0].strip(), max(float(x[1]) * float(x[2]) for x in pairs), pps))
    if ports:
        raw = " ; ".join(p[0] for p in ports)
        ws = [p[1] for p in ports]
        hl = {float(x) for x in re.findall(r"(?<![\d.])(\d+(?:\.\d+)?)\s*W\b", title)}
        if None not in ws and len(hl) == 1 and round(max(ws), 1) == next(iter(hl)):     # complete read AND the best port equals the title's headline W
            add("out.max_single_port_w", round(max(ws), 1), raw)
        else:
            pr.fingerprints["manual_single_port"] = f"not emitted: ports {ws} vs title W {sorted(hl)}"
        if any(p[2] for p in ports):
            add("pd.pps", True, next(p[0] for p in ports if p[2]))
    w = re.search(r"(?im)^\s*Product\s+Weight\s*[:：]\s*(?:About\s+)?(\d{2,4})\s*g\b", text)
    if w:
        add("phys.weight", float(w[1]), w[0].strip())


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
        """The PDF manual whose file-name SKU is one of the product's variant SKUs, OCR'd at fetch (pdftoppm 200 dpi + tesseract psm 3, English
        pages included): {url, sha256, text}. The file name is only a pointer: parse() accepts the manual's content only when it also names this
        product's capacity (Baseus files the 20000mAh PPADM30 manual under the 10000mAh Adaman2 SKU)."""
        import subprocess, tempfile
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
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "m.pdf"
            f.write_bytes(r.content)
            subprocess.run(["pdftoppm", "-q", "-r", "200", "-f", "1", "-l", "2", "-png", str(f), f"{td}/p"], capture_output=True, timeout=300)
            text = ""
            for png in sorted(Path(td).glob("p*.png")):
                text += subprocess.run(["tesseract", str(png), "-", "-l", "eng", "--psm", "3"], capture_output=True, timeout=300).stdout.decode("utf-8", "replace") + "\n"
        return {"url": u, "status": 200, "sha256": hashlib.sha256(r.content).hexdigest(), "ocr_id": "baseus-manual-ocr@1", "text": text}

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
        m = title_model(title)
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
        manual_claims(pr, self.adapter, snap, model, title, d.get("manual"))
        return pr

    def title_claims(self, pr, snap, model, title):
        """Headline figures in the maker's own title: accepted only for out.max_total_w (chargers) and cap.cell_mah (power banks) under claim/mfr-baseus-*@2 (coordinator ruling 2026-12-01): single-model page, exactly one figure of the unit; port counts stay preview."""
        ws = set(re.findall(r"(?<![\d.])(\d+(?:\.\d+)?)\s*W\b", title))
        if self.category == "power-banks":
            ms = {int(re.sub(r"\D", "", x)) for x in re.findall(r"(\d{1,2}[, ]?\d{3})\s*mAh", title, re.I)}
            if len(ms) == 1:
                lit = re.search(r"\d{1,2}[, ]?\d{3}\s*mAh", title, re.I)[0]
                P.emit(pr, self.adapter, snap, "cap.cell_mah", ms.pop(), lit, "title", model, quote=f"the one mAh figure in the maker's product title: {title}")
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
