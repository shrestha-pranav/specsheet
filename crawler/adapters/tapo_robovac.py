#!/usr/bin/env python3
"""Tapo (TP-Link) robot-vacuum adapter v1 (contract ARCHITECTURE 15.5), category robot-vacuums. A2-vac2 r16 2026-12-01. Source = www.tapo.com.

Host     : www.tapo.com (source-policy: kind maker, crawl agent since 2026-12-01.2; robots.txt read through crawl.Net: allow all except query-string
           and /api paths). The spec table is client-rendered in the browser, but the SAME data ships in the page's own server payload (Next.js
           React Server Components `self.__next_f.push`), so no browser is used: every GET is a plain crawl.Net request (robots + Crawl-delay, 1 s).
discover : /en/smart-home/robot-vacuum -> the header navigation payload lists every product ({name, slug, productSlug}); keep names 'Tapo RV<digits>...'
           whose productSlug ends '-robot-vacuum' (accessories RVA*, and 'tapo-rv30-plus-security-camera', a camera slug, are dropped).
fetch    : one snapshot per model = gzip JSON {page_url, html} of /en/product/<productSlug>.
parse    : pure. Decode the RSC chunks, read `productSpecs` rows ({spec:{specName,...,isParent:false}, content}); first occurrence wins (the payload
           repeats the table; a conflicting repeat is kept in fingerprints). Read: Max Suction Power, Battery Capacity, Dustbin Capacity, Product Dimensions
           (robot and dock halves split on <br>), Mapping/Path Planning (nav.type). Dock suction, water tanks, noise, power draw are not read.
Identity : mfr_model = model name without the brand ('RV50 Omni'); alias 'Tapo RV50 Omni'.
"""
import gzip, json, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import _contract as C
import _robovac as RV
import _run

ID, VERSION, SOURCE = "tapo_robovac", 1, "tapo-us-robovac"
CATEGORIES = {"robot-vacuums"}
ADAPTER = f"{ID}@{VERSION}"
HOST = "www.tapo.com"
LISTING = f"https://{HOST}/en/smart-home/robot-vacuum"
NAV = re.compile(r'"name":"Tapo (RV\d[^"]*)","slug":"([^"]*)","productSlug":"([^"]*-robot-vacuum)"')
CHUNK = re.compile(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)')
SPEC = re.compile(r'"specName":"([^"]*)","specId":\d+,"updatedAt":"[^"]*","createdAt":"[^"]*","isParent":false\},"content":"((?:[^"\\]|\\.)*)"')


def rsc(html):
    out = []
    for c in CHUNK.findall(html or ""):
        try:
            out.append(json.loads('"' + c + '"'))
        except ValueError:
            pass
    return "".join(out)


def nav_models(html):
    """-> [(name, productSlug)] in listing order, deduplicated."""
    seen, out = set(), []
    for name, _slug, ps in NAV.findall(rsc(html)):
        if ps not in seen:
            seen.add(ps)
            out.append((name, ps))
    return out


def spec_rows(html):
    """-> (rows {specName: content}, conflicts [specName])."""
    rows, conflicts = {}, []
    for name, content in SPEC.findall(rsc(html)):
        content = json.loads('"' + content + '"')
        if name in rows and rows[name] != content:
            conflicts.append(name)
        rows.setdefault(name, content)
    return rows, conflicts


def model_name(html):
    m = re.search(r'"id":"product-model-name","children":"Tapo (RV[^"]*)"', rsc(html))
    return m[1].strip() if m else None


def split_dims(v):
    """'Robot Vacuum: 342.2 × 341.8 × 78.5 mm (...)<br>Dock: ...' -> (robot cell, dock cell). A cell with no label is the robot."""
    robot = dock = None
    for part in re.split(r"(?i)<br\s*/?>|</br>", v or ""):
        p = RV.text(part)
        if re.match(r"(?i)(all-in-one |auto-empty |omni )?(dock|base|station)\b", p):
            dock = dock or p
        elif p:
            robot = robot or p
    return robot, dock


def round_dims(s):
    """Round body 'Robot Vacuum: Φ350*100.3mm' -> diameter x diameter x height, else None (dims_mm handles boxes)."""
    m = re.search(r"[Φφ⌀]\s*(\d+(?:\.\d+)?)\s*[x×*]\s*(\d+(?:\.\d+)?)\s*mm", s or "")
    return {"length": float(m[1]), "width": float(m[1]), "height": float(m[2])} if m else None


