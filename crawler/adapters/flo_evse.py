#!/usr/bin/env python3
"""FLO EV charger adapter v1 (contract ARCHITECTURE 15.5), category ev-chargers: maker overlay on the ENERGY STAR EVSE records. r59,
modelled on wallbox_evse (r58).
Source = the US spec sheet PDFs that www.flo.com's FLO Home and CoRe+ product pages link (data/source-policy.yaml `www.flo.com` maker agent;
Crawl-delay 10). Terms bar page-scraping (ToS-only, owner 2026-12-01): facts only, no prose.
discover : the two product pages -> X6 / X8 / CoRe+ / CoRe+ MAX sheets and the X6/X8 installation guide, each downloaded once here. A ref per
           ENERGY STAR FLO model number (raw/energystar-evse: run that discover + fetch first) that is either a product name one sheet is titled
           with (CoRe+, CoRe+ Max) or a HOX part number that exactly one '<prefix>XXXX' pattern of the guide's 'Model Name / Part Number'
           table decodes. Every other model is skipped.
fetch    : reuses the PDF discover stored (no second download).
parse    : pure over `pdftotext -layout` of the sheet's specification pages.
Fail-closed: every non-blank line of those pages must be the sheet title, a known header / footnote, or a row of a known label (wrapped lines
are joined to their row). Every row the adapter reads must be present with EXACTLY the recorded cell; every other row is one unhedged line or
exactly one of the recorded wraps. Anything else drops every claim from the sheet. Variants never borrow: each sheet yields only its own facts. The X6 sheet
covers J1772 / NACS and hardwired / NEMA 14-50 configurations, so an X6 part number gets no connector, installation or plug claim.
"""
import hashlib, json, re, subprocess, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _contract as C
import _run

ID, VERSION, SOURCE = "flo_evse", 1, "flo-evse"
CATEGORIES = {"ev-chargers"}
ADAPTER = f"{ID}@{VERSION}"
ES_SOURCE = "energystar-evse"
PAGES = ("https://www.flo.com/products/hardware/flo-home/", "https://www.flo.com/products/hardware/core-plus/")
DELAY = 10.0          # robots.txt Crawl-delay
PDF_BASE = r"https://www\.flo\.com/wp-content/uploads/\d{4}/\d{2}/"
GUIDE = re.compile(PDF_BASE + r"FLO_FLO_Home_X6_and_X8_Installation_Guide_[A-Za-z0-9_.-]*\.pdf")
NAMES = {"core+": "core", "core+ max": "coremax"}          # ENERGY STAR model number -> the sheet titled with that product name
HOX = re.compile(r"HOX([68])[A-Z]\d[0-9A-Z]{4}")

X_WRAPS = {
    "Compatible wiring type": ("Copper", "Aluminum"),
    "Wire entry options": ("Bottom", "Rear", "Side (with modifications)"),
    "Compliance": ("NEC 2023 article 625 / CSA C22.1", "FCC 47 CFR Part 15 / CAN ICES-003(B); NMB-003(B)"),
    "FLO mobile app": ("Restrict access, remote start & stop, charging schedule,", "real-time status, charging history, charging notifications"),
    "Mounting": ("Wall mount", "Pedestal mount"),
    "Compatible accessories": ("Basic pedestal", "Residential pedestal", "Wall mounted charging cable retractor"),
}
X_LABELS = {"Maximum output power", "Maximum output current", "AC input voltage", "Wiring schema", "Daisy chain", "Operating temperature",
            "Operating humidity", "Storage temperature", "Humidity non-operating", "Dimensions (H x W xD)", "Weight", "Cable diameter",
            "Power cord length", "Cable and connector holster", "Status indicator", "Enclosure material", "Impact rating", "Colour",
            "Colour options", "Limited warranty"}
