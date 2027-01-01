#!/usr/bin/env python3
"""Wallbox EV charger adapter v1 (contract ARCHITECTURE 15.5), category ev-chargers: maker overlay on the ENERGY STAR EVSE records. r58,
modelled on grizzle_evse (r56).
Source = wallbox.com en_us Pulsar product pages and the North America datasheet PDFs they link (data/source-policy.yaml `wallbox.com` maker
agent; `d1lnencgr7glws.cloudfront.net` document_host, so every claim source carries linked_from = the product page). Terms bar republishing
content (ToS-only, owner 2026-12-01): facts only, no prose.
discover : US sitemap -> Pulsar product pages -> their datasheet PDFs, each downloaded once here; a ref for each concrete ENERGY STAR Wallbox
           model number that one sheet's 'Part Number Structure' table decodes segment by segment (raw/energystar-evse/discovery.json; run
           that first). ENERGY STAR pattern rows are never decoded. A model two sheets decode is dropped.
fetch    : reuses the PDF discover stored (no second download).
parse    : pure over three `pdftotext -layout` column crops of page 1 (general, electrical + safety, part number table).
Values   : from the part number itself: connector (EVC code), cable length (Output code), hardwired / NEMA 14-50 plug (Version code, only
           when the electrical table's 'Connection type' for that power states the same). From the spec rows, ONLY for the model number prefix
           the sheet's 'Model' row names: enclosure 'NEMA Type 4', safety mark 'ul' (stated UL certification), Wi-Fi (Pulsar Plus only,
           positive). Cells must match exactly, so a hedged cell gives nothing (the sheet-wide hedge veto of r55 cannot apply: the sheet
           says 'SAE J1772 or NACS' for the family and the part number picks one). Silence = unknown.
"""
import json, re, subprocess, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _contract as C
import _run

ID, VERSION, SOURCE = "wallbox_evse", 1, "wallbox-evse"
CATEGORIES = {"ev-chargers"}
ADAPTER = f"{ID}@{VERSION}"
ES_SOURCE = "energystar-evse"
SITEMAP = "https://wallbox.com/en_us/sitemap.xml"
PAGE = re.compile(r"<loc>(https://wallbox\.com/en_us/pulsar-[a-z0-9-]+-ev-charger)</loc>")
SHEET = re.compile(r"https://d1lnencgr7glws\.cloudfront\.net/wp-content/uploads/[0-9/]+/Wallbox_Datasheet_Pulsar[A-Za-z]*_NA_[A-Za-z0-9_]*\.pdf")
DELAY = 5.0
MAX_PAGES, MAX_SHEETS = 6, 6
CROPS = ((0, 280), (280, 305), (585, 257))      # (x, width) in points of the A4 landscape sheet; anchored cells below fail closed

CONNECTORS = {"Type 1": "j1772", "NACS": "nacs"}
VERSIONS = {"Hardwired": "hardwired", "NEMA 14-50P": "nema_14_50"}
CONNECTION = {"NEMA 14-50 or hardwired": {"hardwired", "nema_14_50"}, "Hardwired": {"hardwired"}, "NEMA 14-50": {"nema_14_50"}}
ENCLOSURE = re.compile(r"(?:Indoor & Outdoor: )?(NEMA Type \d[A-Z]?)(?: per UL 50E)?")
UL_SAID = re.compile(r"UL Certification \(NRTL\) UL 2594 - UL 2231")


def es_models(path):
    """ENERGY STAR discovery.json -> the concrete (non-pattern, still listed) Wallbox model numbers."""
    refs = json.loads(path.read_text())["refs"]
    return sorted({h["model"].upper() for h in (r.get("hints") or {} for r in refs)
                   if h.get("brand") == "wallbox" and not h.get("pattern") and "*" not in h["model"] and h.get("listing") != "delisted"})


def columns(path):
    return tuple(subprocess.run(["pdftotext", "-f", "1", "-l", "1", "-layout", "-x", str(x), "-y", "0", "-W", str(w), "-H", "600",
                                 str(path), "-"], capture_output=True, text=True, check=True).stdout for x, w in CROPS)