class TapoRobovac:
    id, version, source_id, categories = ID, VERSION, SOURCE, CATEGORIES

    def __init__(self):
        self.store = C.BlobStore(SOURCE)

    def discover(self, checkpoint, net):
        r = net.get(LISTING, 1.0)
        if not hasattr(r, "status_code") or r.status_code != 200:
            return C.Discovery([], False, f"listing: {getattr(r, 'status_code', r)}", {})
        ms = nav_models(r.text)
        refs = [C.Ref(SOURCE, re.sub(r"[^a-z0-9]+", "-", n.lower()).strip("-"), f"https://{HOST}/en/product/{ps}", {"model": n, "product_slug": ps}) for n, ps in ms]
        return C.Discovery(refs, bool(refs), None if refs else "no robot models in the navigation payload", {"models": len(refs)})

    def fetch(self, ref, prior, net):
        now = time.strftime("%FT%TZ", time.gmtime())
        r = net.get(ref.url, 1.0)
        if not hasattr(r, "status_code") or r.status_code != 200:
            s = C.Snapshot("sha256:", ref, getattr(r, "status_code", r) or "breaker", now, ref.url, {})
            self.store.append(s, ADAPTER, ".json.gz")
            return s
        blob = gzip.compress(json.dumps({"page_url": r.url, "html": r.text}, sort_keys=True).encode(), 6, mtime=0)
        s = C.Snapshot(self.store.put(blob, ".json.gz"), ref, 200, now, r.url, {"etag": r.headers.get("ETag"), "last_modified": r.headers.get("Last-Modified")})
        self.store.append(s, ADAPTER, ".json.gz")
        return s

    def parse(self, snap, blobs, profile):
        return parse_bundle(snap, RV.read_bundle(blobs, snap))


def parse_bundle(snap, b):
    pr = C.ParseResult()
    pr.sources = [{"id": "s1", "url": snap.ref.url, "snapshot": snap.snapshot, "tier": "manufacturer", "title": "Tapo product page " + snap.ref.key}]
    html = b.get("html") or ""
    name = model_name(html)
    if not name:
        pr.absences.append({"key": "*", "reason": "no product-model-name in the page payload", "source": "s1"})
        return pr
    pr.identifiers.append(RV.ident("mfr_model", RV.plus(name), "model", "tp_link", raw="Tapo " + name, series=re.match(r"[A-Z]+\d+", name)[0]))
    pr.aliases.append({"text": "Tapo " + name, "kind": "marketing_name"})
    rows, conflicts = spec_rows(html)
    if not rows:
        pr.absences.append({"key": "*", "reason": "no productSpecs rows in the page payload", "source": "s1"})

    def add(k, v, raw, label, cond=None):
        RV.add(pr, ADAPTER, snap, name, k, v, raw, label, cond)
    for lab, v in rows.items():
        l, t = lab.lower(), RV.text(v)
        if l == "max suction power":
            add("clean.suction_pa", RV.pa(t), t, lab, {"claim_basis": "mfr_unstated"})
        elif l == "battery capacity":
            add("bat.capacity_mah", RV.mah(t), t, lab)
        elif l == "dustbin capacity":
            add("clean.dustbin_ml", RV.ml(t), t, lab)
        elif l == "mapping/path planning":
            add("nav.type", RV.navigation(t), t, lab)
        elif l == "product dimensions":
            robot, dock = split_dims(v)
            d = round_dims(robot) or RV.dims_mm(robot)
            if d:
                d = RV.robot_dims(d)
                add("phys.robot_dimensions", d, robot, lab); add("phys.robot_height_mm", RV.robot_height(d), robot, lab)
            if dock and (dd := RV.dims_mm(dock)):
                add("phys.dock_dimensions", dd, dock, lab)
    read = ("max suction power", "battery capacity", "dustbin capacity", "mapping/path planning", "product dimensions")
    pr.fingerprints = {"raw": snap.snapshot, "labels": sorted(rows), "conflicting_repeats": conflicts,
                       "unmapped": {k: v[:100] for k, v in rows.items() if k.lower() not in read}}
    return pr


if __name__ == "__main__":
    _run.main(TapoRobovac())
