No P1 findings.

- **P2 — [router_eol.py:117](/home/pranavsh/projects/specsheet/crawler/adapters/router_eol.py:117): Duplicate revisions bypass the uniqueness guard.** Two stored revision entities with the same parent and `revision_label` overwrite each other in the dictionary. Discovery then counts one label and emits a claim despite the requirement for exactly one stored revision. Fix: retain all revision IDs per numeric version and skip unless exactly one entity matches.

- **P2 — [router_eol.py:242](/home/pranavsh/projects/specsheet/crawler/adapters/router_eol.py:242): PDF extraction failure becomes successful empty discovery.** A corrupt or truncated HTTP-200 PDF can make `pdftotext` exit nonzero, but its return code is ignored. Discovery reports completion with zero TP-Link matches, allowing existing refs to be marked delisted from extraction failure. Fix: check the process result and reject empty or structurally invalid extraction as incomplete discovery.

Ran 17 read-only router and Matter unit cases; all passed.