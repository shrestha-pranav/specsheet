#!/usr/bin/env python3
"""ENERGY STAR imaging equipment adapter (r53), built ON crawler/adapters/energystar_appliances.py like energystar_ups.py.

  energystar-printers  t2v6-g4nf  ENERGY STAR Certified Imaging Equipment (V3.x) -> category printers

Base fit: the shared paged SoQL discover, no-network fetch, US-market filter, pattern-row entities, UPC attribution and re-filing
disagreement = unknown are reused; scope, model cells, brands and per-row checks are replaced HERE. The shared module is imported unchanged
and its methods are rebound to this module's parser ids.

Dataset facts (live 2026-12-31, 2,845 rows; /api/views/t2v6-g4nf.json):
  - Scope = Printers, Multifunction Devices, Digital Duplicators, Printers Upgradable to MFDs. Scanners (475) and Mailing Machines (31)
    are another category and are dropped.
  - model_number is the certified model string, often the order SKU (model_name then holds the retail name, kept as an alias).
  - Wildcards: '*' = a letter, '#' = a digit (metadata). Filings add their own notes, '(#=A-Z,0-9,...)' or '(X = A-Z)', sometimes followed
    by an interface list; note and tail are not part of the model and the string is a pattern.
  - monochrome speed is pages per minute only for page printers: for small-format, thermal, impact and dye-sublimation units the filed
    figures run to 9144, so no speed is claimed for them. 1 is a placeholder.
  - TEC (kWh/week; the yearly column is exactly x52), sleep, off and delay: 0 is a placeholder.
  - UPCs: an 11-digit cell is a 12-digit UPC with its leading zero stripped by a spreadsheet (169 of 182 pass the check digit with it
    restored). Codes ending '000000' are spreadsheet truncations. Only check-digit-valid codes are used.
  - No connectivity, resolution, paper handling or color speed in the source. DFE and professional-press energy columns are not used.
Pattern rows transfer only cert facts, device type, technology, color and format class: no number, duplex or UPC.
Usage    : python3 -I crawler/adapters/energystar_printers.py discover|fetch|parse|run
"""
import dataclasses, json, re, sys, types
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import energystar_appliances as E
import energystar_dehumidifiers as D      # valid_gtin only (GS1 check digit)
import _run

ID, VERSION = "energystar_printers", 1
ADAPTER = f"{ID}@{VERSION}"
PATTERN_EXTRACTOR = f"{ID}_pattern@{VERSION}"
clean, num, yesno, enum_of = E.clean, E.num, E.yesno, E.enum_of
TP = {"test_procedure": "es_imaging_v3"}
BRAND_SPLIT = re.compile(r"[;,]|\s+or\s+", re.I)
LEGAL_SUFFIX = {"llc", "inc", "ltd", "co", "corp", "lp"}
BRAND_ALIASES = {"hp_inc": "hp", "custom_s_p_a": "custom"}             # spelling variants only
WILD_NOTE = re.compile(r"\s*\(\s*[#*x]\s*=[^)]*(?:\)|$).*$", re.I)     # the filing's wildcard note and whatever follows it
WILD = re.compile(r"[*#\[]|/|\([a-z]\d?\)|x{3,}$|-x{2,}\b|\bseries\b", re.I)

DEVICE = {"printers": "printer", "printers upgradable to mfds": "printer", "multifunction devices (mfd)": "mfd", "digital duplicators": "duplicator"}
TECH = {"electro-photographic (ep)": "laser", "ink jet (ij)": "inkjet", "high performance ij": "inkjet_high_performance",
        "solid ink (si)": "solid_ink", "direct thermal (dt)": "direct_thermal", "thermal transfer (tt)": "thermal_transfer",
        "dye sublimation (ds)": "dye_sublimation", "impact": "impact", "stencil": "stencil"}
COLOR = {"color": "color", "monochrome": "monochrome"}
SIZE = {"small": "small", "standard": "standard", "large": "large"}
DUPLEX = {"yes": "included", "optional": "optional", "no": "not_included"}
NO_PAGE_SPEED = ("direct_thermal", "thermal_transfer", "impact", "dye_sublimation")


def filed_brands(raw):
    """brand_name cell -> the brand names it lists (r48e first-listed rule); 'X Co., Ltd.' is one brand, not two."""
    return [p for p in (clean(x) for x in BRAND_SPLIT.split(clean(raw))) if p and p.lower().strip(". ") not in LEGAL_SUFFIX]


