#!/usr/bin/env python3
"""Philips Hue + WiZ (Signify) US smart-bulb adapters v1 (contract ARCHITECTURE 15.5), category light-bulbs. A2-hue r13 (owner priority).

Hosts    : www.philips-hue.com, www.wizconnected.com (data/source-policy.yaml: kind maker, crawl agent; robots.txt + the Signify Terms of Use
           re-read through crawl.Net 2026-11-27 before any other request: Hue robots `User-agent: *` disallows /WTB, /Export and /<locale>-new
           only; WiZ robots Allow /; terms (January 2019, identical on both hosts) have no robot / scraping / automated-access clause, only
           'no unreasonably or disproportionately large load'). Every GET goes through crawl.Net (robots + Crawl-delay per hop), DELAY 1.5 s.
discover : ONE request per host: /en-us.catalog-sitemap.xml (the US product catalogue the sitemap index lists) -> /en-us/p/<slug>/<id>.
           Kept: single-bulb pages (slug names a bulb / spotlight / candle / filament / globe / edison shape). Dropped and counted in the
           checkpoint: multi-packs (-2-pack, 4pack, -x2 ...: a pack is a package of a model, never a bulb of its own; packs are not fetched),
           starter kits, bundles, fixtures, lamps, strips, string lights, accessories.
fetch    : the SSR product page, stored gzip-compressed (.html.gz), one request per ref.
parse    : pure over the stored page. Hue: the <section><h3>group</h3><dl><dt>label</dt><dd>value</dd> spec table + the 'highlights' list.
           WiZ: the specificationList entries {specificationName, valueList, unit} + highlights.
Rules (research/light-bulbs/spec-profile.yaml; identity research/light-bulbs/identity.md):
  - identity: mfr_model = the page's 'Material number (12NC)' row verbatim (12 digits, the 1-pack material number), issuer philips (Hue) /
    wiz (WiZ). A page whose 12NC is listed VERBATIM in the additional_model_information of exactly ONE same-brand ENERGY STAR filing binds to
    that filing's model string instead (ES_BIND, generated from the stored ENERGY STAR snapshot by `python3 -I signify_bulbs.py bind`; the
    12NC is kept as alias x_signify_12nc). Nothing else binds: the 12NC's first 10 digits equal to an ES model number is a stem PROPOSAL
    (category.yaml stem), never a merge; WiZ EOC order codes are aliases only (one EOC is listed on several ES filings). GTIN/UPC = package alias.
  - WHITE output -> ONE light.lumens claim per page, always with lumens_basis and, when the maker states it, cct_k (a key holding two
    different values on different bases resolves to unknown, scripts/resolve.py). Priority, most specific first:
      1 the highest 'Lumen output at 4000K' / 'at 2700K' / 'Lumen @4000K' row (Hue) -> maker_rated + that cct_k (all pairs -> light.lumens_by_cct);
      2 'Max lumen output' style rows -> maker_max;
      3 'Lumen output' (Hue), 'Rated luminous flux' (WiZ) -> maker_rated (+ cct_k from '800 lm @ 4000K');
      4 highlight 'Up to N lumen(s)' / 'Up to N @ 2700K lumens' -> maker_up_to (+ cct_k when printed). Shown, never a preset gate.
    The figures not chosen are kept in fingerprints.lumen_candidates (and the stored page), never as claims.
    'Lumen output bulb included' (kits), 'Total lumen output' (disagrees with the per-CCT rows on the same page) and 'Nominal luminous flux'
    (WiZ duplicate of Rated) are not written. TRAP: Hue 'CCT max lumen output: 4,000' is the colour temperature (K) of the maximum, not lumens.
    'Lumen output: 800 lm @ 4000K' carries that CCT. The same figure printed twice on one page is one claim.
  - FULL-COLOUR output -> light.lumens_color_max ONLY from a row or highlight that names colour output explicitly (COLOR_LUMEN_RX:
    'lumen(s) ... in colour' / 'colour lumen output'). Never derived from white lumens, never from 'White and color light'. On 2026-11-27
    no US Hue or WiZ bulb page printed one (see the report): the key stays empty, the rule is here so a page that starts printing it is read.
  - smart.color: Hue 'Light output' / WiZ 'Light Color Category': colour wording -> full_color; 'warm to cool' / 'tunable' -> tunable_white;
    'white' / 'soft warm white' alone -> fixed_white. smart.connected true (every page is a smart bulb). smart.protocols from
    'Communication protocol' (Bluetooth / Zigbee / WiFi; 'Matter' only from the protocol row, never from the 3rd-party list).
  - light.cct_min_k / cct_max_k from 'Color temperature' 'A-B K' (a single 'N K' -> light.cct_k). CRI only a plain number (">=80" -> raw
    only, no value: a bound is not a rating). power.watts from 'Power' / 'Rated power' / 'Wattage' (W); power.equiv_watts from 'Wattage
    equivalent' or the WiZ slug '60w' is NOT used (page rows only). form.shape / form.base when the value is in the profile enum.
Usage    : python3 -I crawler/adapters/signify_bulbs.py hue|wiz discover|fetch|parse|run ;  python3 -I crawler/adapters/signify_bulbs.py bind
"""
import gzip, html as H, json, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import _contract as C
import _run
try:
    from _signify_es import ES_BIND          # generated by `bind` (pure data); absent = nothing binds
