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
  TP-Link  https://www.tp-link.com/us/support/faq/3562/ links the US "EOS List for Home Network" PDF (static.tp-link.com). EOS = End of SALES (TP-Link
           End-of-Life policy), NEVER a security-update date: eol_policy text only, stating the EOS date and TP-Link's policy wording (end of maintenance is
           usually 3 years after EOS); no computed end date, no security_updates_until. One claim per stored hardware-version (revision) entity: model name
           exact, version numerically equal (list 1.6 == stored V1.60, 2.0 == V2; one stored revision per number), region exactly 'US', every list row for
           that model+version (any region) one date, a row needs exactly one EOS-date cell. Otherwise skipped.
  ASUS     https://www.asus.com/event/network/eol-product/ lists bare model names (no dates): eol_policy 'Listed by ASUS as end-of-life' only, exact
           (separator-insensitive) model match to a stored model; names with a regional / variant note in parentheses ('(only EU)', '(Annex A)') are skipped.
Matching: existing records only (state/specsheet.sqlite entities.identifiers, read-only); nothing is minted. One ref = one model
(the importer takes one primary model per parse), the evidence rows travel in the stored bundle, fetch makes no request.
"""
import csv, gzip, io, json, re, sqlite3, subprocess, sys, tempfile, time
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import _contract as C
import _run

ID, VERSION, SOURCE = "router_eol", 2, "router-eol"
CATEGORIES = {"routers"}
ADAPTER = f"{ID}@{VERSION}"
DELAY = 1.0
GL_URL = "https://www.gl-inet.com/en-us/pages/firmware-versions"
NG_PAGE = "https://www.netgear.com/about/eos/"
NG_POLICY = "https://downloads1.netgear.com/files/netgear/pdfs/EOS-Policy-2025.pdf"
TP_FAQ = "https://www.tp-link.com/us/support/faq/3562/"
ASUS_URL = "https://www.asus.com/event/network/eol-product/"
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


def known_revisions(brand):
    """{model entity id: {revision_label: [revision entity ids]}} for one brand's existing router revision entities (state db, read-only)."""
    p = C.ROOT / "state" / "specsheet.sqlite"
    out = {}
    if not p.exists():
        return out
    c = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    for rid, par, lab in c.execute("select id, parent_id, json_extract(extra,'$.revision_label') from entities "
                                   "where category='routers' and kind='revision' and brand=? and parent_id is not null", (brand,)):
        if lab:
            out.setdefault(par, {}).setdefault(lab, []).append(rid)
    return out


def asus_names(html):
    """Plain model names of the ASUS EOL page (eol-name cards). Names with a parenthesised note are dropped. Pure."""
    import html as H
    return [H.unescape(x).strip() for x in re.findall(r'class="eol-name">([^<]*)<', html) if "(" not in x]


_W = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="[\d.]+" yMax="[\d.]+">([^<]*)</word>')
_DT = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")


def tp_rows(bbox):
    """[(model, version, region, eos_iso)] from `pdftotext -bbox-layout` of the TP-Link EOS list. A row is anchored on its version cell; the date cells
    (x >= 500, vertically centred so not on the anchor line) go to the nearest anchor and only when that is clearly nearer than the next one; a row
    must end with exactly one region cell and exactly one EOS-date cell (x >= 630), else it is dropped. 'Before 2018' style dates are dropped. Pure."""
    out = []
    for page in bbox.split("<page ")[1:]:
        ws = [(float(x), float(y), t.replace("&amp;", "&")) for x, y, t in _W.findall(page)]
        anchors = sorted({round(y, 1) for x, y, t in ws if 150 <= x < 240 and re.fullmatch(r"\d+\.\d+", t)})
        if not anchors:
            continue
        recs = {a: {"n": [], "reg": [], "ver": [], "nd": [], "ed": []} for a in anchors}
        for x, y, t in ws:
            near = sorted(anchors, key=lambda a: abs(a - y))
            a = near[0]
            if abs(a - y) < 1.5:
                if x < 150:
                    recs[a]["n"].append((x, t))
                elif x < 240:
                    recs[a]["ver"].append(t)
                elif x < 310:
                    recs[a]["reg"].append(t)
            if x >= 500 and (_DT.match(t) or t in ("Before", "2018")):
                if abs(a - y) > 40 or (len(near) > 1 and abs(near[1] - y) - abs(a - y) < 8):
                    continue
                recs[a]["ed" if x >= 630 else "nd"].append(t)
        for r in recs.values():
            model = " ".join(t for _, t in sorted(r["n"]))
            if model and len(r["ver"]) == 1 and len(r["reg"]) == 1 and len(r["ed"]) == 1 and len(r["nd"]) <= 1 and _DT.match(r["ed"][0]):
                mm, dd, yy = map(int, _DT.match(r["ed"][0]).groups())
                try:
                    out.append((model, r["ver"][0], r["reg"][0], datetime(yy, mm, dd).strftime("%Y-%m-%d")))
                except ValueError:
                    pass
    return out


def pdf_bbox(content):
    """pdftotext -bbox-layout output for PDF bytes; raises RuntimeError on a nonzero exit or empty output."""
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "eos.pdf"
        f.write_bytes(content)
        r = subprocess.run(["pdftotext", "-bbox-layout", str(f), "-"], capture_output=True, text=True, timeout=120)
    if r.returncode != 0 or "<page " not in r.stdout:
        raise RuntimeError(f"pdftotext rc={r.returncode} {r.stderr.strip()[:100]}")
    return r.stdout


