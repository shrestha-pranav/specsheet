#!/usr/bin/env python3
"""ENERGY STAR dehumidifiers adapter (r48e), built ON crawler/adapters/energystar_appliances.py like energystar_roomac.py.

  energystar-dehumidifiers  mgiu-hu4z  ENERGY STAR Certified Dehumidifiers -> category dehumidifiers (DOE Appendix X1 pints/day, IEF L/kWh)

Own module for the same reason as energystar_roomac: the approved policies pin the energystar_appliances@1 fingerprint, so that file is imported unchanged
and its methods are rebound to this module's parser ids (claims carry energystar_dehumidifiers@1 / energystar_dehumidifiers_pattern@1).
Shared rules reused verbatim: paged SoQL discover, no-network fetch, pattern rows are their own entities (x_energystar_model_pattern; '*' = a letter,
'#' = a digit per the dataset metadata), US-market rows only, re-filings that disagree leave a field unknown, absent from ES = unknown
(cert.energy_star only ever true).

Dataset facts (live 2026-12-29, 560 rows: 536 portable, 24 whole-home; 31 Canada-only; columns from /api/views/mgiu-hu4z.json):
  - Capacity is "per Appendix X1" pints/day (DOE 2019+ test). It is stored with test_procedure doe_appendix_x1_2019 and never merged with old-test
    (pre-2019, '70-pint') figures. IEF and annual kWh do not name the procedure in the column metadata: es_certified_doe.
  - brand_name may list several brands ('A; B; C', 'A, B', 'A or B'): the FIRST listed brand is the entity brand, each other one becomes a
    searchable '<brand> <model>' alias (research/dehumidifiers/identity.md).
  - UPC cells: only values with a valid GS1 check digit (8/12/13/14 digits) reach the shared attribution; invalid ones stay in the raw page.
  - Refrigerant spellings HFC-32 / R32 / R-32 / R290/60g / R-454B; the shared regex misses 'HFC-32' and R-454B, so this module has its own.
  - Numeric columns scanned for 0/1 placeholders: none. One capacity (1.91) repeats that row's IEF: below CAPACITY_FLOOR = quarantined (unknown).
  - alternate_configuration_type is blank on every row and connected_features is not mapped (9 rows): both stay in the raw page.
Pattern rows transfer only energy-defining / type keys; case volume, refrigerant charge / GWP, connectivity and UPC never transfer from a pattern.
Usage    : python3 -I crawler/adapters/energystar_dehumidifiers.py discover|fetch|parse|run
"""
import re, sys, types
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import energystar_appliances as E
import _run

ID, VERSION = "energystar_dehumidifiers", 1
ADAPTER = f"{ID}@{VERSION}"
PATTERN_EXTRACTOR = f"{ID}_pattern@{VERSION}"
clean, num, yesno, enum_of = E.clean, E.num, E.yesno, E.enum_of
TP_CAP = {"test_procedure": "doe_appendix_x1_2019"}
TP = {"test_procedure": "es_certified_doe"}
CAPACITY_FLOOR = 5    # pints/day; the smallest plausible filing on 2026-12-29 is 9
BRAND_SPLIT = re.compile(r"[;,]|\s+or\s+", re.I)


def filed_brands(raw):
    """brand_name cell -> the brand names it lists, in filed order."""
    return [p for p in (clean(x) for x in BRAND_SPLIT.split(clean(raw))) if p]


def primary_brand_id(raw):
    parts = filed_brands(raw)
    return E.brand_id(parts[0] if parts else raw)


def _rebind(fn):
    """Same code object as the shared method, this module's parser ids (and first-listed-brand rule)."""
    g = dict(E.__dict__, ADAPTER=ADAPTER, PATTERN_EXTRACTOR=PATTERN_EXTRACTOR, brand_id=primary_brand_id)
    return types.FunctionType(fn.__code__, g, fn.__name__, fn.__defaults__, fn.__closure__)


def valid_gtin(d):
    """GS1 check digit (same rule as scripts/identity.gtin_valid)."""
    if not d.isdigit() or len(d) not in (8, 12, 13, 14):
        return False
    s = sum(int(c) * (3 if i % 2 == 0 else 1) for i, c in enumerate(reversed(d[:-1])))
    return (10 - s % 10) % 10 == int(d[-1])


