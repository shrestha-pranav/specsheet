#!/usr/bin/env python3
"""ENERGY STAR ceiling fans adapter (r51), built ON crawler/adapters/energystar_appliances.py like energystar_evse.py.

  energystar-ceiling-fans  2te3-nmxp  ENERGY STAR Certified Ceiling Fans -> category ceiling-fans

Base fit: _EnergyStarAppliance is dataset-generic (paged SoQL discover, no-network fetch, US-market filter, pattern-row entities, UPC
attribution, re-filing disagreement = unknown), so it is reused; model cells, brand split and per-row checks are replaced HERE. The shared
module is imported unchanged and its methods are rebound to this module's parser ids.

Dataset facts (live 2026-12-30, 1,501 rows; /api/views/2te3-nmxp.json):
  - NO airflow (CFM), motor type (DC / AC), speed count, remote, damp / wet rating column: none is ever inferred (not from model names).
  - ceiling_fan_efficiency_cfm_w is one column with two metrics (ENERGY STAR V4.0): standard / hugger = weighted low + high + standby;
    low-mount HSSD = weighted high speed + standby. They get separate keys and are never mixed.
  - The metadata documents NO wildcard alphabet (rows carry their own notes), so category.yaml does not claim strict_letter. Model strings
    with '*', '#', 'XX', 'YYY', 'ZZZ', '/' alternations or a '(* = ...)' note are patterns.
  - A row listing several models files one set of figures: measured fields come only from a model's own rows (a blank there stays blank),
    and a model with no row of its own has them unknown.
  - Standby 0 W is not a value (pull-chain zero and blank cannot be told apart). High-speed power over 200 W is quarantined (4425 W typo).
  - Indoor / outdoor is the filed use; 'outdoor' says nothing about damp or wet rating.
  - Smart / sensor flags are positive evidence only.
Pattern rows transfer only cert facts, mount, light kit presence and indoor / outdoor: no measured number, size, lumens or UPC.
Usage    : python3 -I crawler/adapters/energystar_ceilingfans.py discover|fetch|parse|run
"""
import re, sys, types
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import energystar_appliances as E
import energystar_dehumidifiers as D      # valid_upcs only (GS1 check digit)
import _run

ID, VERSION = "energystar_ceilingfans", 1
ADAPTER = f"{ID}@{VERSION}"
PATTERN_EXTRACTOR = f"{ID}_pattern@{VERSION}"
clean, num, yesno, enum_of = E.clean, E.num, E.yesno, E.enum_of
TP = {"test_procedure": "es_ceiling_fans_v4"}
BRAND_SPLIT = re.compile(r"[;,]|\s+or\s+", re.I)
LEGAL_SUFFIX = {"llc", "inc", "ltd", "co", "corp", "lp"}
DOC_GROUP = re.compile(r"\s*\([^()]*(?:=|can be)[^()]*\)", re.I)     # '(* = A ~ Z, ...)', '("*" can be any length ...)'
WILD = re.compile(r"X{2,}|Y{3,}|Z{3,}|/", re.I)
GENERIC_NAME = re.compile(r"(?:led )?ceiling fans?(?: fan)?", re.I)


def filed_brands(raw):
    """brand_name cell -> the brand names it lists (r48e first-listed rule); 'X, Inc.' is one brand, not two."""
    return [p for p in (clean(x) for x in BRAND_SPLIT.split(clean(raw))) if p and p.lower().strip(". ") not in LEGAL_SUFFIX]


def primary_brand_id(raw):
    parts = filed_brands(raw)
    return E.brand_id(parts[0] if parts else raw)


def is_pattern(m):
    return E.is_pattern(m) or bool(WILD.search(str(m or "")))


def model_cells(raw):
    """model_number cell -> [(model string, is_pattern)]: wildcard notes are removed first and keep the pattern flag."""
    t, documented = DOC_GROUP.subn("", clean(raw))
    return [(m, pat or bool(documented) or is_pattern(m)) for m, pat in E.model_cells(t)]


def _rebind(fn):
    """Same code object as the shared method, this module's parser ids, brand, model-cell and pattern rules."""
    g = dict(E.__dict__, ADAPTER=ADAPTER, PATTERN_EXTRACTOR=PATTERN_EXTRACTOR, brand_id=primary_brand_id, model_cells=model_cells,
             is_pattern=is_pattern)
    return types.FunctionType(fn.__code__, g, fn.__name__, fn.__defaults__, fn.__closure__)