X_HEADERS = {"ELECTRICAL", "ENVIRONMENT", "CERTIFICATIONS AND COMPLIANCE", "COMMUNICATION", "PHYSICAL"}
X_READ = {
    "Cable length": ("7.62 m (25 ft) commercial grade",),
    "Elements protection": ("Type 4X",),
    "Certifications": ("UL listed to UL2594 / CSA C22.2 No 280 (certificate # E522576)", "ENERGY STAR"),
    "Connection": ("Wi-Fi 2.4GHz", "Cellular LTE-M*"),
}
PLUG_WORDS = ("with embedded heat sensor",)
J1772 = ("SAE J1772 designed to withstand 10,000+ charging cycles",) + PLUG_WORDS
NACS = ("NACS designed to withstand 10,000+ charging cycles",) + PLUG_WORDS
CORE_HEADERS = {"HARDWARE", "ELECTRICAL", "INTERFACE", "CONNECTIVITY", "CERTIFICATIONS AND COMPLIANCE"}
CORE_LABELS = {"Operating and storage temperature", "Operating and Storage Temperature", "Humidity", "Weight", "Electrical load",
               "Charging Power", "Output Current", "Integrated GFCI", "Frequency", "Card reader", "RFID User Authentification",
               "Communication Interface", "Cellular Communication", "ENERGY STAR", "EMC Compliance", "Metering Accuracy", "Input Rating",
               "Max Output Power", "Max Output Current", "Metering Certifications", "Accessibility"}
UL_CELL = ("CSA- C22.2 No. 280, UL 2594, CSA C22.2 No 281.1 and 281.2,", "UL 2231-1 and 2231-2, UL Listed")

