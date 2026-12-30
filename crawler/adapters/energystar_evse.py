#!/usr/bin/env python3
"""ENERGY STAR AC EV chargers adapter (r49), built ON crawler/adapters/energystar_appliances.py like energystar_dehumidifiers.py.

  energystar-evse  5jwe-c8xm  ENERGY STAR Certified EVSE - AC-Output -> category ev-chargers (Level 1 / 2 AC only; DC dataset t3a6-mkxz not used)

Base fit: EVSE is not an appliance, but _EnergyStarAppliance is dataset-generic (paged SoQL discover, no-network fetch, US-market filter,
pattern-row entities, UPC attribution, re-filing disagreement = unknown), so it is reused; what does not fit is replaced HERE: model cells
(lists separated by spaces or in parentheses, filing notes), multi-brand split (legal suffixes), and per-row value checks. The shared module
is imported unchanged (approved policies pin its fingerprint) and its methods are rebound to this module's parser ids.

Dataset facts (live 2026-12-30, 490 rows: 448 Level 2, 36 Level 1/2 dual input, 6 Level 1; 1 Canada-only; /api/views/5jwe-c8xm.json):
  - NO connector (J1772 / NACS) and NO safety listing column: neither is ever inferred (not from the model string, not from the
    'protocols ... smart charging' column that says 'SAE J1772').
  - The metadata documents NO wildcard alphabet for model_number (filing notes show '*' / '#' standing for several or zero characters), so
    category.yaml does not claim strict_letter.
  - Numerics: 0 W power, 0 outputs, cord length 0 (= no cord supplied at test) and its gauge 0 are not values. input_voltage 2.08 / 0.17 kW is a
    typing error (quarantined). Cord gauge 14 AWG or thinner on a >= 32 A charger is quarantined. '8/9' and '2x9' gauges = unknown.
  - A row listing several models files one amps / kW figure for all (some lists mix ratings): a model with no row of its own has amps and kW
    unknown. Also unknown when the model string names other amps ('-50A-') than filed. Ratings are never derived from model codes.
  - A parenthesised '(x = ...)' wildcard note is removed before any list expansion and keeps the pattern flag.
  - Feature flags (RFID, revenue meter, ISO 15118 board, display, OCPP) are positive evidence only: a blank or unlisted cell = no claim.
  - product_type naming DC is dropped (none on 2026-12-30).
Pattern rows transfer only level, input voltage, standby power and cert facts: a wildcard may stand for the current rating ('## = 32, 40, 48,
80'), so amps / kW never transfer; nor do cord, connectivity, features or UPC.
Usage    : python3 -I crawler/adapters/energystar_evse.py discover|fetch|parse|run
"""
import re, sys, types
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import energystar_appliances as E
import energystar_dehumidifiers as D      # valid_upcs only (GS1 check digit)
import _run

ID, VERSION = "energystar_evse", 1
ADAPTER = f"{ID}@{VERSION}"
PATTERN_EXTRACTOR = f"{ID}_pattern@{VERSION}"
clean, num, yesno, enum_of = E.clean, E.num, E.yesno, E.enum_of
TP = {"test_procedure": "es_certified_evse"}
BRAND_SPLIT = re.compile(r"[;,]|\s+or\s+", re.I)
DOC_GROUP = re.compile(r"\s*\([^()]*=[^()]*\)")    # '(x = a-z, 0-9, blank)': wildcard documentation, never a model list
LEGAL_SUFFIX = {"llc", "inc", "ltd", "uab", "co", "corp", "lp"}


def filed_brands(raw):
    """brand_name cell -> the brand names it lists (r48e first-listed rule); 'X, LLC' is one brand, not two."""
    return [p for p in (clean(x) for x in BRAND_SPLIT.split(clean(raw))) if p and p.lower().strip(". ") not in LEGAL_SUFFIX]


def primary_brand_id(raw):
    parts = filed_brands(raw)
    return E.brand_id(parts[0] if parts else raw)


def _space_list(p):
    """'CP6000 CP6011B-50A ...' is a list; 'Maxi US AC W12' and 'ICE-80A Gen2' are one name."""
    t = p.split()
    return t if len(t) > 1 and all(len(x) >= 5 and re.search(r"\d", x) and not x.startswith("(") for x in t) and len({x[:2] for x in t}) == 1 else [p]


