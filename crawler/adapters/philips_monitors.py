#!/usr/bin/env python3
"""Philips monitors (MMD) US adapter v2 (contract ARCHITECTURE 15.5), category monitors (A2-mon3 r19, 2026-12-05).
v2 (A2-philips2 r33, stored pages only): usb.usbc_inputs from 'Signal Input' (only USB-C ports whose own parenthetical names DP Alt mode / DisplayPort Alt
mode; any USB-C item with an unstated or non-DP-Alt role voids the count; downstream ports never count; no zero is ever written) and flk.pwm 'none'
from the explicit 'Flicker-free: Yes' row, else a 'TUV Flicker Free certified' item of 'Regulatory Approvals' (same declaration meaning as BenQ /
Dell / Samsung). Every v1 claim is unchanged.

Source policy: www.usa.philips.com crawl agent (robots 200, no Crawl-delay, monitor /c-p/ pages allowed; Philips terms of use carry no
scraping clause, owner override 2026-12-01). Philips monitors are made by MMD (TP Vision's monitor business); brand id stays `philips`
(registered monitor ids), display name 'Philips (MMD)' via research/monitors/category.yaml (NOT Philips Hue / Signify).
discover : the B2C product sitemaps https://www.usa.philips.com/prx/sitemap-B2C-en_US-products-index.xml -> sub-sitemaps -> /c-p/<CODE>_<NN>/<slug>
           with 'monitor' or 'display' in the slug (support sub-pages and non-monitors dropped). One Ref per model code (the _27 US variant wins).
fetch    : GET the product page; its server-rendered payload carries the spec table as csItemName / csValueName pairs. Only that table (facts) and the
           product title are stored, as JSON {code, url, title, rows: [[label, [values]]]}; the 1 MB page itself is not kept.
parse    : pure; see parse_rows.
"""
import json, re, sys, time, urllib.parse
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _contract as C
import _run

ID, VERSION, SOURCE = "philips_monitors", 2, "philips-us-monitors"
CATEGORIES = {"monitors"}
ADAPTER = f"{ID}@{VERSION}"
DELAY = 2.0
BASE = "https://www.usa.philips.com"
INDEX = BASE + "/prx/sitemap-B2C-en_US-products-index.xml"
LOC = re.compile(r"<loc>([^<]+)</loc>")
URL = re.compile(r"^https://www\.usa\.philips\.com/c-p/([A-Za-z0-9]+)_(\d\d)/([a-z0-9-]+)$")
ITEM = re.compile(r'"csItemName":"([^"]*)","csItemCode":"[^"]*","csItemIsFreeFormat":"\d","csValue":\[(.*?)\]\}')
VAL = re.compile(r'"csValueName":"([^"]*)"')


def _unesc(s):
    """The payload is a JSON string inside a JSON string: after one unescape pass what is left is \\uXXXX and stray backslash escapes."""
    s = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m[1], 16)), s)
    return re.sub(r"\s+", " ", s.replace("\\r", " ").replace("\\n", " ").replace("\\", "")).strip()


class PhilipsMonitors:
    id, version, source_id, categories = ID, VERSION, SOURCE, CATEGORIES

    def __init__(self):
        self.store = C.BlobStore(SOURCE)

    def discover(self, checkpoint, net):
        r = net.get(INDEX, DELAY)
        if not hasattr(r, "status_code") or r.status_code != 200:
            return C.Discovery([], False, f"sitemap index {getattr(r, 'status_code', r)}", checkpoint or {})
        best, complete = {}, True
        for sm in LOC.findall(r.text):
            x = net.get(sm, DELAY)
            if not hasattr(x, "status_code") or x.status_code != 200:
                complete = False
                continue
            for u in LOC.findall(x.text):
                m = URL.match(u)
                if not m or not re.search(r"monitor|display", m[3]):
                    continue
                code = m[1].upper()
                cur = best.get(code)
                if cur is None or (m[2] == "27" and cur[1] != "27"):
                    best[code] = (u, m[2], m[3])
        refs = [C.Ref(SOURCE, code, u, {"variant": v}) for code, (u, v, _) in sorted(best.items())]
        return C.Discovery(refs, complete, None if complete else "a product sub-sitemap failed", {"models": len(refs)})

    def fetch(self, ref, prior, net):
        now = time.strftime("%FT%TZ", time.gmtime())
        r = net.get(ref.url, DELAY)
        if r is None or isinstance(r, str):
            s = C.Snapshot("sha256:", ref, r or "breaker", now, ref.url, {})
            self.store.append(s, ADAPTER, ".json")
            return s
        if r.status_code != 200:
            s = C.Snapshot("sha256:", ref, r.status_code, now, r.url, {})
            self.store.append(s, ADAPTER, ".json")
            return s
        if f"/c-p/{ref.key}_".upper() not in urllib.parse.urlsplit(r.url).path.upper():
            # retired model: the site redirects to its home page. Recorded as a 200 snapshot with no rows (parse = absence), so a run of retired
            # models is not read as a refusal by the runner's consecutive-failure stop
            sha = self.store.put(json.dumps({"code": ref.key, "url": ref.url, "retired_redirect_to": r.url, "rows": [], "title": ""}, sort_keys=True).encode(), ".json")
            s = C.Snapshot(sha, ref, 200, now, ref.url, {})
            self.store.append(s, ADAPTER, ".json")
            return s
        t = r.text.replace('\\"', '"').replace("\\\\", "\\")
        rows = [[_unesc(n), [_unesc(v) for v in VAL.findall(vs)]] for n, vs in ITEM.findall(t)]
        mt = re.search(r"<title>([^<]*)</title>", r.text)
        # identity: the page must say it is this product (its own code appears as the csItem value-code owner)
        ok = f"TPV_PRD-{ref.key}_{ref.hints.get('variant', '27')}".upper() in t.upper() or f"{ref.key}_" in t.upper()
        body = json.dumps({"code": ref.key, "url": r.url, "title": (mt.group(1).strip() if mt else ""), "rows": rows, "identity_seen": bool(ok)},
                          sort_keys=True).encode()
        sha = self.store.put(body, ".json")
        s = C.Snapshot(sha, ref, 200, now, r.url, {})
        self.store.append(s, ADAPTER, ".json")
        return s

    def parse(self, snap, blobs, profile):
        return parse_rows(snap, json.loads(blobs.read(snap.snapshot, ".json")))