# kind -> what its specification pages look like. facts: (claim key, value, unit, sheet row it comes from)
SHEETS = {
    "x6": {"url": re.compile(PDF_BASE + r"flo-home-x6-specsheet-en-[A-Za-z0-9_.-]*\.pdf"), "title": "FLO Home X6", "pages": (2, 3),
           "headers": X_HEADERS, "labels": X_LABELS,
           "read": dict(X_READ, **{"AC input connection options": ("Hardwired (default current set to 48 A)",
                                                                   "NEMA 14-50 (default current set to 40 A)"),
                                   "Charging connector": J1772 + NACS}),
           "wraps": dict(X_WRAPS, **{"Prevention features": ("Integrated GFCI 20mA, auto-retry", "Connector heat sensor", "NEMA plug heat sensor"),
                                     "Weight": ("Hardwired: 7.8 kg (17.5 lbs)", "Plug-in: 8.5 kg (18.6 lbs)"),
                                     "Cable diameter": ("J1772: 14 mm (0.55 in.)", "NACS: 14.5 mm (0.57 in.)"),
                                     "Colour options": ("Absolute black", "Deep silver")}),
           "facts": (("evse.cable_length_ft", 25, "ft", "Cable length"), ("evse.enclosure_rating", "Type 4X", None, "Elements protection"),
                     ("cert.safety_mark", ["ul"], None, "Certifications"), ("conn.wifi", True, None, "Connection"))},
    "x8": {"url": re.compile(PDF_BASE + r"flo-home-x8-specsheet-en-[A-Za-z0-9_.-]*\.pdf"), "title": "FLO Home X8", "pages": (2, 3),
           "headers": X_HEADERS, "labels": X_LABELS,
           "read": dict(X_READ, **{"AC input connection": ("Hardwired (default current set to 80 A)",), "Charging connector": J1772}),
           "wraps": dict(X_WRAPS, **{"Prevention features": ("Integrated GFCI 20mA, auto-retry", "Connector heat sensor")}),
           "facts": (("evse.connector", ["j1772"], None, "Charging connector"), ("evse.cable_length_ft", 25, "ft", "Cable length"),
                     ("evse.enclosure_rating", "Type 4X", None, "Elements protection"), ("cert.safety_mark", ["ul"], None, "Certifications"),
                     ("conn.wifi", True, None, "Connection"), ("evse.installation", ["hardwired"], None, "AC input connection"))},
    "core": {"url": re.compile(PDF_BASE + r"flo-core-specsheet-[A-Za-z0-9_.-]*\.pdf"), "title": "CoRe+", "pages": (3, 3),
             "headers": CORE_HEADERS, "labels": CORE_LABELS,
             "read": {"Enclosure": ("Aluminum Type 4X",), "Charging Connector": ("SAE J1772",), "Cable Length": ("6.4 m / 21 ft",),
                      "Cable Management System (optional)": ("6.4 m / 21 ft - Calibrated suspended weight",),
                      "EMI Compliance": UL_CELL + ("CAN - ICES-003 (A); ADA Compliant",)},
             "wraps": {"Weight": ("Charging station: 9.5 kg / 21 lbs", "Pedestal: 14.5 kg / 32 lbs", "CMS: 6.8 kg / 15 lbs")},
             "facts": (("evse.connector", ["j1772"], None, "Charging Connector"), ("evse.cable_length_ft", 21, "ft", "Cable Length"),
                       ("evse.enclosure_rating", "Type 4X", None, "Enclosure"), ("cert.safety_mark", ["ul"], None, "EMI Compliance"))},
    "coremax": {"url": re.compile(PDF_BASE + r"flo-coremax-specsheet-[A-Za-z0-9_.-]*\.pdf"), "title": "CoRe+ MAX", "pages": (3, 3),
                "headers": CORE_HEADERS, "labels": CORE_LABELS,
                "read": {"Enclosure": ("Aluminum Type 3R",), "Charging Connectors": ("SAE J1772",), "Standard Cable Length": ("7.62 m / 25 ft",),
                         "Cable Management System (optional)": ("Calibrated suspended weight (optional)",),
                         "Cable Length with CMS": ("5.79 m / 19 ft",), "Certifications": UL_CELL},
                "wraps": {"Weight": ("Charging station: 9.5 kg / 21 lb", "Pedestal: 14.5 kg / 32 lb", "Cable management system: 10.9 kg / 24 lbs")},
                "facts": (("evse.connector", ["j1772"], None, "Charging Connectors"),
                          ("evse.cable_length_ft", 25, "ft", "Standard Cable Length"), ("evse.enclosure_rating", "Type 3R", None, "Enclosure"),
                          ("cert.safety_mark", ["ul"], None, "Certifications"))},
}
PAGE_KINDS = {PAGES[0]: ("x6", "x8"), PAGES[1]: ("core", "coremax")}
# the Home sheets' cellular footnote under the electrical table, by sha256 of the exact line (prose is not copied into the code)
FOOTNOTES = {'f5a620cfc00d2fe1', 'ef653951398b3c38', '0b215476b37ca56e'}
# a qualifier in a row the adapter does not read still says the sheet is not what was recorded
HEDGE = re.compile(r"[*\u2020\u2021]|\b(optional|may|select|available|sold separately|coming|planned|pending|in development|varies|only)\b", re.I)


def clean(text):
    for a, b in (("\ufb01", "fi"), ("\ufb02", "fl"), ("\u2122", ""), ("\u00ae", ""), ("\f", "\n")):
        text = text.replace(a, b)
    return text


def line_hash(said):
    return hashlib.sha256(said.encode()).hexdigest()[:16]


def table(text, kind):
    """All-or-nothing read of a sheet's specification pages -> {label: (cell lines)}, or None."""
    sheet = SHEETS[kind]
    title, labels = sheet["title"], sheet["labels"] | set(sheet["read"]) | set(sheet["wraps"])
    titles = {title, f"{title} TM", f"{title}TM"}
    lines = [line.rstrip() for line in clean(text).split("\n") if line.strip()]
    if len(lines) < 3 or lines[0].strip() not in titles or lines[1].strip() != "Technical specifications":
        return None
    out, label, column = {}, None, None
    for line in lines[2:]:
        said, indent = line.strip(), len(line) - len(line.lstrip())
        cells = re.split(r"\s{2,}", said)
        if said in sheet["headers"] or said in titles or line_hash(said) in FOOTNOTES:
            label = None
        elif len(cells) == 2 and indent <= 4 and cells[0] in labels:
            label, column = cells[0], indent + said.index(cells[1], len(cells[0]))
            if label in out:
                return None
            out[label] = [cells[1]]
        elif len(cells) == 1 and label and abs(indent - column) <= 2:
            out[label].append(said)
        else:
            return None
    out = {k: tuple(v) for k, v in out.items()}
    if any(out.get(k) != v for k, v in sheet["read"].items()):
        return None
    for k, v in out.items():
        if k not in sheet["read"] and (v != sheet["wraps"].get(k) if len(v) != 1 else HEDGE.search(v[0])):
            return None
    return out


