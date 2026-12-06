#!/usr/bin/env python3
"""VTOMAN portable power station adapter v1 (r14 A2-dji 2026-12-01), category power-stations, source vtoman-us-stations.

New module (shopify_powerstations / shopify_pwr_r13 fingerprints stay put). Host vtoman.com (Shopify; crawl agent since source-policy 2026-12-01.2;
robots.txt allows /products, Disallow lines are cart/checkout/account/filters only). Fetch / discover are the shared Shopify ones (products.json + product
page + <handle>.json in one blob, 1 req/s + robots Crawl-delay through crawl.Net).

discover : products.json titles naming a Power Station, minus other markets ('ONLY MEX', 'CANADA ONLY', 'Mexico'), solar-panel / solar-generator / battery /
           jump-starter / bundle pages. 'with Jumper Cable' is the unit (the shared PKG_TITLE would drop it).
parse    : pure. PageFly pages carry (a) a per-product spec table whose 'Product Name' row names this product (4-cell rows = two label/value pairs, a
           pair with a label and no value is a section header of its column), printed twice (desktop + mobile copy), and (b) multi-model COMPARISON tables
           ('Product | Jump 1800 | FlashSpeed 1500 | ...'). Comparison binding (column-per-model): a table is used only when its header names exactly one
           VTOMAN model per column, all different, AND exactly one column is this page's own model; only that column's cells are read, as rows
           'Comparison / <label>'. Never another model's column, never a cross-page value (the same model prints different values on different pages:
           Jump 600X 299 Wh vs 268.8 Wh). Any key the spec table and the comparison column both produce with different values is dropped from both
           (fingerprints.comparison_conflicts); a label whose two spec-table copies disagree is dropped.
Identity : the unit variant SKU stem ('A-US-JUMP600X-NEW' -> JUMP600X, 'A-US-FlashSpeed-2400' -> FlashSpeed 2400), which must be contained in the
           spec table's Product Name; one stem and one Product Name, else absence. Accessory variants ('...-A-US-VS400' panels) are packages.
"""
import re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import _contract as C
import _powerbank as P
import _powerstation as PS
import _run
import shopify_powerstations as SP
from pecron_stations import APPROX

VERSION = 2
MODEL_NAME = re.compile(r"^(?:vtoman\s+)?(jump|flashspeed)\s*(pro)?\s*(\d{3,4}x?)$", re.I)
OTHER_MARKET = re.compile(r"only\s*mex|canada only|\bmexico\b|\bmex\b", re.I)
NOT_UNIT = re.compile(r"cable for|solar generator|\bpanel\b|battery|jump starter|\bkit\b|bundle|\+|\bcharger\b|adapter|\bbag\b|case\b|deposit|refurb", re.I)


def cells(tr):
    return [P.clean(c) for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, re.S)]


def tables(page):
    page = re.sub(r"<style.*?</style>|<script.*?</script>|<svg.*?</svg>", " ", page, flags=re.S)
    return [[cells(tr) for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S)] for t in re.findall(r"<table[^>]*>(.*?)</table>", page, re.S)]


