#!/usr/bin/env python3
"""Lexar SSD adapter v1 (A2-ssd r27, 2026-12-19), category ssds. Source = www.lexar.com/global/ (Nuxt static site).

robots  : https://www.lexar.com/robots.txt returns the SPA 404 page (no robots file = no restrictions); /global/sitemap.xml is public.
discover : /global/sitemap.xml (1 request) -> /global/products/<slug> URLs whose slug names an SSD (NVMe / SATA / Portable-SSD / PLAY / NQ / NM / ARES / THOR),
           minus enclosures, hubs, memory, JumpDrive flash drives. One Ref per product page (one model family, several capacities).
fetch    : the product HTML is an empty Nuxt shell; the data is `_nuxt/static/<build>/products/<slug>/payload.js` (named by the page's state.js script).
           2 requests per product (page, payload); the payload is stored gzip (.js.gz). 1 req/s.
parse    : pure Python (no node). The payload is `__NUXT_JSONP__(path, (function(a,b,..){return {data:[..]}}(args)))`; it is converted to JSON by
           substituting the parameter values (js_payload). pageBase.argsData = [{name,value}] (Capacities, Form Factor, Interface, Speed, TBW, MTBF,
           Warranty, temperatures...), pageBase.numberData = [{region, data:[{capacity, part}]}] = the maker's part number per capacity and region.
           configuration = part number (LNM790X004T-RNNNU); model = the stem before the capacity token (LNM790X). Region suffix U = North America,
           G = Global: both kept as separate configurations (same hardware, different SKU).
Traps    : Speed/TBW cells hold per-capacity blocks ('512GB: ..., 1TB: ...') or one figure for all: split by capacity label, never spread a
           block over capacities it does not name. IOPS carry no queue depth -> not mapped. DRAM / HMB / controller are printed on NO Lexar page
           checked (selling points say '3D TLC NAND' and '12nm Controller'): no hw.dram_type claim is made from silence. nand_type is taken from the
           maker's own selling-point title only.
"""
import gzip, json, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import _contract as C
import _ssd as S
import _lt as L
import _run

ID, VERSION, SOURCE = "lexar_ssd", 1, "lexar-us-ssd"
CATEGORIES = {"ssds"}
ADAPTER = f"{ID}@{VERSION}"
BASE = "https://www.lexar.com"
SITEMAP = BASE + "/global/sitemap.xml"
DELAY = 1.0
LOC = re.compile(r"<loc>(https://www\.lexar\.com/global/products/([^<]+))</loc>")
KEEP = re.compile(r"SSD|NVMe", re.I)
DROP = re.compile(r"Enclosure|Hub|Memory|JumpDrive|Workflow|Hard-Drive|DDR|Card", re.I)
STATE = re.compile(r'src="(/global/_nuxt/static/\d+/products/[^"]+/)state\.js"')
PART = re.compile(r"^(L[A-Z0-9]*?)(\d{3}[GT])-([A-Z0-9]+)$")
PART_LEGACY = re.compile(r"^(L[A-Z]+\d{3})-(\d+[GT]?)(R[A-Z]*)$")      # NM100 / NS100: LNM100-512RBNA, LNS100-1TRBJP
USB_EXPLICIT = re.compile(r"Gen\s*(?:1|2x2|2)\b|\d+\s*Gb|USB\s*4|thunderbolt", re.I)
WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "ten": 10}
CAPLAB = re.compile(r"(\d+(?:\.\d+)?\s*(?:TB|GB))\s*[:：—–-]", re.I)


