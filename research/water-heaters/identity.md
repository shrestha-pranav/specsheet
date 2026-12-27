# water-heaters identity (r46b pilot). Rules: research/water-heaters/spec-profile.yaml identity + freezers/refrigerators identity.md.
- Key: (canonical brand, normalised model string) via importer 'model'. Brand folding is in category.yaml brand_aliases; Rheem / Ruud / Richmond and
  A. O. Smith / State / American are distinct ES brand_name values and are NOT folded into one brand.
- ES pattern rows (model_number with `*`; 595 of 1,382 rows, e.g. `PH76-80****`, `GT15-540-NO 1**`) -> key scheme x_energystar_model_pattern: never merges
  with a concrete mfr_model, never expanded. `*` = one letter, `#` = one digit (strict_letter, scripts/escover_strict.py); see open question in the build report.
- A model cell may contain a parenthesised alternation (`ACTH-199M-(N,P) 1**`, `NRCR111DV (GQ-C3260WXQ-FF US)`, 31 rows): the comma inside parentheses never
  splits the cell (the shared splitter would invent a bogus model). A comma outside parentheses still names several models; no UPC is attributed from such a row.
- UPCs (81 rows): concrete row = gtin alias; pattern row = covered_upc lookup alias only.
- Coverage edge concrete -> pattern (covered_by_certification) only by escover_strict rules; no claim transfers over the edge except the pattern_keys list.
- Re-filings (several pd_id for one string): latest date wins for the date; any disagreeing field is unresolved (unknown), never picked.
- Gas tankless rows carry placeholder tank fields (0 or 1): blanked, never a claim. See adapter docstring.
