#!/usr/bin/env python3
"""ENERGY STAR water heaters adapter (r46b pilot), built ON crawler/adapters/energystar_appliances.py like energystar_siblings.py.

  energystar-water-heaters  pbpq-swnu  ENERGY STAR Certified Water Heaters -> category water-heaters (DOE 10 CFR 430 Subpart B App. E, UEF)

Own module for the same reason as energystar_siblings: the approved refrigerator / dishwasher / sibling policies pin the energystar_appliances@1
fingerprint, so that file is imported unchanged and its methods are rebound to this module's parser ids (claims carry energystar_waterheaters@1 /
energystar_waterheaters_pattern@1). Shared rules reused verbatim: paged SoQL discover, no-network fetch, pattern rows are their own entities
(x_energystar_model_pattern; '*' = a letter, '#' = a digit per the dataset metadata), US-market rows only, re-filings that disagree leave a field
unknown, absent from ES = unknown (cert.energy_star only ever true).

Differences from the appliance datasets (verified against the live dataset 2026-12-27, 1,382 rows):
  - model_cells: a model string may contain a parenthesised alternation, 'ACTH-199M-(N,P) 1**' / 'NRCR111DV (GQ-C3260WXQ-FF US)'; the shared splitter
    cuts at ',' and would invent a bogus 'P) 1**' model. Here commas inside parentheses never split (the string stays whole, and is a pattern when it has '*').
  - Gas tankless rows carry PLACEHOLDER storage volume / tank height / tank diameter (0 or 1; 295 of 464 rows, 'Storage Volume is not applicable
    for gas tankless'): blanked before mapping (no claim = unknown), the raw cell is kept in fingerprints.placeholder_blanked.
  - The Btu/hr column is named input_rate_for_gas_thousand_btu_per_hour but holds plain Btu/hr (199000): mapped as Btu/h, never scaled.
  - HPWH 'recovery_efficiency' is a % that exceeds 100 (heat pump COP-like, 350-457); gas rows are real thermal efficiency (<100). Same key, trap noted.
  - A lower compressor cut-off above 100 F (210 / 220 in 26 rows) is not an ambient temperature: quarantined (status unknown, raw kept).
  - Solar rows (Solar with Electric/Gas Backup, 55) carry only SUEF, collector and OG-300 columns: only type / fuel / draw pattern / connected map, no UEF.
Usage    : python3 -I crawler/adapters/energystar_waterheaters.py discover|fetch|parse|run
"""
import re, sys, types
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import energystar_appliances as E
import _run

ID, VERSION = "energystar_waterheaters", 1
ADAPTER = f"{ID}@{VERSION}"
PATTERN_EXTRACTOR = f"{ID}_pattern@{VERSION}"
clean, num, yesno, enum_of = E.clean, E.num, E.yesno, E.enum_of
TP = {"test_procedure": "appendix_e"}


def model_cells(raw):
    """Like E.model_cells but a ',' or ';' inside parentheses does not split: 'ACTH-199M-(N,P) 1**' is one model string."""
    t = clean(raw)
    doc = bool(E.DOC_NOTE.search(t))
    t = E.DOC_NOTE.sub("", t)
    parts, depth, cur = [], 0, ""
    for ch in t:
        depth += (ch == "(") - (ch == ")")
        if ch in ",;" and depth <= 0:
            parts.append(clean(cur)); cur = ""
        else:
            cur += ch
    parts.append(clean(cur))
    return [(m, doc or E.is_pattern(m)) for m in parts if m and re.search(r"\d", m) and len(E.norm(m)) >= 3 and len(m) <= 60]


def _rebind(fn):
    """Same code object as the shared method, this module's parser ids and the parenthesis-aware model_cells."""
    g = dict(E.__dict__, ADAPTER=ADAPTER, PATTERN_EXTRACTOR=PATTERN_EXTRACTOR, model_cells=model_cells)
    return types.FunctionType(fn.__code__, g, fn.__name__, fn.__defaults__, fn.__closure__)