def patterns(text):
    """The guide's 'Model Name / Part Number' table -> the '<prefix>XXXX' prefixes, or None. Between the header and the NOTE every line must
    be a Home model name and / or one part number pattern, every pattern's generation digit must have its model name in the table, and the
    note must say the X's are configuration variables."""
    lines = [line.strip() for line in clean(text).split("\n") if line.strip()]
    heads = [i for i, line in enumerate(lines) if re.fullmatch(r"Model Name\s+Part Number", line)]
    if len(heads) != 1:
        return None
    names, found = set(), []
    for i, line in enumerate(lines[heads[0] + 1:], heads[0] + 1):
        if line.startswith("NOTE:"):
            if not line.startswith("NOTE: The X's in the table above represent configuration variables"):
                return None
            ok = found and len(set(found)) == len(found) and {p[3] for p in found} == names
            return found if ok else None
        m = re.fullmatch(r"(?:FLO Home X([68]))?\s*(?:(HOX\d[A-Z]\d)XXXX)?", line)
        if not m:
            return None
        if m.group(1):
            names.add(m.group(1))
        if m.group(2):
            found.append(m.group(2))
    return None


def kind_of(model, prefixes):
    """ENERGY STAR model number -> sheet kind, or None."""
    if model.casefold() in NAMES:
        return NAMES[model.casefold()]
    m = HOX.fullmatch(model)
    if m and sum(model[:-4] == p for p in prefixes or ()) == 1:
        return f"x{m.group(1)}"
    return None


def es_models(store_dir):
    """ENERGY STAR raw store -> every still-listed FLO model number of the filed rows (read from the row pages, not from the refs: the ES
    adapter makes no ref for a model number without a digit, e.g. CoRe+)."""
    refs = [r.get("hints") or {} for r in json.loads((store_dir / "discovery.json").read_text())["refs"]]
    gone = {h.get("model") for h in refs if h.get("listing") == "delisted"}
    pages = sorted({p for h in refs if h.get("listing") != "delisted" for p in h.get("pages") or []})
    blobs, out = C.BlobStore(ES_SOURCE), set()
    for sha in pages:
        rows = json.loads(blobs.path(sha, ".json").read_text())
        out |= {str(r.get("model_number") or "").strip() for r in rows if str(r.get("brand_name") or "").strip().upper() == "FLO"}
    return sorted(out - gone - {""})


def pdf_text(path, first=None, last=None):
    crop = ["-f", str(first), "-l", str(last), "-x", "0", "-y", "0", "-W", "584", "-H", "730"] if first else []
    return subprocess.run(["pdftotext", "-layout", *crop, str(path), "-"], capture_output=True, text=True, check=True).stdout


