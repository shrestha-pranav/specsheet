# Coordinator approvals tally (owner review later)
Delegation: owner 2026-11-26 "Consider all policies approved, just keep a running tally so I can review them later."
Approvals under delegation carry `by: coordinator-delegated`. Grep policies.yaml for that string to list them all.
Still held (licensing-driven, not a data gap): claim/mfr-monitor-aoc@3 (www.aoc.com free:false, storage clause) — parked owner decision (b).

| date | policy | what it publishes | source agent / report |
|---|---|---|---|
| 2026-11-26 | claim/mfr-monitor-structured@12 | ASUS native refresh (overview-gated), LG O/C split, Lenovo max fix | A2-ref r10 |
| 2026-11-26 | claim/mfr-monitor-benq@5 | BenQ res.native + refresh_native | A2-ref r10 |
| 2026-11-26 | claim/mfr-monitor-dell@3 | Dell flk.pwm none from TÜV Flicker Free footnote | A2-ref r10 |
| 2026-11-26 | claim/derive-tuv-eye-comfort-5star@6 | re-pin only (lenovo_monitors@7) | A2-ref r10 |
| 2026-11-26 | rel/source-stated-hierarchy@17 | re-pin only | A2-ref r10 |
| 2026-11-26 | claim/document-power-pdo@5 | PDO from documents; IEC PS-class lines skipped; Belkin leaflets | A2-pb r10 |
| 2026-11-26 | claim/spec-image-power-pdo@3 | re-pin (docparse) | A2-pb r10 |
| 2026-11-26 | claim/hub-document-power-pdo@3 | re-pin (docparse) | A2-pb r10 |
| 2026-11-26 | claim/mfr-power-banks-structured@10 | pb_pps_r7@8 negation + exact model | A3-fix review-10 |
| 2026-11-26 | claim/derive-samsung-sfc2-pps@3 | SFC 2.0 => pd.pps, negation-safe | A3-fix review-10 |
| 2026-11-26 | claim/mfr-power-stations-structured@10 | UPS alternatives/lower bounds never exact | A3-fix review-10 |
| 2026-11-26 | claim/document-tv-ports@3 | TV port inventory only from trusted hdmi.count | A3-fix review-10 |
| 2026-11-26 | rel/bundle-contents@10 | re-pin (pb parsers) | A3-fix review-10 |

