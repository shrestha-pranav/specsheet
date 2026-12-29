# dehumidifiers identity (r48e). Rules: research/room-ac/identity.md + research/water-heaters/identity.md.
- Key: (canonical brand, normalised model string) via importer 'model'. ES brand_name is the filing brand, kept as filed except casing / suffix
  aliases in category.yaml brand_aliases (GE Appliances / GE, Carrier Corporation, Dreo Home). KNKA PRO, Honeywell Home stay separate.
- Multi-brand strings ('A; B; C', 'A, B, C', 'A or B', any casing): the FIRST listed brand is the entity brand, so re-filings of one list with other
  separators or casing fold together. Each other listed brand gets a searchable '<brand> <model>' alias; it is never a second entity and never a merge
  key. A later single-brand filing by a secondary brand (e.g. a KESNOS-only row) stays its own entity, as filed. OPEN: owner / coordinator may prefer a
  composite brand or one entity per brand.
- Same model string under different brands (private label) = different entities.
- ES pattern rows (`*` letter, `#` digit, e.g. `ADSE50W**#`, `HCWHD#-080`) -> x_energystar_model_pattern: never merges with a concrete model, never
  expanded (strict_letter).
- additional_model_information = family members / retail numbers: model_variant aliases, never keys.
- UPCs: only cell values with a valid GS1 check digit are used (gtin on a concrete row, covered_upc on a pattern row); invalid ones stay in the raw page.
  A row naming several models attributes no UPC. Never fabricated or padded to fit.
- Pints/day: Appendix X1 only, test_procedure doe_appendix_x1_2019. Never merged with pre-2019 pint figures from retailers or makers.
- Model cells with no usable model number (no digit or under 3 characters) are rejected, not guessed.
- Re-filings: latest date wins for the date; a disagreeing field is unknown, never picked. Canada-only rows dropped. Absent from ES = unknown.
- Not mapped (raw only): alternate_configuration_type (blank on every row), connected_features.
