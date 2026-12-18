#!/usr/bin/env python3
"""Router end-of-support adapter v1 (contract ARCHITECTURE 15.5), category routers. A2-router r22. Fills sup.eol_policy and
sup.security_updates_until ONLY where the maker states it for that model; silence stays unknown.

Sources (all through crawl.Net, 1 req/s, robots + data/source-policy.yaml, facts + source link only):
  GL.iNet  https://www.gl-inet.com/en-us/pages/firmware-versions : per model Status (Active / Maintenance / Ended), EOL Date, Supported Until.
           security_updates_until = the 'Supported Until' date, only when a date is printed. eol_policy = the printed status line
           (Ended = GL.iNet's security page: end of service life = no firmware updates incl. security patches). The PSTI page
           ('June 11, 2027 or later') is a floor, not a date: NOT mapped to security_updates_until (coordinator ruling r22).
  NETGEAR  https://www.netgear.com/about/eos/ links the EOS product list CSV (assets.contentstack.io). Rows are per orderable SKU
           (item_number); a model is matched ONLY when one of its stored SKUs equals an item_number exactly and the row prints an EOS date
           (comments 'reached / is scheduled to reach EOS on DD-MON-YYYY'; the eos_date column is MM-DD-YYYY, the comment is cross-checked).
           security_updates_until = that EOS date (NETGEAR EOS policy PDF: at EOS no firmware or security updates). Several matched SKUs
           must agree, else nothing is written. Rows without an EOS date (ACT / OPL: not yet at last sale date) stay unknown.
  TP-Link / ASUS: eol_policy only (no dates) -- not in this version (see report).
Matching: existing records only (state/specsheet.sqlite entities.identifiers, read-only); nothing is minted. One ref = one model
(the importer takes one primary model per parse), the evidence rows travel in the stored bundle, fetch makes no request.
"""
import csv, gzip, io, json, re, sqlite3, sys, time
from datetime import datetime
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import _contract as C
import _run

ID, VERSION, SOURCE = "router_eol", 1, "router-eol"
CATEGORIES = {"routers"}
ADAPTER = f"{ID}@{VERSION}"
DELAY = 1.0
GL_URL = "https://www.gl-inet.com/en-us/pages/firmware-versions"
NG_PAGE = "https://www.netgear.com/about/eos/"
NG_POLICY = "https://downloads1.netgear.com/files/netgear/pdfs/EOS-Policy-2025.pdf"
MON = {m: i for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split(), 1)}


def norm(m):
    return re.sub(r"[\s\-_]+", "", str(m or "")).upper()


def known_models(brand):
    """{norm(identifier): model entity's primary mfr_model} for one brand's existing router model entities (state db, read-only)."""
    p = C.ROOT / "state" / "specsheet.sqlite"
    out = {}
    if not p.exists():
        return out
    c = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    ents = {}
    for e, v, s in c.execute("select e.id, i.value_raw, i.scheme from identifiers i join entities e on e.id=i.entity_id "
                             "where e.category='routers' and e.kind='model' and e.brand=? and i.scheme in ('mfr_model','mfr_sku')", (brand,)):
        ents.setdefault(e, []).append((s, v))
    for e, ids in ents.items():
        models = sorted(v for s, v in ids if s == "mfr_model")
        if models:
            out[e] = {"model": models[0], "models": models, "skus": sorted(v for s, v in ids)}
    return out


def gl_rows(html):
    """[(model_token, status, eol_date_iso|None, supported_until_iso|None)] of every firmware-table row. Pure."""
    rows = []
    for tr in re.findall(r"<tr>(.*?)</tr>", html, re.S):
        tds = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", t)).strip() for t in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
        if len(tds) != 7 or not re.match(r"(GL-|microuter|VIXMINI)", tds[0]) or tds[4] not in ("Active", "Maintenance", "Ended"):
            continue
        rows.append((tds[0], tds[4], iso_long(tds[5]), iso_long(tds[6])))
    return rows


def iso_long(s):
    try:
        return datetime.strptime(s.strip(), "%B %d, %Y").strftime("%Y-%m-%d")
    except ValueError:
        return None


def ng_eos(comment):
    m = re.search(r"EOS on (\d\d)-([A-Z]{3})-(\d{4})", comment or "")
    return f"{m[3]}-{MON[m[2]]:02d}-{m[1]}" if m and m[2] in MON else None


def ng_rows(text):
    """{ITEM_NUMBER: (status, eos_iso|None)} from the EOS CSV; eos_date column (MM-DD-YYYY) must equal the comment's date. Pure."""
    out = {}
    for r in csv.DictReader(io.StringIO(text.lstrip("﻿"))):
        iso, col = ng_eos(r.get("comments")), (r.get("eos_date") or "").strip()
        if iso and col:
            try:
                if datetime.strptime(col, "%m-%d-%Y").strftime("%Y-%m-%d") != iso:
                    iso = None
            except ValueError:
                iso = None
        else:
            iso = None
        out[(r.get("item_number") or "").strip().upper()] = (r.get("item_status"), iso)
    return out


