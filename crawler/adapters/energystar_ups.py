#!/usr/bin/env python3
"""ENERGY STAR uninterruptible power supply adapter (r52), built ON crawler/adapters/energystar_appliances.py like energystar_ceilingfans.py.

  energystar-ups  ifxy-2uty  ENERGY STAR Certified Uninterruptible Power Supplies (V2.0) -> category ups

Base fit: _EnergyStarAppliance is dataset-generic (paged SoQL discover, no-network fetch, US-market filter, pattern-row entities, UPC
attribution, re-filing disagreement = unknown), so it is reused; model cells, brand handling and per-row checks are replaced HERE. The
shared module is imported unchanged and its methods are rebound to this module's parser ids.

Dataset facts (live 2026-12-30, 875 rows; /api/views/ifxy-2uty.json):
  - Every row is AC output, static conversion, listed for the US. Application is a filed multi-select (Consumer / Commercial / Data
    Center); all rows are kept and the list is a spec key, so nobody has to guess the consumer subset from text.
  - Efficiency = the ES weighted average over 25 / 50 / 75 / 100 % load (percent), per normal mode. The "lowest input dependency" column
    is the only mode of a single-mode unit and the more conditioning mode of a multi-mode one; "highest" is the other mode (it files the
    higher efficiency, although the metadata's parenthetical mode names contradict each other). Each is its own key. The dataset's
    separate `efficiency` column disagrees with both on 67 rows and is not used.
  - Power at 0 % load = total real input power, per mode. 0 is a placeholder.
  - "minimum configuration" columns are the rating of a non-modular unit. A modular UPS files its smallest tested build: no rating,
    efficiency, 0 % load or runtime is given to the model. Maximum-configuration columns are never used.
  - A weighted figure whose per-load inputs are impossible (9.9 %, 100 %) is unknown; inverted runtimes (100 % load longer than 50 %)
    and outlet counts that do not add up are unknown.
  - Model strings with '*', '[a|b]', '(c1)'-style placeholders, '/', a trailing 'xxx' or 'Series' (any letter case) are patterns. The metadata says both "any letter or
    digit" and "* = letter, # = digit", and filings use their own bracket notation, so category.yaml claims no strict_letter.
  - Network port and protocol lists are positive evidence only.
Pattern rows transfer only cert facts, topology, output type, application and rack mounting: no rating, measured number or UPC.
Usage    : python3 -I crawler/adapters/energystar_ups.py discover|fetch|parse|run
"""
import re, sys, types
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import energystar_appliances as E
import energystar_dehumidifiers as D      # valid_upcs only (GS1 check digit)
import _run

ID, VERSION = "energystar_ups", 1
ADAPTER = f"{ID}@{VERSION}"
PATTERN_EXTRACTOR = f"{ID}_pattern@{VERSION}"
clean, num, yesno, enum_of = E.clean, E.num, E.yesno, E.enum_of
TP = {"test_procedure": "es_ups_v2"}
BRAND_SPLIT = re.compile(r"[;,]|\s+or\s+", re.I)
LEGAL_SUFFIX = {"llc", "inc", "ltd", "co", "corp", "lp"}
# Spelling variants of one brand only. APC / Schneider Electric and Vertiv / Liebert stay separate, as filed.
BRAND_ALIASES = {"apc_by_schneider_electric": "apc", "tripp_lite": "tripplite", "eaton_tripp_lite_series": "tripplite",
                 "eaton_brand_ups": "eaton", "minuteman_power_technologies": "minuteman", "vertiv_liebert": "vertiv",
                 "amazonbasics": "amazon_basics", "amazoncommerical": "amazon_commercial", "ablerex_electronics_co": "ablerex"}
VOLTAGE_NOTE = re.compile(r"\s*\(\s*\d{3}\s*-\s*\d{3}\s*V\s*\)", re.I)
WILD = re.compile(r"[*\[]|/|\([a-z]\d?\)|x{3,}$|\bseries\b", re.I)     # either case: '(C1)' / 'XXX' as '(c1)' / 'xxx'
RATING_TOKEN = re.compile(r"\d+(?:\.\d+)?(?:k?va|k?w|v|hz|awg|u)?|.*(?:\d{2,3}V(?:ac)?$|\+).*", re.I)
PER_LOAD = "efficiency_at_{}_load_min_config_{}_dependency_ac"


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
    """model_number cell -> [(model string, is_pattern)]; an input-voltage note is not part of the model."""
    return [(m, pat or is_pattern(m)) for m, pat in E.model_cells(VOLTAGE_NOTE.sub("", clean(raw)))]


def _rebind(fn):
    """Same code object as the shared method, this module's parser ids, brand, model-cell and pattern rules."""
    g = dict(E.__dict__, ADAPTER=ADAPTER, PATTERN_EXTRACTOR=PATTERN_EXTRACTOR, brand_id=primary_brand_id, model_cells=model_cells,
             is_pattern=is_pattern)
    return types.FunctionType(fn.__code__, g, fn.__name__, fn.__defaults__, fn.__closure__)


def positive(v):
    x = num(v)
    return x if x is not None and x > 0 else None


