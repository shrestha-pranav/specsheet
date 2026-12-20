#!/usr/bin/env python3
"""PNY SSD adapter v1 (A2-ssd3 r28, 2026-12-20), category ssds. Source = www.pny.com (server-rendered ASP.NET product pages).

robots   : https://www.pny.com/robots.txt = one `*` group (account/checkout/admin, /product-type/ and a few PDFs Disallowed); no AI-bot group, no Crawl-delay.
discover : /productsitemap.xml (1 request) -> root-level slugs naming an SSD, minus SSD covers/GPU/memory. One Ref per product page. 1 req/s.
fetch    : plain GET, stored gzip. Each page shows ONE capacity (the selected variant): other capacities are ASP.NET __doPostBack buttons (viewstate
           POST) which this adapter never sends, so only the displayed SKU of each page is a record (the others are absence, not guessed).
parse    : pure Python. SKU = the `SKU:` line (== the table's Part Number row); identity configuration = that part number, model = the stem before
           the capacity token. Values come from the page's Features table (<th> or <td><strong> labels) for THAT capacity: Capacity, Form Factor,
           Interface (PCIe Gen x lanes / SATA) or Drive Type (USB generation), Max Sequential Read/Write, NAND Type, MTBF, Operating Temperature, TBW.
Traps    : no PNY page checked prints DRAM / HMB / controller -> no hw.dram_type claim (silence is never dramless). Prose warranty is "5-Year Limited
           Warranty or TBW" (conditional) -> only a table Warranty row is mapped. "3D Flash Memory" names no cell type -> no nand_type. IOPS carry
           no queue depth. "Chia Plotting TBW" / "Plotting Read Speed" (LX series) are plotting workloads, not mapped; only "Standard TBW" is.
           Nine pages (CS2150, CS3140, CS3250, CS2230, CS2241, CS2243, CS2342, CS900 8TB, RP60) have no Features table but a 'Specifications' accordion of div label/value pairs ('Capacity:' / '2TB'), parsed the same way (footnote marks stripped).
"""
import gzip, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import _contract as C
import _ssd as S
import _lt as L
import _run

ID, VERSION, SOURCE = "pny_ssd", 1, "pny-us-ssd"
CATEGORIES = {"ssds"}
ADAPTER = f"{ID}@{VERSION}"
BASE = "https://www.pny.com"
SITEMAP = BASE + "/productsitemap.xml"
DELAY = 1.0
LOC = re.compile(r"<loc>(https://www\.pny\.com/([^<]+))</loc>")
KEEP = re.compile(r"ssd", re.I)
DROP = re.compile(r"cover|geforce|memory|card|^product-type/", re.I)


class PnySsd:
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
        r = net.get(ref.url, DELAY)
        if r is None or isinstance(r, str) or r.status_code != 200:
            st = r if (r is None or isinstance(r, str)) else r.status_code
            s = C.Snapshot("sha256:", ref, st or "breaker", now, ref.url, {})
            self.store.append(s, ADAPTER, ".html.gz")
            return s
        s = C.Snapshot(self.store.put(gzip.compress(r.content, 6, mtime=0), ".html.gz"), ref, 200, now, r.url, {})
        self.store.append(s, ADAPTER, ".html.gz")
        return s

    def parse(self, snap, blobs, profile):
        return parse_html(snap, gzip.decompress(blobs.read(snap.snapshot, ".html.gz")).decode("utf-8", "replace"))


PCIE = re.compile(r"PCIe\s*(?:Gen\s*)?(\d)\s*x\s*(\d)", re.I)
SKU = re.compile(r"<strong>\s*SKU:\s*</strong>\s*([A-Z0-9][A-Z0-9_-]*)", re.I)
STEM = re.compile(r"^(.+?)-(?:\d+(?:\.\d+)?(?:GB|TB|G|T)?)-[A-Z0-9]+$", re.I)
ROW = re.compile(r"<tr>\s*<(?:th|td)[^>]*>(.*?)</(?:th|td)>\s*<td[^>]*>(.*?)</td>\s*</tr>", re.S | re.I)


DIVROW = re.compile(r'<div class="column med-10 productTools-specification">(.*?)</div>\s*<div class="column med-14">(.*?)</div>', re.S)
FOOT = re.compile(r"[\u00b9\u00b2\u00b3\u2070-\u2079*]+")
USB_EXPLICIT = re.compile(r"Gen\s*(?:1|2x[12]|2)\b|\d+\s*Gb|USB\s*4|thunderbolt", re.I)     # a bare 'USB 3.2' names no generation


def _cell(x):
    return FOOT.sub("", S.clean(re.sub(r"<sup[^>]*>.*?</sup>", "", x, flags=re.S))).strip()


def table_rows(html):
    """Spec rows of the page: the Features <table> (label/value cells) plus the Specifications accordion's div pairs ('Capacity:' / '2TB')."""
    i = html.find("<tbody>")
    j = html.find("</tbody>", i) if i >= 0 else -1
    rows = {_cell(k): _cell(v) for k, v in ROW.findall(html[i:j])} if j > i else {}
    for k, v in DIVROW.findall(html):
        k = _cell(k).rstrip(":").strip()
        if k and k not in rows:
            rows[k] = _cell(v)
    return rows


