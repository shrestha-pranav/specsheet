Review (read-only) branch worktree-agent-a91ec4c843da11a4d of ~/projects/specsheet, commits f048eaf10..HEAD
(`git log -p f048eaf10..HEAD`; you are in its checkout): r58 Wallbox EV charger maker adapter crawler/adapters/wallbox_evse.py, registry
entry, pending policy claim/mfr-evse-wallbox@1 in data/decisions/policies.yaml, tests; report team/reports/2027-01-01-A2-wallbox-evse-r58.md.
Compare with crawler/adapters/grizzle_evse.py (r56, reviewed clean after 3 rounds).
Check: the join decodes the datasheet part-number table to the exact ENERGY STAR model number (PUP1-U-1-6-C-002, PUP2-U-1-6-C-002);
a row or ES wildcard that does not decode unambiguously is dropped (PUP3); variants never merge or borrow values (PUP1 gets only what its own
part-number row states: coordinator ruling); values only from stated datasheet text (positive-only, silence = unknown); per-cell exact matching
instead of a sheet-wide hedge veto, and connection type must agree with the part number (plug vs hardwired: no claim if they disagree);
enclosure from the spec row (NEMA Type 4), not the label graphic; 'ul' only from stated UL listing/certification wording; cable length / connector /
Wi-Fi units and parsing; ES 24 ft vs datasheet 25 ft conflict surfaced, no silent override; robots / politeness / raw storage (facts only, no prose
republished); policy fields and parser fingerprint pin; fixtures synthetic.
Output: findings P1/P2/P3 with file:line, scenario, fix. Concise. If none at P1/P2, say so.