def rows(text):
    """'Label    value' lines -> {label lower: [cells]}; a label printed twice with different cells is dropped."""
    out = {}
    for line in text.splitlines():
        cells = re.split(r"\s{2,}", line.strip())
        if len(cells) >= 2:
            out.setdefault(cells[0].lower(), set()).add(tuple(cells[1:]))
    return {k: list(v.pop()) for k, v in out.items() if len(v) == 1}


def one(table, label):
    cells = table.get(label) or []
    return cells[0] if len(cells) == 1 else ""


def part_table(text):
    """The 'Part Number Structure' legend -> per-segment code maps, or None unless the printed 'PN:' sample has six segments."""
    if not re.search(r"^\s*PN: [A-Z0-9]+(?:-[A-Z0-9]+){5}\s*$", text, re.M):
        return None
    found = {k: {} for k in ("model", "output", "connector", "power", "version", "color")}
    for line in text.splitlines():
        cells = re.split(r"\s{2,}", line.strip())
        if len(cells) == 4 and re.fullmatch(r"[A-G]", cells[0]):      # 'B  Output  U  25ft'
            cells = cells[2:]
        if len(cells) != 2:
            continue
        code, meaning = cells
        if re.fullmatch(r"Pulsar [A-Za-z]+ North America", meaning):
            seg, codes = "model", code.split(" / ")
        else:
            seg = ("connector" if meaning in CONNECTORS else "version" if meaning in VERSIONS else "color" if meaning == "Black"
                   else "output" if re.fullmatch(r"\d+ft", meaning) else "power" if re.fullmatch(r"\d+(?:\.\d+)? kW", meaning) else None)
            codes = [code]
        for c in codes if seg else []:
            found[seg].setdefault(c, set()).add(meaning)
    out = {seg: {c: next(iter(m)) for c, m in codes.items() if len(m) == 1} for seg, codes in found.items()}
    return out if all(out.values()) else None


def decode(model, table):
    """PUPn-output-connector-power-version-(2 custom)(color) -> the legend's meaning per segment; None unless every segment is listed."""
    parts = model.split("-")
    if not table or len(parts) != 6 or not re.fullmatch(r"[0-9A-Z]{3}", parts[5]):
        return None
    segs = ("model", "output", "connector", "power", "version", "color")
    codes = parts[:5] + [parts[5][2]]
    if any(c not in table[s] for s, c in zip(segs, codes)):
        return None
    return {s: (c, table[s][c]) for s, c in zip(segs, codes)}


def parse_text(snap, cols, observed=None):
    pr = C.ParseResult()
    observed = observed or snap.fetched_at
    general, electrical, legend = cols
    model = snap.ref.key.upper()
    d = decode(model, part_table(legend))
    page = snap.ref.hints.get("page")
    if not d or not page:
        pr.fingerprints = {"raw": snap.snapshot, "skipped": "model number does not decode from the sheet's part number table", "model": model}
        return pr
    g, e = rows(general), rows(electrical)
    pr.sources = [{"id": "s1", "url": snap.ref.url, "label": "Wallbox datasheet", "source_id": SOURCE, "tier": "manufacturer",
                   "retrieved_at": observed, "snapshot": snap.snapshot, "linked_from": page}]
    pr.identifiers.append({"scheme": "mfr_model", "value": model, "value_raw": model, "issuer": "wallbox", "market": "US"})
    family = d["model"][1].removesuffix(" North America")
    pr.aliases.append({"text": f"{model} Wallbox {family}", "kind": "marketing_name", "source": "s1", "observed_at": observed})

    def put(key, value, unit, raw, section, label):
        pr.claims.append(C.claim(model, key, value, unit, raw, "s1", ADAPTER, "table", observed, {"section": section, "label": label}, raw))

    legend_at = "part number structure"
    connector = CONNECTORS[d["connector"][1]]
    said = one(e, "connector type")
    if re.fullmatch(r"SAE J1772 Type 1 and NACS", said):
        put("evse.connector", [connector], None, f"{d['connector'][0]} = {d['connector'][1]}", legend_at, "EVC")
    length = int(d["output"][1].removesuffix("ft"))
    # the general table (and everything read from it) describes only the model prefix its 'Model' row names
    bound = one(g, "model") == d["model"][0] and one(g, "product") == family
    printed = one(g, "cable length") if bound else ""
    if length > 0 and printed in ("", f"{length}ft"):
        put("evse.cable_length_ft", length, "ft", f"{d['output'][0]} = {d['output'][1]}", legend_at, "Output")

    powers = e.get("charging power") or []
    connection = e.get("connection type") or []
    if len(powers) == len(connection) and powers.count(d["power"][1]) == 1:
        version = VERSIONS[d["version"][1]]
        if version in CONNECTION.get(connection[powers.index(d["power"][1])], ()):
            raw = f"{d['version'][0]} = {d['version'][1]}"
            if version == "hardwired":
                put("evse.installation", ["hardwired"], None, raw, legend_at, "Version")
            else:
                put("evse.installation", ["plug_in"], None, raw, legend_at, "Version")
                put("evse.input_plug", [version], None, raw, legend_at, "Version")

    if bound:
        m = ENCLOSURE.fullmatch(one(g, "environmental rating"))
        if m:
            put("evse.enclosure_rating", m.group(1), None, m.group(0), "general specifications", "Environmental rating")
        raw = one(e, "electrical safety")
        if UL_SAID.fullmatch(raw):
            put("cert.safety_mark", ["ul"], None, raw, "regulation & safety", "Electrical safety")
        raw = one(g, "connectivity")
        if family == "Pulsar Plus" and re.fullmatch(r"Wi-?Fi(?:, (?:Bluetooth|RFID))*", raw):
            put("conn.wifi", True, None, raw, "user interface & communications", "Connectivity")
    pr.fingerprints = {"raw": snap.snapshot, "model": model, "sheet_model": one(g, "model"), "table_bound": bound}
    return pr


