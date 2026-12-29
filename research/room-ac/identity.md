# room-ac identity (r48b). Rules: research/water-heaters/identity.md + freezers/refrigerators identity.
- Key: (canonical brand, normalised model string) via importer 'model'. ES brand_name is the filing brand and is kept as filed except casing / suffix
  aliases in category.yaml brand_aliases (GE Appliances / GE, Noma / Noma iQ, "Perfect aire" casing). Frigidaire Gallery and GE Profile stay
  separate brands, as filed (coordinator, r48c).
  Private labels (Keystone, Seasons, Comfort-Aire ...) are separate brands even when the model strings look like Midea.
- ES pattern rows (model_number with `*` or `#`; 23 of 632 rows, e.g. `PWJV08W**#`, `AWC08F***#`) -> key scheme x_energystar_model_pattern: never merges with a
  concrete mfr_model, never expanded. `*` = one letter, `#` = one digit (dataset metadata 5xn2-dv4h model_number text; strict_letter like freezers).
- additional_model_information = family members / marketing names / retail numbers: model_variant aliases, never keys.
- UPCs (497 rows): a cell may hold several UPCs joined by ';' (e.g. `084691960089;084691964230`): each is a gtin alias on a concrete row, a covered_upc
  lookup alias on a pattern row; a row naming several models attributes no UPC. Never fabricated.
- Re-filings (several pd_id for one string): latest date wins for the date; a disagreeing field is unknown, never picked.
- Canada-only rows (17, all window) dropped; US-only (60) kept. Absent from ES = unknown.
- Brand text can arrive with a broken encoding (`K?hl`, `K?hl+`): kept as filed, folded only by an explicit alias, never guessed.