def canonical_brand(name):
    b = E.brand_id(name)
    return BRAND_ALIASES.get(b, b)


def primary_brand_id(raw):
    parts = filed_brands(raw)
    return canonical_brand(parts[0] if parts else raw)


def is_pattern(m):
    return E.is_pattern(m) or bool(WILD.search(str(m or "")))


def model_cells(raw):
    """model_number cell -> [(model string, is_pattern)]. A cell with a lost character (U+FFFD) names nothing."""
    t = clean(raw)
    if "\ufffd" in t:
        return []
    doc = bool(WILD_NOTE.search(t))
    t = WILD_NOTE.sub("", t)
    if "," in t:
        t = re.sub(r"(?<=[A-Z0-9])\.\s+(?=[A-Z])", ", ", t)            # one list typed with a '.' for a ','
    return [(m, doc or pat or is_pattern(m)) for m, pat in E.model_cells(t)]


def filed_count(raw):
    """How many strings the model_number cell lists, before any is rejected: a rejected sibling still makes the filing shared."""
    t = WILD_NOTE.sub("", clean(raw))
    return len([x for x in re.split(r"[;,]", t) if clean(x)]) if re.search(r"[;,]", t) else 1


def shared(r):
    return max(filed_count(r.get("model_number")), len(model_cells(r.get("model_number")))) > 1


def _rebind(fn):
    """Same code object as the shared method, this module's parser ids, brand, model-cell and pattern rules."""
    g = dict(E.__dict__, ADAPTER=ADAPTER, PATTERN_EXTRACTOR=PATTERN_EXTRACTOR, brand_id=primary_brand_id, model_cells=model_cells,
             is_pattern=is_pattern)
    return types.FunctionType(fn.__code__, g, fn.__name__, fn.__defaults__, fn.__closure__)


def in_scope(r):
    return clean(r.get("product_type")).lower() in DEVICE


def positive(v):
    x = num(v)
    return x if x is not None and x > 0 else None


# Columns starting with '_' are derived per row in prepare(); their raw text names the source column.
FIELDS = [
    ("product_type", "config.device_type", None, enum_of(DEVICE), None),
    ("marking_technology", "print.technology", None, enum_of(TECH), None),
    ("color_capability", "print.color", None, enum_of(COLOR), None),
    ("size_format", "print.size_format", None, enum_of(SIZE), None),
    ("automatic_duplex_output_capable", "print.auto_duplex", None, enum_of(DUPLEX), None),
    ("professional_imaging_product", "config.professional", None, yesno, None),
    ("_speed (monochrome_product_speed_ipm_or_mppm)", "print.speed_mono_ipm", "ipm", positive, None),
    ("_tec (typical_electricity_consumption_tec_kwh_wk)", "energy.tec_kwh_week", "kWh/wk", positive, TP),
    ("_sleep (power_in_sleep_w)", "power.sleep_w", "W", positive, TP),
    ("_off (power_in_standby_w)", "power.off_w", "W", positive, TP),
    ("_delay (default_delay_time_to_sleep_minutes)", "power.sleep_delay_min", "min", positive, None),
]
# Pattern transfer list: class facts only, no measured number.
PATTERN_KEYS = ("cert.energy_star", "cert.es_date", "gen.is_pattern", "config.device_type", "print.technology", "print.color",
                "print.size_format")
# Keys that a model listed only in multi-model cells cannot be given.
MEASURED = ("_speed", "_tec", "_sleep", "_off", "_delay")
MEASURED_COLS = tuple(c for c, *_ in FIELDS if c.split(" ")[0] in MEASURED)
MEASURED_KEYS = tuple(k for c, k, *_ in FIELDS if c in MEASURED_COLS)


def upcs(cell):
    out = []
    for u in re.split(r"[;,\s]+", str(cell or "")):
        if len(u) == 11 and u.isdigit():
            u = "0" + u
        if D.valid_gtin(u) and not u.endswith("000000"):
            out.append(u)
    return ";".join(out)


def additional_models(text):
    """'name,number; name2,number2' with free text and UPCs mixed in -> the space-free model-like parts only."""
    parts = [clean(p) for p in re.split(r"[;,]", text or "")]
    return ",".join(p for p in parts if p and " " not in p and not re.fullmatch(r"\d{8,}|\d+(?:ppm|ipm|dpi|gb|mb)", p, re.I))


