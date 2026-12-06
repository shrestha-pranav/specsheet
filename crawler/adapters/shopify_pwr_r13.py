#!/usr/bin/env python3
"""Round-13 (A2-pwr 2026-12-01) Shopify-store adapters for makers whose hosts were flipped to crawl agent by source-policy 2026-12-01.2.
New module so the audited shopify_chargers / shopify_powerstations fingerprints do not move.

chargers       OtterBox (www.otterbox.com, 'specification-list' ul), Nimble (gonimble.com), LENTION (www.lention.com). Same fetch, row reader
               (_charger.read_rows) and claim semantics as shopify_chargers; only discover filters, row extraction and the identity rule differ.
power-stations Dabbsson (www.dabbsson.com, 'spec-cell' title/value rows under h3 sections), FOSSiBOT (www.fossibot.com, uk-grid rows under h4
               sections; US-version variants only). Same parse_station() as shopify_powerstations.
Not built (records in team/reports/2026-12-01-A2-pwr.md): ESR (no spec rows or model on the page), VTOMAN (PageFly pages: comparison tables
spanning several models, no per-model spec block), Zendure (EU-market SKUs, balcony sets), DJI (not Shopify; /power-500|1000|2000/specs is server-rendered and robots-open, but one page mixes the DYM*L (US) and DYM*H (220 V) variants in every output cell: needs a per-variant cell splitter, left for a follow-up).

discover : {base}/products.json, per-brand predicate (single-unit models only; bundles, '+', solar generator sets, accessories dropped).
Identity : OtterBox  maker part number = the single unit variant SKU (77-000766); the page prints no model name.
           Nimble    SKU stem of the unit variants (NB-AL-PD45W-1C-14378), colour/region suffix letters kept (no printed model).
           LENTION   model in the title parentheses (SW600U).
           Dabbsson  printed 'Model' row (DBS1000 Pro); unit SKU (USOWDBS1000PRO-B-US001) is a configuration alias.
           FOSSiBOT  US-version unit SKU minus the 'US' prefix and colour (F1800, F3600-Pro); no US variant = absence.
"""
import html, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import _contract as C
import _charger as G
import _powerbank as P
import _powerstation as PS
import _run
import shopify_chargers as SC
import shopify_powerstations as SP

VERSION = 1
DELAY = 1.0


def _skus(prod):
    return [(v.get("sku") or "").strip() for v in prod.get("variants") or [] if (v.get("sku") or "").strip()]


def _spec_ul(page):
    """OtterBox: <ul class="specification-list"><li><p class="product-key-feature-title">Label:</p><div>...value...</div></li> -> html table."""
    out = []
    for ul in re.findall(r'<ul class="specification-list">(.*?)</ul>\s*</div>\s*</div>', page, re.S):
        for lab, val in re.findall(r'<p class="product-key-feature-title">(.*?)</p>\s*<div>(.*?)</div>\s*</li>', ul, re.S):
            lab = G.clean(re.sub(r"<[^>]+>", " ", lab)).rstrip(":")
            val = G.clean(re.sub(r"</li>\s*<li", " ; <li", val))
            if lab and val:
                out.append(f"<tr><th>{html.escape(lab)}</th><td>{html.escape(val)}</td></tr>")
    return "<table>" + "".join(out) + "</table>" if out else ""


class _ChgR13(SC._ShopC):
    version, categories = VERSION, {"chargers"}
    brand_name = None

    def parse(self, snap, blobs, profile):
        import gzip, json
        d = json.loads(gzip.decompress(blobs.read(snap.snapshot, ".json.gz")))
        return G.parse_store(self, snap, self.page_of(d["page"]), d.get("product") or {})

    def page_of(self, page):
        return page


class OtterboxChargers(_ChgR13):
    id, source_id, base, brand, brand_name = "otterbox_chargers", "otterbox-us-chargers", "https://www.otterbox.com", "otterbox", "OtterBox"

    def keep(self, p):
        t = p.get("title") or ""
        return bool(re.search(r"wall charger", t, re.I)) and not re.search(r"bundle|\+|kit|wireless|magnetic|cable(?! charger)", t.replace("With Retractable Cable", ""), re.I) or \
            bool(re.fullmatch(r"\d+W Wall Charger With Retractable Cable", t))

    def page_of(self, page):
        return page + _spec_ul(page)

    def model_of(self, rows, skus, title, handle):
        pn = sorted({s for s in skus if re.fullmatch(r"77-\d{6}", s)})
        return (pn[0], "maker part number (variant SKU 77-xxxxxx; no model name printed)") if len(pn) == 1 else (None, f"part numbers {pn or skus}")