except ImportError:                          # pragma: no cover
    ES_BIND = {}

VERSION = 1
DELAY = 1.5
STAGE = "html_table"
CATEGORIES = {"light-bulbs"}

BULB_RX = re.compile(r"bulb|spotlight|candle|filament|globe|edison|a19|a21|br30|par38|par16|gu10", re.I)
DROP_RX = re.compile(r"(\d+-?pack|-x\d+$|pack-|starter-kit|bundle|lamp-for|table-lamp|pendant|cord|string-light|festavia|strip|fixture|"
                     r"downlight|holder|perifo|bridge|switch|dimmer|sensor|camera|plug|accessor|wizmote|button)", re.I)
COLOR_LUMEN_RX = re.compile(r"(lumens?\b[^.;|]{0,40}\b(in|at full|full)[ -]colou?r|colou?r(ed)? (light )?(lumen|brightness|output|luminous))", re.I)
SHAPES = {"a19", "a21", "a23", "a15", "br30", "br40", "br20", "r20", "par16", "par20", "par30", "par30s", "par30l", "par38", "mr16", "g25", "g40",
          "b10", "b11", "b13", "ba10", "c7", "c9", "st19", "st64", "t8"}
BASES = {"e26", "e12", "e17", "e11", "gu10", "gu24", "g9", "gx53"}


def clean(s):
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", str(s or "")))).strip()


def num(s):
    m = re.fullmatch(r"\s*([0-9][0-9,]*(?:\.\d+)?)\s*(lm|lumens?|w|k|kelvin|year\(s\)|years?|h|hours?)?\s*", str(s or ""), re.I)
    if not m:
        return None
    v = float(m.group(1).replace(",", ""))
    return int(v) if v == int(v) else v


def slug_of(url):
    p = url.rstrip("/").split("/")
    return p[-2] if len(p) >= 2 else ""


def keep(url):
    s = slug_of(url)
    return bool(BULB_RX.search(s)) and not DROP_RX.search(s)


# ---------------------------------------------------------------- page readers (pure)
def hue_rows(page):
    """[(group, label, value)] from the Hue spec table; first occurrence of a label wins (the bulb section repeats some in inches)."""
    out, seen = [], set()
    for grp, body in re.findall(r"<section><h3>(.*?)</h3>(.*?)</section>", page, re.S):
        for dt, dd in re.findall(r"<dt>(.*?)</dt>\s*<dd>(.*?)</dd>", body, re.S):
            lab = clean(dt)
            if lab and lab not in seen:
                seen.add(lab); out.append((clean(grp), lab, clean(dd)))
    return out


def _js_str(s):
    try:
        return json.loads('"' + s + '"')
    except ValueError:
        return s


