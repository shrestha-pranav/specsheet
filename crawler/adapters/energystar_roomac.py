#!/usr/bin/env python3
"""ENERGY STAR room air conditioners adapter (r48b), built ON crawler/adapters/energystar_appliances.py like energystar_waterheaters.py.

  energystar-room-ac  5xn2-dv4h  ENERGY STAR Certified Room Air Conditioners -> category room-ac (DOE 10 CFR 430 Subpart B App. F, CEER)

Own module for the same reason as energystar_siblings / energystar_waterheaters: the approved policies pin the energystar_appliances@1 fingerprint, so that
file is imported unchanged and its methods are rebound to this module's parser ids (claims carry energystar_roomac@1 / energystar_roomac_pattern@1).
Shared rules reused verbatim: paged SoQL discover, no-network fetch, pattern rows are their own entities (x_energystar_model_pattern; '*' = a letter,
'#' = a digit per the dataset metadata), US-market rows only, re-filings that disagree leave a field unknown, absent from ES = unknown
(cert.energy_star only ever true), UPC cells split on ';' / ',' (several UPCs per cell exist) and attributed only on single-model rows.

Dataset facts (live 2026-12-28, 632 rows; columns from /api/views/5xn2-dv4h.json):
  - type Window (552) / Through the Wall (80); 17 Canada-only rows (all window) are dropped by the shared US filter; 23 model cells carry '*' / '#'.
  - product_class is a long DOE label ('3. Without reverse cycle, with louvered sides, and 8,000 to 13,999 Btu/h'): mapped to its leading class id by regex.
  - casement_window holds the text 'None' on every row (= not casement); variable_speed_compressor is Yes on every row; connected columns are blank/No.
  - refrigerant_with_gwp carries the GWP inside text ('R-32 (GWP:675 | Lower GWP)'); shared E.refrigerant_gwp splits it.
  - Numeric columns scanned for 0/1 placeholder sentinels on 2026-12-28: none (weight 30-160 lb, dims 10-41 in, 5,000-34,100 Btu/h), so no blanking pass.
  - Voltage is NOT all 115 (230 on 113 rows; 116, 120, 208 also filed): kept as filed.
Pattern rows transfer only energy-defining / type keys; dimensions, weight, voltage, connectivity and UPC never transfer from a pattern.
Usage    : python3 -I crawler/adapters/energystar_roomac.py discover|fetch|parse|run
"""
import re, sys, types
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import energystar_appliances as E
import _run

ID, VERSION = "energystar_roomac", 1
ADAPTER = f"{ID}@{VERSION}"
PATTERN_EXTRACTOR = f"{ID}_pattern@{VERSION}"
clean, num, yesno, enum_of = E.clean, E.num, E.yesno, E.enum_of
# ES v5 4.B accepts the DOE procedure (App. F) or a DOE-approved waiver, and the dataset does not say which: the condition records the
# certification basis, never a specific procedure (Codex r48b P2).
TP = {"test_procedure": "es_certified_doe"}


def _rebind(fn):
    """Same code object as the shared method, this module's parser ids."""
    g = dict(E.__dict__, ADAPTER=ADAPTER, PATTERN_EXTRACTOR=PATTERN_EXTRACTOR)
    return types.FunctionType(fn.__code__, g, fn.__name__, fn.__defaults__, fn.__closure__)


def product_class(s):
    """'8a. Without reverse cycle, ...' -> 'class_8a' (None when the label has no leading class id: unknown, never guessed)."""
    m = re.match(r"\s*(\d{1,2}[ab]?)\s*\.", str(s or ""), re.I)
    return f"class_{m.group(1).lower()}" if m else None


def casement(s):
    t = clean(s).lower()
    if not t:
        return None
    return {"none": "none", "casement only": "casement_only", "casement-only": "casement_only", "casement-slider": "casement_slider",
            "casement slider": "casement_slider"}.get(t, "other")


PROTO = {"wi-fi": "wifi", "wifi": "wifi", "bluetooth": "bluetooth", "zigbee": "zigbee"}


def protocols(s):
    parts = [clean(x).lower() for x in re.split(r"[,;]", str(s or "")) if clean(x)]
    return tuple(sorted({PROTO.get(p, "other") for p in parts})) if parts else None


TYPE = {"window": "window", "through the wall": "through_wall", "through-the-wall": "through_wall"}
MOUNT = {"does not straddle window or windowsill": "no_straddle", "straddles window": "straddles_window", "straddles windowsill": "straddles_windowsill"}

FIELDS = [
    ("type", "config.es_type", None, enum_of(TYPE), None),
    ("product_class", "config.product_class", None, product_class, None),
    ("installation_mounting_type", "config.mounting", None, enum_of(MOUNT), None),
    ("support_bracket", "config.support_bracket", None, yesno, None),
    ("heating_mode", "config.reverse_cycle", None, yesno, None),
    ("casement_window", "config.casement", None, casement, None),
    ("variable_speed_compressor", "config.inverter", None, yesno, None),
    ("cooling_capacity_btu_hour", "capacity.cooling_btu_h", "Btu/h", num, TP),
    ("combined_energy_efficiency_ratio_ceer", "energy.ceer", "Btu/Wh", num, TP),
    ("annual_energy_use_kwh_yr", "energy.annual_kwh", "kWh/yr", num, TP),
    ("percent_less_energy_use_than_us_federal_standard", "energy.pct_better_than_federal", "%", num, TP),
    ("voltage_volts", "elec.voltage", "V", num, None),
    ("height_inches", "dims.height_in", "in", num, None),
    ("width_inches", "dims.width_in", "in", num, None),
    ("depth_inches", "dims.depth_in", "in", num, None),
    ("weight_lbs", "dims.weight_lb", "lb", num, None),
    ("refrigerant_type", "refrigerant.type", None, E.refrigerant_type, None),
    ("refrigerant_with_gwp", "refrigerant.gwp", None, E.refrigerant_gwp, None),
    ("connected_capable", "conn.connected", None, yesno, None),
    ("connects_using", "conn.protocols", None, protocols, None),
    ("meets_most_efficient_criteria", "cert.es_most_efficient", None, yesno, None),
]
# Pattern transfer list: energy-defining / type keys only. Dimensions, weight, voltage, connectivity never transfer from a pattern.
PATTERN_KEYS = ("cert.energy_star", "cert.es_most_efficient", "cert.es_date", "gen.is_pattern", "config.es_type", "config.product_class", "config.reverse_cycle",
                "capacity.cooling_btu_h", "energy.ceer", "energy.annual_kwh", "energy.pct_better_than_federal", "refrigerant.type")


class EnergyStarRoomAC(E._EnergyStarAppliance):
    id, version = ID, VERSION
    snapshot_formats = [f"{ID}@*"]
    source_id, categories = "energystar-room-ac", {"room-ac"}
    dataset, label, date_field = "5xn2-dv4h", "ENERGY STAR Certified Room Air Conditioners", "date_certified"
    fields, pattern_keys = FIELDS, PATTERN_KEYS
    discover = _rebind(E._EnergyStarAppliance.discover)
    fetch = _rebind(E._EnergyStarAppliance.fetch)
    parse_rows = _rebind(E._EnergyStarAppliance.parse_rows)


CLASSES = {"room-ac": EnergyStarRoomAC}

if __name__ == "__main__":
    _run.main(EnergyStarRoomAC())      # argparse: -h/--help prints usage, unknown arguments exit 2
