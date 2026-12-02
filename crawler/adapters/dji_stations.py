#!/usr/bin/env python3
"""DJI Power portable power station adapter v1 (r14 A2-dji 2026-12-01), category power-stations, source dji-us-stations.

Host     : www.dji.com (crawl agent since source-policy 2026-12-01.2). robots.txt (User-agent * path rules; /power-*/specs not disallowed) via crawl.Net.
discover : the three DJI Power spec pages (power-500, power-1000, power-2000), fixed list; one request per page, 1 req/s + robots Crawl-delay.
fetch    : spec page HTML (gzip).
parse    : pure. Server-rendered spec lists (<ul class="detailed-parameter-list"><h4>label</h4> ... <div class="detailed-parameter-value">) under
           <h3 class="group-list-title"> sections. One page serves the US (DYM<n>L, 120 V) and the 220 V (DYM<n>H) variants: the Model row reads
           'DYM1000L/DYM1000H'. PER-VARIANT SPLITTER (split_cell): a cell that names no DYM model applies to the product as printed and is kept
           as is; a cell that names models is split on <br> into lines, ONLY lines tagged 'DYM<n>L:' (the US variant, own n) are kept, with the tag
           stripped; <sup> footnotes are dropped (they are shared prose, never a value). A mixed cell is unresolved (no row, listed in
           fingerprints.unresolved) unless every non-empty line carries a tag, there is exactly one US line, and exactly one H line (clean
           separation); an untagged continuation line, a missing US line, a second US line, or a tag naming another model's number all abstain.
           Approximate values ('Approx. 13 kg') are never emitted (same APPROX rule as pecron_stations).
Identity : the US model number (DYM1000L), only when the Model row names exactly one L and one H model with the same number n and the page's
           own marketing name matches 'DJI Power <n>'. The 220 V model is a label alias only, never a second entity.
"""
import gzip, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import _contract as C
import _lt as L
import _powerbank as P
import _powerstation as PS
import _run
from pecron_stations import APPROX

ID, VERSION, SOURCE = "dji_stations", 1, "dji-us-stations"
CATEGORIES = {"power-stations"}
ADAPTER = f"{ID}@{VERSION}"
BASE = "https://www.dji.com"
PAGES = ("power-500", "power-1000", "power-2000")
DELAY = 1.0
TAG = re.compile(r"^\s*DYM(\d{3,4})([LH])\s*:\s*(.*)$", re.S)


def split_cell(inner, n):
    """inner = the value cell's inner HTML, n = the page's model number -> (value | None, reason | None). None = unresolved (reason set) or reason None = empty."""
    inner = re.sub(r"<sup\b[^>]*>.*?</sup>", " ", inner, flags=re.S)
    lines = [PS.txt(x) for x in re.split(r"<br\s*/?>", inner)]
    lines = [re.sub(r"[​-‏‪-‮﻿]", "", l).strip() for l in lines]
    lines = [l for l in lines if l]
    if not any(re.search(r"\bDYM\d", l) for l in lines):
        return " ; ".join(lines) if lines else None, None            # not variant-specific as printed
    us, hv = [], []
    for l in lines:
        m = TAG.match(l)
        if not m:
            return None, f"untagged line in a variant cell: {l[:60]}"
        if m[1] != n:
            return None, f"tag names another model number: DYM{m[1]}{m[2]}"
        (us if m[2] == "L" else hv).append(m[3].strip())
    if len(us) != 1 or len(hv) != 1:
        return None, f"{len(us)} US lines, {len(hv)} 220 V lines"
    if not us[0]:
        return None, "empty US line"
    return us[0], None


def parse_page(snap, page):
    pr, key = C.ParseResult(), snap.ref.key
    pr.sources = [L.source(snap, f"DJI {key} specs page")]
    title = P.clean(re.search(r"<title>(.*?)</title>", page, re.S)[1]) if re.search(r"<title>(.*?)</title>", page, re.S) else key
    pr.fingerprints = {"raw": snap.snapshot, "title": title, "final_url": snap.final_url}
    page = re.sub(r"<style.*?</style>|<script.*?</script>|<svg.*?</svg>", " ", page, flags=re.S)
    mm = re.search(r'<h4>Model</h4></li><li class="detailed-parameter"><div class="detailed-parameter-value">(.*?)</div>', page, re.S)
    models = re.findall(r"DYM(\d{3,4})([LH])\b", PS.txt(mm[1])) if mm else []
    ns = {n for n, _ in models}
    kinds = sorted(t for _, t in models)
    nm = re.search(r"DJI Power (\d{3,4})\b", title)
    if len(ns) != 1 or kinds != ["H", "L"] or not nm or nm[1] != next(iter(ns)):
        pr.absences.append({"key": "*", "reason": f"no model identity: Model row {mm and PS.txt(mm[1])!r}, title {title[:60]!r}", "source": "s1"})
        return pr
    n = ns.pop()
    model, alt = f"DYM{n}L", f"DYM{n}H"
    pr.identifiers.append(L.ident("mfr_model", model, "model", "dji"))
    pr.identifiers.append(L.ident("mfr_label_model", alt, "model", "dji", role="alias", market="220V"))
    pr.aliases.append({"text": f"DJI Power {n}", "kind": "marketing_name"})
    rows, unresolved, sec = {}, {}, ""
    for m in re.finditer(r'<h3 class="group-list-title">(.*?)</h3>|<h4>(.*?)</h4></li><li class="detailed-parameter"><div class="detailed-parameter-value">(.*?)</div></li>', page, re.S):
        if m[1] is not None:
            sec = P.clean(m[1]); continue
        lab = P.clean(m[2])
        if re.fullmatch(r"(?i)model", lab):
            continue
        v, why = split_cell(m[3], n)
        if v is None:
            if why:
                unresolved[f"{sec} / {lab}"] = why
            continue
        if APPROX.search(v) or PS.dash(v):
            continue
        rows.setdefault(f"{sec} / {lab}" if sec else lab, v)
    pr.fingerprints["labels"] = list(rows)
    pr.fingerprints["unresolved"] = unresolved
    if not rows:
        pr.absences.append({"key": "*", "reason": "no spec rows resolvable to the US variant", "source": "s1"})
        return pr
    pr.fingerprints["unmapped"] = {k: v[:80] for k, v in PS.emit_rows(pr, ADAPTER, snap, model, rows, "specs").items()}
    pr.claims = list({c["id"]: c for c in reversed(pr.claims)}.values())[::-1]
    return pr


class DjiStations:
    id, version, source_id, categories = ID, VERSION, SOURCE, CATEGORIES

    def __init__(self):
        self.store = C.BlobStore(SOURCE)
        self.adapter = ADAPTER

    def discover(self, checkpoint, net):
        refs = [C.Ref(SOURCE, h, f"{BASE}/{h}/specs", {}) for h in PAGES]
        return C.Discovery(refs, True, None, {"products": len(refs)})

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
        return parse_page(snap, gzip.decompress(blobs.read(snap.snapshot, ".html.gz")).decode("utf-8", "replace"))


CLASSES = (DjiStations,)

if __name__ == "__main__":
    _run.main(DjiStations())
