# ceiling-fans identity (r51). Rules: research/dehumidifiers/identity.md.
- Key: (canonical brand, normalised model string) via importer 'model'. ES brand_name is kept as filed except casing / suffix aliases in
  category.yaml brand_aliases (WAC Lighting -> wac, 'Mente Carlo' typo -> monte_carlo).
- Multi-brand strings ('Monte Carlo, Visual Comfort & Co'): r48e first-listed rule, the rest are aliases; 'AFX, Inc.' is one brand.
- Model cells: ',' / ';' lists name each model. Cells with no digit or under 3 characters ('DC', 'Lehr II') are rejected, not guessed.
  A model named only in multi-model cells has every measured number unknown.
- Patterns: '*', '#', 'XX', 'YYY', 'ZZZ', '/' alternations, or a '(* = ...)' note (stripped before list expansion). They are keyed
  x_energystar_model_pattern, never merged with or expanded into a SKU. No wildcard alphabet in the metadata, so no strict_letter.
- Light-kit variants: the model string is the identity. Fan-only and with-light-kit filings of one string are one entity: light_kit is
  unresolved and light figures are dropped. Different strings stay different entities (finish / kit codes are never parsed).
- Re-filings: a disagreeing field is unknown. Standard / hugger vs HSSD disagreement drops efficiency. Canada-only rows dropped.
- additional_model_information tokens: model_variant aliases (sibling SKUs, store item numbers), never keys.
- UPCs: valid GS1 check digit only (gtin on a concrete row, covered_upc on a pattern row); a multi-model cell attributes none.
- Generic model_name ('Ceiling Fan') is not an alias.