def js_payload(text):
    """Nuxt payload.js -> python dict (the `data` list). Strings are copied verbatim, bare keys quoted, single-letter parameters substituted."""
    start = text.index("function(") + 9
    params = [p.strip() for p in text[start:text.index(")", start)].split(",")]
    body0 = text.index("return ", start) + 7
    cut = text.rindex("}}(")
    body, argtxt = text[body0:cut + 1], text[cut + 3:]
    argtxt = re.sub(r"\)+;?\s*$", "", argtxt.strip())
    args = json.loads("[" + argtxt.replace("\\x", "\\u00") + "]")
    env = dict(zip(params, args))
    out, i, n = [], 0, len(body)
    while i < n:
        c = body[i]
        if c == '"':
            j = i + 1
            while body[j] != '"':
                j += 2 if body[j] == "\\" else 1
            out.append(body[i:j + 1]); i = j + 1
        elif c.isalpha() or c in "_$":
            j = i
            while j < n and (body[j].isalnum() or body[j] in "_$"):
                j += 1
            w = body[i:j]
            k = j
            while k < n and body[k] == " ":
                k += 1
            if k < n and body[k] == ":" and out and out[-1][-1:] in "{,":
                out.append(json.dumps(w))
            elif w in env:
                out.append(json.dumps(env[w]))
            elif w in ("true", "false", "null"):
                out.append(w)
            elif w == "void":
                out.append("null"); j += 2
            else:
                raise ValueError("unknown token " + w)
            i = j
        elif c == "!" and body[i + 1] in "01":
            out.append("true" if body[i + 1] == "0" else "false"); i += 2
        else:
            out.append(c); i += 1
    return json.loads("".join(out).replace("\\x", "\\u00"))["data"]


class LexarSsd:
    id, version, source_id, categories = ID, VERSION, SOURCE, CATEGORIES

    def __init__(self):
        self.store = C.BlobStore(SOURCE)

    def discover(self, checkpoint, net):
        r = net.get(SITEMAP, DELAY)
        if not hasattr(r, "status_code") or r.status_code != 200:
            return C.Discovery([], False, f"sitemap {getattr(r, 'status_code', r)}", checkpoint or {})
        seen, refs = set(), []
        for u, slug in LOC.findall(r.text):
            slug = slug.strip("/")
            if slug in seen or "/" in slug or not KEEP.search(slug) or DROP.search(slug):
                continue
            seen.add(slug)
            refs.append(C.Ref(SOURCE, slug, u, {}))
        refs.sort(key=lambda x: x.key)
        return C.Discovery(refs, True, None, {"products": len(refs)})

    def fetch(self, ref, prior, net):
        now = time.strftime("%FT%TZ", time.gmtime())
        r = net.get(ref.url.rstrip("/") + "/", DELAY)
        m = STATE.search(r.text) if hasattr(r, "status_code") and r.status_code == 200 else None
        p = net.get(BASE + m[1] + "payload.js", DELAY) if m else r
        if p is None or isinstance(p, str) or p.status_code != 200:
            st = p if (p is None or isinstance(p, str)) else p.status_code
            s = C.Snapshot("sha256:", ref, st or "breaker", now, ref.url, {})
            self.store.append(s, ADAPTER, ".js.gz")
            return s
        s = C.Snapshot(self.store.put(gzip.compress(p.content, 6, mtime=0), ".js.gz"), ref, 200, now, p.url, {})
        self.store.append(s, ADAPTER, ".js.gz")
        return s

    def parse(self, snap, blobs, profile):
        return parse_payload(snap, gzip.decompress(blobs.read(snap.snapshot, ".js.gz")).decode("utf-8", "replace"))


def split_caps(text):
    """'512GB: a, 1TB: b' -> {'512GB': 'a,', '1TB': 'b'}; text with no capacity label -> {None: text}."""
    ms = list(CAPLAB.finditer(text))
    if not ms:
        return {None: text}
    out = {}
    for i, m in enumerate(ms):
        blk = text[m.end():(ms[i + 1].start() if i + 1 < len(ms) else len(text))].strip()
        if re.match(r"\d+(?:\.\d+)?\s*(?:TB|GB)\s+[A-Za-z]", blk, re.I):      # '128 GB - 512 GB ...' is a range statement: no per-capacity block
            blk = ""
        out[re.sub(r"\s+", "", m[1]).upper()] = blk
    return out


