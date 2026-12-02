# Lane A2-support r15 (rules: coord-2026-12-01-collect.md + common.md)
Goal: charger + power-bank pd.pps / out.max_single_port_w / per-port PDOs from maker SUPPORT sites (manuals,
datasheets, FAQ spec tables). Hosts (new; add source-policy entries, kind maker): support.anker.com,
support.baseus.com, support.satechi.com, UGREEN download/support pages (find host), any CUKTECH/INIU/AUKEY/CHOETECH
support host. For each new host BEFORE any other request: read robots.txt (crawler UA) and terms; record evidence
in source-policy. Owner ruling 2026-12-01: terms clauses alone do not block (crawl agent); robots Disallow or naming
Claude/AI = stop; 403/challenge = stop, no workaround.
Reuse crawler/manualocr.py (two agreeing reads + identity gate), _docparse.py, _docspec.py. Belkin/A1 rule: a
fixed-PDO list never proves pd.pps false. New policies pending. Report team/reports/2026-12-01-A2-support-r15.md
(fill before/after for chargers pd.pps + out.max_single_port_w; hosts refused with exact line). Reply <= 8 lines.