def valid_upcs(cell):
    return ";".join(u for u in re.split(r"[;,\s]+", str(cell or "")) if valid_gtin(u))


REFRIGERANT = re.compile(r"\b(?:HFC-?|R\s*-?\s*)(32|290|454B|454A|454C|452B|513A|410A|1234yf|600a)\b", re.I)


def refrigerant_type(s):
    found = {m.group(1).lower() for m in REFRIGERANT.finditer(str(s or ""))}
    return ("r" + found.pop()) if len(found) == 1 else None


PROTO = {"wi-fi": "wifi", "wifi": "wifi", "bluetooth": "bluetooth", "zigbee": "zigbee"}


def protocols(s):
    parts = [clean(x).lower() for x in re.split(r"[,;]", str(s or "")) if clean(x)]
    return tuple(sorted({PROTO.get(p, "other") for p in parts})) if parts else None


def capacity_quarantine(v):
    return f"implausible capacity (< {CAPACITY_FLOOR} pints/day) for a certified dehumidifier; quarantined, not corrected" \
        if v is not None and v < CAPACITY_FLOOR else None


TYPE = {"portable dehumidifier": "portable", "whole-home dehumidifier": "whole_home"}

FIELDS = [
    ("dehumidifier_type", "config.es_type", None, enum_of(TYPE), None),
    ("dehumidifier_water_removal_capacity_per_appendix_x1_pints_day", "capacity.pints_per_day", "pint/day", num, TP_CAP),
    ("dehumidifier_efficiency_integrated_energy_factor_l_kwh_", "energy.ief", "L/kWh", num, TP),
    ("annual_energy_consumption_kwh_yr", "energy.annual_kwh", "kWh/yr", num, TP),
    ("whole_home_dehumidifier_case_volume_ft3", "dims.case_volume_ft3", "ft3", num, None),
    ("refrigerant_type", "refrigerant.type", None, refrigerant_type, None),
    ("refrigerant_with_gwp", "refrigerant.gwp", None, E.refrigerant_gwp, None),
    ("refrigerant_charge_oz", "refrigerant.charge_oz", "oz", num, None),
    ("connected_capable", "conn.connected", None, yesno, None),
    ("connects_using", "conn.protocols", None, protocols, None),
    ("meets_most_efficient_criteria", "cert.es_most_efficient", None, yesno, None),
]
# Pattern transfer list: energy-defining / type keys only.
PATTERN_KEYS = ("cert.energy_star", "cert.es_most_efficient", "cert.es_date", "gen.is_pattern", "config.es_type", "capacity.pints_per_day", "energy.ief",
                "energy.annual_kwh", "refrigerant.type")


class EnergyStarDehumidifiers(E._EnergyStarAppliance):
    id, version = ID, VERSION
    snapshot_formats = [f"{ID}@*"]
    source_id, categories = "energystar-dehumidifiers", {"dehumidifiers"}
    dataset, label, date_field = "mgiu-hu4z", "ENERGY STAR Certified Dehumidifiers", "date_certified"
    fields, pattern_keys = FIELDS, PATTERN_KEYS
    quarantine = {"capacity.pints_per_day": capacity_quarantine}
    discover = _rebind(E._EnergyStarAppliance.discover)
    fetch = _rebind(E._EnergyStarAppliance.fetch)
    _shared_parse_rows = _rebind(E._EnergyStarAppliance.parse_rows)

    def parse_rows(self, snap, h, rows):
        pr = self._shared_parse_rows(snap, h, [dict(r, upc=valid_upcs(r.get("upc"))) for r in rows])
        if not pr.claims:
            return pr
        seen = {h["brand"]}
        for r in rows:
            if "united states" not in (r.get("markets") or "").lower():
                continue
            for name in filed_brands(r.get("brand_name")):
                b = E.brand_id(name)
                if b not in seen:
                    seen.add(b)
                    pr.aliases.append({"text": f"{name} {h['model']}", "kind": "certifier_listing", "source": "s1", "observed_at": snap.fetched_at})
        return pr


CLASSES = {"dehumidifiers": EnergyStarDehumidifiers}

if __name__ == "__main__":
    _run.main(EnergyStarDehumidifiers())      # argparse: -h/--help prints usage, unknown arguments exit 2
