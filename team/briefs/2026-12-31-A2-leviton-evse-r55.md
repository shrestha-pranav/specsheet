# r55 lane brief: Leviton EV charger maker adapter (Sonnet build lane, worktree)

Goal: maker overlay for Leviton EVSE on top of r49 ENERGY STAR records. Input: team/reports/2026-12-31-A2-evmaker-r54.md (probe:
12/14 ES models have leviton.com/products/<model>; EV48S page gives J1772, 18 ft cable, NEMA 3R, cETLus, 208/240 V, hardwired),
research/ev-chargers/ (spec-profile.yaml PROPOSED keys block), crawler/adapters/leviton_strips.py (existing Leviton adapter: reuse
its fetch/robots plumbing, do not edit it), crawler/adapters/energystar_evse.py.

## Do (in your worktree; commit there by path; never git add -A)
1. crawler/adapters/leviton_evse.py + registry entry: discover = ES Leviton model numbers intersected with sitemap-products.xml
   (long timeout); exact model = URL slug. Extract only values the page states: connector, cable length, enclosure rating,
   safety mark, voltage, hardwired/plug. Positive-only flags; silence = unknown. Raw pages stored like leviton_strips.
2. Promote the needed PROPOSED spec keys in spec-profile.yaml (units, enums).
3. Policy claim/mfr-evse-leviton@1, pending, parser fingerprint pinned (copy how r53 printers pinned). Do not approve or lock.
4. Synthetic tests (invented models) through parse + discover; must pass tests/test_fixture_hygiene.py.
5. Live fetch: at most ~15 leviton.com requests (sitemap + the 12 product pages), polite, robots obeyed.
6. Run only the new tests plus tests/test_adversarial* and tests/test_fixture_hygiene.py (python3 -I tests/<file>.py; pytest is not
   installed). No import, build, release or push; nothing outside this worktree.

## Rules
No Bright Data. Only leviton.com. Never commit secrets or raw source copies.
HARD STOP 23:50 PST 2026-12-31 (check `date` often): commit finished work, or a `wip: <what>, <why stopped>` commit, and report.

## Report
team/reports/2026-12-31-A2-leviton-evse-r55.md (commit it), <=30 lines: models matched, fields filled per model, pending policy,
tests, what remains.