## Source-policy rulings under delegation (owner review)
| date | policy version | ruling |
|---|---|---|
| 2026-11-26 | 2026-11-26.8 | www.lg.com crawl human_only (terms bar manual/automated scraping); ~1,414 stored values stay published (parked a) |
| 2026-11-26 | 2026-11-26.10 | Terms audit r11 (team/queue/terms-audit-r11.yaml, apply-terms-audit.py): 24 hosts human_only on A/R/X basis incl. www.asus.com (10,841 values), rog.asus.com (3,651), www.tp-link.com (3,927), us.tcl.com (2,088), www.cyberpowersystems.com (4,929), assets.tripplite.com (4,898), www.kingston.com (425), NETGEAR x3 (661), Winix (307), Levoit (64); stored values stay published (parked a) |
| 2026-11-26 | 2026-11-26.10 | DEFERRED LICENSING (basis B, personal non-commercial licence, no automated-access clause; crawl stays agent): www.sandisk.com 2,605, www.vizio.com 1,922, www.dell.com 1,418, www.dreametech.com 542, www.gl-inet.com 508, us.mova.tech 265, documents.sandisk.com 124, www.irobot.com 119, learn.microsoft.com 18, www.microsoft.com, www.razer.com. Inconsistency to note: earlier B-basis flips (www.se.com/www.apc.com .2, satechi .9) predate the 'licensing later' direction and were left as human_only |
| 2026-11-26 | claim/appliances-energystar@2 | see report | r11 |
| 2026-11-26 | claim/appliances-es-pattern@2 | see report | r11 |
| 2026-11-26 | claim/mfr-power-banks-nitecore@1 | see report | r11 |
| 2026-11-26 | claim/mfr-power-stations-pecron@1 | see report | r11 |
| 2026-11-26 | claim/mfr-chargers-kuxiu@1 | see report | r11 |
| 2026-11-26 | claim/mfr-laptop-ports@4 | see report | r11 |
| 2026-11-26 | rel/appliances-es-pattern-coverage@2 | see report | r11 |
| 2026-11-26 | rel/source-stated-hierarchy@18 | see report | r11 |
| 2026-11-27 | claim/smart-home-zigbee2mqtt@2 | see report | r12 |
| 2026-11-27 | claim/cpsc-recalls@1 | see report | r12 |
| 2026-11-27 | claim/light-bulbs-energystar@1 | see report | r12 |
| 2026-11-27 | claim/appliances-siblings-energystar@1 | see report | r12 |
| 2026-11-27 | claim/appliances-siblings-es-pattern@1 | see report | r12 |
| 2026-11-27 | claim/mfr-power-banks-nitecore@2 | see report | r12 |
| 2026-11-27 | claim/mfr-power-stations-pecron@2 | see report | r12 |
| 2026-11-27 | claim/mfr-chargers-kuxiu@2 | see report | r12 |
| 2026-11-27 | claim/usbif-certified-products@1 | see report | r12 |
| 2026-11-27 | (no version) | A5-recon r13 (team/queue/recon-r13.yaml): no flips applied. satechi.net/otterbox stay human_only pending a full terms read; se.com/apc.com B-only but also bar hypertext links (0 values) — stay; us.govee.com 'shall not copy, publish, download' => human_only |
| 2026-12-01 | claim/light-bulbs-signify@1 | see report | r13+r14 (2026-12-01) |
| 2026-12-01 | claim/light-bulbs-makers@2 | see report | r13+r14 (2026-12-01) |
| 2026-12-01 | claim/mfr-robovac-switchbot@1 | see report | r13+r14 (2026-12-01) |
| 2026-12-01 | claim/asus-techspec-typed@6 | see report | r13+r14 (2026-12-01) |
| 2026-12-01 | claim/mfr-routers-structured@6 | see report | r13+r14 (2026-12-01) |
| 2026-12-01 | claim/mfr-routers-class@6 | see report | r13+r14 (2026-12-01) |
| 2026-12-01 | claim/mfr-robovac-structured@6 | see report | r13+r14 (2026-12-01) |
| 2026-12-01 | claim/mfr-monitor-aoc@3 | see report | r13+r14 (2026-12-01) |
| 2026-12-01 | claim/mfr-chargers-r13@1 | see report | r13+r14 (2026-12-01) |
| 2026-12-01 | claim/mfr-power-stations-r13@1 | see report | r13+r14 (2026-12-01) |
| 2026-12-01 | claim/mfr-baseus-chargers@2 | see report | r13+r14 (2026-12-01) |
| 2026-12-01 | claim/mfr-baseus-powerbanks@2 | see report | r13+r14 (2026-12-01) |
| 2026-12-01 | claim/mfr-laptop-lg@1 | see report | r13+r14 (2026-12-01) |
| 2026-12-01 | rel/appliances-siblings-es-pattern-coverage@1 | see report | r13+r14 (2026-12-01) |
| 2026-12-01 | rel/source-stated-hierarchy@19 | see report | r13+r14 (2026-12-01) |
| 2026-12-01 | claim/mfr-baseus-chargers@3 | see report | r14b (2026-12-01) |
| 2026-12-01 | claim/mfr-baseus-powerbanks@3 | see report | r14b (2026-12-01) |
| 2026-12-01 | claim/mfr-power-stations-r14@1 | see report | r14b (2026-12-01) |
| 2026-12-01 | claim/hub-document-power-pdo@4 | see report | r15 (2026-12-01) |
| 2026-12-02 | claim/mfr-robovac-vac2@1 | see report | r16 (2026-12-02) |
| 2026-12-02 | claim/mfr-monitor-samsung@1 | see report | r16 (2026-12-02) |
| 2026-12-04 | claim/mfr-gan-marketing@1 | see report | r17 (2026-12-04) |
| 2026-12-04 | claim/mfr-robovac-eufy@1 | see report | r17 (2026-12-04) |
| 2026-12-05 | claim/mfr-gan-marketing@2 | see report | r19 (2026-12-05) |
| 2026-12-05 | claim/mfr-robovac-vac2@2 | see report | r19 (2026-12-05) |
| 2026-12-05 | claim/laptops-energystar@1 | see report | r19 (2026-12-05) |
| 2026-12-05 | claim/laptops-es-pattern@1 | see report | r19 (2026-12-05) |
| 2026-12-05 | claim/mfr-monitor-philips@1 | see report | r19 (2026-12-05) |
| 2026-12-05 | claim/mfr-chargers-r13@2 | see report | r19 (2026-12-05) |
| 2026-12-05 | claim/mfr-power-stations-r13@2 | see report | r19 (2026-12-05) |
| 2026-12-05 | claim/mfr-baseus-chargers@4 | see report | r19 (2026-12-05) |
| 2026-12-05 | claim/mfr-baseus-powerbanks@4 | see report | r19 (2026-12-05) |
| 2026-12-05 | claim/mfr-power-stations-r14@2 | see report | r19 (2026-12-05) |
| 2026-12-05 | rel/laptops-es-pattern-coverage@1 | see report | r19 (2026-12-05) |
| 2026-12-05 | claim/mfr-ssd-corsair@1 | see report | r19 (2026-12-05) |
| 2026-12-05 | rel/ssd-corsair-hierarchy@1 | see report | r19 (2026-12-05) |
| 2026-12-18 | claim/light-bulbs-makers@3 | see report | r20 |
| 2026-12-18 | claim/mfr-strips-leviton@1 | see report | r20 |
| 2026-12-19 | claim/mfr-router-eero@1 | see report | r25 |
| 2026-12-28 | claim/water-heaters-energystar@1 | see report | r47 |
| 2026-12-28 | claim/water-heaters-es-pattern@1 | see report | r47 |
| 2026-12-29 | claim/room-ac-energystar@1 | see report | r48c |
| 2026-12-29 | claim/room-ac-es-pattern@1 | see report | r48c |
| 2026-12-29 | claim/dehumidifiers-energystar@1 | see report | r48e |
| 2026-12-29 | claim/dehumidifiers-es-pattern@1 | see report | r48e |
| 2026-12-30 | claim/ev-chargers-energystar@1 | see report | r49 |
| 2026-12-30 | claim/ev-chargers-es-pattern@1 | see report | r49 |
| 2026-12-30 | claim/ceiling-fans-energystar@1 | see report | r51 |
| 2026-12-30 | claim/ceiling-fans-es-pattern@1 | see report | r51 |
| 2026-12-30 | claim/ups-energystar@1 | see report | r52 |
| 2026-12-30 | claim/ups-es-pattern@1 | see report | r52 |
| 2026-12-31 | claim/printers-energystar@1 | see report | r53 |
| 2026-12-31 | claim/printers-es-pattern@1 | see report | r53 |
| 2026-12-31 | claim/mfr-evse-leviton@1 | see report | r55 |
| 2026-12-31 | claim/mfr-evse-grizzle@1 | see report | r56 |
| 2027-01-01 | claim/mfr-evse-wallbox@1 | see report | r58 |
| 2027-01-01 | claim/mfr-evse-flo@1 | see report | r59 |
| 2027-01-01 | claim/mfr-fan-modernforms@1 | see report | r61 |
