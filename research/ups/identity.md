# UPS identity (r52). Rules: research/dehumidifiers/identity.md.
- Key: (canonical brand, normalised model string) via importer 'model'. Spelling variants only are folded (APC by Schneider Electric -> apc,
  Tripp Lite / EATON TRIPP LITE SERIES -> tripplite, Eaton Brand UPS -> eaton). APC vs Schneider Electric and Vertiv vs Liebert stay as filed.
- Multi-brand strings: r48e first-listed rule, the rest are aliases; 'X Co., Ltd.' is one brand. OEM rebrands (amazonbasics, W BOX,
  UltraTech filed by another maker) stay their own brands.
- Model cells: ',' lists name each model; a model named only in such a list has every rating and measured number unknown.
  A trailing input-voltage note '(110-120V)' is not part of the model. Cells with no digit, or longer than 60 characters (Vertiv
  '53[S|P]...' bracket strings), are rejected, not guessed.
- Patterns: '*', '#', '[a|b]', '/', '(c1)'-style placeholders, a trailing 'xxx' or 'Series', in either letter case ('XX' alone is not one). Keyed x_energystar_model_pattern, never merged with or
  expanded into a SKU. No strict_letter: the metadata wording is contradictory and filings use their own notation.
- Modular UPS: the source rates the smallest tested build only, so rating, efficiency, idle power and runtime are withheld.
- additional_model_information: space-free model-like parts become model_variant aliases, never keys; no numbers move through them.
- UPCs: valid GS1 check digit only; sibling SKUs often share one UPC (gtin conflict review, never a merge).