HZ = re.compile(r"(\d{2,3}(?:\.\d+)?)\s*Hz\b", re.I)
OC_PAREN = re.compile(r"\(\s*(?:OC|overclock(?:ed|ing)?)\s*(?:to\s*)?(\d{2,3})\s*Hz\s*\)", re.I)
OC_ANY = re.compile(r"\bOC\b|overclock", re.I)
VSCAN = re.compile(r"(\d{2,3})\s*(?:Hz)?\s*[-~]\s*(\d{2,3})\s*Hz", re.I)
SIZE = re.compile(r"\s*(\d{1,2}(?:\.\d+)?)\s*inch\s*/\s*(\d{2,3}(?:\.\d+)?)\s*cm\s*", re.I)
PD_W = re.compile(r"\s*(?:up to|max(?:imum)?\.?)?\s*(\d{2,3})\s*W\b", re.I)
PANEL = re.compile(r"\b(IPS|VA|TN)\b")
USBC = re.compile(r"USB-?\s?C\b", re.I)
DPALT = re.compile(r"\b(?:DP|DisplayPort)\s*[\d.]*\s*Alt", re.I)
TUV_FF = re.compile(r"\bTUV\s+Flicker[- ]Free\s+certified\b", re.I)


def split_items(s):
    """Split on commas outside parentheses."""
    out, depth, cur = [], 0, ""
    for ch in s:
        depth += (ch == "(") - (ch == ")")
        if ch == "," and depth <= 0:
            out.append(cur.strip())
            cur = ""
        else:
            cur += ch
    return out + [cur.strip()]


def usbc_video_inputs(sig):
    """Count of USB-C ports a Signal Input row names as DP Alt inputs, or None when nothing is provable (a USB-C item of unstated / other role voids it)."""
    n = 0
    for it in split_items(sig):
        if not USBC.search(it):
            continue
        head, _, par = it.partition("(")
        if re.search(r"downstream|output", par, re.I):
            continue
        if not DPALT.search(par):
            return None
        m = re.search(r"\bx\s*(\d+)\b", head, re.I) or re.search(r"\b(\d+)\s*x\b", head, re.I)
        n += int(m[1]) if m else 1
    return n or None