def parse_html(snap, html):
    pr = C.ParseResult()
    pr.sources = [L.source(snap, "PNY product page " + snap.ref.key)]
    m = SKU.search(html)
    if not m:
        pr.absences.append({"key": "*", "reason": "no SKU line on page", "source": "s1"})
        return pr
    part = re.sub(r"\s+", "", m[1])
    rows = table_rows(html)
    rows_pn = rows.get("Part Number") or rows.get("PNY Part Number")
    if rows_pn and re.sub(r"\s+", "", rows_pn) != part:
        pr.absences.append({"key": "*", "reason": f"SKU line {part} != table Part Number {rows_pn}", "source": "s1"})
        return pr
    h2 = re.search(r'<h2 class="h-h6">(.*?)</h2>', html, re.S)
    title = S.clean(h2[1]) if h2 else ""
    h1 = re.search(r'<h1[^>]*>(.*?)</h1>', html, re.S)
    name = S.clean(h1[1]) if h1 else snap.ref.key
    sm = STEM.match(part)
    stem = sm[1] if sm else part
    pr.identifiers.append(L.ident("mfr_model", stem, "model", "pny", series=snap.ref.key))
    pr.identifiers.append(L.ident("mfr_sku", part, "configuration", "pny", parent=stem))
    pr.aliases.append({"text": title or name, "kind": "marketing_name"})

    def add(k, v, raw, label):
        S.add(pr, ADAPTER, snap, k, v, raw, "sku", part, label)
    cap = rows.get("Capacity") or (re.search(r"\b(\d+(?:\.\d+)?\s*(?:TB|GB))\b", title, re.I) or [None, ""])[1]
    add("gen.capacity", S.capacity_gb(cap), cap, "Capacity")
    ff_raw = rows.get("Form Factor") or ""
    iface = rows.get("Interface") or ""
    drive = rows.get("Drive Type") or (iface if re.search(r"USB", iface, re.I) else "")
    prose = S.clean(re.sub(r"<script.*?</script>|<style.*?</style>", "", html, flags=re.S))
    if re.search(r"NVMe", iface, re.I) and not re.search(r"PCIe", iface, re.I) and (pm := PCIE.search(prose)):
        iface = pm[0]                  # div rows print 'NVMe Gen5 x4'; the same page's feature text names it 'NVMe PCIe Gen5 x4'
    if not rows:                       # no table: only what the title / feature sentence states for this page's SKU
        ff_raw = title if re.search(r"M\.2\s*2280", title) else ""
        pm = PCIE.search(prose)
        iface = pm[0] if pm else ""
        drive = title if re.search(r"USB\s*3\.\d\s*Gen\s*\d(?:x\d)?", title, re.I) else ""
    if drive:
        add("if.usb_standard", S.usb(drive) if USB_EXPLICIT.search(drive) else None, drive, "Drive Type")
        add("gen.device_class", "portable_usb", drive, "Drive Type")
        add("if.protocol", S.usb_protocol(drive), drive, "Drive Type")
    elif re.search(r"NVMe", iface, re.I) and not re.search(r"PCIe\s*Gen", iface, re.I):
        add("if.protocol", "nvme", iface, "Interface")       # CS2030: 'M.2 2280 PCIe NVMe' names the protocol, not the generation
    else:
        for k, x in S.interface(iface):
            add(k, x, iface, "Interface")
    ff = S.form_factor(ff_raw) if ff_raw and not drive else None
    if ff_raw and re.fullmatch(r"M\.2", ff_raw) and not ff:      # bare 'M.2' names no length: no form-factor claim
        ff = None
    if ff:
        add("gen.form_factor", ff, ff_raw, "Form Factor")
    elif not ff_raw and (mm := re.search(r"M\.2\s*(2280)", rows.get("Interface", ""))):
        add("gen.form_factor", "m2_2280", rows["Interface"], "Interface")
    for lab, key in (("Max Sequential Read Speed", "perf.seq_read"), ("Max Seq. Read", "perf.seq_read"), ("Read Speed", "perf.seq_read"),
                     ("Max Sequential Write Speed", "perf.seq_write"), ("Max Seq. Write", "perf.seq_write"), ("Write Speed", "perf.seq_write")):
        if lab in rows and not any(c["key"] == key for c in pr.claims) and S.speed_mbs(rows[lab]):
            add(key, S.speed_mbs(rows[lab]), rows[lab], lab)
    for lab in ("NAND Type", "NAND"):
        if lab in rows and S.nand_type(rows[lab]):
            add("hw.nand_type", S.nand_type(rows[lab]), rows[lab], lab)
    tb = rows.get("Standard TBW") or rows.get("TBW") or ""
    if re.fullmatch(r"[\d,]+", tb):
        add("end.tbw", S.n(tb), tb, "Standard TBW" if "Standard TBW" in rows else "TBW")
    if (mt := re.match(r"([\d,]+)\s*Hours", rows.get("MTBF", ""), re.I)):
        add("end.mtbf", S.n(mt[1]), rows["MTBF"], "MTBF")
    elif (mt := re.match(r"(\d+(?:\.\d+)?)\s*Million Hours", rows.get("MTBF", ""), re.I)):
        add("end.mtbf", round(float(mt[1]) * 1000000), rows["MTBF"], "MTBF")
    if (t := S.temp_range(rows.get("Operating Temperature", ""))):
        add("therm.temp_operating", t, rows["Operating Temperature"], "Operating Temperature")
    if (w := re.match(r"(\d+)[- ]Year Limited Warranty\W*$", rows.get("Warranty", ""), re.I)):
        add("end.warranty_years", int(w[1]), rows["Warranty"], "Warranty")
    used = {"Capacity", "Part Number", "PNY Part Number", "Form Factor", "Interface", "Drive Type", "Max Sequential Read Speed", "Max Sequential Write Speed",
            "Max Seq. Read", "Max Seq. Write", "Read Speed", "Write Speed", "NAND Type", "NAND", "Standard TBW", "TBW", "MTBF", "Operating Temperature", "Warranty"}
    pr.fingerprints = {"raw": snap.snapshot, "series": snap.ref.key, "parts": [part], "table": bool(rows), "unmapped": sorted(set(rows) - used)}
    return pr


if __name__ == "__main__":
    _run.main(PnySsd())