class WallboxEvse:
    id, version, source_id, categories = ID, VERSION, SOURCE, CATEGORIES

    def __init__(self):
        self.store = C.BlobStore(SOURCE)

    def discover(self, checkpoint, net):
        es = C.ROOT / "raw" / ES_SOURCE / "discovery.json"
        if not es.exists():
            return C.Discovery([], False, "no ENERGY STAR discovery (run energystar_evse discover first)", {})
        models = es_models(es)
        errors = []

        def get(url):
            r = net.get(url, DELAY)
            if r is None or isinstance(r, str) or r.status_code != 200:
                errors.append(f"{url}: {getattr(r, 'status_code', r)}")
                return None
            return r

        r = get(SITEMAP)
        pages = sorted(set(PAGE.findall(r.text))) if r else []
        if not pages:
            return C.Discovery([], False, ("no product URLs " + "; ".join(errors))[:200], {})
        sheets = {}
        for url in pages[:MAX_PAGES]:
            r = get(url)
            for pdf in sorted(set(SHEET.findall(r.text))) if r else []:
                sheets.setdefault(pdf, url)
        matches = {}
        for pdf, page in list(sheets.items())[:MAX_SHEETS]:
            r = get(pdf)
            if not r:
                continue
            sha = self.store.put(r.content, ".pdf")
            now = time.strftime("%FT%TZ", time.gmtime())
            table = part_table(self.columns(self.store.path(sha, ".pdf"))[2])
            if table is None:
                errors.append(f"{pdf}: no readable part number table")
            for m in models:
                if decode(m, table):
                    matches.setdefault(m, []).append(C.Ref(SOURCE, m, pdf, {"page": page, "blob": sha, "downloaded_at": now}))
        refs = [matches[m][0] for m in sorted(matches) if len(matches[m]) == 1]
        complete = not errors and len(pages) <= MAX_PAGES and len(sheets) <= MAX_SHEETS and bool(sheets)
        return C.Discovery(refs, complete, "; ".join(errors)[:200] or None,
                           {"es_models": len(models), "matched": len(refs), "missing": [m for m in models if m not in {x.key for x in refs}]})

    columns = staticmethod(columns)

    def fetch(self, ref, prior, net):
        sha, at = ref.hints.get("blob"), ref.hints.get("downloaded_at")
        if sha and at and self.store.path(sha, ".pdf").exists():
            snap = C.Snapshot(sha, ref, 200, at, ref.url, {})
            self.store.append(snap, ADAPTER, ".pdf")
            return snap
        snap, _ = C.http_snapshot(self.store, ref, ref.url, DELAY, ".pdf", ADAPTER)
        return snap

    def parse(self, snap, blobs, profile):
        return parse_text(snap, self.columns(blobs.path(snap.snapshot, ".pdf")))


if __name__ == "__main__":
    _run.main(WallboxEvse())
