"""Per-radio throughput sentences from router user manuals, r43 (2026-12-26, A2-ngdoc): docspec-router-um@2 (r44: the follow-bullet radio check is anchored to the bullet start; @1 matched "GHz radio" anywhere). No network, deterministic,
text layer only. Read by docspec-attach-r3@4 (scripts/docspec_r3.py) for router documents of kind `manual` only.

Rulings: team/briefs/coord-2026-12-25-r41-A2-ngdoc-scoping.md (r41 rulings 2 + 3). The one layout read (NETGEAR Orbi 770 / 970 UMs):

    The Whole Home Tri-Band WiFi 7 Mesh System ... provides three WiFi radios that operate simultaneously:
    •   One 2.4 GHz radio that supports IEEE 802.11be with 1024-QAM for a throughput of 688 Mbps
    •   One 5 GHz radio that support ... a 240 MHz channel width for a throughput of 4320 Mbps
    •   One 6 GHz radio that supports ... a 320 MHz channel width for a throughput of 5760 Mbps

-> wifi.rate_24_mbps / wifi.rate_5_mbps / wifi.rate_5_2_mbps / wifi.rate_6_mbps, one fact per radio sentence. Rules:
  - the lead-in states the radio count in words, and exactly that many bullet items follow, each 'One <band> GHz radio ... throughput of
    N Mbps' (a complete enumeration; any item that does not read voids the whole list);
  - a lead-in naming a satellite / extender is a different unit of the kit and is never read; the lead-in subject must be the router or
    the (mesh) system;
  - two 5 GHz radios follow the _router.per_band convention: a '5 GHz-1' / '5 GHz-2' label decides; without labels the first-listed is
    rate_5 and the second rate_5_2. Mixed / repeated labels or a third 5 GHz radio -> no 5 GHz rate at all. A repeated 2.4 / 6 GHz radio
    -> no rate for that band;
  - the "total WiFi throughput of N Mbps" sentence is never read; nothing is summed, maxed or derived from a class code or stream count;
  - one value per key per document (T.single): two enumerations that disagree read nothing for that key.
Every fact carries `row` (lead-in + item), like docspec-router@2.
"""
import re

import _docspec_tv as T

VERSION = 2
NAME = "docspec-router-um"

WORDS = {"two": 2, "three": 3, "four": 4, "five": 5}
BULLET = "•●▪"
LEAD = re.compile(r"(?i)\bprovides\s+(two|three|four|five)\s+(?:WiFi\s+|wireless\s+)?radios\s+that\s+operate\s+simultaneously\s*:")
ITEM = re.compile(r"(?i)^One\s+(2\.4|5|6)\s*GHz(?:\s*-\s*([12]))?\s+radio\b(.*?)\bfor\s+a\s+throughput\s+of\s+(\d{3,5}|\d{1,2},\d{3})\s*Mbps\b")
RADIO = re.compile(r"(?i)^(?:(?:One|Two|Three|Four|An?|Another|The|\d+)(?:\s+\S+){0,3}?\s+(?:2\.4|5|6)\s*GHz\b|(?:2\.4|5|6)\s*GHz\b)")   # Codex r43 P2-2: item-shaped bullet start
RADIO_ANY = re.compile(r"(?i)\b(?:GHz|radios?|transceivers?|backhaul|bands?|Mbps|Gbps|throughput|second|third|fourth|fifth|additional|extra)\b")    # radio / band / rate wording anywhere in the bullet's first sentence...
PROSE = re.compile(r"(?i)^(?:To|If|Click|Tap|Select|Open|Go|Change|Set|Enable|Disable|Configure|Use|See|Note|For|When|You|Your)\b(?!.*\b(?:Mbps|Gbps|throughput)\b)")
# ...unless the bullet opens as procedure / instruction prose and states no rate (r44, Codex r43b-r44d: a blacklist of prose openers fails closed,
# a whitelist of radio-item openers did not)
KEY = {"24": "wifi.rate_24_mbps", "5": "wifi.rate_5_mbps", "5_2": "wifi.rate_5_2_mbps", "6": "wifi.rate_6_mbps"}


def _f(k, v, item, row, page):
    q = " ".join(item.split())
    return {"key": k, "value": v, "raw": q[:200], "quote": q[:200], "page": page, "ocr": False, "ocr_conf": None, "row": " ".join(row.split())}


def enumeration(text, page):
    """All radio enumerations on one page -> facts (each enumeration complete or nothing)."""
    out = []
    flat = " ".join(text.split())
    for m in LEAD.finditer(flat):
        start = max(flat.rfind(". ", 0, m.start()), flat.rfind(": ", 0, m.start()))
        lead = flat[start + 1 if start >= 0 else 0:m.end()].strip()
        if re.search(r"(?i)\bsatellites?\b|\bextenders?\b|\badd-on\b", lead) or not re.search(r"(?i)\brouter\b|\bsystem\b", lead):
            continue
        n = WORDS[m[1].lower()]
        rest = flat[m.end():].lstrip()
        if not rest or rest[0] not in BULLET:
            continue
        segs = [s.strip() for s in re.split(rf"[{BULLET}]", rest)[1:]]
        if len(segs) < n:
            continue
        got = [ITEM.match(s) for s in segs[:n]]
        if not all(got) or any(len(re.findall(r"(?i)\bthroughput\b", g[0])) != 1 for g in got):
            continue
        nxt = re.split(r"(?<=[.!?])\s", segs[n], maxsplit=1)[0] if len(segs) > n else ""   # the bullet's first sentence (the segment runs on into body text)
        if len(segs) > n and (ITEM.match(segs[n]) or RADIO.match(segs[n]) or (RADIO_ANY.search(nxt) and not PROSE.match(nxt))):
            continue                                                     # another radio-shaped item (readable or not): not complete
        radios = [({"2.4": "24", "5": "5", "6": "6"}[g[1]], g[2], int(g[4].replace(",", "")), g[0]) for g in got]
        facts = []
        fives = [r for r in radios if r[0] == "5"]
        labels = [r[1] for r in fives]
        if len(fives) == 1 and labels[0] in (None, "1"):
            facts.append(("5", fives[0]))
        elif len(fives) == 2 and (labels == [None, None] or sorted(labels, key=str) == ["1", "2"]):
            order = fives if labels == [None, None] else sorted(fives, key=lambda r: r[1])
            facts += [("5", order[0]), ("5_2", order[1])]
        for b in ("24", "6"):
            one = [r for r in radios if r[0] == b]
            if len(one) == 1:
                facts.append((b, one[0]))
        out += [_f(KEY[b], r[2], r[3], f"{lead} {r[3]}", page) for b, r in facts]
    return out


def rates(doc):
    out = []
    for page in doc.get("pages") or []:
        if page.get("method") == "text_layer":
            out += enumeration(page.get("text", ""), page["n"])
    return T.single(out)
