#!/usr/bin/env python3
"""Published-detail encoding (A3-slim r13): drop fields that carry a documented default, restore them on read. Lossless.

A profile-driven detail (docs/api/v1/<cat>/products/<id>.json and preview/<cat>/products/<id>.json) is written with
`"defaults": "detail/1"`. In such a record:
  - every specs[key] that lacks one of the SPEC keys has that key's default value (status known, kind official, unit null,
    confidence null, source_scope field). Only the top-level specs map is encoded: conditional[], alternatives[], revisions[].specs are
    written in full.
  - in a TRUSTED record (review_scope "trusted"), a missing top-level RECORD key has its default text (the standard notes / identity
    caveat). Preview deltas carry their own notes and no caveat, so the record table does not apply to them.
detail/2 (r50, current) = detail/1 plus: static files omit the claim ids of every top-level specs[key]. That is NOT a default: decoders leave
`claims` absent. The publisher keeps the ids in a local sidecar (not published) from which build_r2.py restores them for the pack / export.

expand(compact(d)) == strip_claims(d) for every record the publisher emits (compact() refuses a spec that lacks a defaultable key, so an absent key can
never be confused with a default). Readers: expand() here (build_r2.py, corrections.py, tests); docs/app.js + scripts/smoke.mjs carry the
same table (keep the three in step; tests/test_detail_codec.py checks them against this one).
External local reader: ~/projects/bf-deals/specs.py imports this module to decode (an encoding change it cannot read must raise, not
read every value as unknown: 2026-12-01 the unreleased r13 tree silently emptied every bf-deals fact). The table is also published in
manifest.json `detail_defaults` and schemas/public-detail.schema.json.
The 2026-11-27 size cut: these five spec fields were ~35 MiB of the 173.5 MiB live API (454k specs x ~80 bytes).
"""
import hashlib, json

ID = "detail/2"
SPEC = {"status": "known", "kind": "official", "unit": None, "confidence": None, "source_scope": "field"}
RECORD = {
    "notes": "Values are manufacturer-published claims accepted by a recorded decision (data/decisions: ledger or versioned policy).",
    "identity_caveat": "Identity from manufacturer identifiers; links shown are approved (source-stated or human-reviewed).",
}
OMITTED = {"claims": "claims omitted in static files; available in export"}
SIDECAR = "detail-claims.json"     # beside the store (state/): {"<cat>/products/<id>.json": {sha256, claims: {key: [ids]}}}
TABLE = {"detail/1": {"spec": SPEC, "record": RECORD}, ID: {"spec": SPEC, "record": RECORD, "omitted": OMITTED}}


def claims_digest(claim_map):
    """Commitment to the whole sidecar (every file hash + every omitted claim id), published as manifest.json release.claims_sha256 by the
    same run that writes the sidecar: build_r2.py refuses a sidecar from another run or with edited/emptied claims even where the static
    bytes are identical (Codex r50 P2)."""
    return hashlib.sha256(json.dumps(claim_map, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def strip_claims(d):
    """Full detail without the top-level specs' claim ids (input untouched): what a static detail/2 file decodes to."""
    if not isinstance(d.get("specs"), dict):
        return d
    return dict(d, specs={k: {f: x for f, x in s.items() if f != "claims"} for k, s in d["specs"].items()})


def _same(a, b):
    return type(a) is type(b) and a == b       # True != 1, 0 != False: a bool never stands in for a number default


def compact(d):
    """Full published detail -> encoded copy (input untouched). Key order of what remains is preserved (byte stability)."""
    if "defaults" in d:
        raise ValueError(f"{d.get('id')}: already encoded")
    rec = RECORD if d.get("review_scope") == "trusted" else {}
    out = {}
    for k, v in d.items():
        if k in rec and _same(v, rec[k]):
            continue
        if k == "specs" and isinstance(v, dict):
            sp = {}
            for key, s in v.items():
                miss = [f for f in SPEC if f not in s]
                if miss:
                    raise ValueError(f"{d.get('id')}/{key}: spec lacks {miss}; an absent key would decode as its default")
                sp[key] = {f: x for f, x in s.items() if f not in OMITTED and not (f in SPEC and _same(x, SPEC[f]))}
            v = sp
        out[k] = v
    missing = [k for k in rec if k not in d]
    if missing:
        raise ValueError(f"{d.get('id')}: record lacks {missing}; an absent key would decode as its default")
    out["defaults"] = ID
    return out


def expand(d):
    """Encoded detail -> full detail (new dict). Records without `defaults` (legacy v0, fixtures, already expanded) are returned as-is."""
    if not isinstance(d, dict) or "defaults" not in d:
        return d
    t = TABLE.get(d["defaults"])
    if t is None:
        raise ValueError(f"{d.get('id')}: unknown detail encoding {d['defaults']!r}")
    out = {}
    for k, v in d.items():
        if k == "defaults":
            continue
        if k == "specs" and isinstance(v, dict):
            v = {key: _expand_spec(s, t["spec"]) for key, s in v.items()}
        out[k] = v
    if out.get("review_scope") == "trusted":
        for k, v in t["record"].items():
            out.setdefault(k, v)
    return out


def _expand_spec(s, defaults):
    """Restored keys are appended (dict equality ignores order; build_r2 writes the pack with sort_keys, so pack bytes do not move)."""
    full = dict(s)
    for f, v in defaults.items():
        full.setdefault(f, v)
    return full


def load(path):
    with open(path, encoding="utf-8") as f:
        return expand(json.load(f))
