# ev-chargers identity (r49). Rules: research/dehumidifiers/identity.md.
- Key: (canonical brand, normalised model string) via importer 'model'. ES brand_name is kept as filed except casing / suffix aliases in
  category.yaml brand_aliases (Blink Network, Lite-On Technology Corp, Enphase Energy, ...).
- Multi-brand strings: the r48e first-listed rule; a legal suffix after a comma ('Blink Network, LLC', 'eTreego Co.,LTD') is not a second brand.
  On 2026-12-30 every comma in brand_name was a suffix or stray punctuation: no real multi-brand row. Odd brand strings ('AA', 'TYPES',
  'EV charging', 'Universal Wall Connector') stay as filed.
- Model cells: ',' / ';' lists, 'BASE (A, B, C)' and space-separated lists of like-prefixed models name each model. '... followed by ...' notes are
  kept whole as a pattern. Cells with no digit or under 3 characters ('SPAN Drive', 'CoRe+ Max', 'UA-US-AC#*-#**') are rejected, not guessed.
- Ratings: a multi-model cell files one amps / kW for the whole list, so a model named only in such cells has both unknown (some lists mix
  ratings; codes are never read as values). A '(x = ...)' wildcard note is documentation: stripped before list expansion, the string stays a pattern.
- ES pattern rows (`*`, `#`) -> x_energystar_model_pattern: never merges with a concrete model, never expanded. The dataset metadata documents no
  wildcard alphabet ('*' is also used for blank or several characters), so no strict_letter and no coverage edge is auto-approved.
- Connector (J1772 / NACS) is not filed: models differing only by connector are separate only if their model numbers differ. Never inferred.
- additional_model_information tokens: model_variant aliases, never keys.
- UPCs: valid GS1 check digit only (gtin on a concrete row, covered_upc on a pattern row); a multi-model cell attributes none.
- Re-filings / shared rows: a disagreeing field is unknown. Canada-only rows dropped. Absent from ES = unknown.
- Not mapped (raw only): allowances, power factors, operation-mode losses, dual-input Level 2 figures, screen area / luminance / ABC, network
  security standards, broadband-for-DR, product_features, date_available_on_market.