def tp_pick(revs, models, g):
    """{label: eos_iso} for one model's stored revisions {label: [entity ids]}: a numeric version needs exactly ONE stored entity (across labels),
    one list key over the model names, one date, and a US row. Pure."""
    taken = {}
    for lab, ids in revs.items():
        taken.setdefault(vnum(lab), []).extend(ids)
    found = {}
    for lab in revs:
        v = vnum(lab)
        hit = [g[(norm(mn), v)] for mn in models if (norm(mn), v) in g]
        if len(taken[v]) == 1 and len(hit) == 1 and len(hit[0][0]) == 1 and hit[0][1]:
            found[lab] = next(iter(hit[0][0]))
    return found


def vnum(v):
    try:
        return Decimal(str(v).lstrip("Vv"))
    except InvalidOperation:
        return None


def tp_by_key(rows):
    """{(norm(model), Decimal version): (set of EOS dates over every region, has_US_row)} Pure."""
    g = {}
    for m, v, reg, d in rows:
        k = (norm(m), vnum(v))
        if k[1] is None:
            continue
        ds, us = g.get(k, (set(), False))
        g[k] = (ds | {d}, us or reg == "US")
    return g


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
        err = self.discover_asus(refs, stats, net) or self.discover_tplink(refs, stats, net)
        return C.Discovery(refs, err is None, err, stats)

    def discover_asus(self, refs, stats, net):
        r = net.get(ASUS_URL, DELAY)
        if not hasattr(r, "status_code") or r.status_code != 200:
            return f"asus eol page {getattr(r, 'status_code', r)}"
        names = {norm(x) for x in asus_names(r.text)}
        n0 = len(refs)
        for ent, k in sorted(known_models("asus").items()):
            if any(norm(m) in names for m in k["models"]):
                refs.append(C.Ref(SOURCE, ent, ASUS_URL, {"brand": "asus", "model": k["model"], "maker": "asus"}))
        stats["asus"] = len(refs) - n0

    def discover_tplink(self, refs, stats, net):
        r = net.get(TP_FAQ, DELAY)
        m = re.search(r'href="(https://static\.tp-link\.com/[^"]*EOS_List_Home[^"]*\.pdf)"', r.text if hasattr(r, "text") else "")
        if not m:
            return "tp-link faq: no EOS list link"
        pdf = net.get(m[1], DELAY)
        if not hasattr(pdf, "status_code") or pdf.status_code != 200:
            return f"tp-link eos pdf {getattr(pdf, 'status_code', pdf)}"
        try:
            g = tp_by_key(tp_rows(pdf_bbox(pdf.content)))
        except (RuntimeError, OSError, subprocess.SubprocessError) as e:
            return f"tp-link eos pdf extraction failed: {e}"
        if len(g) < 50:      # the list has ~565 keys; a near-empty parse is a structural failure, not "no matches"
            return f"tp-link eos pdf: only {len(g)} model+version keys parsed"
        revs, mods = known_revisions("tp_link"), known_models("tp_link")
        n0 = len(refs)
        for ent, k in sorted(mods.items()):
            found = tp_pick(revs.get(ent, {}), k["models"], g)
            if found:
                refs.append(C.Ref(SOURCE, ent, m[1], {"brand": "tp_link", "model": k["model"], "maker": "tplink", "revs": found}))
        stats["tp_link"] = len(refs) - n0
        stats["tp_link_pdf_rows"] = len(g)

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
    title = {"glinet": "GL.iNet firmware versions and support status", "netgear": "NETGEAR end-of-service product list",
             "tplink": "TP-Link US end-of-sales (EOS) list", "asus": "ASUS end-of-life product list"}.get(maker, "router EOL source")
    pr.sources = [{"id": "s1", "url": snap.ref.url, "snapshot": snap.snapshot, "tier": "manufacturer", "source_id": SOURCE, "title": title}]
    if maker == "netgear":      # CSV on assets.contentstack.io (document_host): inherit the linking page's disposition (source policy)
        pr.sources[0]["linked_from"] = NG_PAGE
    if maker == "tplink":       # PDF on static.tp-link.com (document_host), linked from the TP-Link US support FAQ
        pr.sources[0]["linked_from"] = TP_FAQ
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
    elif maker == "asus":
        txt = "Listed by ASUS as end-of-life"
        add("sup.eol_policy", txt, txt, txt)
    elif maker == "tplink":
        for lab, d in sorted((b.get("revs") or {}).items()):
            txt = (f"TP-Link end of sales (EOS) {d}, hardware version {lab} (TP-Link US EOS list). TP-Link policy: end of maintenance (no further support "
                   "or maintenance) is usually 3 years after EOS; no model-specific end date is published")
            pr.identifiers.append({"scheme": "hw_version", "value": f"{model} {lab}", "value_raw": f"{model} {lab}", "issuer": brand, "market": "US",
                                   "package_level": "revision", "role": "key", "revision_label": lab, "sources": ["s1"]})
            pr.claims.append(C.claim(f"{model} {lab}", "sup.eol_policy", txt, None, txt, "s1", ADAPTER, "adapter", snap.fetched_at,
                                     locator={"hw_rev": lab, "model_code": model, "doc": snap.ref.url}, quote=txt))
            out.append("sup.eol_policy")
    if not out:
        pr.absences.append({"key": "*", "reason": "no maker-stated end-of-support date for this model (or conflicting SKU dates)", "source": "s1"})
    pr.fingerprints = {"raw": snap.snapshot, "keys": out}
    return pr


if __name__ == "__main__":
    _run.main(RouterEol())
