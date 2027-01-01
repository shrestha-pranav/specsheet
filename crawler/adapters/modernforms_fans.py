#!/usr/bin/env python3
"""Modern Forms ceiling-fan adapter v1 (contract ARCHITECTURE 15.5), category ceiling-fans: maker overlay on the ENERGY STAR ceiling-fan
records. r61, modelled on flo_evse (r59).
Route: product-sitemap.xml -> the fan product pages (FAN_SLUGS) -> the SPECSHEET_PDF each page links. modernforms.com is a maker agent host in
data/source-policy.yaml; facts only, no prose. No robots Crawl-delay for our UA: DELAY 5.5 s. Every document is fetched once (documents.jsonl).
A ref only for a concrete ENERGY STAR model number (raw/energystar-ceiling-fans discovery.json: run that first) printed as the model line of
exactly one sheet. Maker overlays never create maker-only records; wildcard ES rows are not decoded.
parse: pure over page 1 of `pdftotext -layout`, whole (header) and cropped into its two columns. Read blocks: FEATURES, AIRFLOW/ENERGY
EFFICIENCY (left), SPECIFICATIONS (right). Fail-closed: the header is exactly series / model / one size, and every non-blank line of those
blocks is a known bullet or a fully parsed row (a drawing label naming this model excepted); else the whole sheet gives no claims.
Light-kit facts are not read. Airflow is kept as printed, weighted and high speed apart, never derived.
"""
import html, json, re, subprocess, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _contract as C
import _run

ID, VERSION, SOURCE = "modernforms_fans", 1, "modernforms-fans"
CATEGORIES = {"ceiling-fans"}
ADAPTER = f"{ID}@{VERSION}"
ES_SOURCE = "energystar-ceiling-fans"
BASE = "https://modernforms.com/"
SITEMAP = BASE + "product-sitemap.xml"
DELAY = 5.5
SHEET = re.compile(r'(?:href|data-file)="(?:https://modernforms\.com)?(/images/products/SPECSHEET_PDF/[A-Za-z0-9_.-]+\.pdf)"', re.I)
# fan product pages of the sitemap (the rest are lights and accessories). Which model a page is comes from its sheet, never from the slug.
FAN_SLUGS = frozenset("""
aura aura-60 aviator aviator-5-flush aviator-54-5 aviator-70 aviator-flush axis-44 axis-44-flush axis-52 axis-52-flush bolo bolo-62
carve-60 carve-72 corona-44 corona-52 crown hydra-80 hydra-96 hydra-120 mocha morpheus-ii morpheus-iii mykonos mykonos-5 nautilus nirvana
osprey radiant-56 radiant-64 renegade-52 renegade-66 roboto-52 roboto-62 roboto-xl size-matters-56 size-matters-65 size-matters-84 skylark-54
skylark-62 skylark-flush slim slim-flush smooth smooth-5 smooth-flush spinster spoke tip-top-44 tip-top-52 torque torque-70
veloce-smart-fan vortex vox-26 vox-26-2 vox-38 windflower-60 windflower-80 woody-60 woody-72 wynd-42 wynd-52 wynd-60 wynd-xl wyndmill
zephyr-5 zephyr-52 zephyr-62 zephyr-72
""".split())


def es_models(path):
    """ENERGY STAR discovery.json -> the concrete, still listed Modern Forms model numbers the ES adapter keys an entity for."""
    refs = json.loads(path.read_text())["refs"]
    return sorted({h["model"] for h in (r.get("hints") or {} for r in refs)
                   if h.get("brand") == "modern_forms" and not h.get("pattern") and h.get("listing") != "delisted"
                   and "*" not in h["model"]})


# bullets the FEATURES block may hold, exactly; anything else drops the sheet
SPEEDS = "6 fan speeds through both Summer and Winter Modes"
DC = "Silent DC motor"
REMOTE = {"Includes BT remote control", "Includes remote control", "Includes Bluetooth remote control", "Includes BT remote control (F-RCBT-WT)"}
OTHER_BULLETS = {
    "Compatible with Modern Forms app", "Optional wall control sold separately", "Optional wall control for 3, 4-way control sold separately",
    "Additional wall control for 3, 4-way control sold separately", "Optional wall control (F-WCBT-WT) sold separately",
    "Optional wall control is available", "Includes BT wall control", "Includes RF wall control", "Optional remote control sold separately",
    "Additional remote control with wall cradle sold separately", "Optional LED light kit included", "LED light kit included",
    "LED luminaire included", "LED luminaire and cover included", "LED luminaire is not optional", "Luminaire cover included",
    "Luminaire cover not included", "Luminaire cover not available", "Luminaire cover not avaliable", "Luminaire cover available",
    "Optional LED luminaire cover included", "Optional luminaire cover included", "Optional luminaire cover is included",
    "Optional light cover included", "Optional luminaire sold separately", "Optional LED luminaire sold separately (F-1811-LED-**)",
    "Optional LED luminaire sold separately (F-1811-5-LED-**)", "LED luminaire is not included - only cover"}