def wiz_rows(page):
    out, seen = [], set()
    for k, vals, unit in re.findall(r'specificationName:"((?:[^"\\]|\\.)*)",valueList:\[([^\]]*)\],unit:"((?:[^"\\]|\\.)*)"', page):
        lab = clean(_js_str(k))
        v = ", ".join(clean(_js_str(x)) for x in re.findall(r'"((?:[^"\\]|\\.)*)"', vals))
        u = clean(_js_str(unit))
        if lab and lab not in seen:
            seen.add(lab); out.append(("", lab, f"{v} {u}".strip()))
    return out


def highlights(page):
    """The page's own product's highlights: the first highlights:[...] list in the SSR state (related products follow later)."""
    m = re.search(r"highlights:\[(.*?)\]", page, re.S)
    return [clean(_js_str(t)) for t in re.findall(r'text:"((?:[^"\\]|\\.)*)"', m.group(1))] if m else []


def page_title(page):
    m = re.search(r"<title>(.*?)</title>", page, re.S)
    return re.sub(r"\s*\|\s*(Philips Hue|WiZ).*$", "", clean(m.group(1)), flags=re.I) if m else None


def protocols(v):
    t = v.lower()
    out = set()
    if "bluetooth" in t:
        out.add("bluetooth")
    if "zigbee" in t:
        out.add("zigbee")
    if re.search(r"wi-?fi", t):
        out.add("wifi")
    if "thread" in t:
        out.add("thread")
    if "matter" in t:
        out.add("matter")
    return sorted(out) or None


def color_class(v):
    t = v.lower()
    if re.search(r"colou?r light|full colou?r|million colou?rs|\brgb", t):
        return "full_color"
    if re.search(r"warm (white )?to cool|tunable|cool to warm|ambiance", t):
        return "tunable_white"
    if re.fullmatch(r"(soft )?(warm )?white( light)?", t.strip()):
        return "fixed_white"
    return None


def slug_contradicts(url, shape):
    """The page's own URL slug names a different shape than its spec row (Hue 'filament-g40-globe' page whose Form factor row says G25):
    the page contradicts itself, so form.shape is not written (raw stays in the snapshot)."""
    named = {s for s in re.split(r"[-_]", slug_of(url).lower()) if s in SHAPES}
    return bool(named) and shape.lower().replace(" ", "") not in named