def warranty_match(cell):
    """Warranty cell -> regex match of the SSD's own period. One period printed = that one; several (accessory + drive) = only the one labelled
    'SSD' ('Portable SSD: 5-year'); otherwise None (ambiguous)."""
    t = S.clean(re.sub(r"<br\s*/?>", " | ", cell or ""))
    yrs = re.compile(r"(\d+|" + "|".join(WORDS) + r")[- ]year", re.I)
    found = list(yrs.finditer(t))
    if len(found) == 1:
        return found[0]
    return re.search(r"\bSSD\s*[:：]\s*(\d+|" + "|".join(WORDS) + r")[- ]year", t, re.I)


def speed_pair(blk):
    """-> (read, write) MB/s from one block, only unambiguous printed forms; else None for that side."""
    b = blk
    m = re.search(r"read\s*speed\s*/\s*write\s*up to\s*([\d,]+)\s*/\s*([\d,]+)\s*MB/s", b, re.I)
    if m:
        return S.n(m[1]), S.n(m[2])
    rd = re.search(r"([\d,]+)\s*MB/s\s*read", b, re.I) or re.search(r"read[^M/]{0,40}?up to\s*([\d,]+)\s*MB/s", b, re.I)
    wr = re.search(r"([\d,]+)\s*MB/s\s*write", b, re.I) or re.search(r"write[^M/]{0,40}?up to\s*([\d,]+)\s*MB/s", b, re.I)
    return (S.n(rd[1]) if rd else None), (S.n(wr[1]) if wr else None)


