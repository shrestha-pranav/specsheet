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
SEGMENTS = {"A": ("Model", "model"), "B": ("Output", "output"), "C": ("EVC", "connector"), "D": ("Power", "power"),
            "E": ("Version", "version"), "F": ("Custom", "custom"), "G": ("Color", "color")}
CUSTOM = re.compile("Custom")
PN_SAMPLE = re.compile(r"PN: [A-Z0-9]+(?:-[A-Z0-9]+){5}")
LEGEND_END = "usceptible to changes."      # the tail of the page footer inside the legend crop
# the wrapped rows of the two sheets (label above, remainder lines); none of these rows is read
WRAPPED = {("Charger status", ("information",)), ("Load balancing", ("Management [1]",)), ("Authentication", ("ULTRALIGHT), Wallbox App",)),
           ("Configurable current", ("Software configuration: 6A to rated current EMS dynamically", "adjusted - optional")),
           ("Configurable current", ("Software configuration: 6A to rated current", "EMS dynamically adjusted - optional")),
           ("Current fault protection", ("20mA) + Ground monitoring, according to UL 2231",)),
           ("Current fault safety", ("20mA) + Ground monitoring, according to UL 2231",))}
GENERAL = ("General Specifications", re.compile(r"www\.support\.wallbox\.com\s.*"),
           {"User Interface & Communications", "Energy Management", "[1] May require power meter accessory"},
           {"Product", "Model", "Color", "Cable Length", "Cable length", "Charging protocol", "Dimensions", "Weight", "Operating temperature",
            "Storage temperature", "Environmental rating", "Mounting", "Connectivity", "User identification", "User interface",
            "Charger status", "ISO-15118", "User Control", "Permission management", "Authentication", "OCPP", "Current adjustment",
            "Load balancing", "Solar integration", "Schedule planning"}, (2,))
ELECTRICAL = ("Electrical Specifications", re.compile("Dimensions"), {"Regulation & Safety"},
              {"Model", "Charging Power", "Charging power", "Rated current", "Connection type", "Rated voltage (AC± 10%)", "Connector type",
               "Configurable current", "Electrical safety", "EMC", "Current fault protection", "Current fault safety",
               "Energy Star® certification"}, (2, 3))
CODE = re.compile(r"[0-9A-Z]{1,4}(?: / [0-9A-Z]{1,4})*")
VOCAB = {seg: re.compile(x) for seg, x in (      # in part number order
    ("model", r"Pulsar [A-Za-z]+ North America"), ("output", r"\d+ft"), ("connector", "|".join(CONNECTORS)),
    ("power", r"\d+(?:\.\d+)? kW"), ("version", "|".join(VERSIONS)), ("color", "Black"))}


def es_models(path):
    """ENERGY STAR discovery.json -> the concrete (non-pattern, still listed) Wallbox model numbers."""
    refs = json.loads(path.read_text())["refs"]
    return sorted({h["model"].upper() for h in (r.get("hints") or {} for r in refs)
                   if h.get("brand") == "wallbox" and not h.get("pattern") and "*" not in h["model"] and h.get("listing") != "delisted"})


def columns(path):
    return tuple(subprocess.run(["pdftotext", "-f", "1", "-l", "1", "-layout", "-x", str(x), "-y", "0", "-W", str(w), "-H", "600",
                                 str(path), "-"], capture_output=True, text=True, check=True).stdout for x, w in CROPS)


def rows(text, layout):
    """All-or-nothing spec table: '<label>    value' rows between layout's start and end lines -> {label lower: [cells]}. A row is a known
    label in the label column with the expected cell count; the only other lines allowed are the known headers and, directly under its row,
    the exact wrapped remainder of a known row the adapter never reads (WRAPPED). Anything else, or a label printed with differing values,
    gives None: no claim at all from the sheet."""
    start, end, headers, labels, widths = layout
    lines = text.splitlines()
    at = next((i for i, line in enumerate(lines) if line.strip() == start), None)
    if at is None:
        return None
    column = len(lines[at]) - len(lines[at].lstrip())
    out, label, wrapped = {}, None, []
    for line in lines[at + 1:]:
        said, cells = line.strip(), re.split(r"\s{2,}", line.strip())
        row = abs(len(line) - len(line.lstrip()) - column) <= 1 and cells[0] in labels and len(cells) in widths
        if said and not row and said not in headers and not end.fullmatch(said):
            if label is None:          # not directly under a row
                return None
            wrapped.append(" ".join(said.split()))
            continue
        if wrapped and (label, tuple(wrapped)) not in WRAPPED:
            return None
        label, wrapped = cells[0] if row else None, []
        if end.fullmatch(said):
            return {k: list(next(iter(v))) for k, v in out.items()} if all(len(v) == 1 for v in out.values()) else None
        if row:
            out.setdefault(cells[0].lower(), set()).add(tuple(cells[1:]))
    return None


