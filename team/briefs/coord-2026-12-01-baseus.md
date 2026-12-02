# Brief coord-2026-12-01-baseus — lane A2-baseus
Shared rules also: team/briefs/coord-2026-12-01-collect.md (report format, lock, etiquette).

OWNER instruction 2026-12-01: "Collect baseus anyway. Specs should be public data."
source-policy 2026-12-01.1 flips www.baseus.com crawl human_only -> agent (owner override of the ToS
automated-collection clause). Conditions (MUST): honest crawler UA via the normal crawl.Net path,
robots.txt RFC 9309 + Crawl-delay on every hop (crawler/robots.py), DELAY >= 1 s, no alternate fetchers /
proxies, spec facts + source link only (no image or marketing copy republished).

Goal: publish Baseus chargers + power banks (and refresh power strips if cheap) with real spec facts.

Known (research/chargers/manufacturers.yaml, crawler/adapters/shopify_powerbanks2.py docstring):
- Shopify store; products.json 200 (32 charger pages, 58 power-bank pages probed 2026-11-23,
  raw/baseus-us-powerbanks has discovery + 58 blobs).
- Electrical specs are IMAGES; body_html 'Specs' block is an Amazon-attribute template ('Voltage: volts') -> ignore.
- Newer lines print only a colour SKU (E0028H03); the model (FC41, AM71, AR11, GaN5 Pro ...) is in the title.
- Precedent for image specs: crawler/specimages.py + claim/spec-image-power-pdo@3 (OCR of spec images). Reuse
  it; tesseract is installed. OCR values need the same guards as that policy (exact model on the image or
  page-bound image, unresolved on any ambiguity, unknown never means no).
- Identity: write the title-model rule into research/chargers/identity.md (+ power-banks); colour SKUs are
  aliases (scripts/identity.py already treats baseus separators as cosmetic). Multi-model / capacity-selector
  pages = absences. Respect existing v0 retired Baseus ids (redirects) — no resurrection without a fresh
  identity-checked 200.
- tests/fixtures/match_titles.jsonl line 40 expects "Baseus GaN5 Pro 65W 3-Port Charger" -> null
  ("Baseus not built"): update when the model lands.

Rules: team/briefs/common.md. New claim policies go in as PENDING (coordinator approves at release under
the delegated tally). Do NOT touch scripts/presets.py or docs/app.js (A2-hue r13 up_to fix is partial there).
Do NOT release. Run strict import + build + scripts/run-tests.sh under the release lock
(/tmp/specsheet-release.lock). Report to team/reports/2026-12-01-A2-baseus.md: records per category,
fill per key (esp. pd.pps, out.max_single_port_w), pending policy ids, rulings needed, fetch count.
