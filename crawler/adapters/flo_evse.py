#!/usr/bin/env python3
"""FLO EV charger adapter v1 (contract ARCHITECTURE 15.5), category ev-chargers: maker overlay on the ENERGY STAR EVSE records. r59,
modelled on wallbox_evse (r58).
Source = the US spec sheet PDFs that www.flo.com's FLO Home product page links (data/source-policy.yaml `www.flo.com` maker agent;
Crawl-delay 10). Terms bar page-scraping (ToS-only, owner 2026-12-01): facts only, no prose.
discover : the FLO Home product page -> X6 / X8 sheets and the X6/X8 installation guide, each downloaded once here. A ref per ENERGY STAR
           FLO model (raw/energystar-evse discovery.json: run that first) that is a HOX part number exactly one '<prefix>XXXX' pattern of the
           guide's 'Model Name / Part Number' table decodes. A maker overlay never creates a maker-only record: a model the ENERGY STAR adapter
           keys no entity for (CoRe+, CoRe+ Max) gets nothing; other models are skipped.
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
PAGE = "https://www.flo.com/products/hardware/flo-home/"
DELAY = 10.0          # robots.txt Crawl-delay
PDF_BASE = r"https://www\.flo\.com/wp-content/uploads/\d{4}/\d{2}/"
GUIDE = re.compile(PDF_BASE + r"FLO_FLO_Home_X6_and_X8_Installation_Guide_[A-Za-z0-9_.-]*\.pdf")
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
}

# the Home sheets' cellular footnote under the electrical table, by sha256 of the exact line (prose is not copied into the code)
FOOTNOTES = {'f5a620cfc00d2fe1', 'ef653951398b3c38', '0b215476b37ca56e'}

# the guide's configuration note, whole (continuation lines joined), by the same hash; it ends at the next heading
NOTE_HASH = "fb95e209220d67cd"
NOTE_END = "Responsible Party - U.S. Contact Information"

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
    """The guide's 'Model Name / Part Number' table -> {'<prefix>' of '<prefix>XXXX': sheet kind}, or None. Between the header and the NOTE
    every line must be a Home model name and / or one part number pattern. A name is centred on its group: as many patterns follow it as
    stand before it (plus one on its own line, if any), and each of them must carry the name's generation digit; each name and pattern once,
    none left over. The NOTE, up to the next heading, must be exactly the recorded text (NOTE_HASH), so any added qualification drops all."""
    lines = [line.strip() for line in clean(text).split("\n") if line.strip()]
    heads = [i for i, line in enumerate(lines) if re.fullmatch(r"Model Name\s+Part Number", line)]
    if len(heads) != 1:
        return None
    out, before, group, after = {}, [], None, 0      # group = the name whose trailing patterns are still due
    for i, line in enumerate(lines[heads[0] + 1:], heads[0] + 1):
        if line.startswith("NOTE:"):
            end = next((j for j in range(i, len(lines)) if lines[j] == NOTE_END), None)
            note = " ".join(" ".join(lines[i:end]).split())
            return out if out and not before and not after and end is not None and line_hash(note) == NOTE_HASH else None
        m = re.fullmatch(r"(?:FLO Home X([68]))?\s*(?:(HOX\d[A-Z]\d)XXXX)?", line)
        if not m:
            return None
        name, prefix = m.groups()
        if name:
            if after or f"x{name}" in out.values() or not (before or prefix):
                return None
            group, after = name, len(before)
            members, before = before + ([prefix] if prefix else []), []
        elif after:
            members, after = [prefix], after - 1
        else:
            before.append(prefix)
            continue
        for p in members:
            if p[3] != group or p in out:
                return None
            out[p] = f"x{group}"
    return None


def kind_of(model, prefixes):
    """ENERGY STAR model number -> the sheet kind of the name its guide pattern is grouped under, or None."""
    return (prefixes or {}).get(model[:-4]) if HOX.fullmatch(model) else None


def es_models(path):
    """ENERGY STAR discovery.json -> the concrete, still listed FLO models the ES adapter keys an entity for (value as it writes it)."""
    refs = json.loads(path.read_text())["refs"]
    return sorted({h["model"] for h in (r.get("hints") or {} for r in refs)
                   if h.get("brand") == "flo" and not h.get("pattern") and h.get("listing") != "delisted"})


def pdf_text(path, first=None, last=None):
    crop = ["-f", str(first), "-l", str(last), "-x", "0", "-y", "0", "-W", "584", "-H", "730"] if first else []
    return subprocess.run(["pdftotext", "-layout", *crop, str(path), "-"], capture_output=True, text=True, check=True).stdout


def parse_text(snap, text, observed=None):
    pr = C.ParseResult()
    observed = observed or snap.fetched_at
    model, kind, page = snap.ref.key, snap.ref.hints.get("kind"), snap.ref.hints.get("page")
    m = HOX.fullmatch(model)
    t = table(text, kind) if m and kind == f"x{m.group(1)}" and page else None
    if t is None:
        pr.fingerprints = {"raw": snap.snapshot, "skipped": "sheet does not fit the model, or a table line or cell is not exactly as recorded",
                           "model": model}
        return pr
    sheet = SHEETS[kind]
    pr.sources = [{"id": "s1", "url": snap.ref.url, "label": "FLO spec sheet", "source_id": SOURCE, "tier": "manufacturer",
                   "retrieved_at": observed, "snapshot": snap.snapshot, "linked_from": page}]
    pr.identifiers.append({"scheme": "mfr_model", "value": model, "value_raw": model, "issuer": "flo", "market": "US"})
    pr.aliases.append({"text": f"{model} {sheet['title']}", "kind": "marketing_name", "source": "s1",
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
        r = get(PAGE)
        if r:
            for kind in SHEETS:
                url = only(SHEETS[kind]["url"], r.text, kind)
                got = keep(url) if url else None
                if got:
                    sheets[kind] = (url, *got)
            url = only(GUIDE, r.text, "guide")
            guide = keep(url) if url else None
        prefixes = patterns(self.text(self.store.path(guide[0], ".pdf"))) if guide else None
        if guide and not prefixes:
            errors.append("guide: no readable part number table")
        refs = []
        for model in models:
            kind = kind_of(model, prefixes)
            if kind in sheets:
                url, sha, at = sheets[kind]
                hints = {"kind": kind, "page": PAGE, "blob": sha, "downloaded_at": at, "guide": guide[0]}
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