def spec_rows(tbs):
    """-> ({label: value}, [product names], [labels dropped for disagreeing copies])."""
    seen, names = {}, []
    for rows in tbs:
        pn = [r for r in rows if len(r) >= 2 and re.fullmatch(r"(?i)product name", r[0])]
        if not pn or any(len(r) not in (2, 4) for r in rows):
            continue                                   # not a spec table (comparison tables have 4+ columns of models, or no Product Name row)
        if len(rows[0]) > 4 or (len(rows[0]) not in (2, 4)):
            continue
        sec = [""] * (len(rows[0]) // 2)
        for r in rows:
            for i in range(0, len(r), 2):
                lab, val = r[i].rstrip(":").strip(), r[i + 1]
                if not lab:
                    continue
                if not val:
                    sec[i // 2] = lab; continue
                if re.fullmatch(r"(?i)product name", lab):
                    names.append(val); continue
                seen.setdefault(f"{sec[i // 2]} / {lab}" if sec[i // 2] else lab, []).append(val)
    out, dropped = {}, []
    for k, vs in seen.items():
        if len({re.sub(r"\s+", "", v) for v in vs}) > 1:      # whitespace-only differences between the desktop / mobile copies are not disagreements
            dropped.append(k)
        elif not APPROX.search(vs[0]) and not PS.dash(vs[0]):
            out[k] = vs[0]
    return out, names, dropped


def comparison_rows(tbs, own):
    """Column-per-model binding. -> ({'Comparison / label': value}, n tables used)."""
    out, used = {}, 0
    for rows in tbs:
        if len(rows) < 2 or len(rows[0]) < 3:
            continue
        hdr = rows[0][1:]
        ms = [MODEL_NAME.match(h.strip()) for h in hdr]
        if not all(ms):
            continue                                   # a header cell that does not name exactly one model
        keys = [(m[1].lower(), (m[2] or "").lower(), m[3].lower()) for m in ms]
        if len(set(keys)) != len(keys):
            continue
        mine = [i for i, k in enumerate(keys) if k == own]
        if len(mine) != 1:
            continue
        used += 1
        for r in rows[1:]:
            if len(r) != len(rows[0]) or not r[0].strip():
                continue
            v = r[1 + mine[0]]
            if v and not APPROX.search(v) and not PS.dash(v):
                out.setdefault(f"Comparison / {r[0].rstrip(':').strip()}", v)
    return out, used


MODEL_TOK = re.compile(r"(?<![A-Za-z0-9])(jump|flashspeed)[\s-]*(pro)?[\s-]*(\d{3,4})(x?)(?![A-Za-z0-9])", re.I)


def model_tuples(text):
    """Whole-token model names in `text` -> {(line, 'pro'|'', digits, 'x'|'')}; 'JUMP600' and 'Jump 600X' are different models."""
    return {(m[1].lower(), (m[2] or "").lower(), m[3], m[4].lower()) for m in MODEL_TOK.finditer(text or "")}


class VtomanStations(SP._Station):
    id, source_id, base, brand, version = "vtoman_stations", "vtoman-us-stations", "https://vtoman.com", "vtoman", VERSION

    def keep(self, p):
        t = p.get("title") or ""
        return bool(re.search(r"power station", t, re.I)) and not OTHER_MARKET.search(t) and not NOT_UNIT.search(t)

    def _model(self, prod):
        stems = set()
        for v in SP._variants(prod):
            m = re.fullmatch(r"A-US-((?:JUMP|FlashSpeed)[- ]?(?:Pro[- ])?\d{3,4}X?)(?:-NEW)?", v["sku"].strip(), re.I)
            if m:
                stems.add(re.sub(r"-", " ", m[1]))
        return stems

    def identity(self, prod, page, blocks):
        unit = [v for v in SP._variants(prod) if re.fullmatch(r"A-US-(?:JUMP|FlashSpeed)[- ]?(?:Pro[- ])?\d{3,4}X?(?:-NEW)?", v["sku"].strip(), re.I)]
        pkg = [v for v in SP._variants(prod) if v not in unit]
        stems = {re.sub(r"-", " ", re.fullmatch(r"A-US-(.*?)(?:-NEW)?", v["sku"].strip(), re.I)[1]) for v in unit}
        names = {PS.txt(v) for _, r in blocks for k, v in r.items() if k == "__product_name__"}
        if len(stems) != 1:
            return None, f"{len(stems)} unit SKU stems {sorted(stems)}", unit, pkg
        stem = stems.pop()
        # one consistent model across SKU stem, printed Product Name and the product title (r18 review 12 P1-3: stem JUMP600 is not 'Jump 600X')
        st = model_tuples(stem)
        if len(names) != 1 or not st or model_tuples(next(iter(names))) != st:
            return None, f"Product Name {sorted(names)} does not name the same model as SKU stem {stem}", unit, pkg
        tt = model_tuples((prod.get("title") or ""))
        if tt and tt != st:
            return None, f"product title models {sorted(tt)} differ from SKU stem {stem}", unit, pkg
        return stem, None, unit, pkg

    def blocks(self, page, prod, title):
        tbs = tables(page)
        rows, names, dropped = spec_rows(tbs)
        if not rows and not names:
            return [], "no spec table with a Product Name row"
        rows = dict(rows)
        rows["__product_name__"] = names[0] if len(set(names)) == 1 else ""
        self._dropped = dropped
        return [("Specs", rows)], None

    def parse(self, snap, blobs, profile):
        import gzip, json
        d = json.loads(gzip.decompress(blobs.read(snap.snapshot, ".json.gz")))
        page, prod = d["page"], d.get("product") or {}
        tbs = tables(page)
        base = SP.parse_station(self, snap, page, prod)
        model = next((i["value"] for i in base.identifiers if i.get("scheme") == "mfr_model"), None)
        if not model:
            return base
        base.fingerprints["spec_label_disagreements"] = getattr(self, "_dropped", [])
        m = re.fullmatch(r"(?i)(jump|flashspeed)\s*(pro)?\s*(\d{3,4}x?)", model.strip())
        own = (m[1].lower(), (m[2] or "").lower(), m[3].lower()) if m else None
        crows, used = comparison_rows(tbs, own) if own else ({}, 0)
        base.fingerprints["comparison_tables_used"] = used
        if not crows or base.fingerprints["spec_label_disagreements"]:
            return base               # a disagreeing spec label leaves its key unresolved: the comparison column does not fill it in
        cmp_pr = C.ParseResult()
        cmp_pr.fingerprints = {}
        base.fingerprints["comparison_unmapped"] = {k: v[:80] for k, v in PS.emit_rows(cmp_pr, f"{self.id}@{VERSION}", snap, model, crows, "comparison").items()}
        have = {}
        for c in base.claims:
            have.setdefault(c["key"], []).append(json.dumps(c.get("value"), sort_keys=True))
        conflicts = set()
        for c in cmp_pr.claims:
            if c["key"] in have and json.dumps(c.get("value"), sort_keys=True) not in have[c["key"]]:
                conflicts.add(c["key"])
        base.fingerprints["comparison_conflicts"] = sorted(conflicts)
        base.claims = [c for c in base.claims if c["key"] not in conflicts]
        ids = {c["id"] for c in base.claims}
        base.claims += [c for c in cmp_pr.claims if c["key"] not in conflicts and c["id"] not in ids and c["key"] not in have]
        return base


CLASSES = (VtomanStations,)

if __name__ == "__main__":
    _run.main(VtomanStations())
