# Printer identity (r53). Rules: research/ups/identity.md.
- Key: (canonical brand, normalised model string) via importer 'model'. HP Inc. -> hp, CUSTOM S.P.A. -> custom. Lanier / Savin / Ricoh,
  Oce / Canon stay as filed.
- Multi-brand strings: r48e first-listed rule, the rest are aliases.
- model_number is what the maker certified, often the order SKU (HP J7Z99A, Epson C11CK65205, Canon K10633). The retail name in model_name
  (when it has a digit) is an alias, never a key. No SKU <-> retail name join beyond one filing.
- Model cells: ',' / ';' lists name each model; a model named only in such a list has speed, TEC, sleep, off and delay unknown. Cells
  with no digit, longer than 60 characters (press + print-server descriptions) or with a lost character (U+FFFD) are rejected.
- Patterns: '*' (letter), '#' (digit), a filing's '(#=...)' / '(X = A-Z)' note (dropped with the interface list after it), '/', trailing
  'xxx' / '-XX', '(c1)'-style placeholders, 'Series'. Keyed x_energystar_model_pattern, never merged with or expanded into a SKU. Rows that
  differ only in the dropped interface list share one pattern; where they disagree the value is unknown.
- additional_model_information: space-free model-like parts become model_variant aliases, never keys; no numbers move through them.
- UPCs: 11-digit cells get their stripped leading zero back; valid GS1 check digit only; codes ending '000000' (spreadsheet truncation)
  dropped; shared UPCs are gtin conflict review, never a merge.
- Scope: scanners and mailing machines are dropped (another category).
