# Codex gpt-6.1-sol review r22 (2026-12-18)
No P1 findings.

- **P2 — Policy is inactive:** [policies.yaml:10368](/home/pranavsh/projects/specsheet/data/decisions/policies.yaml:10368). `claim/router-eol@1` sits under `retired_policies`; approval therefore never accepts its claims or enforces its parser pin. Move the entry into `claim_policies`.

- **P2 — NETGEAR claims cannot pass source policy:** [router_eol.py:147](/home/pranavsh/projects/specsheet/crawler/adapters/router_eol.py:147). CSV sources omit `linked_from`, so `assets.contentstack.io` receives its all-false fallback. All nine NETGEAR models remain withheld even after policy activation. Record `NG_PAGE` as the linking page and preserve that edge through import.

- **P2 — NETGEAR policy text is always withheld:** [router_eol.py:167](/home/pranavsh/projects/specsheet/crawler/adapters/router_eol.py:167). The value embeds `NG_POLICY`’s URL, triggering the publication expression guard independently of source permissions. Keep the URL in evidence metadata and emit URL-free policy text.

- **P2 — Undated matched SKUs bypass agreement:** [router_eol.py:163](/home/pranavsh/projects/specsheet/crawler/adapters/router_eol.py:163). Filtering out undated rows before checking agreement lets one dated SKU establish a model-wide date when another matched SKU is ACT/undated or has failed date validation. Require every matched SKU to have the same validated date; otherwise abstain. Add dated-plus-undated and dated-plus-invalid fixtures.

The four existing tests pass; they do not cover these failures.

Resolution: all 4 P2 fixed by A2-router (claim/router-eol@1 retired -> @2, approved coordinator-delegated).
