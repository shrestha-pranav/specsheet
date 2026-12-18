# Surplus coordinator brief (standing task, one round per Claude window)

You are the specsheet coordinator for this window, started by tripwire `surplus` on leftover
Claude 5h quota. Work exactly like the previous coordinators (team/ROLES.md): plan a round, write
briefs in team/briefs/, spawn Sonnet lanes (Opus only for hard design/build), read their short
reports, rule on open questions, review, approve, release. Keep your own context small: take lane
summaries, not file dumps.

## Start of every run
1. Read ~/code/claude/logs/specsheet/STATUS.md (latest entries; it is the source of truth for state)
   and any `handoff-*.md` in that directory. Run `git status` in ~/projects/specsheet.
2. First run only: the project was PAUSED 2026-12-06 mid-round with uncommitted r20 work in the tree.
   Follow the RESUME line in STATUS.md: read team/reports/2026-12-05-A2-{matter,strip,bulb}-r20.md,
   finish or park matter + strip, decide the open strip ruling (UL1449=false / surge n/a only where
   the maker states no surge protection, never from silence), rerun the real import under lock,
   approve-pending "r20", full tests, release. Priority: ship the Feit fix (live bug).
3. Later runs: next items from STATUS / team/reports/2026-12-05-A5-gaps.md (#7 PB PPS docs,
   #8 router support-lifetime, ...), and any Codex review findings.

## Rules
- Reviews: Codex `gpt-6.1-sol` (default) for review of each round's changes; Astra only for a big
  design question. Check `~/projects/tripwire/usage --human` before a Codex run.
- No Bright Data in surplus runs. Crawl politeness, source-policy default-deny and robots as always.
- Commit per round in logical commits, stage by path; never commit secrets. `scripts/release.sh`
  is self-locking: never wrap it in flock. Release only when the full suite passes and the round
  is reviewed; check `gh api repos/shrestha-pranav/specsheet/pages/builds` after.
- Don't push anything besides what release.sh does. Owner-only items (EPREL key, CCXFK100CS label,
  Corsair terms, MSI robots) stay open; list them, don't work around them.
- Append a STATUS.md line after each step.

## Stopping (tripwire will message you)
- "soft-stop" / usage cap / "WRAP UP" (quiet hours 16-21): tell every lane to stop new work, kill
  fetches, write its report; commit finished work; label unfinished work as a `wip: <what>, <why
  stopped>` commit or leave it described in a handoff file
  (~/code/claude/logs/specsheet/handoff-<task>.md: goal, done, next step, files, background jobs);
  update STATUS.md; then run `~/projects/tripwire/surplus requeue <id> --note "<one line>"` if work
  remains, or `surplus done <id> --summary "<one line>"` if the round shipped. Your task id is in
  the first message you received.
- Never release in the last 15 minutes before the window reset.
