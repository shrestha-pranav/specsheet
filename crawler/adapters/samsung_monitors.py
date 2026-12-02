#!/usr/bin/env python3
"""Samsung US monitor adapter v1 (contract ARCHITECTURE 15.5), category monitors (A2-sam r16, 2026-12-01).

Owner 2026-12-01 ("I allow samsung monitors"); source-policy www.samsung.com crawl agent. Same discovery/fetch path as samsung_tvs.py.
discover : https://www.samsung.com/us/vd-sitemap.xml -> /us/monitors/<line>/<slug>-sku-<modelcode>/ (one Ref per model code).
fetch    : the product page embeds the size-group id ("groupId"); GET /us/gapi/v1/bridge/cacheable/bridge-data?data_type=Specs&store_type=B2C&group_id=<id>
           (robots: only /us/api/ is disallowed for the generic agent) returns fullSpecs for every size of the line. Blob = {group_id, page_url, page_model_codes, specs}.
parse    : pure; see parse_bundle.
"""
import json, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _contract as C
import _run

ID, VERSION, SOURCE = "samsung_monitors", 1, "samsung-us-monitors"
CATEGORIES = {"monitors"}
ADAPTER = f"{ID}@{VERSION}"
DELAY = 1.0
BASE = "https://www.samsung.com"
SITEMAP = BASE + "/us/vd-sitemap.xml"
API = BASE + "/us/gapi/v1/bridge/cacheable/bridge-data?data_type=Specs&store_type=B2C&group_id={g}"
URL = re.compile(r"<loc>(https://www\.samsung\.com/us/monitors/[a-z0-9-]+/[a-z0-9-]+-sku-([a-z0-9]+)/)</loc>")


class SamsungMonitors:
    id, version, source_id, categories = ID, VERSION, SOURCE, CATEGORIES

    def __init__(self):
        self.store = C.BlobStore(SOURCE)
        self.groups = {}

    def discover(self, checkpoint, net):
        r = net.get(SITEMAP, DELAY)
        if not hasattr(r, "status_code") or r.status_code != 200:
            return C.Discovery([], False, f"sitemap {getattr(r, 'status_code', r)}", checkpoint or {})
        seen, refs = set(), []
        for url, code in URL.findall(r.text):
            code = code.upper()
            if code not in seen:
                seen.add(code)
                refs.append(C.Ref(SOURCE, code, url, {"line": url.split("/")[5]}))
        refs.sort(key=lambda x: x.key)
        return C.Discovery(refs, True, None, {"models": len(refs)})

    def fetch(self, ref, prior, net):
        now = time.strftime("%FT%TZ", time.gmtime())

        def snap(sha, st, url):
            s = C.Snapshot(sha, ref, st, now, url, {})
            self.store.append(s, ADAPTER, ".json")
            return s
        if ref.key in self.groups:
            return snap(self.groups[ref.key], 200, ref.url)
        page = net.get(ref.url, DELAY)
        if not hasattr(page, "status_code") or page.status_code != 200:
            return snap("sha256:", getattr(page, "status_code", page) or "breaker", ref.url)
        g = re.search(r'"groupId":"(\d+)"', page.text)
        if not g:
            return snap("sha256:", "no-groupId", ref.url)
        sp = net.get(API.format(g=g.group(1)), DELAY)
        if not hasattr(sp, "status_code") or sp.status_code != 200:
            return snap("sha256:", getattr(sp, "status_code", sp) or "breaker", ref.url)
        specs = sp.json()
        codes = sorted({m.upper() for m in re.findall(r'"modelCode":"([A-Z0-9]{6,20})"', page.text)})
        body = json.dumps({"group_id": g.group(1), "page_url": ref.url, "page_model_codes": codes, "specs": specs}, sort_keys=True).encode()
        sha = self.store.put(body, ".json")
        for m in specs if isinstance(specs, list) else []:
            if m.get("modelCode"):
                self.groups[m["modelCode"].upper()] = sha
        return snap(sha, 200, ref.url)

    def parse(self, snap, blobs, profile):
        return parse_bundle(snap, json.loads(blobs.read(snap.snapshot, ".json")))


