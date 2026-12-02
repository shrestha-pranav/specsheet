# Brief coord-2026-12-01-collect — shared rules for lanes A2-pwr, A2-dev, A2-home2 (and A2-baseus)

OWNER 2026-12-01: "Specs should be public data" — collect makers previously skipped only because of their
terms. source-policy 2026-12-01.2 flipped those hosts to crawl agent (changelog line lists all). Do NOT re-litigate terms.

MUST: team/briefs/common.md rules; honest crawler UA through crawl.Net; robots.txt RFC 9309 + Crawl-delay
on every hop (crawler/robots.py) — a robots Disallow or a 403/challenge = stop for that host, no workaround,
no alternate fetchers/proxies. Facts + source link only. Still human_only (never fetch): www.viewsonic.com,
www.bissell.com, www.winixamerica.com, www.ledvance.com, and all evidence-blocked hosts.

Many hosts already have adapters that were frozen at the flip (crawler/adapters/*, registry.py): first re-run /
re-verify those (fresh fetch, identity-checked), then build adapters for makers never built. Stored values from
before the flip stay; refresh them. New claim policies = PENDING (coordinator approves at release).

Shared-tree etiquette (4 lanes run at once): edit only your hosts' entries in data/source-policy.yaml,
data/decisions/policies.yaml, registry.py; do NOT touch scripts/presets.py, docs/app.js (A2-hue r13 partial);
strict import + build + scripts/run-tests.sh ONLY under the lock: `flock -w 3600 /tmp/specsheet-release.lock <cmd>`.
Do NOT release, commit, or push.

Report (short, <= 60 lines) to team/reports/2026-12-01-<lane>.md: records + key fill per category before/after,
pending policy ids, hosts that refused (robots/403) with the exact line, rulings needed. Final message to the
coordinator: 10 lines max, pointing at the report.