def parse_payload(snap, text):
    pr = C.ParseResult()
    pr.sources = [L.source(snap, "Lexar product page " + snap.ref.key)]
    try:
        page = js_payload(text)[0]["pageBase"]
    except (ValueError, KeyError, IndexError, json.JSONDecodeError) as e:
        pr.absences.append({"key": "*", "reason": f"payload not parseable: {e}", "source": "s1"})
        return pr
    name = S.clean(page.get("name"))
    args = {S.clean(a["name"]): a["value"] for a in page.get("argsData") or []}
    numbers = page.get("numberData") or []
    if not args or not numbers:
        pr.absences.append({"key": "*", "reason": "no argsData / numberData (not a part-numbered SSD page)", "source": "s1"})
        return pr
    plain = {k: S.clean(re.sub(r"<sup[^>]*>.*?</sup>", "", v, flags=re.S)) for k, v in args.items()}
    ff_raw = plain.get("Form Factor") or plain.get("Forma Factor", "")
    sp_label = next((l for l in ("Speed", "Performance", "performace", "Transfer Speed") if l in args), None)
    speed = split_caps(S.clean(re.sub(r"<sup[^>]*>.*?</sup>", "", args.get(sp_label, ""), flags=re.S).replace("<br>", " "))) if sp_label else {}
    iface = plain.get("Interface") or plain.get("Interface Protocol", "")
    if len(set(re.findall(r"Gen\s*2x2|Gen\s*2|Gen\s*1", iface, re.I))) > 1:      # a drive listing several USB generations: no single value
        iface = ""
    drams = split_caps(plain.get("Dram Capacity", ""))
    nand_cell = plain.get("NAND flash", "")
    tbw = split_caps(plain.get("TBW", ""))
    nand = next((S.nand_type(sp["title"]) for sp in page.get("sellingPoint") or [] if re.search(r"NAND", sp.get("title", ""), re.I)), None)
    nand_raw = next((sp["title"] for sp in page.get("sellingPoint") or [] if re.search(r"NAND", sp.get("title", ""), re.I)), None)
    wm = warranty_match(args.get("Warranty", ""))
    used = {"Capacities", "Form Factor", "Forma Factor", "Interface", "Interface Protocol", "Speed", "Performance", "performace", "Transfer Speed", "TBW", "Warranty", "MTBF",
            "Operating Temperature", "Dram Capacity", "NAND flash"}
    sku_seen = set()
    for reg in numbers:
        for row in reg.get("data") or []:
            part = re.sub(r"\s+", "", row.get("part") or "")
            cap = (row.get("capacity") or "").strip()
            if not part or part in sku_seen:
                continue
            sku_seen.add(part)
            m = PART.match(part) or PART_LEGACY.match(part)
            stem = m[1] if m else re.sub(r"\d{3}[GT].*$", "", part)
            pr.identifiers.append(L.ident("mfr_model", stem, "model", "lexar", series=snap.ref.key))
            pr.identifiers.append(L.ident("mfr_sku", part, "configuration", "lexar", parent=stem))
            pr.aliases.append({"text": f"{name} {cap}".strip(), "kind": "marketing_name"})
            capkey = re.sub(r"\s+", "", cap).upper()

            def add(k, v, raw, label):
                S.add(pr, ADAPTER, snap, k, v, raw, "sku", part, label)
            add("gen.capacity", S.capacity_gb(cap), cap, "numberData capacity")
            blk = speed.get(capkey, speed.get(None))
            if blk and not re.search(r"Type-A", blk, re.I):
                rd, wr = speed_pair(blk)
                if rd:
                    add("perf.seq_read", rd, blk, sp_label)
                if wr:
                    add("perf.seq_write", wr, blk, sp_label)
            tb = tbw.get(capkey, tbw.get(None))
            if tb and (tm := re.match(r"\s*([\d,]+)\s*(?:TBW|TB)?\s*,?\s*$", tb, re.I)):
                add("end.tbw", S.n(tm[1]), tb.rstrip(", "), "TBW")
            if re.search(r"USB", iface + ff_raw, re.I):
                add("if.usb_standard", S.usb(iface) if USB_EXPLICIT.search(iface) else None, iface, "Interface")      # bare "USB 3.1" names no generation
                add("gen.device_class", "portable_usb", iface, "Interface")
                add("if.protocol", S.usb_protocol(iface), iface, "Interface")
            elif re.search(r"SATA", iface, re.I):
                add("if.protocol", "sata_ahci", iface, "Interface")
            else:
                for k, x in S.interface(iface):
                    add(k, x, iface, "Interface")
            ff = S.form_factor(ff_raw) if len(set(re.findall(r"M\.?2\W{0,3}(\d{4,5})", ff_raw))) <= 1 else None      # a size list names no single fit
            if ff:
                add("gen.form_factor", ff, ff_raw, "Form Factor")
            if wm:
                v = wm[1].lower()
                add("end.warranty_years", int(v) if v.isdigit() else WORDS[v], plain["Warranty"], "Warranty")
            if (mt := re.match(r"\s*([\d,]+)\s*Hours", plain.get("MTBF", ""), re.I)):
                add("end.mtbf", S.n(mt[1]), plain["MTBF"], "MTBF")
            if (t := S.temp_range(plain.get("Operating Temperature", ""))):
                add("therm.temp_operating", t, plain["Operating Temperature"], "Operating Temperature")
            if nand:
                add("hw.nand_type", nand, nand_raw, "sellingPoint")
            elif S.nand_type(nand_cell):
                add("hw.nand_type", S.nand_type(nand_cell), nand_cell, "NAND flash")
            dm = drams.get(capkey)
            if dm and (dg := re.match(r"\s*(\d+(?:\.\d+)?)\s*GB\b", dm, re.I)):      # the maker's own 'Dram Capacity' row, per capacity
                add("hw.dram_type", "dram", f"Dram Capacity {capkey}: {dm.strip(', ')}", "Dram Capacity")
                add("hw.dram_size", S.n(dg[1]), f"Dram Capacity {capkey}: {dm.strip(', ')}", "Dram Capacity")
    pr.fingerprints = {"raw": snap.snapshot, "series": snap.ref.key, "parts": sorted(sku_seen), "unmapped": sorted(set(args) - used),
                       "speed_blocks": sorted(k or "*" for k in speed)}
    return pr


if __name__ == "__main__":
    _run.main(LexarSsd())
