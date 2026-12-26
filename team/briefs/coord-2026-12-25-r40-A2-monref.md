# r40 A2-monref (coordinator brief, 2026-12-25 15:52, surplus s-pjuhxu run12 — stored pages only, NO network)
Context: team/reports/2026-12-25-A5-gaps2-r33.md row 'monitors' + item 3: res.refresh_native is known 912/1699; Samsung 0 native vs 141 max,
AOC 7 vs 165, Lenovo 270 vs 426. Existing ruling (already applied for BenQ / Dell / ASUS — find it in their adapters/reports, e.g.
team/reports/2026-11-26-a2-r10-refresh.md): res.refresh_native only from ONE plain refresh figure with no overclock/OC/'up to'/'max'/
'(OC)'/DP-vs-HDMI split wording; if the page prints two figures (native + OC) native = the non-OC one only when explicitly labelled.
Never from model name, never from max, never from panel class. Keys/definitions: research/monitors/spec-profile.yaml.
Goal: widen the Samsung, AOC and Lenovo monitor adapters to emit res.refresh_native under that same ruling from their STORED pages. Do
the maker with the biggest gain first; do all three only if time allows. Measure before/after known counts with a local parse.
Spot-check 10 newly emitted rows by eye against the stored text (OC wording must be absent). Report any page where max != native.
Deliver if changed: new adapter module/version per the r35-r39 precedent (subclass so audited fingerprints of other adapters stay put),
registry update, claim policy NEW pending version (retire old) for every policy pinning the bumped parser(s), pure-parse tests on real
stored fixtures (incl. a negative OC case). `grep -rn` tests/ for every policy id/version and parser version you bump and update pins.
Run the FULL suite: scripts/run-tests.sh (expect only test_adversarial's lock check to fail until release import). Do not commit.
Do NOT change any other policy's approval state. HARD STOP 16:30 (check `date`). If not finishable, revert your edits for the unfinished
maker(s) (keep finished makers only if their tests pass) and report.
Report (<=20 lines): team/reports/2026-12-25-A2-monref-r40.md: rule source, per-maker before/after, files, tests, open questions.
