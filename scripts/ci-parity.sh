#!/usr/bin/env bash
# CI parity: run the test suite the way GitHub Actions (.github/workflows/tests.yml) sees the repo — over a temp copy holding only the files
# git would commit (tracked + untracked-not-ignored), so raw/, state/, docs/api/, api-worker/pack/ and .venv-browser/ are absent.
# Why: release.sh runs the suite on roxy where the local store exists, so a new test that reads raw/ without a skip guard passes locally and
# fails every CI run (2026-12-26: test_a2_monref_r40 failed 3 pushes in a row). release.sh calls this before pushing.
#
#   scripts/ci-parity.sh [tests/test_x.py ...]     (default: every tests/test_*.py; output of scripts/run-tests.sh)
#   scripts/ci-parity.sh -h | --help
set -euo pipefail
usage() { sed -n '2,8p' "$0" | sed 's/^# \{0,1\}//'; }
files=()
for a in "$@"; do
  case "$a" in
    -h|--help) usage; exit 0;;
    tests/test_*.py) files+=("$a");;
    *) echo "ci-parity: unknown argument: $a" >&2; usage >&2; exit 2;;
  esac
done
cd "$(dirname "$0")/.."
tmp=$(mktemp -d /tmp/specsheet-ci-parity.XXXXXX); trap 'rm -rf "$tmp"' EXIT; trap "exit 143" TERM INT
# -c lists tracked files deleted in the working tree too: copy only those that exist.
git ls-files -z -co --exclude-standard | while IFS= read -r -d '' f; do [ -e "$f" ] && printf '%s\0' "$f"; done \
  | tar --null -T - -cf - | tar -xf - -C "$tmp"
cd "$tmp"
export SPECSHEET_CI_PARITY=1   # tests/_local_store.py: store-backed tests skip here as in CI (under release.sh RELEASE=1 they would fail)
scripts/run-tests.sh "${files[@]}"