BULLET_WRAP = ("LED luminaire is not included - only cover (purchase luminiare", "version if a light is needed)")

WEIGHED = r"Weigh(?:t)?ed[- ]Average/High "
AIRFLOW_ROWS = (("cfm", WEIGHED + r"Airflow CFM:? (\d{3,5})/(\d{3,5})"),
                ("watts", WEIGHED + r"Energy Use \(W\):? \d+(?:\.\d+)?/\d+(?:\.\d+)?(?: \(High\))?"),
                ("cost", r"Estimated Yearly Energy Cost \(\$\): \$?\d+(?:\.\d+)?"),
                ("eff", r"(?:(?:Weigh(?:t)?ed[- ]Average/|Low/)?High )?Efficiency \(CFM/W\):? \d+(?:/\d+)?(?: \(High\))?"),
                ("rpm", r"Max RPM: \d+"))
SPEC_ROWS = (("construction", r"Construction: Aluminum(?:[,/] ?(?:ABS|Steel|Paulownia|Balsa Wood))*"),
             ("blade", r"Blade: \d{2}[º°] ?Pitch, (\d{2,3})[”\"] ?sweep"),
             ("downrod", r"Downrod: [0-9./]+[”\"]?(?: O\.D\.|W\.?)? ?[xX+] ?[0-9.]+[”\"]?H(?: included)?"),
             ("slope", r"Mounting Slope: Up to \d+°"), ("wire", r"Wire: \d+[”\"]"),
             ("weight", r"Hanging Weight: [0-9.]+ lbs\.?(?: \(requires > 35 lb\. cUL/UL Outlet Box\))?"),
             ("power", r"Total Power: [0-9.]+W"),
             ("standards", r"Standards: (UL/cUL|ETL/cETL) (Wet|Damp|Dry) Location listed, Title 24 JA8-2016"),
             ("motor", r"Motor Type: \d+ x (?:D-)?\d+ sensorless (DC) motor"))
STANDARDS_WRAPS = {"Compliant, Title 20, Energy Star rated", "Compliant, Title 20, Energy Star", "Compliant, Title 20"}
# a label left in the maker's sheet template: in the text layer of several sheets, not visible on the rendered page. Exactly this line only.
TEMPLATE_GHOST = "FR-W1813-60L"
SIZE = re.compile(r"(\d{2,3})[”\"] (?:Ceiling|Flush Mounted) Fan")
HEADER_END = "PRODUCT DESCRIPTION SPECIFICATIONS"
# the series titles of the sheets read; the title line must be exactly one of them (a new series is added here after reading its sheet)
SERIES = {"AXIS", "CORONA 44", "CORONA 52", "MYKONOS", "MYKONOS 5", "RENEGADE", "ROBOTO XL", "TIP TOP", "TORQUE", "WYND", "WYNDMILL"}
MODEL = re.compile(r"F[RH]-W[0-9A-Za-z-]+")
DIMENSION = re.compile(r"\d[\d.,]*[a-z]?[”\"]?|[”\"]")     # drawing figures; the fraction glyphs extract as a trailing letter


def squash(text):
    return [" ".join(line.split()) for line in text.replace("\f", "\n").split("\n") if line.strip()]


def header(full):
    """(model, size) from the whole header block, everything above 'PRODUCT DESCRIPTION SPECIFICATIONS': series, model, one size, then only
    the line drawing's dimension figures. A qualifier or another model label anywhere in it, or the template label as model, gives None."""
    lines = squash(full)
    if lines.count(HEADER_END) != 1:
        return None
    head = lines[:lines.index(HEADER_END)]
    size = SIZE.fullmatch(head[2]) if len(head) > 2 else None
    if not size or head[0] not in SERIES or not MODEL.fullmatch(head[1]) or head[1] == TEMPLATE_GHOST:
        return None
    if not all(DIMENSION.fullmatch(token) for line in head[3:] for token in line.split()):
        return None
    return head[1], size.group(1)


def block(lines, start, end):
    """The lines strictly between the one `start` line and the next line equal to `end`, or None."""
    if lines.count(start) != 1:
        return None
    i = lines.index(start)
    return lines[i + 1:lines.index(end, i + 1)] if end in lines[i + 1:] else None


