# r24 A2-matter (coordinator brief, 2026-12-19 01:45, surplus run5)
Goal: fix dormant Codex r21 P2 in csa-matter-products: sibling suppression reads other snapshots but registry parse cache
keys only on this snapshot + parser fingerprint, so a newly fetched sibling certificate leaves the first page's cached
cert_id/cert_date live. Read: ~/code/claude/logs/specsheet/handoff-matter.md, reviews/2026-12-18-codex-review-r21.md,
crawler/adapters/csa_matter_products.py, crawler/adapters/registry.py (parse cache).
Fix minimal: preferred = include a digest of the sibling snapshot set in the cache key for this source (or bypass the parse
cache for it). Add a test reproducing: page A parsed+cached, sibling B arrives -> A's cert_id/cert_date suppressed.
If csa module fingerprint changes, add claim/smart-home-csa-matter@2 PENDING (retire @1 per precedent); coordinator approves.
No network fetches. Run only matter tests + any registry/cache tests. Do NOT run full import. Do not commit.
HARD STOP 02:40. Report (<=20 lines) team/reports/2026-12-19-A2-matter-r24.md: fix, files, tests, expected data change (should be none now).
