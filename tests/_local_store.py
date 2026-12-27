"""Real-data checks against the local store (raw/, gitignored; roxy only).

Rule (owner 2026-12-27, team/ROLES.md "Test fixtures"): committed test fixtures never contain verbatim source responses from sources without
licence_grant; CI uses synthetic data; real-data checks run on roxy at release. A test that reads raw/ wraps itself in local_only(...):

  - store present (roxy, any run): the test runs against the real stored responses (drift vs the live source is caught here);
  - store absent in CI or under scripts/ci-parity.sh (SPECSHEET_CI_PARITY=1): skipped, the synthetic twin in the same file covers the parser;
  - store absent under scripts/release.sh (RELEASE=1, not ci-parity): FAILS, so a release can never silently skip the real-data check.
"""
import functools, os, unittest


def local_only(*paths, why="needs the local raw/ store"):
    def deco(fn):
        @functools.wraps(fn)
        def wrapper(self, *a, **kw):
            missing = [str(p) for p in paths if not p.exists()]
            if missing:
                if os.environ.get("RELEASE") == "1" and os.environ.get("SPECSHEET_CI_PARITY") != "1":
                    self.fail(f"release: real-data check needs the local store, missing: {', '.join(missing)}")
                self.skipTest(f"{why} (local store only; this real-data check runs on roxy at release)")
            return fn(self, *a, **kw)
        return wrapper
    return deco