def rows(lines, patterns, wraps=(), label_ok=None, skip=()):
    """All-or-nothing: {row name: match}, every line one row, each row at most once; or None."""
    out, last = {}, None
    skip = set(skip)
    for line in lines:
        if line in skip:        # each at most once
            skip.remove(line)
            continue
        if label_ok:    # the line drawing's model label shares some rows
            line = re.sub(r"(?: |^)F[RH]-W[0-9A-Z-]+$", lambda m: "" if m.group().strip() in label_ok else m.group(), line)
            if not line:
                continue
        if line in wraps and last == "standards":
            last = None
            continue
        hit = [(name, m) for name, rx in patterns for m in [re.fullmatch(rx, line)] if m]
        if len(hit) != 1 or hit[0][0] in out:
            return None
        last = hit[0][0]
        out[last] = hit[0][1]
    return out


def bullets(lines):
    out, i = [], 0
    while i < len(lines):
        said = lines[i].removeprefix("• ")
        if said == lines[i]:
            return None
        if said == BULLET_WRAP[0] and lines[i + 1:i + 2] == [BULLET_WRAP[1]]:
            i += 2
            continue
        if said not in REMOTE | OTHER_BULLETS | {SPEEDS, DC}:
            return None
        out.append(said)
        i += 1
    return out


def read(full, left, right, model):
    """-> (facts [(key, value, unit, raw, section)], None) or (None, why the sheet gives nothing)."""
    head = header(full)
    if not head or head[0] != model:
        return None, "header is not series / model / one size"
    size = head[1]
    left, right = squash(left), squash(right)
    feats = block(left, "FEATURES", "AIRFLOW/ENERGY EFFICIENCY")
    air = block(left, "AIRFLOW/ENERGY EFFICIENCY", "ORDER NUMBER")
    spec = block(right, "SPECIFICATIONS", "WIRELESS PERFORMANCE")
    if feats is None or air is None or spec is None:
        return None, "a read block is missing"
    said = bullets(feats)
    if said is None:
        return None, "unknown features line"
    air = rows(air, AIRFLOW_ROWS)
    if air is None:
        return None, "unreadable airflow line"
    spec = rows(spec, SPEC_ROWS, STANDARDS_WRAPS, {model, model.removesuffix("L")}, (TEMPLATE_GHOST,))
    if spec is None:
        return None, "unreadable specifications line"
    facts = []
    if "blade" in spec:
        if spec["blade"].group(1) != size:
            return None, "sweep and heading size differ"
        facts.append(("fan.blade_span_in", int(size), "in", spec["blade"].group(), "specifications"))
    if "cfm" in air:
        weighted, high = int(air["cfm"].group(1)), int(air["cfm"].group(2))
        if weighted <= high:        # weighted above high speed is a misprint: neither is claimed
            facts += [("fan.airflow_cfm_weighted", weighted, "CFM", air["cfm"].group(), "airflow"),
                      ("fan.airflow_cfm_high", high, "CFM", air["cfm"].group(), "airflow")]
    if DC in said and "motor" in spec:
        facts.append(("fan.motor_type", "dc", None, spec["motor"].group(), "specifications"))
    if SPEEDS in said:
        facts.append(("fan.speed_count", 6, None, SPEEDS, "features"))
    remote = [s for s in said if s in REMOTE]
    if remote and not any("remote" in s.lower() for s in said if s not in REMOTE):    # a second, qualified remote line: no claim
        facts.append(("fan.remote_included", True, None, remote[0], "features"))
    if "standards" in spec and spec["standards"].group(1) == "UL/cUL":
        facts.append(("fan.location_rating", spec["standards"].group(2).lower(), None, spec["standards"].group(), "specifications"))
    return facts, None


def pdf_text(path):
    """Page 1 only (later pages are accessories): (whole page, left column, right column)."""
    def run(*crop):
        return subprocess.run(["pdftotext", "-layout", "-f", "1", "-l", "1", *crop, str(path), "-"],
                              capture_output=True, text=True, check=True).stdout
    return (run(), run("-x", "0", "-y", "0", "-W", "314", "-H", "792"), run("-x", "314", "-y", "0", "-W", "298", "-H", "792"))