def model_cells(raw):
    """model_number cell -> [(model string, is_pattern)]: the shared rule after undoing this dataset's list spellings."""
    t = clean(raw).strip(' "')
    if " followed by" in t:                  # 'TB80USMJX followed by1, 2, ...': a filing note = a pattern, kept whole as filed
        return [(t, True)] if len(t) <= 60 else []
    t, documented = DOC_GROUP.subn("", t)                 # before any list expansion; the string it documents is a pattern
    t = re.sub(r"\(([^()]*,[^()]*)\)", r", \1", t)        # 'BASE (A, B, C)'
    out = []
    for p in re.split(r"[;,]", t):
        for c in _space_list(p.strip(' ."')):
            for m, pat in E.model_cells(c):
                if (m, pat or bool(documented)) not in out:
                    out.append((m, pat or bool(documented)))
    return out


def _rebind(fn):
    """Same code object as the shared method, this module's parser ids, brand rule and model-cell rule."""
    g = dict(E.__dict__, ADAPTER=ADAPTER, PATTERN_EXTRACTOR=PATTERN_EXTRACTOR, brand_id=primary_brand_id, model_cells=model_cells)
    return types.FunctionType(fn.__code__, g, fn.__name__, fn.__defaults__, fn.__closure__)


def positive(v):
    x = num(v)
    return x if x is not None and x > 0 else None


def count(v):
    x = positive(v)
    return int(x) if x is not None and x.is_integer() else None


def flag(s):
    return True if clean(s) == "Yes" else None


def tokens(table):
    """Comma list -> sorted known tokens; free-text sentences and 'None' are ignored, nothing is guessed."""
    def conv(s):
        found = {table[p] for p in (clean(x).lower() for x in str(s or "").split(",")) if p in table}
        return tuple(sorted(found)) or None
    return conv


NETWORK_TYPES = {"wi-fi or gigabit ethernet": "wifi_or_ethernet", "cellular": "cellular", "other lan (local area network)": "other_lan"}
CONNECTS = {"wi-fi": "wifi", "wired ethernet": "ethernet", "cellular": "cellular", "4g cellular": "cellular"}
DR = {"open charge point protocol (ocpp)": "ocpp", "openadr": "openadr"}
LEVEL = {"level 1": "level_1", "level 2": "level_2", "level 1/level 2 dual input": "level_1_2"}


def voltage_quarantine(v):
    return "implausible input voltage for an AC charger (outside 100-300 V); quarantined, not corrected" if v is not None and not 100 <= v <= 300 else None


def power_quarantine(v):
    return "implausible output power (< 1 kW); quarantined, not corrected" if v is not None and v < 1 else None


# Columns starting with '_' are derived per row in prepare(); their raw text names the source column.
FIELDS = [
    ("product_type", "evse.level", None, enum_of(LEVEL), None),
    ("max_nameplate_output_current_a", "evse.max_current_a", "A", positive, None),
    ("input_voltage_v", "evse.input_voltage_v", "V", positive, None),
    ("maximum_output_power_kw", "evse.max_power_kw", "kW", positive, None),
    ("number_of_outputs", "evse.output_count", None, count, None),
    ("output_cord_length_ft", "evse.cable_length_ft", "ft", positive, None),
    ("output_cord_gauge_awg", "evse.cable_awg", "AWG", count, None),
    ("idle_mode_input_power_w", "power.idle_w", "W", positive, TP),
    ("no_vehicle_mode_input_power_w", "power.no_vehicle_w", "W", positive, TP),
    ("partial_on_mode_input_power_w", "power.partial_on_w", "W", positive, TP),
    ("network_capability", "conn.network_capable", None, yesno, None),
    ("network_protocol_with_wake_capability", "conn.network_types", None, tokens(NETWORK_TYPES), None),
    ("communication_standard_network_layer", "conn.protocols", None, tokens(CONNECTS), None),
    ("communication_standard_application_layer", "conn.dr_protocols", None, tokens(DR), None),
    ("connected_functionality", "conn.connected", None, yesno, None),
    ("_ocpp (application layer / smart charging protocols)", "conn.ocpp", None, flag, None),
    ("_rfid (auxiliary_product_features)", "features.rfid", None, flag, None),
    ("_revenue_meter (auxiliary_product_features)", "features.revenue_meter", None, flag, None),
    ("_iso15118 (auxiliary_product_features)", "features.iso15118_hardware", None, flag, None),
    ("_display (auxiliary_product_features)", "features.hires_display", None, flag, None),
]
# Pattern transfer list: no amps / kW (the wildcard may encode the current rating).
PATTERN_KEYS = ("cert.energy_star", "cert.es_date", "gen.is_pattern", "evse.level", "evse.input_voltage_v", "power.idle_w", "power.no_vehicle_w",
                "power.partial_on_w")