def parse_rows(snap, b):
    """One product page's spec table -> claims. Rules (all from the maker's own rows; absence never becomes a value):
    res.refresh_max / res.refresh_native  from 'Maximum resolution' ('1920 x 1080 @ 100 Hz (OC 120Hz)'):
      - '(OC N Hz)' present: native = the figure before it, max = N.   - 'OC' / 'Overclock' elsewhere in the row (e.g. '120 Hz (Overclock)'):
        max = that figure, native not printed -> nothing for native.   - plain row: ONE distinct Hz figure and no scanning-frequency '(V)'-style
        range reaching higher -> native = max = that figure; several distinct figures -> max only; a scanning range above the row's figure
        (a mode the row does not name) -> nothing (the two rows disagree).
    usb.usbc_pd_w  only from rows that state the upstream power the monitor gives the host: 'USB-C max. power delivery' / 'Max power delivery'
      ('Up to 90W (5V/3A; ...)'), 'Power delivery' ('USB-C: USB PD version 3.0, up to 90W'), a lone USB-C in 'Signal Input' ('USB-C (PD up to 65 W)');
      all rows present must agree on one figure.
      The portable monitors' 'USB-C (input)' / '(output)' rows are NOT read: input is power the monitor receives, output has no stated direction.
    gen.viewable_diag  from 'Panel Size' only in the printed 'N inch / M cm' form whose cm agrees with the inch (a diagonal); panel.technology
      from the 'LCD panel type' row when it names exactly one of IPS / VA / TN."""
    pr, obs, code = C.ParseResult(), snap.fetched_at, snap.ref.key.upper()
    rows = {}
    for n, vs in b.get("rows") or []:
        if vs:
            rows.setdefault(n, "; ".join(vs))
    if b.get("retired_redirect_to"):
        pr.absences.append({"key": "*", "reason": f"page redirects to {b['retired_redirect_to']} (retired model)", "source": "s1"})
        return pr
    if "Panel Size" not in rows:
        pr.absences.append({"key": "*", "reason": "no Panel Size row (not a monitor spec table)", "source": "s1"})
        return pr
    pr.sources = [{"id": "s1", "url": snap.ref.url, "label": f"Philips US {code}", "source_id": SOURCE, "tier": "manufacturer",
                   "retrieved_at": obs, "snapshot": snap.snapshot}]
    pr.identifiers.append({"scheme": "mfr_model", "value": code, "value_raw": code, "issuer": "philips", "market": "US",
                           "package_level": "model", "role": "key", "sources": ["s1"]})
    pr.aliases.append({"text": snap.ref.url.rstrip("/").rsplit("/", 1)[-1], "kind": "retail_slug", "source": "s1", "observed_at": obs})
    if b.get("title"):
        pr.aliases.append({"text": b["title"].split(" | ")[0].strip(), "kind": "marketing_name", "source": "s1", "observed_at": obs})
    used = set()

    def add(k, v, label, unit=None):
        used.add(label)
        pr.claims.append(C.claim(code, k, v, unit, f"{label}: {rows[label]}", "s1", ADAPTER, "feed", obs,
                                 locator={"model_code": code, "label": label}, quote=f"{label}: {rows[label]}"))
    mr = rows.get("Maximum resolution")
    if mr:
        figs = sorted({float(z) for z in HZ.findall(mr)})
        scan = rows.get("Scanning Frequency", "")
        vmax = max([int(m[2]) for m in VSCAN.finditer(scan)] or [0])
        oc = OC_PAREN.search(mr)
        first = HZ.search(mr)
        if oc and first and float(first[1]) < int(oc[1]):
            add("res.refresh_max", int(oc[1]), "Maximum resolution", "Hz")
            add("res.refresh_native", int(float(first[1])), "Maximum resolution", "Hz")
        elif OC_ANY.search(mr) and figs:
            add("res.refresh_max", int(max(figs)), "Maximum resolution", "Hz")
        elif len(figs) == 1 and vmax <= figs[0]:
            add("res.refresh_max", int(figs[0]), "Maximum resolution", "Hz")
            add("res.refresh_native", int(figs[0]), "Maximum resolution", "Hz")
        elif len(figs) > 1 and vmax <= max(figs):
            add("res.refresh_max", int(max(figs)), "Maximum resolution", "Hz")
    pd = {}                               # row label -> W: every row that states the upstream USB-C power must agree on one figure
    for lab in ("USB-C max. power delivery", "Max power delivery"):
        if lab in rows and (m := re.match(r"\s*(?:up to\s*)?(\d{2,3})\s*W\b", rows[lab], re.I)):
            pd[lab] = int(m[1])
    if "Power delivery" in rows and (m := re.search(r"USB-?C:[^;]*?up to\s*(\d{2,3})\s*W\b", rows["Power delivery"], re.I)):
        pd["Power delivery"] = int(m[1])
    if "Signal Input" in rows and len(re.findall(r"USB-?C", rows["Signal Input"])) == 1 and (m := re.search(r"USB-?C\s*\(\s*PD up to\s*(\d{2,3})\s*W\s*\)", rows["Signal Input"], re.I)):
        pd["Signal Input"] = int(m[1])
    if len(set(pd.values())) == 1:
        lab = next(iter(pd))
        add("usb.usbc_pd_w", pd[lab], lab, "W")
    if "Signal Input" in rows and (n := usbc_video_inputs(rows["Signal Input"])):
        add("usb.usbc_inputs", n, "Signal Input")
    if rows.get("Flicker-free", "").strip().lower() == "yes":
        add("flk.pwm", "none", "Flicker-free")
    elif "Flicker-free" not in rows and "Regulatory Approvals" in rows and any(TUV_FF.search(x) for x in split_items(rows["Regulatory Approvals"])):
        add("flk.pwm", "none", "Regulatory Approvals")
    if (m := SIZE.fullmatch(rows["Panel Size"])) and abs(float(m[1]) * 2.54 - float(m[2])) <= 0.3:
        add("gen.viewable_diag", float(m[1]) if "." in m[1] else int(m[1]), "Panel Size", "in")
    fam = set(PANEL.findall(rows.get("LCD panel type", "")))
    if len(fam) == 1:
        add("panel.technology", fam.pop(), "LCD panel type")
    pr.fingerprints = {"raw": snap.snapshot, "model": code, "terms": len(rows), "unmapped": {k: v for k, v in rows.items() if k not in used}}
    return pr


if __name__ == "__main__":
    _run.main(PhilipsMonitors())