def positive(v):
    x = num(v)
    return x if x is not None and x > 0 else None


def flag(s):
    return True if clean(s) == "Yes" else None


def light_kit(s):
    t = clean(s).lower()
    return True if t.endswith("with light kit") else False if t.endswith("fan only") else None


def mount(s):
    t = clean(s).lower()
    return next((v for k, v in (("standard ", "standard"), ("hugger ", "hugger"), ("low-mount hssd ", "low_mount_hssd")) if t.startswith(k)), None)


def location(s):
    found = {clean(x).lower() for x in str(s or "").split(",") if clean(x)}
    return {frozenset({"indoor ceiling fan"}): "indoor", frozenset({"outdoor ceiling fan"}): "outdoor",
            frozenset({"indoor ceiling fan", "outdoor ceiling fan"}): "indoor_outdoor"}.get(frozenset(found))


def cct(s):
    parts = [clean(x) for x in str(s or "").split(",") if clean(x)]
    return tuple(sorted(set(parts))) if parts and all(re.fullmatch(r"\d{4}(?:/\d{4})?K", p) for p in parts) else None


def protocols(s):
    table = {"wi-fi": "wifi", "wifi": "wifi", "bluetooth": "bluetooth", "wired ethernet": "ethernet"}
    found = {table[p] for p in (clean(x).lower() for x in str(s or "").split(",")) if p in table}
    return tuple(sorted(found)) or None


def power_quarantine(v):
    return "implausible ceiling fan power (> 200 W); quarantined, not corrected" if v is not None and v > 200 else None


# Columns starting with '_' are derived per row in prepare(); their raw text names the source column.
FIELDS = [
    ("ceiling_fan_size_diameters_in_inches", "fan.blade_span_in", "in", positive, None),
    ("_mount (product_type)", "fan.mount", None, mount, None),
    ("_light_kit (product_type)", "fan.light_kit", None, light_kit, None),
    ("indoor_outdoor", "fan.location", None, location, None),
    ("_cfm_w_weighted (ceiling_fan_efficiency_cfm_w)", "energy.cfm_per_w_weighted", "CFM/W", positive, TP),
    ("_cfm_w_hssd (ceiling_fan_efficiency_cfm_w, HSSD)", "energy.cfm_per_w_high_speed_standby", "CFM/W", positive, TP),
    ("fan_power_consumption_low_speed_w", "power.low_speed_w", "W", positive, TP),
    ("fan_power_consumption_high_speed_w", "power.high_speed_w", "W", positive, TP),
    ("fan_power_consumption_standby_w", "power.standby_w", "W", positive, TP),
    ("light_output_lumens", "light.output_lm", "lm", positive, None),
    ("total_input_power_watts", "light.input_w", "W", positive, None),
    ("color_quality_cri", "light.cri", None, positive, None),
    ("correlated_color_temperature_kelvin", "light.cct_options", None, cct, None),
    ("_dimmable (light_kit_dimmability)", "light.dimmable", None, flag, None),
    ("connected_functionality", "conn.connected", None, flag, None),
    ("communication_standard_media_network_layer", "conn.protocols", None, protocols, None),
    ("_occupancy (ceiling_fan_features)", "features.occupancy_sensor", None, flag, None),
    ("_humidity (ceiling_fan_features)", "features.humidity_sensor", None, flag, None),
    ("meets_most_efficient_criteria", "cert.es_most_efficient", None, yesno, None),
]
# Pattern transfer list: class facts only, no measured number.
PATTERN_KEYS = ("cert.energy_star", "cert.es_date", "cert.es_most_efficient", "gen.is_pattern", "fan.mount", "fan.light_kit", "fan.location")
# Keys that a model listed only in multi-model cells cannot be given.
NUMERIC_KEYS = tuple(k for _, k, unit, conv, _ in FIELDS if conv in (positive, cct))
NUMERIC_COLS = tuple(c for c, _, _, conv, _ in FIELDS if conv in (positive, cct))


