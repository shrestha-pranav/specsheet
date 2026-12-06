#!/usr/bin/env python3
"""ENERGY STAR Certified Computers adapter v1 (A2-escomp r19), category laptops. Built ON crawler/adapters/energystar_appliances.py.

Source   : data.energystar.gov Socrata dataset rxdj-2c88 "ENERGY STAR Certified Computers V9.0" (U.S. EPA open data, public domain; the
           data.energystar.gov policy entry is unchanged: free/paid/licence_grant true; robots.txt allows /resource/ with Crawl-delay 1, obeyed
           by crawl.Net, own UA, DELAY 1.5 s). One paged SoQL walk (1,000 rows per page, ~2 pages), raw pages stored.
Verified field list (2026-12-05, /api/views/rxdj-2c88.json, 1,849 rows, 62 columns). THERE IS NO GPU-TYPE COLUMN. The dataset carries
           discrete_graphics_frame_buffer_{bandwidth_gb_s,data_width_bits}, capable_of_switchable_graphics, mux_device; CPU / memory / display /
           battery columns describe the single TESTED configuration of a family, not every orderable configuration.
Reuse    : discover (paged SoQL), fetch (no network) and the parse_rows rule set are the energystar_appliances@1 code, rebound to this module's
           parser ids (same code object, ADAPTER / PATTERN_EXTRACTOR replaced; see energystar_siblings.py). A1 r11 pattern-row rule applies:
           a model_number with '*' or '#' is its OWN entity (x_energystar_model_pattern, gen.is_pattern) and may assert ONLY the energy facts
           (PATTERN_KEYS); it is never merged with or expanded into a concrete model.
Scope    : notebook-class rows only (TYPES); desktops / tablets / thin clients / workstations are another category and are not emitted.
           US-market rows only (markets contains "United States"). Re-filings of one model string that disagree on a field leave it unknown.
Identity : model_number is the maker's CERTIFIED model string, not an orderable SKU: ASUS platform code (FA607NUQ), Dell regulatory model
           (P212G) or a platform code (D14260), Lenovo machine type (83TA) or family name, Apple A-number, HP series (14-mh). Exact
           normalised match with a maker model unifies; nothing else does.
Claims   : gpu.type / gpu.mux (model-level), the energy facts (TEC, ETEC max, idle / sleep / off watts), cert.energy_star, cert.es_date.
           gpu.type is POSITIVE evidence only: "discrete" when a frame-buffer bandwidth / width > 0, switchable graphics = Yes or a MUX is
           present; "integrated" only when the frame-buffer width is reported as 0 and none of those is present; otherwise unknown (the
           columns are under-reported: 'No data' is not 'integrated'). CPU, memory, display size, battery, PSU rating, NPU, touch of the
           tested configuration stay raw in fingerprints.unmapped (a family has many configurations).
Usage    : python3 -I crawler/adapters/energystar_computers.py discover|fetch|parse|run
"""
import re, sys, types
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import energystar_appliances as E
import _run

ID, VERSION = "energystar_computers", 1
ADAPTER = f"{ID}@{VERSION}"
PATTERN_EXTRACTOR = f"{ID}_pattern@{VERSION}"
clean, num, yesno = E.clean, E.num, E.yesno

TYPES = {"notebook", "two-in-one notebook", "ruggedized notebook", "mobile workstation"}
TP = {"test_method": "energy_star_computers_v9"}


def _rebind(fn):
    g = dict(E.__dict__, ADAPTER=ADAPTER, PATTERN_EXTRACTOR=PATTERN_EXTRACTOR)
    return types.FunctionType(fn.__code__, g, fn.__name__, fn.__defaults__, fn.__closure__)


def gpu_type(row):
    """Positive-evidence rule (module docstring). row = one certification row."""
    def pos(c):
        v = num(row.get(c))
        return v is not None and v > 0
    discrete = pos("discrete_graphics_frame_buffer_bandwidth_gb_s") or pos("discrete_graphics_frame_buffer_data_width_bits") \
        or yesno(row.get("capable_of_switchable_graphics")) is True or yesno(row.get("mux_device")) is True
    if discrete:
        return "discrete"
    if num(row.get("discrete_graphics_frame_buffer_data_width_bits")) == 0 and yesno(row.get("capable_of_switchable_graphics")) is not True:
        return "integrated"
    return None


