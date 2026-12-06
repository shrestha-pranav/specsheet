#!/usr/bin/env python3
"""Proscenic robot-vacuum adapter v1 (contract ARCHITECTURE 15.5), category robot-vacuums. A2-vac2 r16 2026-12-01. Source = www.proscenic.com (Shopify).

Host     : www.proscenic.com (source-policy: kind maker, crawl agent since 2026-12-01.2). The storefront serves the 'Robot Vacuums Specs Comparison
           Table' only after client-side rendering (no JSON endpoint carries it: products.json has marketing body_html, metafields are empty), so the
           page is rendered in the headless browser (crawler/browser.py: robots + policy check per page, honest UA, >= 1 s, third parties blocked,
           run under .venv-browser/bin/python). products.json and /products/<handle>.json go through crawl.Net as for every Shopify source.
discover : /products.json -> titles 'Proscenic <model> Robot Vacuum' (refurbished, accessories, mop packs, window / cordless / wet-dry machines dropped).
fetch    : bundle = {page_url, html (RENDERED page), products: [/products/<handle>.json ...]}.
parse    : pure. Comparison table = N columns (product-comparison-list-<n>), each with a <select> whose selected option names the model and its URL,
           and list-item-<k> cells aligned to the label column. The column whose option URL is this model's own page is read: Navigation Type,
           Battery Capacity, Suction Power. Noise / runtime / brush / dock rows are not read.
Identity : one consistent model across column label, column URL (unique) and the title (r18 review 12: otherwise abstain). mfr_model = 'Q20 Plus' (the title's model name; Proscenic prints no regulatory code on the page), variant SKUs (88014711402-1) are aliases.
"""
import gzip, json, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import _contract as C
import _robovac as RV
import _run

ID, VERSION, SOURCE = "proscenic_robovac", 2, "proscenic-us-robovac"
CATEGORIES = {"robot-vacuums"}
ADAPTER = f"{ID}@{VERSION}"
HOST = "www.proscenic.com"
NOT = re.compile(r"(?i)window|cordless|wet[- ]?dry|\bmop\b|cleaning solution|new arrival")


def model_of(p):
    t = RV.text(p.get("title", ""))
    if not RV.skus(p) or RV.NOISE_TITLE.search(t) or NOT.search(t):
        return None
    m = re.match(r"(?i)(?:updated version\W*)?proscenic\s+([A-Za-z]\d+[A-Za-z0-9+ ]*?)\s+robot vacuum\b", t)
    return m[1].strip() if m else None


class ProscenicRobovac:
    id, version, source_id, categories = ID, VERSION, SOURCE, CATEGORIES

    def __init__(self):
        self.store = C.BlobStore(SOURCE)
        self._b = None

    def discover(self, checkpoint, net):
        ps, stop = RV.catalogue(net, HOST)
        refs = RV.refs_from_groups(SOURCE, HOST, RV.group(ps, model_of, lambda p: 0, conflicts := []))
        return C.Discovery(refs, stop is None, stop, {"products": len(ps), "models": len(refs), "identity_conflicts": conflicts})

    def fetch(self, ref, prior, net):
        if self._b is None:
            sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
            from crawler.browser import Browser     # crawler/browser.py (playwright: .venv-browser only)
            self._b = Browser(net)
        now = time.strftime("%FT%TZ", time.gmtime())
        status, final, html = self._b.render(ref.url, wait_ms=6000)
        if status != 200 or not html:
            s = C.Snapshot("sha256:", ref, status if isinstance(status, int) and status else "refused", now, ref.url, {})
            self.store.append(s, ADAPTER, ".json.gz")
            return s
        base = ref.url.split("/products/")[0]
        prods, missing = [], []
        for h in ref.hints.get("handles") or [ref.url.rsplit("/", 1)[1]]:
            j = net.get(f"{base}/products/{h}.json", RV.DELAY)
            if hasattr(j, "status_code") and j.status_code == 200:
                try:
                    prods.append(j.json()["product"]); continue
                except (ValueError, KeyError):
                    pass
            missing.append(h)
        blob = gzip.compress(json.dumps({"page_url": final, "html": html, "products": prods, "missing": missing}, sort_keys=True).encode(), 6, mtime=0)
        s = C.Snapshot(self.store.put(blob, ".json.gz"), ref, 200, now, final, {})
        self.store.append(s, ADAPTER, ".json.gz")
        return s

    def parse(self, snap, blobs, profile):
        return parse_bundle(snap, RV.read_bundle(blobs, snap))