def multi(table):
    """'Power Vent,Power Direct Vent' / 'Natural Gas, Propane' -> sorted tuple of enum ids (order in the cell is not meaningful)."""
    def conv(s):
        parts = [clean(x).lower() for x in str(s or "").split(",") if clean(x)]
        return tuple(sorted({table.get(p, "other") for p in parts})) if parts else None
    return conv


TYPE = {"hybrid/electric heat pump": "heat_pump", "gas tankless": "gas_tankless", "gas storage": "gas_storage",
        "gas-fired storage residential-duty commercial": "gas_storage_rdc", "solar with electric backup": "solar_electric_backup",
        "solar with gas backup": "solar_gas_backup"}
HPWH = {"240 volt integrated hpwh": "integrated_240v", "120 volt integrated hpwh": "integrated_120v", "split system hpwh": "split"}
FUEL = {"natural gas": "natural_gas", "propane": "propane", "electric": "electric"}
VENT = {"power vent": "power_vent", "power direct vent": "power_direct_vent", "direct vent": "direct_vent"}
DRAW = {"very-small-usage": "very_small", "low-usage": "low", "medium-usage": "medium", "high-usage": "high"}
PROTO = {"wi-fi": "wifi", "wifi": "wifi", "bluetooth": "bluetooth", "cta-2045": "cta2045"}


def protocols(s):
    parts = [clean(x).lower() for x in re.split(r"[,;]", str(s or "")) if clean(x)]
    return tuple(sorted({PROTO.get(p, "other") for p in parts})) if parts else None


def cutoff_quarantine(v):
    return "implausible ambient cut-off temperature (> 100 F): not a temperature; quarantined, not converted" if v is not None and v > 100 else None


FIELDS = [
    ("type", "config.es_type", None, enum_of(TYPE), None),
    ("heat_pump_type", "config.hpwh_type", None, enum_of(HPWH), None),
    ("fuel", "config.fuel", None, multi(FUEL), None),
    ("vent_type", "config.vent_type", None, multi(VENT), None),
    ("draw_pattern", "config.draw_pattern", None, enum_of(DRAW), None),
    ("storage_volume_gallons", "capacity.tank_gal", "gal", num, None),
    ("first_hour_rating_gallons", "capacity.first_hour_gal", "gal", num, TP),
    ("maximum_gallons_per_minute", "flow.max_gpm", "gal/min", num, TP),
    ("minimum_gallons_per_minute", "flow.min_gpm", "gal/min", num, TP),
    ("uniform_energy_factor_uef", "energy.uef", None, num, TP),
    ("electric_usage_kwh_yr", "energy.annual_kwh", "kWh/yr", num, TP),
    ("therms_year_for_natural_gas", "energy.annual_therms", "therm/yr", num, TP),
    ("gallons_year_for_propane", "energy.annual_propane_gal", "gal/yr", num, TP),
    ("input_rate_for_gas_thousand_btu_per_hour", "energy.input_btu_h", "Btu/h", num, None),
    ("electric_input_kw", "energy.input_kw", "kW", num, None),
    ("recovery_efficiency", "energy.recovery_eff_pct", "%", num, None),
    ("input_volts_for_hpwh", "elec.voltage", "V", num, None),
    ("max_amps", "elec.max_amps", "A", num, None),
    ("lower_compressor_cut_off_temp_for_hpwh_f", "hpwh.compressor_cutoff_low_f", "F", num, None),
    ("upper_compressor_cut_off_temp_for_hpwh_f", "hpwh.compressor_cutoff_high_f", "F", num, None),
    ("sound_pressure_level", "noise.dba", "dBA", num, None),
    ("water_heater_height_inches", "dims.height_in", "in", num, None),
    ("water_heater_width_inches", "dims.width_in", "in", num, None),
    ("water_heater_depth_inches", "dims.depth_in", "in", num, None),
    ("tank_height_inches", "dims.tank_height_in", "in", num, None),
    ("tank_diameter_inches", "dims.tank_diameter_in", "in", num, None),
    ("refrigerant_type", "refrigerant.type", None, E.refrigerant_type, None),
    ("refrigerant_with_gwp", "refrigerant.gwp", None, E.refrigerant_gwp, None),
    ("connected_capable", "conn.connected", None, yesno, None),
    ("connects_using", "conn.protocols", None, protocols, None),
]
# Pattern transfer list: energy-defining / type keys only. Dimensions, voltage, noise, connectivity, cut-off temperatures never transfer from a pattern.
PATTERN_KEYS = ("cert.energy_star", "cert.es_date", "gen.is_pattern", "config.es_type", "config.hpwh_type", "config.fuel", "config.draw_pattern",
                "capacity.tank_gal", "capacity.first_hour_gal", "flow.max_gpm", "energy.uef", "energy.annual_kwh", "energy.annual_therms",
                "refrigerant.type")