class RouterEol:
    id, version, source_id, categories = ID, VERSION, SOURCE, CATEGORIES

    def __init__(self):
        self.store = C.BlobStore(SOURCE)

    def discover(self, checkpoint, net):
        refs, stats = [], {}
        r = net.get(GL_URL, DELAY)
        if not hasattr(r, "status_code") or r.status_code != 200:
            return C.Discovery([], False, f"gl-inet firmware-versions {getattr(r, 'status_code', r)}", {})
        glr = gl_rows(r.text)
        for ent, k in sorted(known_models("gl_inet").items()):
            hit = [x for x in glr if any(norm(t) in {norm(m) for m in k["models"]} for t in x[0].split("/"))]
            if len({x[1:] for x in hit}) == 1:
                refs.append(C.Ref(SOURCE, ent, GL_URL, {"brand": "gl_inet", "model": k["model"], "maker": "glinet", "rows": [list(x) for x in hit[:1]]}))
        stats["gl_inet"] = len(refs)
        r = net.get(NG_PAGE, DELAY)
        m = re.search(r"https:\\u002F\\u002Fassets\.contentstack\.io[^\"]*?EOS-product-list[^\"]*?\.csv", r.text if hasattr(r, "text") else "")
        if not m:
            return C.Discovery(refs, False, "netgear eos page: no csv link", stats)
        url = json.loads('"' + m[0] + '"')
        c = net.get(url, DELAY)
        if not hasattr(c, "status_code") or c.status_code != 200:
            return C.Discovery(refs, False, f"netgear csv {getattr(c, 'status_code', c)}", stats)
        rows = ng_rows(c.content.decode("utf-8", "replace"))
        n0 = len(refs)
        for ent, k in sorted(known_models("netgear").items()):
            hit = {s.upper(): rows[s.upper()] for s in k["skus"] if s.upper() in rows}
            if any(v[1] for v in hit.values()):
                refs.append(C.Ref(SOURCE, ent, url, {"brand": "netgear", "model": k["model"], "maker": "netgear", "rows": hit}))
        stats["netgear"] = len(refs) - n0
        return C.Discovery(refs, True, None, stats)

    def fetch(self, ref, prior, net):
        now = time.strftime("%FT%TZ", time.gmtime())
        blob = gzip.compress(json.dumps(ref.hints, sort_keys=True).encode(), 6, mtime=0)
        s = C.Snapshot(self.store.put(blob, ".json.gz"), ref, 200, now, ref.url, {"etag": None, "last_modified": None})
        self.store.append(s, ADAPTER, ".json.gz")
        return s

    def parse(self, snap, blobs, profile):
        return parse_bundle(snap, json.loads(gzip.decompress(blobs.read(snap.snapshot, ".json.gz"))))


def parse_bundle(snap, b):
    pr = C.ParseResult()
    maker, brand, model, rows = b.get("maker"), b.get("brand"), b.get("model"), b.get("rows") or []
    title = {"glinet": "GL.iNet firmware versions and support status", "netgear": "NETGEAR end-of-service product list"}.get(maker, "router EOL source")
    pr.sources = [{"id": "s1", "url": snap.ref.url, "snapshot": snap.snapshot, "tier": "manufacturer", "source_id": SOURCE, "title": title}]
    if maker == "netgear":      # CSV on assets.contentstack.io (document_host): inherit the linking page's disposition (source policy)
        pr.sources[0]["linked_from"] = NG_PAGE
    pr.identifiers.append({"scheme": "mfr_model", "value": model, "value_raw": model, "issuer": brand, "market": None,
                           "package_level": "model", "role": "key", "sources": ["s1"]})
    loc = {"model_code": model, "doc": snap.ref.url}
    out = []

    def add(k, v, raw, q):
        pr.claims.append(C.claim(model, k, v, None, raw, "s1", ADAPTER, "adapter", snap.fetched_at, locator=loc, quote=q))
        out.append(k)
    if maker == "glinet" and len(rows) == 1:
        _, status, eol, until = rows[0]
        txt = f"GL.iNet firmware status: {status}" + (f"; EOL date {eol}" if eol else "") + (f"; supported until {until}" if until else "; no end date published")
        add("sup.eol_policy", txt, txt, txt)
        if until:
            add("sup.security_updates_until", until, f"{status}; supported until {until}", txt)
    elif maker == "netgear":
        dates = {v[1] for v in rows.values()}       # EVERY matched SKU must carry the same validated date (dated + undated / invalid => abstain)
        if rows and len(dates) == 1 and None not in dates:
            d, skus = next(iter(dates)), ", ".join(sorted(rows))
            txt = (f"NETGEAR End of Service {d}: no firmware or security updates after EOS (EOS product list, eos_date column, SKU {skus}; "
                   "NETGEAR EOS policy: EOS is 3 years after the last sale date)")
            add("sup.security_updates_until", d, f"EOS {d}", txt)
            add("sup.eol_policy", txt, txt, txt)
    if not out:
        pr.absences.append({"key": "*", "reason": "no maker-stated end-of-support date for this model (or conflicting SKU dates)", "source": "s1"})
    pr.fingerprints = {"raw": snap.snapshot, "keys": out}
    return pr


if __name__ == "__main__":
    _run.main(RouterEol())
