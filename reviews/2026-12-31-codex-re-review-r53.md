No P1/P2/P3 findings. The r53 P2 is closed by `c5d5c345`.

- Original synthetic reproduction leaks all five measurements and UPCs before the fix; afterward, measurements are unknown without values and no GTINs are emitted.
- Mixed shared/model-specific filings pass with both delimiters and row orders.
- All 9 tests in `tests/test_printers_r53.py` pass using in-memory storage.
- Both policy pins match the computed fingerprint: `sha256:71513f977558e282b91f`.

Repository unchanged.