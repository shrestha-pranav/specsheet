#!/usr/bin/env python3
"""SwitchBot US robot-vacuum adapter v1 (contract ARCHITECTURE 15.5), category robot-vacuums. A2-home2 2026-12-01. Source = us.switch-bot.com (Shopify).

Host     : us.switch-bot.com (data/source-policy.yaml: kind maker, crawl agent since 2026-12-01.2; robots.txt read through crawl.Net first: only
           cart / checkout / account / search style paths disallowed). Every GET goes through crawl.Net (robots + Crawl-delay), 1 s delay.
discover : /products.json, product_type 'HOUSEHOLD ROBOT' whose title names a SwitchBot robot (S10, S20, K10+ Pro Combo, K11+, K11+ Pro, K20+ Pro);
           kits, stands, brackets, bundles ('and'/'Combo' cleaning combos are kept only when the title is the robot itself), parts and the cordless
           vacuum are dropped.
fetch    : bundle = product page + /products/<handle>.json (_robovac.fetch_bundle).
parse    : pure. The page's 'Specs' accordion is a PageFly table: <th class=A#><span>label</span></th><th class=B#><span>value</span></th>. Pages that
           have no such table (S10, K10+ Pro Combo, K11+ Pro on 2026-12-01) are absences, never guesses. Read: Size / Product Dimensions (robot body),
           Main Unit Weight / Net Weight (robot), Charging station weight (dock; K20+ Pro "Mobile Base Weight" is not a dock and is not read), Suction Power (kPa or Pa), Battery / Battery Capacity (mAh),
           Navigation / Navigation System. 'Noise Level <= 80 dB' is a bound, not read. Identity: mfr_model = 'SwitchBot <name>' from the title (the
           US store prints no regulatory model code); variant SKUs (UPC-style 810150543414) are configuration aliases.
"""
import re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import _contract as C
import _robovac as RV
import _run

ID, VERSION, SOURCE = "switchbot_robovac", 1, "switchbot-us-robovac"
CATEGORIES = {"robot-vacuums"}
ADAPTER = f"{ID}@{VERSION}"
HOST = "us.switch-bot.com"
NOT = re.compile(r"(?i)\bkit\b|stand|bracket|series|cordless|bundle|\band\b|brush|filter|mop|dust|water|solution|parts?|replacement|cleaning combo")


def model_of(p):
    t = RV.text(p.get("title", ""))
    if p.get("product_type") != "HOUSEHOLD ROBOT" or not RV.skus(p) or NOT.search(t) or not re.match(r"(?i)switchbot\b", t):
        return None
    t = re.sub(r"(?i)^switchbot\s+(floor cleaning robot\s+|robot vacuum\s+)?", "", t).strip()
    return t if re.match(r"(?i)[SK]\d{2}", t) and len(t) <= 30 else None


class SwitchbotRobovac:
    id, version, source_id, categories = ID, VERSION, SOURCE, CATEGORIES

    def __init__(self):
        self.store = C.BlobStore(SOURCE)

    def discover(self, checkpoint, net):
        ps, stop = RV.catalogue(net, HOST)
        refs = RV.refs_from_groups(SOURCE, HOST, RV.group(ps, model_of, lambda p: 0, conflicts := []))
        return C.Discovery(refs, stop is None, stop, {"products": len(ps), "models": len(refs), "identity_conflicts": conflicts})

    def fetch(self, ref, prior, net):
        return RV.fetch_bundle(self.store, ADAPTER, ref, net)

    def parse(self, snap, blobs, profile):
        return parse_bundle(snap, RV.read_bundle(blobs, snap))


def spec_rows(h):
    out = {}
    for a, b in re.findall(r'<th class="A\d+"><span>(.*?)</span></th><th class="B\d+"><span>(.*?)</span></th>', h or "", re.S):
        out.setdefault(RV.text(a), RV.text(b))
    return out


def parse_bundle(snap, b):
    pr = C.ParseResult()
    pr.sources = [{"id": "s1", "url": snap.ref.url, "snapshot": snap.snapshot, "tier": "manufacturer", "title": "SwitchBot US product page " + snap.ref.key}]
    prods = b.get("products") or []
    canon = next((p for p in prods if snap.ref.url.endswith("/" + p.get("handle", ""))), prods[0] if prods else None)
    name = model_of(canon) if canon else None
    if not name:
        pr.absences.append({"key": "*", "reason": "no robot-vacuum product JSON in bundle", "source": "s1"})
        return pr
    full = "SwitchBot " + name
    pr.identifiers.append(RV.ident("mfr_model", RV.plus(full), "model", "switchbot", raw=full, series=name[0].upper()))
    pr.aliases.append({"text": full, "kind": "marketing_name"})
    prods, quarantined = RV.corroborate(prods, canon, model_of)
    RV.variant_idents(pr, prods, "switchbot", RV.plus(full), lambda s: s)
    rows = spec_rows(b.get("html") or "")

    def add(k, v, raw, label, cond=None):
        RV.add(pr, ADAPTER, snap, full, k, v, raw, label, cond)
    if not rows:
        pr.absences.append({"key": "*", "reason": "no Specs table on the page", "source": "s1"})
    used = set()
    for lab, v in rows.items():
        l, hit = lab.lower(), True
        if l in ("size", "product dimensions") and (d := RV.dims_mm(v)):
            d = RV.robot_dims(d)
            add("phys.robot_dimensions", d, v, lab); add("phys.robot_height_mm", RV.robot_height(d), v, lab)
        elif l in ("main unit weight", "net weight"):
            add("phys.robot_weight_g", RV.robot_weight(RV.weight_g(v)), v, lab)
        elif l == "charging station" and RV.weight_g(v):
            add("phys.dock_weight_g", RV.weight_g(v), v, lab)
        elif l in ("suction power", "max suction power"):
            add("clean.suction_pa", RV.pa(v), v, lab, {"claim_basis": "mfr_unstated"})
        elif l in ("battery", "battery capacity"):
            add("bat.capacity_mah", RV.mah(v), v, lab)
        elif l in ("navigation", "navigation system"):
            add("nav.type", RV.navigation(v), v, lab)
        else:
            hit = False
        if hit:
            used.add(lab)
    pr.fingerprints = {"raw": snap.snapshot, "labels": sorted(rows), "members": [p.get("handle") for p in prods], "quarantined_members": quarantined,
                       "unmapped": {k: v[:100] for k, v in rows.items() if k not in used}}
    return pr


if __name__ == "__main__":
    _run.main(SwitchbotRobovac())
