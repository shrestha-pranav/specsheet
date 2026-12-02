# Robot vacuums: merchants & non-manufacturer sources (A2, 2026-11-23)

Retailers are identifier bridges (UPC/ASIN <-> model) and never spec sources here (team rule: retail titles are aliases only). Nothing below was crawled.

| source | status | use | notes |
|---|---|---|---|
| Maker US stores (dreametech.com, us.roborock.com) | **adapter** | specs + SKUs | Shopify; products.json + product page; robots allow; terms re-read r11: no automated-access clause; 1 req/s |
| irobot.com, us.mova.tech (r2) | **adapter** | specs + SKUs/UPC (iRobot: model codes) | SFCC grid + Product-Variation JSON / Shopify + compare-page inputs; terms re-read r11: no automated-access clause |
| www.ecovacs.com, us.narwal.com | crawl agent (owner flip 2026-12-01.2) | ADAPTER (ecovacs-us-robovac 48 models, narwal-us-robovac 8) | re-run 2026-12-01 (fresh fetch of every ref, robots + terms unchanged). Narwal robots.txt names ClaudeBot / Claude-SearchBot / Claude-User with `Allow: /`. Ecovacs discover crashes (IndexError) on a model group whose items carry no alias; fixed locally for the run but the fix changes the audited parser fingerprint, so it was reverted until the claim policy is re-issued. |
| us.switch-bot.com | crawl agent (2026-12-01.2) | ADAPTER (switchbot-us-robovac, 6 robots, 3 with a Specs table) | PageFly `<th class=A#>/<th class=B#>` Specs table on S20, K11+, K20+ Pro; S10, K10+ Pro Combo, K11+ Pro print none (marketing prose only). |
| us.eufy.com | crawl agent, no spec data | not built | robots `Disallow: /*.json` (products.json refused); product pages carry no server-rendered spec table (specs sit in JS), prose only. |
| www.lefant.com, www.yeedi.com | crawl agent, no spec data | not built | Shopify catalogues (10 / 5 robots) answer in EUR, bodies are marketing prose, no labelled spec rows in the HTML. |
| www.proscenic.com | crawl agent | not built | 'Specs' tab is a comparison table (labels only in the server HTML, values client-rendered); prices in EUR, i.e. the non-US storefront. |
| www.wyze.com, www.tapo.com | crawl agent | not built (robot vacuums) | Wyze Robot Vacuum (1 model, /products/wyze-robot-vacuum) has a 'Tech specs' h3/ul block with free-text cells ('Vacuum size (length*depth*height): 13.8in * 13.8in * 3.7in ...'); a candidate for a later round. tapo.com is client-rendered (no products.json, no static spec rows found). |
| bissell.com | **human_only (r11)** | - | robots.txt 'User-agent: ClaudeBot Disallow: /' |
| sharkclean.com | **blocked** | - | robots.txt itself 403 (WAF) to the honest UA; stopped |
| Amazon | not a source | ASIN alias | retail listings; no product-page scraping; Bright Data not used |
| Best Buy | not probed | UPC/SKU bridge | Products API terms cap caching at 72 h (ARCHITECTURE 0.7); needs a key |
| Home Depot / Target / Walmart | not probed | retailer-exclusive SKUs | robot SKUs with retailer suffixes (Shark RV2620WD vs RV2620WA) would bridge via UPC |
| RTINGS, Vacuum Wars | not probed | measured suction/noise (claim kind measured) | the independent basis; licence/terms unknown |
| CSA Matter DCL | **adapter** (csa_dcl_robovac) | certified smart.matter | public REST ledger; exact-name match to US-store models only |
| FCC (fccid.io) | not used | fcc_id alias, label model code | fcc.gov 403, fcc.report Cloudflare (routers round) |

Retailer-exclusive suffixes: Shark and iRobot sell retailer-specific model codes (one robot, different box/accessories). When a retailer source is
added, those codes are configuration-level `mfr_sku` aliases with `parent` = the model, not new models, unless the hardware differs (dock type).
