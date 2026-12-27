# Common context (all agents read this)
Project: ~/projects/specsheet (README.md = idea; ARCHITECTURE.md section 0 = accepted design decisions;
team/ROLES.md = team rules, follow them). Existing pilot: GaN chargers (data/gan-chargers, crawler/crawl.py
manufacturer-first crawler with Shopify/sitemap discovery, raw/ local store, gitignored).
Pilot categories this round: laptops, power strips (US market: US model numbers, NEMA plugs, UL ratings).
Identity: manufacturer SKU / model number / machine-type-model; retail listing titles are aliases only.

Provisional spec-profile format (A3 will formalize; stay compatible):
```yaml
category: laptops            # slug
version: 0.1
identity:
  levels: [family, model, configuration, package]   # adapt per category, explain
  primary_key: "what uniquely names a buyable configuration, per brand"
  per_brand: {lenovo: "MTM e.g. 83DK0002US", ...}
groups: [{id: cpu, label: Processor}]
specs:
  - key: cpu.model            # dotted, stable, lowercase
    label: Processor
    group: cpu
    type: number|bool|enum|text|range|list|object
    unit: W                   # SI/US unit or null
    enum: [...]               # if enum
    tier: core|important|detail   # core = needed to tell products apart / buy correctly
    facet: true               # filterable in UI
    why: "buyer reason"
    traps: ["how marketing hides/misstates it"]
    sources: ["where officially published: PSREF, spec page table, datasheet PDF, UL Product iQ, ..."]
    example: "Intel Core Ultra 7 258V"
```
Budget: WebSearch + WebFetch/curl only. No Bright Data. Write your report to team/reports/ (<=60 lines).

Hard rules (classifier-enforced, do not retry if denied): no User-Agent spoofing, no curl/header workarounds against 403/Cloudflare/Akamai/WAF blocks, respect robots.txt. A blocked source gets recorded in merchants.md as blocked, then move on.
Never commit or push; never run `scripts/release.sh` without RELEASE_DRY_RUN=1. Coordinator releases.
Policies: new auto-accept policies need explicit source_ids/extractors/keys allowlists, a new @N id, and `approval: pending` (policy-lock.jsonl enforces immutability). Never edit a locked policy in place.
Other agents may be editing in parallel: keep shared-script edits (scripts/*.py, registry.py) minimal and list every shared-file change in your report.
Never run git stash/checkout/reset/restore in the shared working tree: parallel agents have uncommitted work. Compare against old output with `git worktree add /tmp/x HEAD` instead.
Builds: run bare import.py/build.py as `flock /tmp/specsheet-release.lock <cmd>`. release.sh takes that lock itself, so NEVER wrap release.sh in flock (deadlock).
Approvals: agents never fill approval.by/at. New policies land pending; the coordinator approves on the owner's standing authority (granted 2026-11-24) after review. Superseded versions move to retired_policies verbatim with a retired: {at, superseded_by, reason} line.
Fixtures that look like secrets (tokens, keys) must carry an inline '# gitleaks:allow' comment; CI runs gitleaks on every push.
When a site refuses our crawler (403/503/WAF), it is blocked for this round: do not reach it through any other fetcher (WebFetch, search-engine cache, third-party readers) — not even for robots.txt or terms.

## New-host order (coordinator rule 2026-11-26, after 4 r11 slips)
Before the FIRST request to any host not yet in data/source-policy.yaml (product pages, products.json probes, sitemaps, specs pages — anything but robots.txt and the terms/legal pages themselves): read robots.txt AND the site terms in full, add the provisional entry, then fetch. Probing "just to see the catalog" before reading the terms is a violation, even if nothing is stored.
Tests never assert a real policy's approval snapshot (`{"state": "pending"}`): the coordinator approves at release. Assert the invariant (pending, or approved with by + at).
Test fixtures (owner rule 2026-12-27): committed fixtures never contain verbatim source responses from sources without licence_grant; use synthetic data; real-data checks run on roxy at release. Details + enforcement: team/ROLES.md "Test fixtures", tests/_local_store.py, tests/fixtures/PROVENANCE.yaml, tests/test_fixture_hygiene.py.
