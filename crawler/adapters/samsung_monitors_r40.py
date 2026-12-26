#!/usr/bin/env python3
"""Round-40 (A2-monref 2026-12-25) Samsung US monitor adapter v2. New module (subclass of samsung_monitors v1) so the audited v1 fingerprint does not move.

res.refresh_native ruling (same as BenQ / Dell / ASUS, team/reports/2026-11-26-a2-r10-refresh.md): only from ONE plain refresh figure with no
'Max' / 'up to' / OC / per-input (DP vs HDMI) / per-resolution wording. Here: every Hz-bearing refresh row the page has (Frame Rate, Refresh Rate (Hz),
Refresh Rate) must be exactly '<N>Hz' / '<N> Hz' and agree on N; then res.refresh_native = N (and v1 already wrote res.refresh_max = N).
'Max 144Hz', 'DisplayPort Max 180Hz / HDMI Max 144Hz', '60Hz (DP : Max 120Hz)', 'Max 4K 165Hz / FHD 330 Hz' write no native. Never from model name / panel class.
All v1 claims are kept byte-identical except method.extractor / claim id (the adapter id is part of the claim id).
"""
import hashlib, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import _contract as C
import _run
import samsung_monitors as S

VERSION = 2
ADAPTER = f"{S.ID}@{VERSION}"
PLAIN = re.compile(r"\s*(\d{2,3})\s*Hz\s*", re.I)
LABELS = ("Frame Rate", "Refresh Rate (Hz)", "Refresh Rate")
# Page-wide guard (Codex r40 P2): the stored bundle is the spec API only (no page body), so any overclock / OC wording anywhere in the model's
# spec rows, or any other refresh / frame-rate row outside LABELS that carries a Hz figure, withholds native ('Refresh Rate Optimizor: Yes' is a
# latency feature toggle on 3 stored models, not a rate).
OVER = re.compile(r"(?i)over\s*-?\s*clock|\bOC\b")
OTHER = re.compile(r"(?i)refresh|frame\s*rate")


def retag(c):
    c = dict(c)
    c["method"] = dict(c["method"], extractor=ADAPTER)
    ent = (c.get("locator") or {}).get("model_code")
    c["id"] = "c_" + hashlib.sha256("|".join(map(str, (ent, c["key"], json.dumps(c.get("value")), json.dumps(c.get("conditions")), c["source"], ADAPTER))).encode()).hexdigest()[:16]
    return c


def parse_bundle(snap, b):
    pr = S.parse_bundle(snap, b)
    code, obs = snap.ref.key.upper(), snap.fetched_at
    mdl = next((m for m in b.get("specs") or [] if str(m.get("modelCode", "")).upper() == code), None)
    pr.claims = [retag(c) for c in pr.claims]
    if mdl is None or not pr.claims:
        return pr
    rows, tainted = {}, False
    for g in mdl.get("fullSpecs") or []:
        for x in g.get("specList") or []:
            n = re.sub(r"\s+", " ", x.get("name") or "").strip()
            if OVER.search(n) or OVER.search(str(x.get("value") or "")) or (n not in LABELS and OTHER.search(n) and re.search(r"(?i)\d\s*hz", str(x.get("value") or ""))):
                tainted = True
            if n in LABELS:
                rows.setdefault(n, (g.get("groupName"), re.sub(r"\s+", " ", re.sub(r"<br\s*/?>", "; ", str(x.get("value") or ""))).strip()))
    hz = {l: v for l, (g, v) in rows.items() if re.search(r"(?i)\d\s*hz", v)}
    if hz and not tainted and all(PLAIN.fullmatch(v) for v in hz.values()) and len({int(PLAIN.fullmatch(v)[1]) for v in hz.values()}) == 1:
        lab = next(l for l in LABELS if l in hz)
        z = int(PLAIN.fullmatch(hz[lab])[1])
        q = "; ".join(f"{l}: {v}" for l, v in hz.items())
        c = C.claim(code, "res.refresh_native", z, "Hz", f"{lab}: {hz[lab]}", "s1", ADAPTER, "feed", obs,
                    locator={"model_code": code, "label": f"{rows[lab][0]} > {lab}"}, quote=q)
        pr.claims.append(c)
    return pr


class SamsungMonitors(S.SamsungMonitors):
    version = VERSION

    def parse(self, snap, blobs, profile):
        return parse_bundle(snap, json.loads(blobs.read(snap.snapshot, ".json")))


CLASSES = (SamsungMonitors,)

if __name__ == "__main__":
    _run.main(SamsungMonitors())
