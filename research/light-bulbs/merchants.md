# light-bulbs: sources and dispositions (A2-bulb r12, 2026-11-26). Robots + terms read with the crawler UA through crawl.Net first.
| Source | Disposition | Why |
|---|---|---|
| data.energystar.gov msj5-kqfv Connected Light Bulbs | ADAPTER (energystar-light-bulbs) | EPA public domain; lamps programme sunset, dataset frozen 2025-01-15 (465 rows, all connected; 373 US). No "Certified Light Bulbs" dataset remains in the catalog. |
| cacertappliances.energy.ca.gov (CEC MAEDBS) | crawl agent, NOT fetched | robots 404; energy.ca.gov Conditions of Use: public use with credit, no automated-access clause. Owner paused the first catalogue request; open for next round (export mechanism unverified). |
| regulations.doe.gov (DOE CCMS) | human_only (blocked) | robots 403 (r11). |
| designlights.org (DLC QPL) | human_only | terms bar crawl/scrape/spider of the Data; commercial products anyway. |
| www.philips-hue.com, www.wizconnected.com | ADAPTER (philips-hue-us-bulbs, wiz-us-bulbs; r13) | Signify Terms of Use (Jan 2019): no automated-access clause; robots + terms re-read 2026-11-27 through crawl.Net. /en-us.catalog-sitemap.xml -> 34 Hue + 17 WiZ single-bulb pages. Neither prints full-colour lumens on any US bulb page (2026-11-27). |
| www.assets.signify.com (Signify leaflets / images) | not contacted | new host; leaflets might carry more photometry but robots + terms unread. Candidate for a later round. |
| www.creelighting.com | crawl agent (2026-12-01.2), not built | Next.js site, sitemap only; no server-rendered spec rows found; consumer Cree bulbs are sold by Feit. |
| www.gelighting.com (GE / Cync) | crawl agent (2026-12-01.2), not built | Drupal listing pages (/smart-home/led-bulbs/...) carry no product links in the HTML (JS-rendered finder). cync.com not contacted. |
| www.ledvanceus.com | crawl agent, not built | the home page is an ASP.NET redirect shell to www.ledvance.com, which stays human_only (ClaudeBot Disallow: /): the hop is refused. |
| us.govee.com | ADAPTER (govee-us-bulbs, 11 pages -> 10 models; r14) | `<div id=product_specification>` label/value rows incl. Model H6006. Product sitemaps /sitemap/products/N.xml. products.json is not served. |
| nanoleaf.me | crawl agent, not built | Shopify; 3 bulb pages, each carries several models (Matter Thread / Wi-Fi vs HomeKit) in separate spec blocks with different Avg brightness; no rule yet maps a variant SKU to its block, so no identity is minted. |
| www.feit.com | ADAPTER (feit-us-bulbs, 1733 refs; r14) | Shopify products.json carries the maker's own structured tags (Brightness (Lumens), Energy Used (Wattage), CRI, shape, base, life, CCT). The snapshot is the catalogue record itself: no per-product requests. LIFX (a Feit brand) not contacted. |
| us.sengled.com | blocked by robots | `User-agent: *` Disallow: / (70-byte robots.txt, re-read 2026-12-01). www.sengled.com: evidence-blocked, not contacted. |
| www.wyze.com, www.kasasmart.com | ADAPTER (wyze-us-bulbs 2 Color pages, kasa-us-bulbs 3 of 4 pages; r14) | Wyze 'Tech specs' h3/ul blocks; Kasa .specification-item rows (KL135 page prints none). Wyze ClaudeBot group `Allow: /`. |
| CSA DCL (Matter lighting) | A2-home lane | identity coordination only. |
Retailers (Home Depot, Lowe's, Amazon): not contacted; titles would be aliases only. No Bright Data.