def one(table, label):
    cells = table.get(label) or []
    return cells[0] if len(cells) == 1 else ""


def part_table(text):
    """Fail-closed 'Part Number Structure' legend -> {segment: {code: every meaning printed}}. From the title to the end line every non-blank
    line must be a known preamble line, a segment label ('C  EVC'), or a code row in the code column whose meaning fits its segment; anything
    else (wrapped line, qualifier, footnote, stray text) gives None. Each blank-line-separated block carries exactly one segment label,
    which its codes are bound to."""
    lines = text.splitlines()
    start = next((i for i, line in enumerate(lines) if line.strip() == "Part Number Structure"), None)
    if start is None:
        return None
    found = {k: {} for k in VOCAB}
    labels, pairs, column, sample = [], [], None, False
    for line in lines[start + 1:] + [None]:
        said = (line or "").strip()
        done = line is None or said == LEGEND_END
        if done or not said:
            if pairs and len(labels) != 1:
                return None
            for code, meaning in pairs:
                seg = labels[0]
                if not (VOCAB[seg] if seg in VOCAB else CUSTOM).fullmatch(meaning):
                    return None
                for c in code.split(" / ") if seg == "model" else [code]:
                    found.get(seg, {}).setdefault(c, set()).add(meaning)
            labels, pairs = [], []
            if done:
                break
            continue
        indent, cells = len(line) - len(line.lstrip()), re.split(r"\s{2,}", said)
        if column is None and (said in ("C E G", "A B D F") or PN_SAMPLE.fullmatch(said)):
            sample = sample or bool(PN_SAMPLE.fullmatch(said))
            continue
        if len(cells) in (2, 4) and cells[0] in SEGMENTS and SEGMENTS[cells[0]][0] == cells[1]:      # 'B  Output  U  25ft'
            labels.append(SEGMENTS[cells[0]][1])
            if len(cells) == 2:
                continue
            indent = column = re.match(r"\s*[A-G]\s+\S+\s+", line).end()
            cells = cells[2:]
        if not (len(cells) == 2 and column is not None and abs(indent - column) <= 2 and CODE.fullmatch(cells[0])):
            return None
        pairs.append(cells)
    if line is None:         # no end line
        return None
    return found if sample and all(found.values()) else None


def decode(model, table):
    """PUPn-output-connector-power-version-(2 custom)(color) -> the legend's meaning per segment; None unless every selected code has
    exactly one meaning and it is one this adapter knows."""
    parts = model.split("-")
    if not table or len(parts) != 6 or not re.fullmatch(r"[0-9A-Z]{3}", parts[5]):
        return None
    out = {}
    for seg, code in zip(VOCAB, parts[:5] + [parts[5][2]]):
        said = table[seg].get(code) or set()
        if len(said) != 1 or not VOCAB[seg].fullmatch(next(iter(said))):
            return None
        out[seg] = (code, next(iter(said)))
    return out


def parse_text(snap, cols, observed=None):
    pr = C.ParseResult()
    observed = observed or snap.fetched_at
    general, electrical, legend = cols
    model = snap.ref.key.upper()
    d = decode(model, part_table(legend))
    g, e = rows(general, GENERAL), rows(electrical, ELECTRICAL)
    page = snap.ref.hints.get("page")
    if not d or not page or g is None or e is None:
        pr.fingerprints = {"raw": snap.snapshot, "skipped": "model number does not decode, or a sheet table has a line or row it cannot place",
                           "model": model}
        return pr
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
    printed = g.get("cable length") if bound else None
    if length > 0 and printed in (None, [f"{length}ft"]):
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
