#!/usr/bin/env python3
"""PNY SSD sell-sheet adapter v1 (A2 r29 pnysheet, 2026-12-20), category ssds. Sibling of pny_ssd@1 (released, unchanged).

source   : "Product Sell Sheet" PDFs on www.pny.com/File Library/... linked from the r28 product pages (raw/pny-us-ssd). 12 sheets, SEEDS below.
robots   : www.pny.com robots.txt (* group) Disallows only a handful of GPU/NVIDIA/case-study PDFs and ai100e-datasheet.pdf; none of the 12 sell sheets. 1 req/s, plain GET, stored as-is.
parse    : pure over `pdftotext -layout`. Per-capacity rows only: 'PNY Part Number' lists '1TB: M280CS2140-1TB-RB' pairs; speeds come from the capacity-keyed
           performance rows ('500GB | 3,600 MB/s (Read), 2,300 MB/s (Write)' or '1TB: Up to 7,500MB/s read, Up to 5,650MB/s write'). A single value row with several
           capacities (CS2342 'Max Sequential Read Speed 7,300') is NOT assigned to a capacity; with exactly one listed SKU (CS2243) it is.
           Sheet-wide table rows (Interface, Form Factor, USB generation from the sheet title, DRAM Cache / HMB feature) apply to every capacity of the sheet's
           Specifications table. Warranty ('3-/5-Year Limited Warranty or TBW') is conditional -> unmapped; no sheet prints a TBW figure; MTBF/temperature not mapped (page rows cover them).
"""
import re, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import _contract as C
import _ssd as S
import _lt as L
import _run

ID, VERSION, SOURCE = "pny_ssd_sheet", 1, "pny-us-ssd-sheet"
CATEGORIES = {"ssds"}
ADAPTER = f"{ID}@{VERSION}"
BASE = "https://www.pny.com/File%20Library/Company/Support/Product%20Brochures/Solid%20State%20Drives/"
DELAY = 1.0
SEEDS = ["pny-pssd-rp60-sell-sheet-", "pny-pssd-sell-sheets_elitex-pro", "pny-pssd-sell-sheets_pro_elite_v2", "pny-ssd-cs1030-sell-sheet",
         "pny-ssd-cs2140-sell-sheet", "pny-ssd-cs2150-sell-sheet", "pny-ssd-cs2230-sell-sheet-", "pny-ssd-cs2243-sell-sheet--1-", "pny-ssd-cs2342-sell-sheet",
         "pny-ssd-cs3150-1tb-2tb-with-black-heatsink-sell-sheet--1-", "xlr8-ssd-cs3140-sell-sheet", "xlr8-ssd-cs3150-1tb-2tb-with-rgb-heatsink-sell-sheet--3-"]

PART = re.compile(r"(?:\b(\d+(?:GB|TB)):\s*)?\b([A-Z][A-Z0-9]{6,}-(\d+(?:TB|GB)?)-[A-Z]+)\b")
CAP_ROW = re.compile(r"\b(\d+(?:GB|TB))\s+\|?\s*([\d,]+)\s*MB/s\s*\(Read\)[,;]?\s*([\d,]+)\s*MB/s\s*\(Write\)", re.I)
CAP_LAB = re.compile(r"\b(\d+(?:GB|TB)):\s*Up to\b", re.I)
UP_READ = re.compile(r"Up to ([\d,]+)\s*MB/s read", re.I)
UP_WRITE = re.compile(r"Up to ([\d,]+)\s*MB/s write", re.I)
DRAM_YES = re.compile(r"(?<!\bno )(?<!\bnon-)(?<!\bwithout )(?<!\bnot )\bDRAM Cache\b(?!\s*[:=-]?\s*(?:no|none|not)\b)", re.I)
ONE_UP = re.compile(r"Read and Write Speeds\s+Up to ([\d,]+)\s*MB/s read,\s*Up to ([\d,]+)\s*MB/s write", re.I)
USB_TITLE = re.compile(r"USB\s*3\.2\s*Gen\s*(?:2x2|2x1|1)", re.I)


def pdf_to_text(path):
    return subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True, text=True).stdout


def cap_of(tok):
    """capacity token of a part number: '500' -> 500 GB, '1TB' -> 1000 GB; None when not a plain capacity."""
    m = re.fullmatch(r"(\d+)(TB|GB)?", tok, re.I)
    if not m:
        return None
    v = int(m[1])
    return v * 1000 if (m[2] or "").upper() == "TB" else v


def sheet_parts(text):
    out = {}
    for lab, pn, tok in PART.findall(text):
        c = cap_of(tok)
        if c is None or (lab and S.capacity_gb(lab) != c):
            continue
        out.setdefault(pn, c)
    return out