def parse_text(snap, texts, observed=None):
    pr = C.ParseResult()
    observed = observed or snap.fetched_at
    model, page = snap.ref.key, snap.ref.hints.get("page")
    facts, why = read(*texts, model) if page else (None, "no linking page")
    if not facts:
        pr.fingerprints = {"raw": snap.snapshot, "skipped": why or "no fact", "model": model}
        return pr
    pr.sources = [{"id": "s1", "url": snap.ref.url, "label": "Modern Forms spec sheet", "source_id": SOURCE, "tier": "manufacturer",
                   "retrieved_at": observed, "snapshot": snap.snapshot, "linked_from": page}]
    pr.identifiers.append({"scheme": "mfr_model", "value": model, "value_raw": model, "issuer": "modern_forms", "market": "US"})
    for key, value, unit, raw, section in facts:
        cond = {"test_procedure": "maker_unstated"} if key.startswith("fan.airflow") else None
        pr.claims.append(C.claim(model, key, value, unit, raw, "s1", ADAPTER, "table", observed, {"section": section}, raw, cond))
    pr.fingerprints = {"raw": snap.snapshot, "model": model}
    return pr


class ModernFormsFans:
    id, version, source_id, categories = ID, VERSION, SOURCE, CATEGORIES
    text = staticmethod(pdf_text)

    def __init__(self):
        self.store = C.BlobStore(SOURCE)

    def _get(self, url, ext, net, errors):
        """Path of url's stored body: from raw/<source>/documents.jsonl, else one polite GET. Not the snapshot log: that one holds
        only model refs (parse and the importer read every record of it as a model)."""
        index = self.store.dir / "documents.jsonl"
        have = {d["url"]: d for d in map(json.loads, index.read_text().splitlines())} if index.exists() else {}
        d = have.get(url)
        if d and (self.store.dir / d["blob"]).exists():
            return d
        r = net.get(url, DELAY)
        if r is None or isinstance(r, str) or r.status_code != 200 or (ext == ".pdf" and not r.content.startswith(b"%PDF")):
            errors.append(f"{url}: {getattr(r, 'status_code', r)}")
            return None
        sha = self.store.put(r.content, ext)
        d = {"url": url, "snapshot": sha, "fetched_at": time.strftime("%FT%TZ", time.gmtime()), "blob": f"blobs/{sha.split(':')[1]}{ext}"}
        with index.open("a") as f:
            f.write(json.dumps(d) + "\n")
        return d

    def discover(self, checkpoint, net):
        es = C.ROOT / "raw" / ES_SOURCE / "discovery.json"
        if not es.exists():
            return C.Discovery([], False, "no ENERGY STAR discovery (run energystar_ceilingfans discover first)", {})
        models, errors = es_models(es), []
        rec = self._get(SITEMAP, ".xml", net, errors)
        xml = self.store.read_rec(rec).decode("utf-8", "replace") if rec else ""
        pages = [u for u in re.findall(r"<loc>(" + re.escape(BASE) + r"product/[a-z0-9-]+/)</loc>", xml) if u.split("/")[-2] in FAN_SLUGS]
        sheets = {}     # sheet url -> first page linking it
        for page in pages:
            rec = self._get(page, ".html", net, errors)
            if rec:
                for path in SHEET.findall(self.store.read_rec(rec).decode("utf-8", "replace")):
                    sheets.setdefault(BASE.rstrip("/") + path, page)
        found = {}      # ES model -> [(sheet url, page, record)]
        for url, page in sheets.items():
            rec = self._get(url, ".pdf", net, errors)
            if rec:
                head = header(self.text(self.store.dir / rec["blob"])[0])
                m = head[0] if head else None
                if m in models:
                    found.setdefault(m, []).append((url, page, rec))
        refs = [C.Ref(SOURCE, m, hit[0][0], {"page": hit[0][1], "blob": hit[0][2]["snapshot"], "downloaded_at": hit[0][2]["fetched_at"]})
                for m, hit in sorted(found.items()) if len(hit) == 1]
        got = {r.key for r in refs}
        return C.Discovery(refs, not errors, "; ".join(errors)[:600] or None,
                           {"es_models": len(models), "pages": len(pages), "sheets": len(sheets), "matched": len(refs),
                            "ambiguous": sorted(m for m, h in found.items() if len(h) > 1),
                            "missing": [m for m in models if m not in got]})

    def fetch(self, ref, prior, net):
        sha, at = ref.hints.get("blob"), ref.hints.get("downloaded_at")
        if sha and at and self.store.path(sha, ".pdf").exists():
            snap = C.Snapshot(sha, ref, 200, at, ref.url, {})
            self.store.append(snap, ADAPTER, ".pdf")
            return snap
        snap, _ = C.http_snapshot(self.store, ref, ref.url, DELAY, ".pdf", ADAPTER)
        return snap

    def parse(self, snap, blobs, profile):
        return parse_text(snap, self.text(blobs.path(snap.snapshot, ".pdf")))


if __name__ == "__main__":
    _run.main(ModernFormsFans())
