# room-ac: merchants and blocked sources (US, r48b 2026-12-28). No retailer scraped, no maker crawled, Bright Data not used.
- Retailer data = aliases, prices, availability; never identity. Titles ("8,000 BTU", "12000 BTU window AC") are aliases, never capacity: ES holds the DOE
  rated cooling capacity (Btu/h); a title figure has no stated rating basis (Appendix F incorporates ANSI/ASHRAE 16, so no assumption it differs either way; no conversion).
- Midea: blocks ClaudeBot (37% of ES rows); LG and GE: human_only. Friedrich / TCL / Hisense: listed, not probed.
- Home Depot / Lowe's / Amazon / Walmart / Costco: bot-protected listing pages, not probed.
