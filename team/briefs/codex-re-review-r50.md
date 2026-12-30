Review ~/projects/specsheet (read-only) the fix commit HEAD (`git show HEAD`) for your earlier r50 findings
(reviews/2026-12-30-codex-review-r50.md): P2 stale/emptied claim sidecar passing the per-file hash; P3 report wording.
The fix publishes manifest.json release.claims_sha256 = digest of the whole sidecar (scripts/detail_codec.py claims_digest), written by the
same publish run (scripts/v1_publish.py), and scripts/build_r2.py verified_claims() refuses a mismatching sidecar; a manifest without the
digest makes detail/2 files fail closed. Check the fix closes both reproduced cases, digest determinism (key order, compact dump), no new
leak of claim ids into docs/, and nothing else broke. Output: findings P1/P2/P3 with file:line, scenario, fix. If none at P1/P2, say so.