class NimbleChargers(_ChgR13):
    id, source_id, base, brand, brand_name = "nimble_chargers", "nimble-us-chargers", "https://gonimble.com", "nimble", "Nimble"
    extra_not = r"car charger|portable|powerbank|power bank|wireless|podium|fold|powerstack|\bpad\b"

    def keep(self, p):
        return (p.get("product_type") or "") in ("cell-phone-wall-chargers", "Wall Charger") and bool(re.search(r"wall charger", p.get("title") or "", re.I)) \
            and not (self.extra_not and re.search(self.extra_not, p.get("title") or "", re.I))

    DROP = {"out.ports", "out.max_single_port_w", "out.port_count", "out.usb_c_count", "out.usb_a_count", "pd.max_fixed_voltage", "pd.pps", "out.rated_w"}

    def parse(self, snap, blobs, profile):
        """The shared row reader mis-reads Nimble's 'USB-C PD & QC USB-C Output' / 'USB-C + USB-C Output' labels (the Duo 32W lost its USB-C port
        and published the 12 W USB-A one as the single-port maximum), so its port keys are replaced by two narrow readers of the maker's own spec rows:
        out.max_single_port_w = the largest watt figure printed in a single-port '... Output' row ('+' rows, input and simultaneous rows skipped);
        pd.pps = True only when the spec feature list names 'Programmable Power Supply (PPS)' (affirmative only)."""
        import gzip, json
        d = json.loads(gzip.decompress(blobs.read(snap.snapshot, ".json.gz")))
        pr = G.parse_store(self, snap, d["page"], d.get("product") or {})
        model = next((i["value"] for i in pr.identifiers if i.get("scheme") == "mfr_model"), None)
        if not model:
            return pr
        pr.claims = [c for c in pr.claims if c["key"] not in self.DROP]
        rows = G.page_rows(d["page"], d["product"].get("body_html") or "" if d.get("product") else "")
        best = None
        for lab, ls in rows:
            v = " ".join(ls)
            if re.search(r"output", lab, re.I) and not re.search(r"\+|input|simultaneous", lab, re.I):
                ws = [float(x) for x in re.findall(r"(\d+(?:\.\d+)?)\s*W\b", v)]
                if ws and (best is None or max(ws) > best[0]):
                    best = (max(ws), f"{lab}: {v}")
        if best:
            G.emit(pr, self.adapter, snap, model, "out.max_single_port_w", best[0], best[1][:300], "single-port Output rows (largest watt figure)")
        txt = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<script.*?</script>|<style.*?</style>", "", d["page"], flags=re.S)))
        m = re.search(r"Technical specifications(.{0,1500}?)Works with", txt)
        if m and re.search(r"Programmable Power Supply \(PPS\)", m[1]):
            G.emit(pr, self.adapter, snap, model, "pd.pps", True, "Programmable Power Supply (PPS)", "spec feature list", quote="the maker's spec feature list names PPS")
        return pr

    def model_of(self, rows, skus, title, handle):
        st = {s.upper() for s in skus if re.fullmatch(r"NB-[A-Z]+-[A-Z0-9]+-[A-Z0-9]+-\d{5}[A-Z]?", s.upper()) and "FAKE" not in s.upper()}
        return (next(iter(st)), "maker SKU (NB-...-#####; no model name printed)") if len(st) == 1 else (None, f"SKUs {sorted(st) or skus}")


class LentionChargers(_ChgR13):
    id, source_id, base, brand, brand_name = "lention_chargers", "lention-us-chargers", "https://www.lention.com", "lention", "LENTION"

    def keep(self, p):
        return (p.get("product_type") or "") == "Wall Chargers"

    def model_of(self, rows, skus, title, handle):
        m = re.findall(r"\(([A-Z]{1,3}\d{3,4}[A-Z]{0,2})\)", title)
        return (m[0], "model in the maker's title") if len(m) == 1 else (None, f"title models {m}")