def count(v):
    x = num(v)
    return int(x) if x is not None and x >= 0 and x.is_integer() else None


def parts_of(s):
    return [clean(x) for x in str(s or "").split(",") if clean(x)]


def mapped_list(table):
    def conv(s):
        found = {table[p.lower()] for p in parts_of(s) if p.lower() in table}
        return tuple(sorted(found)) or None
    return conv


TOPOLOGY = {"passive standby": "standby", "line interactive": "line_interactive", "double conversion": "double_conversion",
            "multi-mode line interactive": "multi_mode_line_interactive", "multi-mode double conversion": "multi_mode_double_conversion",
            "other": "other"}
DEPENDENCY = {"voltage and frequency dependent": "vfd", "voltage independent": "vi", "voltage and frequency independent": "vfi"}
APPLICATION = {"consumer": "consumer", "commercial": "commercial", "data center": "data_center"}
OUTPUT_TYPE = {"ac-output ups": "ac", "dc-output ups": "dc"}
CHEMISTRY = {"valve regulated lead-acid battery": "vrla", "vented lead-acid battery": "vented_lead_acid", "lithium-ion battery": "li_ion",
             "flywheel": "flywheel", "other": "other"}
PORTS = {"usb port": "usb", "serial port": "serial", "ethernet": "ethernet"}


def protocols(s):
    t = str(s or "")
    found = [k for k, rx in (("snmp", r"\bSNMP\b"), ("http", r"\bHTTP\b"), ("https", r"\bHTTPS\b"), ("modbus_tcp", r"Modbus TCP"),
                             ("modbus_rtu", r"Modbus RTU")) if re.search(rx, t)]
    return tuple(sorted(found)) or None


def volts(s):
    m = re.fullmatch(r"\s*(\d{2,3})\s*-\s*(\d{2,3})\s*", str(s or ""))
    return (m.group(1) if m.group(1) == m.group(2) else f"{m.group(1)}-{m.group(2)}") if m else None


# Columns starting with '_' are derived per row in prepare(); their raw text names the source column.
FIELDS = [
    ("product_type", "config.output_type", None, enum_of(OUTPUT_TYPE), None),
    ("topology_ac", "config.topology", None, enum_of(TOPOLOGY), None),
    ("normal_mode_s_input_dependency_characteristic_ac", "config.input_dependency", None, mapped_list(DEPENDENCY), None),
    ("default_normal_mode_ac", "config.default_input_dependency", None, enum_of(DEPENDENCY), None),
    ("application", "config.applications", None, mapped_list(APPLICATION), None),
    ("rack_mountable", "config.rack_mountable", None, yesno, None),
    ("_rack_units (rack_mount_height_u)", "config.rack_units", "U", positive, None),
    ("_va (apparent_output_power_rating_minimum_configuration_va)", "output.apparent_va", "VA", positive, None),
    ("_w (active_output_power_rating_minimum_configuration_w)", "output.active_w", "W", positive, None),
    ("_volts (rated_output_voltage_v)", "output.voltage_v", None, volts, None),
    ("_eff_low (weighted_efficiency_calc_min_config_lowest_dependency)", "energy.efficiency_avg_lowest_dependency_pct", "%", positive, TP),
    ("_eff_high (weighted_efficiency_calc_min_config_highest_dependency)", "energy.efficiency_avg_highest_dependency_pct", "%", positive, TP),
    ("_idle_low (total_input_power_in_w_at_0_load_min_config_lowest_dependency_ac)", "power.no_load_lowest_dependency_w", "W", positive, TP),
    ("_idle_high (total_input_power_in_w_at_0_load_min_config_highest_dependency_ac)", "power.no_load_highest_dependency_w", "W", positive, TP),
    ("_outlets (total_number_of_outlets)", "outlets.count", None, count, None),
    ("_battery_outlets (number_of_battery_backup_and_surge_protected_outlets)", "outlets.battery_backup_count", None, count, None),
    ("_surge_outlets (number_of_surge_protected_only_outlets)", "outlets.surge_only_count", None, count, None),
    ("_rt_half (energy_storage_system_runtime_at_50_load_min)", "runtime.half_load_min", "min", positive, None),
    ("_rt_full (energy_storage_system_runtime_at_100_load_min)", "runtime.full_load_min", "min", positive, None),
    ("_chemistry (energy_storage_system_technology)", "battery.chemistry", None, enum_of(CHEMISTRY), None),
    ("network_connections_available", "conn.ports", None, mapped_list(PORTS), None),
    ("communication_protocols", "conn.protocols", None, protocols, None),
]
# Pattern transfer list: class facts only, no rating or measured number.
PATTERN_KEYS = ("cert.energy_star", "cert.es_date", "gen.is_pattern", "config.output_type", "config.topology", "config.applications",
                "config.rack_mountable")
# Keys that a model listed only in multi-model cells cannot be given.
MEASURED = ("_rack_units", "_va", "_w", "_volts", "_eff_low", "_eff_high", "_idle_low", "_idle_high", "_outlets", "_battery_outlets",
            "_surge_outlets", "_rt_half", "_rt_full")