def prepare(r):
    """One filed row -> the row the shared field loop reads (derived columns, placeholders removed)."""
    r = dict(r, upc=D.valid_upcs(r.get("upc")))
    kind = clean(r.get("product_type"))
    r["_mount (product_type)"] = r["_light_kit (product_type)"] = kind
    eff, hssd = r.get("ceiling_fan_efficiency_cfm_w") or "", mount(kind) == "low_mount_hssd"
    r["_cfm_w_weighted (ceiling_fan_efficiency_cfm_w)"] = "" if hssd or mount(kind) is None else eff
    r["_cfm_w_hssd (ceiling_fan_efficiency_cfm_w, HSSD)"] = eff if hssd else ""
    r["_dimmable (light_kit_dimmability)"] = "Yes" if light_kit(kind) and flag(r.get("light_kit_dimmability")) else ""
    if not flag(r.get("connected_functionality")):      # positive only: 'No' is not turned into a claim
        r["connected_functionality"] = ""
    feats = str(r.get("ceiling_fan_features") or "").lower()
    r["_occupancy (ceiling_fan_features)"] = "Yes" if "occupancy sensor" in feats else ""
    r["_humidity (ceiling_fan_features)"] = "Yes" if "humidity sensor" in feats else ""
    if num(r.get("fan_power_consumption_standby_w")) == 0:
        r["fan_power_consumption_standby_w"] = ""
    if GENERIC_NAME.fullmatch(clean(r.get("model_name"))):
        r["model_name"] = ""
    r["additional_model_information"] = re.sub(r"\b\d+-?inch\b", "", r.get("additional_model_information") or "", flags=re.I)
    return r


class EnergyStarCeilingFans(E._EnergyStarAppliance):
    id, version = ID, VERSION
    snapshot_formats = [f"{ID}@*"]
    source_id, categories = "energystar-ceiling-fans", {"ceiling-fans"}
    dataset, label, date_field = "2te3-nmxp", "ENERGY STAR Certified Ceiling Fans", "date_qualified"
    fields, pattern_keys = FIELDS, PATTERN_KEYS
    quarantine = {"power.low_speed_w": power_quarantine, "power.high_speed_w": power_quarantine}
    discover = _rebind(E._EnergyStarAppliance.discover)
    fetch = _rebind(E._EnergyStarAppliance.fetch)
    _shared_parse_rows = _rebind(E._EnergyStarAppliance.parse_rows)

    def parse_rows(self, snap, h, rows):
        us = [r for r in rows if "united states" in (r.get("markets") or "").lower()]
        own = any(len(model_cells(r.get("model_number"))) == 1 for r in us)
        ready = [prepare(r) for r in rows]
        if own:             # measured fields come from model-specific rows only: a shared filing never adds to or fills them
            ready = [dict(r, **dict.fromkeys(NUMERIC_COLS, "")) if len(model_cells(r.get("model_number"))) > 1 else r for r in ready]
        pr = self._shared_parse_rows(snap, h, ready)
        if not pr.claims:
            return pr
        kinds = [clean(r.get("product_type")) for r in us]
        if len({light_kit(k) for k in kinds}) > 1:      # fan-only and light-kit filings share the string: light figures are not the model's
            pr.claims = [c for c in pr.claims if not c["key"].startswith("light.")]
        if len({mount(k) for k in kinds}) > 1:          # two efficiency metrics cannot both describe one model
            pr.claims = [c for c in pr.claims if not c["key"].startswith("energy.cfm_per_w")]
        if not own:
            for c in pr.claims:
                if c["key"] in NUMERIC_KEYS:
                    c.pop("value", None)
                    c.update(status="unknown", raw=f"{c['raw']} [listed only among several models sharing one filing; quarantined]"[:300])
                    c["quote"] = c["raw"]
        seen = {h["brand"]}
        for r in us:
            for name in filed_brands(r.get("brand_name")):
                b = E.brand_id(name)
                if b not in seen:
                    seen.add(b)
                    pr.aliases.append({"text": f"{name} {h['model']}", "kind": "certifier_listing", "source": "s1", "observed_at": snap.fetched_at})
        return pr


CLASSES = {"ceiling-fans": EnergyStarCeilingFans}

if __name__ == "__main__":
    _run.main(EnergyStarCeilingFans())      # argparse: -h/--help prints usage, unknown arguments exit 2