def _norm(x):
    return re.sub(r"[^a-z0-9]", "", (x or "").lower().replace("+", "plus"))


def comparison(h):
    """-> (labels [..], columns [{model, url, cells [..]}]) from the rendered comparison table; ([], []) when absent."""
    h = h or ""
    parts = re.split(r'<div class="product-comparison-list(?: product-comparison-list-(title|\d+))?"', h)
    labels, cols = [], []
    for kind, body in zip(parts[1::2], parts[2::2]):
        cells = [RV.text(x) for x in re.findall(r'<div class="list-item-label">(.*?)</div>', body, re.S)]
        if kind == "title":
            labels = cells
        elif kind:
            m = re.search(r'<option value="([^"]*)" selected[^>]*data-url="([^"]*)"', body)
            if m:
                cols.append({"model": RV.text(m[1]), "url": m[2], "cells": cells})
    return labels, cols


def parse_bundle(snap, b):
    pr = C.ParseResult()
    pr.sources = [{"id": "s1", "url": snap.ref.url, "snapshot": snap.snapshot, "tier": "manufacturer", "title": "Proscenic US product page " + snap.ref.key}]
    prods = b.get("products") or []
    canon = next((p for p in prods if snap.ref.url.endswith("/" + p.get("handle", ""))), prods[0] if prods else None)
    name = model_of(canon) if canon else None
    if not name:
        pr.absences.append({"key": "*", "reason": "no robot-vacuum product JSON in bundle", "source": "s1"})
        return pr
    pr.identifiers.append(RV.ident("mfr_model", RV.plus(name), "model", "proscenic", raw=name, series=re.match(r"[A-Za-z]+", name)[0].upper()))
    pr.aliases.append({"text": "Proscenic " + name, "kind": "marketing_name"})
    prods, quarantined = RV.corroborate(prods, canon, model_of)
    RV.variant_idents(pr, prods, "proscenic", RV.plus(name))
    labels, cols = comparison(b.get("html"))
    own = {"/products/" + p.get("handle", "") for p in prods}
    # One consistent model across column label, column URL and the product title's model name: the column must be the ONLY one whose URL is
    # this product's page, and its label (the selected option's name) must name the same model; otherwise abstain (r18 review 12 P1-3).
    mine = [c for c in cols if c["url"].split("?")[0] in own]
    col = mine[0] if len(mine) == 1 else None
    rows, why = {}, "no comparison-table column for this product on the rendered page"
    if col and _norm(col["model"]) != _norm(name):
        why, col = f"comparison column label {col['model']!r} names another model than the product title {name!r} (URL {col['url']})", None
    elif len(mine) > 1:
        why = f"{len(mine)} comparison columns point at this product's URL"
    if col and len(col["cells"]) == len(labels) and sum(_norm(c["model"]) == _norm(col["model"]) for c in cols) == 1:
        rows = dict(zip(labels, col["cells"]))
    else:
        pr.absences.append({"key": "*", "reason": why, "source": "s1"})

    def add(k, v, raw, label, cond=None):
        RV.add(pr, ADAPTER, snap, name, k, v, raw, label, cond)
    for lab, v in rows.items():
        l = lab.lower()
        if l == "navigation type":
            add("nav.type", RV.navigation(v), v, lab)
        elif l == "battery capacity":
            add("bat.capacity_mah", RV.mah(v), v, lab)
        elif l == "suction power":
            add("clean.suction_pa", RV.pa(v), v, lab, {"claim_basis": "mfr_unstated"})
    read = ("navigation type", "battery capacity", "suction power")
    pr.fingerprints = {"raw": snap.snapshot, "labels": labels, "columns": [c["model"] for c in cols], "members": [p.get("handle") for p in prods],
                       "quarantined_members": quarantined, "unmapped": {k: v[:100] for k, v in rows.items() if k.lower() not in read}}
    return pr


if __name__ == "__main__":
    _run.main(ProscenicRobovac())
