# Power banks: identity rules (A1+A2, 2026-11-23)

Levels follow spec-profile.yaml: family > model > configuration (colour SKU) > package (bundle/GTIN). Adapters emit observations; the importer
('model' importer: one page = one model, mfr_model key, colour SKUs and GTINs as aliases) decides entities.

## Model number per brand (what is printed next to the rated energy on the label)
| brand | source | model (`mfr_model`) | colour/edition SKU (alias, `mfr_sku`) | aliases |
|---|---|---|---|---|
| Anker | anker-us-powerbanks | 5-char model shared by the page's non-bundle variant SKUs: A1695 (A1695H11 black, A1695H41 silver) | variant SKU A1695H11 | title "Anker Laptop Power Bank (25K, 165W ...)", marketing numbers (525/737) |
| Belkin | belkin-us-powerbanks | first 3 letters + 3 digits of the variant SKU = JSON-LD productGroupID minus `P-`: BPB012 | BPB012btBK, BPB012btWH, BPD010bkBK-MV | title "BoostCharge Power Bank 20K" |
| INIU | iniu-us-powerbanks | 'Product Model' in Tech Specs: P63-E1, P50-E1, B41 (fallback: model token in the handle) | Shopify variant SKU | title |
| CUKTECH | cuktech-us-powerbanks | 'Model:' in SPEC: PB200N, P23, PB100P | - | "CUKTECH 15 Power Bank" (number = line, not model) |
| UGREEN | ugreen-us-powerbanks | 'SKU' in Specs = UGREEN's 5-digit item number (25188, 90597A) | Shopify variant SKU (colour) | title; label model (PB205-style) is not on the store |
| EcoFlow | ecoflow-us-powerbanks | no model printed: the stem shared by the page's EF- variant SKUs, colour + region suffix stripped: EF-RAPID25K140W (EF-RAPID25K140W-S-US/-G-US/-B-US); >1 stem = absence | variant SKU | title "EcoFlow RAPID Power Bank (25,000mAh, 170W)" |
| SHARGE | sharge-us-powerbanks | 'Product Model' row: P3, E3, X3, M8 ('M6/M7', 'P7 / P7U' = two models -> not minted; 5K/10K pages not minted) | variant SKU YDD-SG-SX3-HEI | title |
| KUXIU | kuxiu-us-powerbanks | 'Model' row: S4, B08, K1 Ultra (colour pages print the same model -> one entity, two refs; 'K1 ; K1 Pro' page not minted) | variant SKU S4-10000mAh-Black | title |
| mophie | mophie-us-powerbanks | no model printed: the page's single 9-digit part number (JSON-LD sku 401109564); licensed/limited skins not discovered | - | title "Powerstation Pro 20K Fabric Power Bank" |
| Baseus | baseus-us-powerbanks | the model in the title (two letters + two digits: FC41, AM71, AR11, GP12, CR11; one distinct token). A token shared by several PRODUCTS (pages with no common variant SKU) = `<TOKEN>-<capacity mAh>` (FC41-25000), else `<TOKEN>-<W>W` (CR11-100W); an inseparable token (AM31, AM41) mints nothing. No title model (Adaman, Qpow2, Blade...): the part-number stem when the variant SKUs differ only in the colour code (P10063801323-00 / P10063801733-00 -> P10063801; PPCX0102) or the single SKU; mixed stems mint nothing. Colour/edition pages that share a SKU are one model | variant SKUs (E0028H03, PPAD050101) | title |

## Rules
1. **Colour = same model.** Every colour/edition SKU of one model number is an alias (configuration level) of that model, never its own model.
   Anker 'Black Myth Wukong edition' (A110G) has its own model number and stays a separate model (store says so; electrical specs are A110B's,
   but equality is not asserted without evidence).
2. **A different capacity or wattage is a different model even with a near-identical name** (Anker 10K 30W A1688 vs 10K 45W A1638; INIU P50 vs P50-E1).
   INIU suffixes (-E1/-E2/-P1) are regional/generation model numbers printed on the page: kept as distinct models, no merge.
3. **Bundles are never models.** Anker variants whose SKU starts BUNDLE-/COMBO-, `bundle-`/`combo-`/`-2-pack` handles, '(Bundle)' and '+' titles
   (UGREEN, INIU) are dropped at discovery or parse; a page whose non-bundle variants carry two model numbers is an absence.
4. **Belkin BBA0xx vs BPB0xx on one slug** (power-bank-10k-with-integrated-cable-and-display/BBA007 and BPB029): two printed model numbers,
   two models. They may be the same hardware for different channels; that is a `possible_match` for review, not a merge.
5. **Page vs label disagreements are review items, not merges (review 3).** `shopify_powerbanks.identity_check` compares the printed model with the
   handle token (INIU `iniu-p41-e1-...` prints 'P41'), the variant SKU model tokens (INIU P41 page: D01-P41-E2-*; qi2 page P73-E1 vs D01-P76-P1;
   palm-size page P61L-P1 vs D01-PPT01), '+' bundle SKUs (UGREEN 35524+70427P) and edition suffixes (UGREEN 75982SR -> 75982). A conflicted page
   is quarantined (not attached, nothing minted) when another page already owns the model, else kept with its existing id; both cases are rows in
   identity_conflicts. So the P41-E1 page no longer feeds iniu-p41 and the Honkai Star Rail editions no longer merge into 75982/75701. INIU SKUs that
   name another model (P55L-E2 SKUs on the P55-E2 page) are dropped as aliases; UGREEN colour item numbers stay typed aliases.
6. Retail listings (Amazon titles, '26800mAh 4-Port') are aliases only. CPSC recall model strings (when added) are alias evidence keyed to the
   printed model; a recall naming 'A1263' attaches to Anker A1263 only by exact match.
7. Market: all five sources are US storefronts printing global model numbers; `identity_scope.cross_market_brands: "*"` (category.yaml).