def sheet_speeds(text, parts):
    sp = {}
    for cap, r, w in CAP_ROW.findall(text):
        sp.setdefault(S.capacity_gb(cap), (S.n(r), S.n(w), cap))
    labs = list(CAP_LAB.finditer(text))
    for i, m in enumerate(labs):          # one block per capacity label: a value never comes from the next capacity's block
        blk = text[m.end() - len("Up to"):(labs[i + 1].start() if i + 1 < len(labs) else m.end() + 300)][:300]
        r, w = UP_READ.search(blk), UP_WRITE.search(blk)
        if r and w:
            sp.setdefault(S.capacity_gb(m[1]), (S.n(r[1]), S.n(w[1]), m[1]))
    if not sp and len(parts) == 1 and (m := ONE_UP.search(text)):
        sp[next(iter(parts.values()))] = (S.n(m[1]), S.n(m[2]), "Read and Write Speeds")
    return sp


def parse_text(snap, text):
    pr = C.ParseResult()
    pr.sources = [L.source(snap, "PNY sell sheet " + snap.ref.key)]
    parts = sheet_parts(text)
    if not parts:
        pr.absences.append({"key": "*", "reason": "no per-capacity part numbers in sheet", "source": "s1"})
        return pr
    speeds = sheet_speeds(text, parts)
    flat = re.sub(r"[ \t]+", " ", text)
    head = "\n".join(text.splitlines()[:8])
    usb = USB_TITLE.search(head)
    im = re.search(r"Interface[ \t]{2,}(PCIe Gen\d x\d)", text)
    fm = re.search(r"Form Factor[ \t]{2,}(M\.2 (?:2230|2242|2260|2280|22110))", text)
    hmb = re.search(r"Performance Optimization[ \t]{2,}(Host Memory Buffer \(HMB\))", text)
    dram = DRAM_YES.search(flat) if not hmb else None
    title = next((s.strip() for s in text.splitlines() if re.search(r"\b(?:CS|RP)\d{3,4}\b|Elite", s)), snap.ref.key)
    for pn, cap in sorted(parts.items()):
        stem = PART.search(pn)[2].rsplit("-", 2)[0]
        pr.identifiers.append(L.ident("mfr_model", stem, "model", "pny", series=snap.ref.key))
        pr.identifiers.append(L.ident("mfr_sku", pn, "configuration", "pny", parent=stem))

        def add(k, v, raw, label):
            S.add(pr, ADAPTER, snap, k, v, raw, "sku", pn, label)
        add("gen.capacity", cap, f"{pn}", "PNY Part Number")
        if cap in speeds:
            r, w, lab = speeds[cap]
            add("perf.seq_read", r, f"{lab}: {r} MB/s read", "Max Sequential Read/Write")
            add("perf.seq_write", w, f"{lab}: {w} MB/s write", "Max Sequential Read/Write")
        if usb:
            add("if.usb_standard", S.usb(usb[0]), usb[0], "Interface")
            add("gen.device_class", "portable_usb", usb[0], "Interface")
            add("if.protocol", S.usb_protocol(usb[0]), usb[0], "Interface")
        elif im:
            for k, x in S.interface(im[1]):
                add(k, x, im[1], "Interface")
            if fm:
                add("gen.form_factor", S.form_factor(fm[1]), fm[1], "Form Factor")
        if hmb:
            for k, x in S.dram(hmb[1]):
                add(k, x, hmb[1], "Performance Optimization")
        elif dram:
            add("hw.dram_type", "dram", "DRAM Cache", "Features: DRAM Cache")
    pr.aliases.append({"text": title, "kind": "marketing_name"})
    pr.fingerprints = {"raw": snap.snapshot, "sheet": snap.ref.key, "parts": sorted(parts), "speed_caps": sorted(speeds)}
    return pr


class PnySsdSheet:
    id, version, source_id, categories = ID, VERSION, SOURCE, CATEGORIES

    def __init__(self):
        self.store = C.BlobStore(SOURCE)

    def discover(self, checkpoint, net):
        refs = [C.Ref(SOURCE, s, f"{BASE}{s}.pdf", {"seed": "links 'Product Sell Sheet' on r28 pny.com product pages (raw/pny-us-ssd)"}) for s in SEEDS]
        return C.Discovery(refs, True, None, {"seeds": len(SEEDS)})

    def fetch(self, ref, prior, net):
        now = time.strftime("%FT%TZ", time.gmtime())
        r = net.get(ref.url, DELAY)
        if r is None or isinstance(r, str) or r.status_code != 200 or r.content[:4] != b"%PDF":
            st = r if (r is None or isinstance(r, str)) else r.status_code
            s = C.Snapshot("sha256:", ref, st or "breaker", now, ref.url, {})
            self.store.append(s, ADAPTER, ".pdf")
            return s
        s = C.Snapshot(self.store.put(r.content, ".pdf"), ref, 200, now, r.url, {})
        self.store.append(s, ADAPTER, ".pdf")
        return s

    def parse(self, snap, blobs, profile):
        return parse_text(snap, pdf_to_text(blobs.path(snap.snapshot, ".pdf")))


if __name__ == "__main__":
    _run.main(PnySsdSheet())
