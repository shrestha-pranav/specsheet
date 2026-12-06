#!/usr/bin/env python3
"""Corsair internal NVMe SSD adapter v1 (contract ARCHITECTURE 15.5), category ssds. A2-ssd2 r19, 2026-12-05.
Source = Corsair's own support article "Which CORSAIR SSDs Have a DRAM Cache?" (www.corsair.com, policy 2026-12-05.11, maker agent, pending).
Robots (read 2026-12-05): User-agent * disallows only cart/checkout/account/filter combinations; no Crawl-delay. Terms bar crawlers (to_clear, owner
ruling 2026-12-01: terms-only barriers do not block). Two GETs only: the article and /us-sitemap-products-1.xml (identity: orderable part numbers).
discover : the article (table rows) + the sitemap -> every /us/en/p/data-storage/cssd-*mp[67]00*/ URL; ONE Ref per table row that has SKUs (key =
           family-product slug, url = the article + '#<key>'), hints carry that row's SKUs. A model's name therefore never leaks to a sibling.
fetch    : the article HTML, stored as-is (fragment dropped; fetched once per run, shared by every row's snapshot).
parse    : pure. The article table (Family | Product Name | DRAM Cache?) -> hw.dram_type per SKU. A SKU is tied to a table row by the URL slug
           prefix (family + product name, longest wins: mp600-pro-xt-hydro-x-edition = PRO XT); a slug that names no table row writes nothing
           (MP600 GS, Force MP600/MP510, EX drives). The article says the capacity makes no difference, so every capacity of a row is covered.
Values   : check = dram (type/size unstated by the maker: never guessed). cross = dramless (the maker says no DRAM cache; the article describes HMB as the
           general alternative, not a per-model HMB statement, so hw.hmb_support stays unknown and never dramless_hmb). Never inferred from a controller.
Traps    : slug capacity is unreliable ('mp600-pro-nh-800gb' is the F8000GB 8TB part): no capacity claim is written; the part number is the identity.
"""
import html, re, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _contract as C
import _lt as L
import _run

ID, VERSION, SOURCE = "corsair_ssd", 1, "corsair-us-ssd"
CATEGORIES = {"ssds"}
ADAPTER = f"{ID}@{VERSION}"
ARTICLE = "https://www.corsair.com/us/en/explorer/diy-builder/storage/which-corsair-ssds-have-a-dram-cache/"
SITEMAP = "https://www.corsair.com/us-sitemap-products-1.xml"
DELAY = 1.0
PROD = re.compile(r"https://www\.corsair\.com/us/en/p/data-storage/(cssd-[a-z0-9]*mp[67]00[a-z0-9]*)/([a-z0-9-]+)")


def table(page):
    """-> [(family 'MP600', product 'PRO NH', has_dram bool)] from the article's text rows."""
    t = html.unescape(re.sub(r"(?s)<(script|style)[^>]*>.*?</\1>", "", page))
    t = re.sub(r"<[^>]+>", "\n", t)
    lines = [x.strip() for x in t.splitlines() if x.strip()]
    try:
        i = next(k for k, x in enumerate(lines) if x == "DRAM Cache?")
    except StopIteration:
        return []
    out, fam, prod = [], None, None
    for x in lines[i + 1:]:
        if x.startswith("What is a DRAM"):
            break
        if re.fullmatch(r"MP\d{3}", x):
            fam = x
        elif x in ("✅", "❌"):
            if fam and prod:
                out.append((fam, prod, x == "✅"))
            prod = None
        else:
            prod = x
    return out


def family_of(slug, rows):
    best = None
    for fam, prod, dram in rows:
        k = row_key(fam, prod)
        if (slug == k or slug.startswith(k + "-")) and (best is None or len(k) > len(best[0])):
            best = (k, fam, prod, dram)
    return best


def row_key(fam, prod):
    return f"{fam}-{prod}".lower().replace(" ", "-")


def parse_text(snap, page):
    pr = C.ParseResult()
    pr.sources = [L.source(snap, "Corsair support article: Which CORSAIR SSDs Have a DRAM Cache?")]
    rows = table(page)
    want = (snap.ref.hints or {}).get("row")
    skus = (snap.ref.hints or {}).get("skus") or []
    tied, skipped = [], []
    for s in skus:
        b = family_of(s["slug"], rows)
        if not b:
            skipped.append(s["pn"]); continue
        _, fam, prod, dram = b
        if want and row_key(fam, prod) != want:
            continue
        model = f"{fam} {prod}"
        raw = f"{fam} {prod}: " + ("DRAM cache yes" if dram else "DRAM cache no")
        pr.identifiers.append(L.ident("mfr_model", model, "model", "corsair", series=fam))
        pr.identifiers.append(L.ident("mfr_sku", s["pn"], "configuration", "corsair", parent=model))
        pr.aliases.append({"text": f"Corsair {model}", "kind": "marketing_name"})
        L.add(pr, ADAPTER, snap, "hw.dram_type", "dram" if dram else "dramless", raw, "sku", s["pn"], "DRAM cache (support article table)")
        tied.append(s["pn"])
    if not rows:
        pr.absences.append({"key": "*", "reason": "no DRAM Cache? table in the article", "source": "s1"})
    pr.fingerprints = {"raw": snap.snapshot, "rows": [list(r) for r in rows], "tied": len(tied), "not_in_table": skipped,
                       "identity_from": SITEMAP}
    return pr


class CorsairSsd:
    id, version, source_id, categories = ID, VERSION, SOURCE, CATEGORIES

    def __init__(self):
        self.store = C.BlobStore(SOURCE)

    def discover(self, checkpoint, net):
        a = self.article(net)
        r = net.get(SITEMAP, DELAY)
        if a is None or r is None or isinstance(r, str) or r.status_code != 200:
            return C.Discovery([], False, None, {"error": str(getattr(r, "status_code", r))})
        rows = table(a.text)
        skus = {}
        for m in PROD.finditer(r.text):
            skus.setdefault(m[1].upper(), {"pn": m[1].upper(), "slug": m[2], "url": m[0]})
        skus = sorted(skus.values(), key=lambda s: s["pn"])
        refs = []
        for fam, prod, _ in rows:
            k = row_key(fam, prod)
            mine = [s for s in skus if (b := family_of(s["slug"], rows)) and row_key(b[1], b[2]) == k]
            if mine:
                refs.append(C.Ref(SOURCE, k, f"{ARTICLE}#{k}", {"row": k, "skus": mine, "identity_from": SITEMAP}))
        return C.Discovery(refs, True, None, {"skus": len(skus), "rows": len(rows)})

    def article(self, net):
        if getattr(self, "_art", None) is None:
            r = net.get(ARTICLE, DELAY)
            self._art = r if (r is not None and not isinstance(r, str) and r.status_code == 200) else None
        return self._art

    def fetch(self, ref, prior, net):
        now = time.strftime("%FT%TZ", time.gmtime())
        r = self.article(net)
        if r is None:
            st = None
            s = C.Snapshot("sha256:", ref, st or "breaker", now, ref.url, {})
            self.store.append(s, ADAPTER, ".html")
            return s
        s = C.Snapshot(self.store.put(r.content, ".html"), ref, 200, now, ARTICLE, {})
        self.store.append(s, ADAPTER, ".html")
        return s

    def parse(self, snap, blobs, profile):
        return parse_text(snap, blobs.path(snap.snapshot, ".html").read_text(errors="replace"))


if __name__ == "__main__":
    _run.main(CorsairSsd())
