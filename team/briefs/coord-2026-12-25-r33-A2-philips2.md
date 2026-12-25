# r33 A2-philips2 (coordinator brief, 2026-12-25 00:50, surplus s-pjuhxu run6 — small, no fetch)
Context: team/reports/2026-12-25-A5-gaps2-r33.md lane #1. philips_monitors@1 (r19, team/reports for A2-mon3 r19) parses stored
Philips monitor pages (raw/philips-us-monitors). Unmapped rows on ~251 stored pages: 'Signal Input' (-> usb.usbc_inputs, maybe
usb.usbc_pd_w context), 'Other convenience', and flicker/PWM wording (flk.pwm 0% on Philips). Keys/enums: research/monitors/spec-profile.yaml.
Goal: philips_monitors@2 widening the parse on STORED pages only. NO network fetches.
Rules: positive evidence only; silence stays unknown. usbc_inputs counts only ports the row names as USB-C inputs (DP Alt / upstream);
USB-C downstream hub ports don't count. flk.pwm=false only on explicit 'Flicker-free'/'PWM-free' maker wording mapped per the
spec-profile definition (if the profile says flicker-free != pwm-free, follow the profile and leave unknown). Read the closest
existing monitor adapters for how they handled the same wording and match them.
Deliver: philips_monitors@2 (bump version), claim policy in data/decisions/policies.yaml as a NEW pending version (retire @1 entry
per the precedent in that file), pure-parse tests on real stored-page fixtures. Run your tests + tests/test_source_policy.py +
tests/test_import_discovery_guard.py + any existing philips/monitor adapter tests. Report counts before/after per key from a
local parse of the stored pages (no full import, no build, no release).
Do not commit. HARD STOP 01:25 (check `date`). If not finishable by then, revert your edits and report what you found.
Report (<=20 lines): team/reports/2026-12-25-A2-philips2-r33.md: keys/counts, wording ruled, files, tests, open questions.