AUX = {"_rfid (auxiliary_product_features)": "radio frequency identification", "_revenue_meter (auxiliary_product_features)": "revenue grade meter",
       "_iso15118 (auxiliary_product_features)": "iso 15118", "_display (auxiliary_product_features)": "high resolution display"}


def prepare(r):
    """One filed row -> the row the shared field loop reads (derived flags, placeholders removed, cross-column checks)."""
    r = dict(r, upc=D.valid_upcs(r.get("upc")))
    aux = str(r.get("auxiliary_product_features") or "").lower()
    for col, needle in AUX.items():
        r[col] = "Yes" if needle in aux else ""
    app = f"{r.get('communication_standard_application_layer') or ''} {r.get('protocols_used_to_support_smart_charging') or ''}"
    r["_ocpp (application layer / smart charging protocols)"] = "Yes" if "ocpp" in app.lower() else ""
    for col in ("idle_mode_input_power_w", "no_vehicle_mode_input_power_w", "partial_on_mode_input_power_w", "number_of_outputs",
                "output_cord_length_ft"):
        if num(r.get(col)) == 0:
            r[col] = ""
    if clean(r.get("network_protocol_with_wake_capability")).lower() == "none":      # no network: conn.network_capable already says so
        r["network_protocol_with_wake_capability"] = ""
    g, amps = num(r.get("output_cord_gauge_awg")), num(r.get("max_nameplate_output_current_a"))
    if g == 0:
        r["output_cord_gauge_awg"] = ""
    elif g is not None and amps is not None and g >= 14 and amps >= 32:
        r["output_cord_gauge_awg"] = f"{r['output_cord_gauge_awg']} (implausible for {amps:g} A; quarantined)"
    return r


def rating_unattributed(model, rows):
    """-> reason when the filed amps / kW cannot be tied to this model, else None. A row whose cell lists several models files ONE rating
    for all of them, so at least one row must name the model alone."""
    if all(len(model_cells(r.get("model_number"))) > 1 for r in rows):
        return "listed only among several models sharing one filed rating"
    return "model string names other amps than the filing" if model_amps_conflict(model, rows) else None


def model_amps_conflict(model, rows):
    named = {float(x) for x in re.findall(r"-(\d{2,3})A(?![A-Za-z0-9])", model)}
    return bool(named) and any(num(r.get("max_nameplate_output_current_a")) not in named for r in rows)


class EnergyStarEvse(E._EnergyStarAppliance):
    id, version = ID, VERSION
    snapshot_formats = [f"{ID}@*"]
    source_id, categories = "energystar-evse", {"ev-chargers"}
    dataset, label, date_field = "5jwe-c8xm", "ENERGY STAR Certified EV Chargers (AC output)", "date_qualified"
    fields, pattern_keys = FIELDS, PATTERN_KEYS
    quarantine = {"evse.input_voltage_v": voltage_quarantine, "evse.max_power_kw": power_quarantine}
    discover = _rebind(E._EnergyStarAppliance.discover)
    fetch = _rebind(E._EnergyStarAppliance.fetch)
    _shared_parse_rows = _rebind(E._EnergyStarAppliance.parse_rows)

    def parse_rows(self, snap, h, rows):
        ac = [r for r in rows if not re.search(r"\bDC\b", r.get("product_type") or "", re.I)]
        pr = self._shared_parse_rows(snap, h, [prepare(r) for r in ac])
        if not pr.claims:
            if rows and not ac:
                pr.absences[0]["reason"] = "DC charger row (out of scope)"
            return pr
        us = [r for r in ac if "united states" in (r.get("markets") or "").lower()]
        why = rating_unattributed(h["model"], us)
        if why:
            for c in pr.claims:
                if c["key"] in ("evse.max_current_a", "evse.max_power_kw"):
                    c.pop("value", None)
                    c.update(status="unknown", raw=f"{c['raw']} [{why}; quarantined]"[:300])
                    c["quote"] = c["raw"]
        seen = {h["brand"]}
        for r in us:
            for name in filed_brands(r.get("brand_name")):
                b = E.brand_id(name)
                if b not in seen:
                    seen.add(b)
                    pr.aliases.append({"text": f"{name} {h['model']}", "kind": "certifier_listing", "source": "s1", "observed_at": snap.fetched_at})
        return pr


CLASSES = {"ev-chargers": EnergyStarEvse}

if __name__ == "__main__":
    _run.main(EnergyStarEvse())      # argparse: -h/--help prints usage, unknown arguments exit 2