class _Signify:
    brand = None
    source_label = None

    def __init__(self):
        self.store = C.BlobStore(self.source_id)

    @property
    def adapter(self):
        return f"{self.id}@{self.version}"

    def discover(self, checkpoint, net):
        r = net.get(self.catalog, DELAY)
        if not hasattr(r, "status_code") or r.status_code != 200:
            return C.Discovery([], False, f"catalog sitemap {getattr(r, 'status_code', r)}", checkpoint or {})
        urls = sorted(set(re.findall(r"<loc>\s*(https://[^<\s]+/en-us/p/[^<\s]+)\s*</loc>", r.text)))
        kept = [u for u in urls if keep(u)]
        refs = [C.Ref(self.source_id, slug_of(u) + "--" + u.rstrip("/").rsplit("/", 1)[1], u, {"slug": slug_of(u)}) for u in kept]
        packs = sum(1 for u in urls if BULB_RX.search(slug_of(u)) and re.search(r"\d+-?pack|-x\d+$", slug_of(u), re.I))
        return C.Discovery(refs, True, None, {"catalog_urls": len(urls), "bulb_pages": len(refs), "pack_pages_skipped": packs,
                                              "other_pages_skipped": len(urls) - len(refs) - packs})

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

    def rows(self, page):
        raise NotImplementedError

    def parse_page(self, snap, page):
        pr, obs = C.ParseResult(), snap.fetched_at
        rows = self.rows(page)
        rd = {lab: v for _, lab, v in rows}
        nc = re.sub(r"\s", "", rd.get("Material number (12NC)", ""))
        if not re.fullmatch(r"\d{12}", nc):
            pr.absences.append({"key": "*", "reason": "no 12-digit Material number (12NC) row: not a single-product page", "source": "s1"})
            pr.fingerprints = {"rows": len(rows), "no_12nc": True}
            return pr
        bound = ES_BIND.get((self.brand, nc))
        model = bound or nc
        title = page_title(page)
        pr.sources = [{"id": "s1", "url": snap.ref.url, "label": f"{self.source_label} product page {nc}", "source_id": self.source_id,
                       "tier": "manufacturer", "retrieved_at": obs, "snapshot": snap.snapshot}]
        pr.identifiers.append({"scheme": "mfr_model", "value": model, "value_raw": model, "issuer": self.brand, "market": "US",
                               "package_level": "model", "role": "key", "sources": ["s1"]})
        pr.identifiers.append({"scheme": "x_signify_12nc", "value": nc, "value_raw": nc, "issuer": "signify", "sources": ["s1"]})
        upc = re.sub(r"\s", "", rd.get("EAN/UPC - product") or rd.get("EAN") or "")
        if re.fullmatch(r"\d{12,14}", upc):
            pr.identifiers.append({"scheme": "gtin", "value": upc.zfill(14), "value_raw": upc, "issuer": "GS1", "package_level": "package",
                                   "role": "alias", "sources": ["s1"]})
        if title:
            pr.aliases.append({"text": title[:120], "kind": "marketing_name", "source": "s1", "observed_at": obs})
        for lab, kind in (("Product title", "model_variant"), ("EOC", "model_variant")):      # maker catalogue title / order code (pack-level)
            if rd.get(lab):
                pr.aliases.append({"text": rd[lab][:80], "kind": kind, "source": "s1", "observed_at": obs})
        loc = {"page": snap.ref.url, "x_signify_12nc": nc}
        used, seen = set(), set()

        def emit(key, value, unit, raw, cond=None, lab=None):
            if lab:
                used.add(lab)
            if (key, json.dumps(value), json.dumps(cond, sort_keys=True)) in seen:
                return                                   # the same figure printed twice (GU10 'Lumen @4000K' + 'Lumen output 450 lm @ 4000K')
            seen.add((key, json.dumps(value), json.dumps(cond, sort_keys=True)))
            pr.claims.append(C.claim(model, key, value, unit, raw, "s1", self.adapter, STAGE, obs, dict(loc, row=lab or key), raw, conditions=cond))

        # White output: every stated figure is a CANDIDATE; ONE becomes light.lumens (scripts/resolve.py makes a key with two different values
        # on different bases 'unknown', so several page figures would blank the brightness column). Priority (most specific first):
        #   1 the highest 'Lumen output at N K' row (maker_rated + its cct_k; every per-CCT pair also goes to light.lumens_by_cct),
        #   2 'Max lumen output' (maker_max), 3 'Lumen output' / 'Rated luminous flux' (maker_rated, + cct_k when '@ N K' is printed),
        #   4 the 'Up to N lumens' highlight (maker_up_to, + cct_k when printed).
        # The figures not chosen stay in the stored page and in fingerprints.lumen_candidates (raw), never as claims.
        by_cct, cands = [], []
        for _, lab, v in rows:
            ll = lab.lower()
            m = re.fullmatch(r"lumen(?: output at| ?@) ?(\d{4,5}) ?k", ll)
            if m and num(v) is not None:
                used.add(lab)
                by_cct.append({"cct_k": int(m.group(1)), "lumens": num(v), "raw": f"{lab}: {v}", "lab": lab})
            elif re.fullmatch(r"max(imum)?\.? lumen output|max(imum)? luminous flux", ll) and num(v) is not None:
                used.add(lab)
                cands.append((2, num(v), {"lumens_basis": "maker_max"}, f"{lab}: {v}", lab))
            elif ll in ("lumen output", "rated luminous flux") and (mv := re.fullmatch(r"([\d,]+)\s*(?:lm|lumens?)?(?:\s*@\s*(\d{4,5})\s*K)?", v.strip(), re.I)):
                used.add(lab)
                cond = {"lumens_basis": "maker_rated"}
                if mv.group(2):
                    cond["cct_k"] = int(mv.group(2))
                cands.append((3, int(mv.group(1).replace(",", "")), cond, f"{lab}: {v}", lab))
            elif COLOR_LUMEN_RX.search(lab) and num(v) is not None:
                emit("light.lumens_color_max", num(v), "lm", f"{lab}: {v}", {"lumens_basis": "maker_rated"}, lab)
        if by_cct:
            top = max(by_cct, key=lambda x: (x["lumens"], x["cct_k"]))
            cands.append((1, top["lumens"], {"cct_k": top["cct_k"], "lumens_basis": "maker_rated"}, top["raw"], top["lab"]))
        uniq = {(x["cct_k"], x["lumens"]) for x in by_cct}
        if len(uniq) >= 2:
            pairs = [{"cct_k": c, "lumens": l} for c, l in sorted(uniq)]
            emit("light.lumens_by_cct", pairs, None, "; ".join(x["raw"] for x in sorted(by_cct, key=lambda x: x["cct_k"])))
        for h in highlights(page):
            if COLOR_LUMEN_RX.search(h):
                m = re.search(r"(\d[\d,]*)\s*(lm|lumens?)", h, re.I)
                if m:
                    emit("light.lumens_color_max", int(m.group(1).replace(",", "")), "lm", f"highlight: {h}", {"lumens_basis": "maker_up_to"})
                continue
            m = re.fullmatch(r"up to (\d[\d,]*)(?: ?@ ?(\d{4,5}) ?k)? ?(?:lm|lumens?)\*?", h.strip(), re.I)
            if m:
                cond = {"lumens_basis": "maker_up_to"}
                if m.group(2):
                    cond["cct_k"] = int(m.group(2))
                cands.append((4, int(m.group(1).replace(",", "")), cond, f"highlight: {h}", None))
        cands.sort(key=lambda x: (x[0], -x[1]))
        if cands:
            _, val, cond, raw, lab = cands[0]
            emit("light.lumens", val, "lm", raw, cond, lab)
        for _, lab, v in rows:
            ll = lab.lower()
            if ll in ("light output", "light color category"):
                c = color_class(v)
                if c:
                    emit("smart.color", c, None, f"{lab}: {v}", None, lab)
            elif ll == "color temperature":
                m = re.fullmatch(r"(\d{4,5})\s*-\s*(\d{4,5})\s*k", v.strip(), re.I)
                if m:
                    emit("light.cct_min_k", int(m.group(1)), "K", f"{lab}: {v}", None, lab)
                    emit("light.cct_max_k", int(m.group(2)), "K", f"{lab}: {v}", None, lab)
                elif num(v) is not None:
                    emit("light.cct_k", num(v), "K", f"{lab}: {v}", None, lab)
            elif ll == "color rendering index (cri)" and num(v) is not None:
                emit("light.cri", num(v), None, f"{lab}: {v}", None, lab)
            elif ll in ("power", "rated power", "wattage") and num(v) is not None and "power.watts" not in {c["key"] for c in pr.claims}:
                emit("power.watts", num(v), "W", f"{lab}: {v}", None, lab)
            elif ll == "wattage equivalent" and num(v) is not None:
                emit("power.equiv_watts", num(v), "W", f"{lab}: {v}", None, lab)
            elif ll == "standby power consumption" and num(v) is not None:
                emit("power.standby_w", num(v), "W", f"{lab}: {v}", None, lab)
            elif ll == "power factor" and num(v) is not None:
                emit("power.power_factor", num(v), None, f"{lab}: {v}", None, lab)
            elif ll in ("form factor", "lamp shape", "bulb shape type") and v.lower().replace(" ", "") in SHAPES and not slug_contradicts(snap.ref.url, v):
                emit("form.shape", v.lower().replace(" ", ""), None, f"{lab}: {v}", None, lab)
            elif ll in ("fitting/cap", "socket") and v.lower() in BASES:
                emit("form.base", v.lower(), None, f"{lab}: {v}", None, lab)
            elif ll == "communication protocol" and protocols(v):
                emit("smart.protocols", protocols(v), None, f"{lab}: {v}", None, lab)
            elif ll in ("nominal lifetime", "rated lifetime") and num(v) is not None and "life.rated_h" not in {c["key"] for c in pr.claims}:
                emit("life.rated_h", num(v), "h", f"{lab}: {v}", None, lab)
            elif ll == "warranty" and num(v) is not None:
                emit("life.warranty_years", num(v), "yr", f"{lab}: {v}", None, lab)
            elif ll == "dimmable" and v.lower() in ("yes", "no"):
                emit("ctl.dimmable", v.lower() == "yes", None, f"{lab}: {v}", None, lab)
            elif ll == "luminous efficacy (lm/w)" and num(v) is not None:
                emit("light.efficacy_lm_w", num(v), "lm/W", f"{lab}: {v}", None, lab)
        emit("smart.connected", True, None, f"{self.source_label} smart bulb product page")
        pr.fingerprints = {"raw": snap.snapshot, "model": model, "x_signify_12nc": nc, "es_bound": bool(bound), "rows": len(rows),
                           "lumen_candidates": [[c[0], c[1], c[2], c[3]] for c in cands],
                           "highlights": highlights(page)[:6],
                           "unmapped": {lab: v[:80] for _, lab, v in rows if lab not in used and re.search(r"lumen|lm|colou?r|bright", lab, re.I)}}
        return pr


