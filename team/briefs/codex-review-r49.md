Review ~/projects/specsheet (read-only) commits 57d3cdb3..11cd93c1 (`git log -p 55527c0a..11cd93c1`): r49 ENERGY STAR EV chargers
(AC EVSE, Socrata 5jwe-c8xm) adapter crawler/adapters/energystar_evse.py rebinding energystar_appliances@1, registry entry,
research/ev-chargers/*, pending policies claim/ev-chargers-energystar@1 + es-pattern@1 in data/decisions/policies.yaml, tests/test_evse_r49.py.
Compare with the dehumidifier adapter (crawler/adapters/energystar_dehumidifiers.py) that passed review.
Check: identity grouping and alias isolation; multi-brand rule; Canada filter; DC exclusion; UPC check digit; 0/1 sentinels;
units (amps, kW, volts, W idle/standby, cord length); pattern rows not transferring amps/kW; wildcard handling with no documented
alphabet (should not set strict_letter); positive-only feature keys (OCPP, ISO 15118) never inferring absence from silence;
policy fields/conditions and parser fingerprint pin; fixtures synthetic (no verbatim source copies). Report:
team/reports/2026-12-30-A2-evse-r49.md.
Output: findings P1/P2/P3 with file:line, scenario, fix. Concise. If none at P1/P2, say so.