# (column, key, unit, conv, conditions). gpu.type is derived from several columns: handled in parse_rows below (not a single-column field).
FIELDS = [
    ("mux_device", "gpu.mux", None, yesno, None),
    ("tec_of_model_kwh", "energy.tec_kwh", "kWh/yr", num, TP),
    ("maximum_tec_requirements_etec_max_kwh", "energy.etec_max_kwh", "kWh/yr", num, TP),
    ("short_idle_watts", "pwr.idle_short_w", "W", num, TP),
    ("long_idle_watts", "pwr.idle_long_w", "W", num, TP),
    ("sleep_mode_watts", "pwr.sleep_w", "W", num, TP),
    ("off_mode_watts", "pwr.off_w", "W", num, TP),
]
# A1 transfer rule for pattern rows: energy-defining facts only (never gpu.*, which is a property of the tested configuration).
PATTERN_KEYS = ("cert.energy_star", "cert.es_date", "energy.tec_kwh", "energy.etec_max_kwh", "pwr.idle_short_w", "pwr.idle_long_w",
                "pwr.sleep_w", "pwr.off_w", "gen.is_pattern")
UNMAPPED = ("type", "processor_brand", "processor_name", "physical_cpu_cores_count", "cpu_base_clock_speed_ghz", "cpu_maximum_clock_speed_ghz",
            "system_memory_ram_gb", "installed_npu", "storage_technology", "number_of_installed_storage_drives",
            "integrated_display_diagonal_screen_size_in", "integrated_display_resolution_megapixels", "touch_screen",
            "total_battery_capacity_watt_hours", "external_power_supply_rated_power_w", "operating_system_name",
            "discrete_graphics_frame_buffer_bandwidth_gb_s", "discrete_graphics_frame_buffer_data_width_bits",
            "capable_of_switchable_graphics", "product_marketed_as_a_workstation", "markets")


class EnergyStarComputers(E._EnergyStarAppliance):
    id, version = ID, VERSION
    snapshot_formats = [f"{ID}@*"]
    source_id, categories = "energystar-computers", {"laptops"}
    dataset, label, date_field = "rxdj-2c88", "ENERGY STAR Certified Computers", "date_certified"
    fields, pattern_keys = FIELDS, PATTERN_KEYS
    discover = _rebind(E._EnergyStarAppliance.discover)
    fetch = _rebind(E._EnergyStarAppliance.fetch)
    _base_parse_rows = _rebind(E._EnergyStarAppliance.parse_rows)

    def parse_rows(self, snap, h, rows):
        keep = [r for r in rows if clean(r.get("type")).lower() in TYPES]
        pr = E.ParseResult()
        if not keep:
            pr.absences.append({"key": "*", "reason": "row types belong to another category (desktop / tablet / thin client / workstation)", "source": "s1"})
            pr.fingerprints = {"model": h["model"], "rows": len(rows), "dropped_other_category": len(rows)}
            return pr
        pr = self._base_parse_rows(snap, h, keep)
        if not pr.claims:
            return pr
        us = [r for r in keep if "united states" in (r.get("markets") or "").lower()]
        pattern, obs = bool(h.get("pattern")), snap.fetched_at
        r0 = max(us, key=lambda r: (r.get(self.date_field) or "", r["pd_id"]))
        loc = next(c["locator"] for c in pr.claims)
        if not pattern:
            nn = {gpu_type(r) for r in us} - {None}       # a silent re-filing does not contradict a positive one; two different values do
            raw = "; ".join(f"{c}={clean(r0.get(c))}" for c in ("discrete_graphics_frame_buffer_bandwidth_gb_s", "discrete_graphics_frame_buffer_data_width_bits",
                                                              "capable_of_switchable_graphics", "mux_device") if clean(r0.get(c)))
            if nn:
                v = nn.pop() if len(nn) == 1 else None
                pr.claims.append(E.claim(h["model"], "gpu.type", v, None, raw, "s1", ADAPTER, E.STAGE, obs, dict(loc), raw,
                                         status="known" if v else "unknown"))
        pr.fingerprints.setdefault("unmapped", {}).update({k: r0[k] for k in UNMAPPED if r0.get(k) not in (None, "")})
        pr.fingerprints["note"] = "ES CPU / memory / display / battery columns describe the tested configuration of a family; not mapped"
        if pattern:
            pr.fingerprints["non_transfer_keys"] = sorted({c["key"] for c in pr.claims} - set(self.pattern_keys))
        return pr


if __name__ == "__main__":
    _run.main(EnergyStarComputers())