# ---------------------------------------------------------------------------------------------------------------------------------------
class DabbssonStations(SP._Station):
    id, source_id, base, brand = "dabbsson_stations", "dabbsson-us-stations", "https://www.dabbsson.com", "dabbsson"
    version = 2          # r18 review 12: printed Model must match the SKU stem (the other classes of this module stay @1)

    def keep(self, p):
        t = p.get("title") or ""
        return bool(re.search(r"power station", t, re.I)) and not re.search(
            r"\+|\bx\s*\d|solar generator|solution|battery|cable|\bbag\b|connector|refurb|bundle|kit\b", t, re.I)

    def blocks(self, page, prod, title):
        rows = {}
        i = page.find("product-spec-box-container")
        if i < 0:
            return [], "no spec box"
        seg = page[i:i + 80000]
        heads = [(m.start(), P.clean(m[1])) for m in re.finditer(r"<h3>([^<]+)</h3>", seg)]
        for m in re.finditer(r'<div class="spec-title">(.*?)</div>\s*<div class="spec-value">(.*?)</div>', seg, re.S):
            sec = next((h for pos, h in reversed(heads) if pos < m.start()), "")
            lab = P.clean(m[1])
            if re.search(r"ac\s*\+\s*solar", lab, re.I):
                continue          # combined AC+solar input is not the AC input rating (emit_rows would write in.ac_w twice)
            rows.setdefault(f"{sec} / {lab}" if sec else lab, PS.txt(m[2]))
        return ([("Specs", rows)] if rows else []), (None if rows else "empty spec box")

    def identity(self, prod, page, blocks):
        unit, pkg = [], []
        for v in SP._variants(prod):
            ok = re.fullmatch(r"USOW[A-Z0-9]+-B[A-Z]*-US\d{3}", v["sku"].strip().upper()) and not SP.UNIT_VARIANT_BAD.search(v.get("title") or "") and not re.search(r"\d\s*\*|\*\s*\d", v.get("title") or "")
            (unit if ok else pkg).append(v)
        printed = {v.strip() for _, r in blocks for k, v in r.items() if k.lower().endswith("/ model")}
        if len(printed) != 1:
            return None, f"printed Model rows {sorted(printed)}", unit, pkg
        model = printed.pop().upper()
        if not unit:
            return None, "no unit-only US variant SKU", unit, pkg
        # one consistent model across the printed Model row and the parsed SKU stem (r18 review 12 P1-3: printed DBS1000 PRO vs SKU USOWDBS2000PRO)
        heads = {re.match(r"USOW([A-Z0-9]+)(?:-|$)", v["sku"].strip().upper())[1] for v in unit}
        if len(heads) != 1:
            return None, f"unit SKU stems {sorted(heads)} are not one model", unit, pkg
        head = re.sub(r"^DBS", "", heads.pop())
        pm = re.sub(r"^DBS", "", re.sub(r"[^A-Z0-9]", "", model))
        plus = pm == head + "PLUS" and any(re.search(r"-BPL-US\d{3}$", v["sku"].strip().upper()) for v in unit)     # DBS2300 Plus = SKU ...-BPL-US001
        if pm != head and not plus:
            return None, f"printed Model {model!r} does not match the SKU stem {head!r}", unit, pkg
        return model, None, unit, pkg


class FossibotStations(SP._Station):
    id, source_id, base, brand = "fossibot_stations", "fossibot-us-stations", "https://www.fossibot.com", "fossibot"
    version = VERSION

    def keep(self, p):
        t = p.get("title") or ""
        return bool(re.search(r"power station", t, re.I)) and not SP.PKG_TITLE.search(t) and not re.search(r"all-in-one|storage system", t, re.I)

    def blocks(self, page, prod, title):
        page = re.sub(r"<style.*?</style>|<script.*?</script>|<svg.*?</svg>", " ", page, flags=re.S)
        i = page.find('data-section-type="product-tech-specs"')
        if i < 0:
            return [], "no tech-specs section"
        seg = page[i:i + 90000]
        heads = [(m.start(), P.clean(m[1])) for m in re.finditer(r'<h4 class="uk-text-bold[^"]*">([^<]+)</h4>', seg)]
        rows, mixed = {}, []
        for m in re.finditer(r'<span class="uk-h5 uk-text-bold uk-margin-remove uk-text-break">\s*(.*?)\s*</span>\s*</div>\s*<div class="uk-width-expand">\s*<span class="uk-text-break">(.*?)</span>', seg, re.S):
            sec = next((h for pos, h in reversed(heads) if pos < m.start()), "")
            lab = P.clean(m[1]).rstrip(":").strip()
            val = PS.txt(m[2])
            if re.search(r"ac\s*\+\s*solar", lab, re.I):
                continue
            if re.search(r"\bEU\b.*\bUS\b|\bUS\b.*\bEU\b|\bEU Model\b|\bUS Model\b", val):
                mixed.append(lab)          # one page serves both markets: a market-split cell is not attributable to the US unit
                continue
            rows.setdefault(f"{sec} / {lab}" if sec else lab, val)
        return ([("Specs", rows)] if rows else []), (None if rows else "no spec rows")

    def identity(self, prod, page, blocks):
        unit, pkg, stems = [], [], set()
        for v in SP._variants(prod):
            s = v["sku"].strip()
            m = re.fullmatch(r"US(F\d{3,4}(?:-Pro)?)(?:-(?:Green|Black|Orange|Grey|Gray|White|Blue))?", s, re.I)
            if m and "US" in (v.get("title") or "").upper():
                unit.append(v); stems.add(m[1].upper().replace("-PRO", "-Pro"))
            else:
                pkg.append(v)
        if len(stems) != 1:
            return None, (f"{len(stems)} US unit stems" if stems else "no US-version unit variant"), unit, pkg
        return stems.pop(), None, unit, pkg


CHG_CLASSES = (OtterboxChargers, NimbleChargers, LentionChargers)
STN_CLASSES = (DabbssonStations, FossibotStations)

if __name__ == "__main__":
    which = {c.source_id: c for c in CHG_CLASSES + STN_CLASSES}
    src = sys.argv.pop(1) if len(sys.argv) > 1 and sys.argv[1] in which else None
    if not src:
        raise SystemExit("usage: shopify_pwr_r13.py <source-id> discover|fetch|parse|run  (" + ", ".join(which) + ")")
    _run.main(which[src]())
