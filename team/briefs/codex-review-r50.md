Review ~/projects/specsheet (read-only) commit c66a8e18 (`git show c66a8e18`): r50 claimslim. Static API detail files move to
`detail/2`, which omits top-level `specs[key].claims`; claim ids are kept in local state/detail-claims.json (gitignored) with a
sha256 per trusted static file; scripts/build_r2.py restores them before building the pack/export. Report:
team/reports/2026-12-30-A3-claimslim-r50.md. Files: scripts/detail_codec.py, scripts/v1_publish.py, scripts/build_r2.py,
docs/app.js, scripts/smoke.mjs, schemas/public-detail.schema.json, tests/test_detail_codec.py, tests/test_source_policy.py.
Check: detail/1 still decodes; lossless round trip apart from claims; the pack/export built by build_r2.py is byte-identical to
what it was before (claims restored in the same order/position); stale or missing claims entry fails closed (no silent pack
without claims); the sidecar never lands under docs/ or in the release; release.sh order (publish then build_r2 on the same data
root); any other reader of detail files (docs/app.js, smoke, external importers in the repo) that needs claims; preview vs
trusted files. Output: findings P1/P2/P3 with file:line, scenario, fix. Concise. If none at P1/P2, say so.