class HueBulbs(_Signify):
    id, version, source_id, categories = "hue_bulbs", VERSION, "philips-hue-us-bulbs", CATEGORIES
    brand, source_label = "philips", "Philips Hue US"
    catalog = "https://www.philips-hue.com/en-us.catalog-sitemap.xml"

    def rows(self, page):
        return hue_rows(page)


class WizBulbs(_Signify):
    id, version, source_id, categories = "wiz_bulbs", VERSION, "wiz-us-bulbs", CATEGORIES
    brand, source_label = "wiz", "WiZ US"
    catalog = "https://www.wizconnected.com/en-us.catalog-sitemap.xml"

    def rows(self, page):
        return wiz_rows(page)


# ---------------------------------------------------------------- ES binding table (offline, from stored ENERGY STAR parse results)
ES_FOLD = {"philips_hue": "philips", "phillips": "philips"}


def build_bind(es_parsed_dir):
    """{(brand, 12NC): ES model} for every 12-digit 12NC that exactly ONE same-brand ES filing lists as a model_variant alias."""
    hits = {}
    for p in sorted(Path(es_parsed_dir).glob("*.json")):
        r = json.loads(p.read_text()).get("result") or {}
        key = next((i for i in r.get("identifiers", []) if i.get("role") == "key" and i.get("scheme") == "mfr_model"), None)
        if not key:
            continue
        brand = ES_FOLD.get(key["issuer"], key["issuer"])
        if brand not in ("philips", "wiz"):
            continue
        for a in r.get("aliases", []):
            if a.get("kind") == "model_variant" and re.fullmatch(r"\d{12}", a["text"]):
                hits.setdefault((brand, a["text"]), set()).add(key["value"])
    return {k: sorted(v)[0] for k, v in sorted(hits.items()) if len(v) == 1}


def write_bind():
    es = C.ROOT / "raw" / "energystar-light-bulbs" / "parsed"
    b = build_bind(es)
    lines = ['"""GENERATED by `python3 -I crawler/adapters/signify_bulbs.py bind` from raw/energystar-light-bulbs/parsed (energystar_bulbs@1).',
             "(brand, 12NC) -> ENERGY STAR model, only where exactly one same-brand ES filing lists that 12NC verbatim. Do not edit by hand.\"\"\"",
             "ES_BIND = {"]
    lines += [f"    ({k[0]!r}, {k[1]!r}): {v!r}," for k, v in sorted(b.items())]
    lines.append("}")
    (Path(__file__).parent / "_signify_es.py").write_text("\n".join(lines) + "\n")
    print(f"bind: {len(b)} 12NCs")


if __name__ == "__main__":
    if sys.argv[1:2] == ["bind"]:
        write_bind()
    else:
        which = sys.argv.pop(1)
        _run.main({"hue": HueBulbs, "wiz": WizBulbs}[which]())