MEASURED_COLS = tuple(c for c, *_ in FIELDS if c.split(" ")[0] in MEASURED)
MEASURED_KEYS = tuple(k for c, k, *_ in FIELDS if c in MEASURED_COLS)


def _weighted(r, mode):
    w = clean(r.get(f"weighted_efficiency_calc_min_config_{mode}_dependency"))
    if not w:
        return ""
    loads = [x for x in (num(r.get(PER_LOAD.format(p, mode))) for p in (25, 50, 75, 100)) if x is not None]
    if (num(w) or 0) >= 100 or any(x < 50 or x >= 100 for x in loads):
        return f"{w} [per-load inputs {', '.join(str(x) for x in loads)}: implausible]"
    return w


def additional_models(text):
    """'name,number; name2,number2' with free text and UPCs mixed in -> the space-free model-like parts only."""
    parts = [clean(p) for p in re.split(r"[;,]", text or "")]
    return ",".join(p for p in parts if p and " " not in p and not RATING_TOKEN.fullmatch(p))


def prepare(r):
    """One filed row -> the row the shared field loop reads (derived columns, placeholders removed)."""
    r = dict(r, upc=D.valid_upcs(r.get("upc")))
    r["additional_model_information"] = additional_models(r.get("additional_model_information"))
    g = lambda col: clean(r.get(col))
    for col, conv in (("network_connections_available", mapped_list(PORTS)), ("communication_protocols", protocols)):
        if conv(g(col)) is None:                                         # positive only: 'None' / 'Other' says nothing
            r[col] = ""
    modular = g("modular_ups").lower() == "yes"
    va = g("apparent_output_power_rating_minimum_configuration_va")
    w = g("active_output_power_rating_minimum_configuration_w")
    if positive(va) and positive(w) and positive(w) > positive(va):     # watts cannot exceed volt-amperes
        va, w = f"{va} [W above VA]", f"{w} [W above VA]"
    total, batt, surge = (g(c) for c in ("total_number_of_outlets", "number_of_battery_backup_and_surge_protected_outlets",
                                         "number_of_surge_protected_only_outlets"))
    if total == "0":
        total = batt = surge = ""                                        # hard-wired or not filled in: cannot be told apart
    elif None not in (count(total), count(batt), count(surge)) and count(total) != count(batt) + count(surge):
        total, batt, surge = (f"{x} [outlet counts do not add up]" for x in (total, batt, surge))
    elif batt == "0":
        batt = ""
    half, full = (g(f"energy_storage_system_runtime_at_{p}_load_min").replace("N/A", "") for p in (50, 100))
    if positive(half) and positive(full) and positive(full) > positive(half):
        half, full = f"{half} [full-load runtime above half-load]", f"{full} [full-load runtime above half-load]"
    idle = {m: g(f"total_input_power_in_w_at_0_load_min_config_{m}_dependency_ac") for m in ("lowest", "highest")}
    derived = {
        "_rack_units": g("rack_mount_height_u") if g("rack_mountable") == "Yes" else "",
        "_va": "" if modular else va, "_w": "" if modular else w,
        "_volts": g("rated_output_voltage_v"),
        "_eff_low": "" if modular else _weighted(r, "lowest"), "_eff_high": "" if modular else _weighted(r, "highest"),
        "_idle_low": "" if modular or num(idle["lowest"]) == 0 else idle["lowest"],
        "_idle_high": "" if modular or num(idle["highest"]) == 0 else idle["highest"],
        "_outlets": total, "_battery_outlets": batt, "_surge_outlets": surge,
        "_rt_half": "" if modular else half, "_rt_full": "" if modular else full,
        "_chemistry": g("energy_storage_system_technology").replace("N/A", ""),
    }
    for col, *_ in FIELDS:
        if col.startswith("_"):
            r[col] = derived[col.split(" ")[0]]
    return r


class EnergyStarUps(E._EnergyStarAppliance):
    id, version = ID, VERSION
    snapshot_formats = [f"{ID}@*"]
    source_id, categories = "energystar-ups", {"ups"}
    dataset, label, date_field = "ifxy-2uty", "ENERGY STAR Certified Uninterruptible Power Supplies", "date_qualified"
    fields, pattern_keys = FIELDS, PATTERN_KEYS
    discover = _rebind(E._EnergyStarAppliance.discover)
    fetch = _rebind(E._EnergyStarAppliance.fetch)
    _shared_parse_rows = _rebind(E._EnergyStarAppliance.parse_rows)

    def parse_rows(self, snap, h, rows):
        us = [r for r in rows if "united states" in (r.get("markets") or "").lower()]
        own = any(len(model_cells(r.get("model_number"))) == 1 for r in us)
        ready = [prepare(r) for r in rows]
        if own:             # measured fields come from model-specific rows only: a shared filing never adds to or fills them
            ready = [dict(r, **dict.fromkeys(MEASURED_COLS, "")) if len(model_cells(r.get("model_number"))) > 1 else r for r in ready]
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
    _run.main(EnergyStarUps())      # argparse: -h/--help prints usage, unknown arguments exit 2