HZ = re.compile(r"(\d{2,3})\s*Hz\b", re.I)
RES = re.compile(r"(?:[A-Za-z0-9]+\s*)?\(?\s*(\d[\d,]{2,5})\s*[x×*]\s*(\d[\d,]{2,5})\s*\)?\s*", re.I)
TIER = re.compile(r"DisplayHDR\s*(True Black\s*)?(\d{3,4})", re.I)
VESA = ("75x75", "100x100", "200x100", "200x200", "400x400")
PANEL = {"IPS": "IPS", "VA": "VA", "TN": "TN"}
NO = re.compile(r"^\s*(?:no|none|n/?a|-)?\s*$", re.I)


def parse_bundle(snap, b):
    pr, obs, code = C.ParseResult(), snap.fetched_at, snap.ref.key.upper()
    mdl = next((m for m in b.get("specs") or [] if str(m.get("modelCode", "")).upper() == code), None)
    if mdl is None:
        pr.absences.append({"key": "*", "reason": f"model code {code} not in spec group {b.get('group_id')}", "source": "s1"})
        return pr
    rows = {}                                   # label -> (group, value); first occurrence wins
    for g in mdl.get("fullSpecs") or []:
        for x in g.get("specList") or []:
            if x.get("name"):
                v = re.sub(r"\s+", " ", re.sub(r"<br\s*/?>", "; ", str(x.get("value") or ""))).strip()
                rows.setdefault(re.sub(r"\s+", " ", x["name"]).strip(), (g.get("groupName"), v))
    if "Resolution" not in rows or "Panel Type" not in rows:
        pr.absences.append({"key": "*", "reason": "no Display > Resolution / Panel Type rows (accessory or non-monitor page)", "source": "s1"})
        return pr
    pr.sources = [{"id": "s1", "url": snap.ref.url, "label": f"Samsung US {code} (spec group {b.get('group_id')})", "source_id": SOURCE,
                   "tier": "manufacturer", "retrieved_at": obs, "snapshot": snap.snapshot}]
    pr.identifiers.append({"scheme": "mfr_model", "value": code, "value_raw": mdl["modelCode"], "issuer": "samsung", "market": "US",
                           "package_level": "model", "role": "key", "sources": ["s1"]})
    pr.aliases.append({"text": snap.ref.url.rstrip("/").rsplit("/", 1)[-1], "kind": "retail_slug", "source": "s1", "observed_at": obs})
    used = set()

    def get(*labels):
        for l in labels:
            if l in rows:
                return l, rows[l][1]
        return None, None

    def add(k, v, labels, unit=None, quote=None):
        label = labels if isinstance(labels, str) else labels[0]
        grp, raw = rows[label]
        used.add(label)
        pr.claims.append(C.claim(code, k, v, unit, f"{label}: {raw}", "s1", ADAPTER, "feed", obs,
                                 locator={"model_code": code, "label": f"{grp} > {label}"}, quote=quote or f"{label}: {raw}"))
    # resolution
    l, v = get("Resolution")
    if v and (m := RES.fullmatch(v)):
        w, h = int(m[1].replace(",", "")), int(m[2].replace(",", ""))
        add("res.native", f"{w}x{h}", l); add("res.width_px", w, l); add("res.height_px", h, l)
    # refresh: every Hz figure of the maker's refresh rows must agree on one value
    figs = {}
    for lab in ("Frame Rate", "Refresh Rate (Hz)", "Refresh Rate"):
        if lab in rows:
            for z in HZ.findall(rows[lab][1]):
                figs.setdefault(int(z), lab)
    if len(figs) == 1:
        (z, lab), = figs.items()
        add("res.refresh_max", z, lab, "Hz")
    # panel technology: LCD type from Panel Type; a stated Mini LED local-dimming row makes it the mini-LED class. Bare 'OLED' names no subtype: nothing.
    l, v = get("Panel Type")
    if v and v.upper() in PANEL:
        mini = rows.get("Mini LED Local Dimming")
        if mini and re.match(r"(?i)yes", mini[1]) and v.upper() in ("IPS", "VA"):
            add("panel.technology", "Mini-LED " + v.upper(), l, quote=f"Panel Type: {v} | Mini LED Local Dimming: {mini[1]}")
        else:
            add("panel.technology", PANEL[v.upper()], l)
    # HDR
    l, v = get("HDR(High Dynamic Range)", "HDR (High Dynamic Range)", "HDR")
    if v:
        if m := TIER.search(v):
            add("hdr.vesa_tier", f"DisplayHDR {'True Black ' if m[1] else ''}{m[2]}", l)
        elif not NO.match(v) and v.lower() != "yes":
            add("hdr.marketed_label", v[:80], l)
    # flicker-free (same rule as aoc_monitors: only an explicit Yes on the maker's Flicker Free row)
    l, v = get("Flicker Free")
    if v and re.fullmatch(r"(?i)yes", v):
        add("flk.pwm", "none", l)
    # VRR: positive rows only
    vrr = []
    for name, labs, rx in (("FreeSync", ("FreeSync", "FreeSync Premium", "FreeSync 2"), r"(?i)^(?:yes|free ?sync.*)$"),
                           ("G-Sync Compatible", ("G-Sync", "G-Sync Compatible"), r"(?i)^(?:yes|g-?sync compatible)$")):
        for lab in labs:
            if lab in rows and re.fullmatch(rx, rows[lab][1]):
                vrr.append(name); l_ = lab; break
        else:
            continue
        used.add(l_)
    if vrr:
        lab = next(x for x in ("FreeSync", "FreeSync Premium", "FreeSync 2", "G-Sync", "G-Sync Compatible") if x in rows and re.fullmatch(r"(?i)yes|free ?sync.*|g-?sync compatible", rows[x][1]))
        add("res.vrr_types", vrr, lab, quote="; ".join(f"{x}: {rows[x][1]}" for x in ("FreeSync", "FreeSync Premium", "FreeSync 2", "G-Sync", "G-Sync Compatible") if x in rows))
    # USB-C power delivery to the host: one W figure on the maker's charging-power row(s)
    ws = {}
    for lab in ("USB-C Charging Power", "USB-C Power Delivery", "Thunderbolt Charging Power (Port 1)"):
        if lab in rows and (m := re.fullmatch(r"\s*(\d{2,3})\s*W\s*", rows[lab][1])):
            ws[lab] = int(m[1])
    if "Thunderbolt Charging Power (Port 2)" in rows or "Thunderbolt 3 Charging Power (Port 2)" in rows:
        ws.pop("Thunderbolt Charging Power (Port 1)", None)            # two TB ports share a power budget: not one figure
    if len(set(ws.values())) == 1:
        lab = next(iter(ws))
        add("usb.usbc_pd_w", ws[lab], lab, "W")
    # size
    l, v = get("Screen Size (Class)")
    if v and re.fullmatch(r"\d{2}", v):
        add("gen.size_class", int(v), l)
    l, v = get("Screen Size (Inch)")
    if v and (m := re.fullmatch(r"(\d{2}(?:\.\d{1,2})?)", v)):
        add("gen.viewable_diag", float(m[1]) if "." in m[1] else int(m[1]), l)
    # inputs
    for k, lab in (("vin.hdmi_count", "HDMI"), ("vin.dp_count", "Display Port")):
        grp, v = rows.get(lab, (None, None))
        if grp == "Interface" and v and (m := re.fullmatch(r"\s*([1-9])(?:\s*EA)?\s*", v)):
            add(k, int(m[1]), lab)
    grp, v = rows.get("HDMI Version", (None, None))
    if grp == "Interface" and v and re.fullmatch(r"\d\.\d", v):
        add("vin.hdmi_version", v, "HDMI Version")
    l, v = get("Wall Mount", "Wall Mount (Size mm)", "Wall Mount (VESA)")
    if v and (m := re.match(r"\s*(\d{2,3})(?:\.0)?\s*[x×*]\s*(\d{2,3})(?:\.0)?\b", v)) and f"{m[1]}x{m[2]}" in VESA:
        add("ergo.vesa", f"{m[1]}x{m[2]}", l)
    l, v = get("Power Consumption (Max)")
    if v and (m := re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*W\s*", v)):
        add("pwr.max", float(m[1]) if "." in m[1] else int(m[1]), l, "W")
    pr.fingerprints = {"raw": snap.snapshot, "model": code, "group_id": b.get("group_id"), "group_size": len(b.get("specs") or []),
                       "terms": len(rows), "unmapped": {k: v[1] for k, v in rows.items() if k not in used}}
    return pr


if __name__ == "__main__":
    _run.main(SamsungMonitors())
