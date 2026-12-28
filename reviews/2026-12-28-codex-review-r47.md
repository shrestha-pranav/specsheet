No P1/P2/P3 findings in the reviewed diff; bulk ID registry excluded.

- Policy scope matches sibling ES policies; allowlists exactly match emitted concrete keys and declared pattern keys.
- Both fingerprint pins match `sha256:d2b347cbd14e619dcbf6`; policy-lock hashes validate.
- UEF and annual-energy draw-pattern conditions match the profile and fail closed on missing/conflicting patterns.
- New tests use synthetic data with mocked HTTP; no copied source fixtures found.

No edits. Verification used read-only checks; tests were not run.