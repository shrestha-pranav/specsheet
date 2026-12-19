No P1 findings.

- **P2 — Incorrect Outdoor 7 exclusion:** [eero_routers.py:34](/home/pranavsh/projects/specsheet/crawler/adapters/eero_routers.py:34). The fetched maker CMS explicitly calls it “Outdoor 7 PoE mesh wifi router” and supplies technical specs, but discovery drops it as an extender. Include the model and correct the policy rationale.

- **P2 — Maximum WAN speed incorrectly withheld:** [eero_routers.py:166](/home/pranavsh/projects/specsheet/crawler/adapters/eero_routers.py:166). Pro 6E explicitly has configurable 2.5 GbE and Gigabit WAN/LAN ports. The profile asks for maximum WAN speed, so this supports `2500` despite mixed speeds, consistent with `_router.ports`. Parse the fastest explicitly WAN-capable port; update the policy and test that currently expects absence.

- **P3 — Pack extraction never matches real payloads:** [eero_routers.py:82](/home/pranavsh/projects/specsheet/crawler/adapters/eero_routers.py:82). `[^{}]*` cannot consume the opening brace of the nested `sys` object. Actual eero 7, Pro 7, and Max 7 pages yield `packs=[]` instead of `[1,2,3]`. Handle the nested object explicitly and test a real payload fragment.

Validation: eight adapter tests passed; source-policy tests could not complete because the read-only sandbox prevents temporary-file creation.