def parse_text(snap, text, observed=None):
    pr = C.ParseResult()
    observed = observed or snap.fetched_at
    model, kind, page = snap.ref.key, snap.ref.hints.get("kind"), snap.ref.hints.get("page")
    m = HOX.fullmatch(model)
    named = NAMES.get(model.casefold()) == kind or (m is not None and f"x{m.group(1)}" == kind)
    t = table(text, kind) if kind in SHEETS and named and page else None
    if t is None:
        pr.fingerprints = {"raw": snap.snapshot, "skipped": "sheet does not fit the model, or a table line or cell is not exactly as recorded",
                           "model": model}
        return pr
    sheet = SHEETS[kind]
    pr.sources = [{"id": "s1", "url": snap.ref.url, "label": "FLO spec sheet", "source_id": SOURCE, "tier": "manufacturer",
                   "retrieved_at": observed, "snapshot": snap.snapshot, "linked_from": page}]
    pr.identifiers.append({"scheme": "mfr_model", "value": model, "value_raw": model, "issuer": "flo", "market": "US"})
    pr.aliases.append({"text": f"{model} {sheet['title']}" if m else f"FLO {model}", "kind": "marketing_name", "source": "s1",
                       "observed_at": observed})
    for key, value, unit, label in sheet["facts"]:
        raw = " / ".join(t[label])
        pr.claims.append(C.claim(model, key, value, unit, raw, "s1", ADAPTER, "table", observed,
                                 {"section": "technical specifications", "label": label}, raw))
    pr.fingerprints = {"raw": snap.snapshot, "model": model, "sheet": kind}
    return pr


class FloEvse:
    id, version, source_id, categories = ID, VERSION, SOURCE, CATEGORIES

    def __init__(self):
        self.store = C.BlobStore(SOURCE)

    def discover(self, checkpoint, net):
        es = C.ROOT / "raw" / ES_SOURCE
        if not (es / "discovery.json").exists():
            return C.Discovery([], False, "no ENERGY STAR discovery (run energystar_evse discover first)", {})
        models = es_models(es)
        errors = []

        def get(url):
            r = net.get(url, DELAY)
            if r is None or isinstance(r, str) or r.status_code != 200:
                errors.append(f"{url}: {getattr(r, 'status_code', r)}")
                return None
            return r

        def keep(url):
            r = get(url)
            return (self.store.put(r.content, ".pdf"), time.strftime("%FT%TZ", time.gmtime())) if r else None

        def only(rx, html, what):
            urls = sorted(set(rx.findall(html)))
            if len(urls) != 1:
                errors.append(f"{what}: {len(urls)} links")
                return None
            return urls[0]

        sheets, guide = {}, None
        for page, kinds in PAGE_KINDS.items():
            r = get(page)
            if not r:
                continue
            for kind in kinds:
                url = only(SHEETS[kind]["url"], r.text, kind)
                got = keep(url) if url else None
                if got:
                    sheets[kind] = (url, page, *got)
            if "x6" in kinds:
                url = only(GUIDE, r.text, "guide")
                guide = keep(url) if url else None
        prefixes = patterns(self.text(self.store.path(guide[0], ".pdf"))) if guide else None
        if guide and not prefixes:
            errors.append("guide: no readable part number table")
        refs = []
        for model in models:
            kind = kind_of(model, prefixes)
            if kind in sheets:
                url, page, sha, at = sheets[kind]
                hints = {"kind": kind, "page": page, "blob": sha, "downloaded_at": at}
                if HOX.fullmatch(model):
                    hints["guide"] = guide[0]
                refs.append(C.Ref(SOURCE, model, url, hints))
        return C.Discovery(refs, not errors, "; ".join(errors)[:200] or None,
                           {"es_models": len(models), "matched": len(refs), "missing": [m for m in models if m not in {x.key for x in refs}]})

    text = staticmethod(pdf_text)

    def fetch(self, ref, prior, net):
        sha, at = ref.hints.get("blob"), ref.hints.get("downloaded_at")
        if sha and at and self.store.path(sha, ".pdf").exists():
            snap = C.Snapshot(sha, ref, 200, at, ref.url, {})
            self.store.append(snap, ADAPTER, ".pdf")
            return snap
        snap, _ = C.http_snapshot(self.store, ref, ref.url, DELAY, ".pdf", ADAPTER)
        return snap

    def parse(self, snap, blobs, profile):
        kind = snap.ref.hints.get("kind")
        first, last = SHEETS.get(kind, {}).get("pages", (1, 1))
        return parse_text(snap, self.text(blobs.path(snap.snapshot, ".pdf"), first, last))


if __name__ == "__main__":
    _run.main(FloEvse())
