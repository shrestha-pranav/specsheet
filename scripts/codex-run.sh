#!/usr/bin/env bash
# codex-run.sh <brief.md> <sandbox: read-only|workspace-write> <out.md> [model]
set -u
cd "$(dirname "$0")/.."
brief=$1; sb=$2; out=$3; model=${4:-gpt-6.1-sol}  # astra only for complex design: pass gpt-6-astra explicitly
log="reviews/$(basename "$out" .md).log"
codex exec -m "$model" --skip-git-repo-check -C "$PWD" \
  -c sandbox_mode="\"$sb\"" -c features.multi_agent=true \
  -o "$out" "$(cat "$brief")" < /dev/null > "$log" 2>&1
rc=$?
# Only codex's own error lines count: the log also holds every file the run read (vault notes, briefs), and
# their text ("outlives usage limits") once queued reset wakes for reviews that had finished fine.
# --unless: if the review file is rewritten after this point (rerun/resume by someone else), the wake skips.
if grep -q -i -E '^ERROR:.*(out of credits|usage limit|hit your .*limit)' "$log"; then
  ~/projects/tripwire/wake add --provider codex --at auto --agent "${WAKE_AGENT:-2ec90b79}" \
    --unless "test -s '$(realpath -m "$out")' && [ \$(stat -c %Y '$(realpath -m "$out")') -gt $(date +%s) ]" \
    --prompt "Codex 5h window reset. Codex run for $brief hit the limit (log $log, out $out). Resume it with: codex exec resume <session id from the log> (cwd ~/projects/specsheet), or rerun scripts/codex-run.sh $brief $sb $out." || true
fi
echo "exit=$rc out=$out log=$log"