def prepare(r):
    """One filed row -> the row the shared field loop reads (derived columns, placeholders removed)."""
    r = dict(r, upc=upcs(r.get("upc")))
    r["additional_model_information"] = additional_models(r.get("additional_model_information"))
    g = lambda col: clean(r.get(col))
    if not re.search(r"\d", g("model_name")):                     # 'Label Printer', 'Thermal Printer': no alias
        r["model_name"] = ""
    paged = TECH.get(g("marking_technology").lower()) not in (None, *NO_PAGE_SPEED) and g("size_format").lower() in ("standard", "large")
    speed = g("monochrome_product_speed_ipm_or_mppm")
    nonzero = lambda col: "" if num(g(col)) == 0 else g(col)
    derived = {
        "_speed": speed if paged and (num(speed) is None or num(speed) > 1) else "",
        "_tec": nonzero("typical_electricity_consumption_tec_kwh_wk"),
        "_sleep": nonzero("power_in_sleep_w"), "_off": nonzero("power_in_standby_w"),
        "_delay": nonzero("default_delay_time_to_sleep_minutes"),
    }
    for col, *_ in FIELDS:
        if col.startswith("_"):
            r[col] = derived[col.split(" ")[0]]
    return r


class EnergyStarPrinters(E._EnergyStarAppliance):
    id, version = ID, VERSION
    snapshot_formats = [f"{ID}@*"]
    source_id, categories = "energystar-printers", {"printers"}
    dataset, label, date_field = "t2v6-g4nf", "ENERGY STAR Certified Imaging Equipment", "date_qualified"
    fields, pattern_keys = FIELDS, PATTERN_KEYS
    fetch = _rebind(E._EnergyStarAppliance.fetch)
    _shared_discover = _rebind(E._EnergyStarAppliance.discover)
    _shared_parse_rows = _rebind(E._EnergyStarAppliance.parse_rows)

    def discover(self, checkpoint, net):
        """Shared discover, then drop scanners / mailing machines: a ref with no in-scope row is not listed."""
        d = self._shared_discover(checkpoint, net)
        if not d.complete:
            return d
        rows = [r for p in d.checkpoint["pages"] for r in json.loads(self.store.read(p["snapshot"], ".json"))]
        keep = {r["pd_id"] for r in rows if in_scope(r)}
        refs = []
        for ref in d.refs:
            ids = [i for i in ref.hints["pd_ids"] if i in keep]
            if ids:
                refs.append(dataclasses.replace(ref, hints=dict(ref.hints, pd_ids=ids)))
        cp = dict(d.checkpoint, refs=len(refs), out_of_scope_rows=len(rows) - len(keep),
                  rejected_model_cells=sum(1 for r in rows if in_scope(r) and not model_cells(r.get("model_number"))),
                  patterns=sum(1 for ref in refs if ref.hints["pattern"]))
        return dataclasses.replace(d, refs=refs, checkpoint=cp)

    def parse_rows(self, snap, h, rows):
        rows = [r for r in rows if in_scope(r)]
        us = [r for r in rows if "united states" in (r.get("markets") or "").lower()]
        own = any(len(model_cells(r.get("model_number"))) == 1 and not shared(r) for r in us)
        # a UPC on a shared filing names none of its models, even when only one sibling survived the model-cell checks
        ready = [dict(prepare(r), upc="") if shared(r) else prepare(r) for r in rows]
        if own:             # measured fields come from model-specific rows only: a shared filing never adds to or fills them
            ready = [dict(r, **dict.fromkeys(MEASURED_COLS, "")) if shared(r) else r for r in ready]
        pr = self._shared_parse_rows(snap, h, ready)
        if not pr.claims:
            return pr
        if not own:
            for c in pr.claims:
                if c["key"] in MEASURED_KEYS:
                    c.pop("value", None)
                    c.update(status="unknown", raw=f"{c['raw']} [listed only among several models sharing one filing; quarantined]"[:300])
                    c["quote"] = c["raw"]
        seen = {h["brand"]}
        for r in us:
            for name in filed_brands(r.get("brand_name")):
                b = canonical_brand(name)
                if b not in seen:
                    seen.add(b)
                    pr.aliases.append({"text": f"{name} {h['model']}", "kind": "certifier_listing", "source": "s1", "observed_at": snap.fetched_at})
        return pr


if __name__ == "__main__":
    _run.main(EnergyStarPrinters())      # argparse: -h/--help prints usage, unknown arguments exit 2
