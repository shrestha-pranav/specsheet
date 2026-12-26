#!/usr/bin/env bash
# Release: import (strict) -> build -> every check -> size budget -> publish the site as ONE orphan commit on gh-pages -> manifest in main.
#
#   scripts/release.sh [--dry-run] "commit message"
#
# Publication is out of main (review 2 risk 5): docs/ (app shell + api/) is copied into a separate worktree of a fresh orphan branch, committed
# as a single parentless snapshot and becomes refs/heads/gh-pages (force-pushed): old snapshots are never reachable from gh-pages, so the
# published branch never accumulates history. main keeps source, decisions, id registry and the small release manifests in releases/;
# docs/api/ is never staged in main (gitignored once the coordinator has removed it from the index).
# --dry-run (or RELEASE_DRY_RUN=1): everything except the pushes and the main commit; prints the commands instead.
# Any failure aborts before anything is pushed.
set -euo pipefail
# Serialize: parallel agents rebuilding docs/api corrupt each other (2026-11-23).
exec 9>/tmp/specsheet-release.lock; flock -w 1800 9 || { echo "release lock busy" >&2; exit 3; }
cd "$(dirname "$0")/.."
dry=${RELEASE_DRY_RUN:-0}
if [ "${1:-}" = "--dry-run" ]; then dry=1; shift; fi
msg=${1:?usage: release.sh [--dry-run] "commit message"}
export RELEASE=1   # scripts/source_policy.py: values citing a domain without a disposition in data/source-policy.yaml fail the build

python3 -I scripts/import.py --strict-parsers > /tmp/specsheet-import.json
python3 -I scripts/build.py > /tmp/specsheet-build.log
node scripts/smoke.mjs
node scripts/frontend-smoke.mjs
python3 -I scripts/zero_trace.py > /tmp/specsheet-zero-trace.log || { tail -20 /tmp/specsheet-zero-trace.log; echo "release: free:false host trace in published artifacts" >&2; exit 3; }
# CI parity runs alongside: the same suite over a copy without raw/ state/ docs/api (what GitHub Actions sees), so a test that needs the local
# store but lacks a skip guard fails here instead of failing CI on every push (2026-12-26).
scripts/ci-parity.sh > /tmp/specsheet-ci-parity.log 2>&1 & cip=$!
scripts/run-tests.sh > /tmp/specsheet-tests.log || { kill $cip 2>/dev/null; grep -v '^PASS' /tmp/specsheet-tests.log; echo "release: tests FAILED (full list /tmp/specsheet-tests.log)" >&2; exit 3; }
tail -1 /tmp/specsheet-tests.log
wait $cip || { grep -v '^PASS' /tmp/specsheet-ci-parity.log; echo "release: CI-parity tests FAILED (no local store; full list /tmp/specsheet-ci-parity.log)" >&2; exit 3; }
tail -1 /tmp/specsheet-ci-parity.log
# Coverage regression guard: a category losing > 5% free records/values vs the live gh-pages coverage.json fails (RELEASE_ALLOW_DROP=1 overrides)
python3 -I scripts/coverage_guard.py || { echo "release: coverage dropped vs the published site" >&2; exit 4; }
# Determinism (scripts/determinism.sh, two full builds into temp dirs) is NOT run here: ~7 min on 2026-11-26, over the 60 s budget. Run it by hand.
if ! python3 -I scripts/release_manifest.py measure > /tmp/specsheet-measure.json; then
  cat /tmp/specsheet-measure.json; echo "release: size budget FAILED (data/release-budget.json)" >&2; exit 2
fi
if grep -q '"budget_state": "warn"' /tmp/specsheet-measure.json; then
  echo "release: size budget WARNING: $(python3 -I -c 'import json; print(json.load(open("/tmp/specsheet-measure.json"))["budget_messages"])')" >&2
fi

# ---- gh-pages: orphan single-snapshot commit built in a separate worktree
wt=$(mktemp -d /tmp/specsheet-ghpages.XXXXXX)/site
tmpbranch="gh-pages-next-$$"
git worktree add -q --orphan -b "$tmpbranch" "$wt"
trap 'git worktree remove --force "$wt" 2>/dev/null || true; git branch -D "$tmpbranch" >/dev/null 2>&1 || true' EXIT
cp -a docs/. "$wt"/
touch "$wt/.nojekyll"
git -C "$wt" add -A
dirty=""; git diff --quiet HEAD -- scripts crawler schemas research data || dirty="+dirty"
git -C "$wt" -c commit.gpgsign=false commit -q -m "site snapshot: $msg (source $(git rev-parse --short HEAD)$dirty)"
new=$(git -C "$wt" rev-parse HEAD)
if [ -n "$(git rev-list --parents -n1 "$new" | cut -s -d' ' -f2-)" ]; then echo "release: gh-pages snapshot has a parent" >&2; exit 1; fi
prev=$(git rev-parse -q --verify refs/heads/gh-pages || echo none)
python3 -I scripts/release_manifest.py write --gh-pages "$new" --prev "$prev"
git update-ref refs/heads/gh-pages "$new"        # local gh-pages = exactly one parentless commit
git worktree remove --force "$wt"; git branch -D "$tmpbranch" >/dev/null; trap - EXIT

if [ "$dry" = 1 ]; then
  echo "DRY RUN: local gh-pages = $new (orphan, single commit). Nothing pushed or committed on main. To publish:"
  echo "  git push --force origin gh-pages"
  echo "  git add -A && git commit -m \"$msg\" && git push origin main"
  exit 0
fi
git push -q --force origin gh-pages
git add -A  # docs/api is gitignored
git commit -q -m "$msg"
git push -q origin main
git log --oneline -1