TANKLESS_BLANK = ("storage_volume_gallons", "tank_height_inches", "tank_diameter_inches")
# UEF and annual energy are rated at one draw pattern and never compare across patterns (spec-profile energy.uef): the pattern is carried as a
# measurement condition; a group whose rows disagree on (or omit) the draw pattern leaves these keys unknown (fail closed, Codex r46b P2).
DRAW_KEYS = ("energy.uef", "energy.annual_kwh", "energy.annual_therms", "energy.annual_propane_gal")
DRAW_UNKNOWN = "draw pattern missing or disagreeing across rows: rated value has no comparable basis; quarantined"


class EnergyStarWaterHeaters(E._EnergyStarAppliance):
    id, version = ID, VERSION
    snapshot_formats = [f"{ID}@*"]
    source_id, categories = "energystar-water-heaters", {"water-heaters"}
    dataset, label, date_field = "pbpq-swnu", "ENERGY STAR Certified Water Heaters", "date_certified"
    fields, pattern_keys = FIELDS, PATTERN_KEYS
    quarantine = {"hpwh.compressor_cutoff_low_f": cutoff_quarantine}
    discover = _rebind(E._EnergyStarAppliance.discover)
    fetch = _rebind(E._EnergyStarAppliance.fetch)
    _parse_rows = _rebind(E._EnergyStarAppliance.parse_rows)

    def parse_rows(self, snap, h, rows):
        clean_rows, blanked = [], {}
        for r in rows:
            if clean(r.get("type")).lower() == "gas tankless":
                r = dict(r)
                for col in TANKLESS_BLANK:
                    if num(r.get(col)) in (0.0, 1.0):
                        blanked.setdefault(r["pd_id"], {})[col] = r.pop(col)
            clean_rows.append(r)
        draws = {DRAW.get(clean(r.get("draw_pattern")).lower(), "other") if clean(r.get("draw_pattern")) else None for r in clean_rows
                 if "united states" in (r.get("markets") or "").lower() and clean(r.get("type")).lower() not in self.drop_types}  # same row set as shared parse_rows
        draw = draws.pop() if len(draws) == 1 else None
        if draw in (None, "other"):
            self.quarantine = dict(type(self).quarantine, **{k: (lambda v: DRAW_UNKNOWN) for k in DRAW_KEYS})
        else:
            self.fields = [(c, k, u, f, dict(cond, draw_pattern=draw) if k in DRAW_KEYS else cond) for c, k, u, f, cond in FIELDS]
        try:
            pr = self._parse_rows(snap, h, clean_rows)
        finally:
            self.__dict__.pop("fields", None); self.__dict__.pop("quarantine", None)
        if blanked:
            pr.fingerprints["placeholder_blanked"] = blanked
        return pr


CLASSES = {"water-heaters": EnergyStarWaterHeaters}

if __name__ == "__main__":
    _run.main(EnergyStarWaterHeaters())      # argparse: -h/--help prints usage, unknown arguments exit 2
