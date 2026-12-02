"""ENERGY STAR pattern coverage under the dataset-documented wildcard (A2-cov r13, transform escover_strict@1). Used by import.py instead of
escover@1 for categories whose category.yaml sets `es_patterns: {source: <ES source id>, wildcard: strict_letter}` (freezers, clothes
washers, clothes dryers). escover.py is imported UNCHANGED (rel/appliances-es-pattern-coverage@2 pins its fingerprint for refrigerators /
dishwashers); this module only replaces apply(). EC.finalize publishes both modules' edges (same es_pattern_edges shape).

Why: the freezer / dryer dataset metadata says "an asterisk (*) represents a letter, and a number symbol (#) a digit", while the same sentence
opens "can be replaced by any letter or digit" (team/reports/2026-11-26-A2-appl2-r12.md). Coordinator ruling (brief coord-2026-11-27-r13,
lane A2-cov): link only if the model matches under the STRICT reading AND is unique under the LOOSE reading, so the edge is right whichever
reading EPA meant.
  strict : '*' = one [A-Z], '#' = one digit, trailing 'R/L' = R or L, every other character literal, whole string
  loose  : '*' = one [A-Z0-9], everything else as strict (= escover@1's reading)
Methods (role basic unless listed):
  es-pattern:listed         the pattern row lists the concrete string verbatim in additional_model_information (wildcards irrelevant)
  es-pattern:strict-unique  exactly ONE pattern of the brand matches under the loose reading, and it also matches under the strict reading
  es-pattern:ambiguous      2+ patterns of the brand match under the loose reading (edge to each that matches)
  es-pattern:loose-only     the only loose match fails the strict reading (a digit where the dataset says '*' = letter)
  es-pattern:undocumented-token   as escover@1 (trailing 'xxx', '/' next to a wildcard): literal-prefix proposal
Only listed and strict-unique are meant to be approvable (rel/appliances-siblings-es-pattern-coverage@1). Coverage, not identity: no merge, no
inheritance, no synthetic SKU, no claim transfer.
"""
import collections, hashlib, re
from pathlib import Path
import escover as EC

ID, VERSION = "escover_strict", 1
TRANSFORM = f"{ID}@{VERSION}"
REL, PATTERN_SCHEME = EC.REL, EC.PATTERN_SCHEME
METHODS_APPROVABLE = ("es-pattern:listed", "es-pattern:strict-unique")


def fingerprint():
    """This file plus escover.py (whose loose_stem / _key / finalize this transform depends on)."""
    h = hashlib.sha256()
    for p in (Path(__file__), Path(EC.__file__)):
        h.update(p.name.encode() + b"\0" + p.read_bytes() + b"\0")
    return "sha256:" + h.hexdigest()[:20]


def pattern_rx(pat, star):
    """-> compiled full-string regex with '*' = `star`, or None for a placeholder nobody defined (same rules as escover.pattern_rx)."""
    p = re.sub(r"\s+", "", pat).upper()
    tail = ""
    if re.search(r"[RL]/[LR]$", p):
        p, tail = p[:-3], "[RL]"
    if "/" in p and re.search(r"/\*|\*/", p):
        return None
    if re.search(r"x{3,}$", re.sub(r"\s+", "", pat)):
        return None
    body = "".join(star if ch == "*" else r"\d" if ch == "#" else re.escape(ch) for ch in p)
    return re.compile(body + tail + r"\Z")


STRICT, LOOSE = "[A-Z]", "[A-Z0-9]"


def classify(kn, brand_pats):
    """kn = normalised concrete string; brand_pats = [(pattern entity, raw pattern)] -> [(entity, method)] for the wildcard matches."""
    loose = [(p, pk) for p, pk in brand_pats if (rx := pattern_rx(pk, LOOSE)) is not None and rx.match(kn)]
    strict = {id(p) for p, pk in loose if pattern_rx(pk, STRICT).match(kn)}
    if len(loose) == 1:
        p = loose[0][0]
        return [(p, "es-pattern:strict-unique" if id(p) in strict else "es-pattern:loose-only")]
    return [(p, "es-pattern:ambiguous") for p, _ in loose]


def apply(world, stats, parser):
    """After every source: build the coverage edges of one category world (replaces escover.apply for strict_letter categories)."""
    pats = [e for e in world.ents if e.kind == "model" and EC._key(e, PATTERN_SCHEME)]
    concrete = [e for e in world.ents if e.kind == "model" and EC._key(e, "mfr_model") and not EC._key(e, PATTERN_SCHEME)]
    by_brand = collections.defaultdict(list)
    for p in pats:
        by_brand[p.brand].append((p, EC._key(p, PATTERN_SCHEME, raw=True)))
    listed = collections.defaultdict(set)
    for p in pats:
        for text, kind in p.aliases.items():
            if kind == "model_variant":
                listed[(p.brand, re.sub(r"\s+", "", text).upper())].add(p)
    stats["es_pattern_entities"] += len(pats)
    for e in concrete:
        kn = re.sub(r"\s+", "", EC._key(e, "mfr_model")).upper()
        edges = [(p, "listed", "es-pattern:listed") for p in sorted(listed.get((e.brand, kn), ()), key=lambda x: EC._key(x, PATTERN_SCHEME))]
        brand_pats = by_brand.get(e.brand, [])
        for p, m in classify(kn, brand_pats):
            if not any(x[0] is p for x in edges):
                edges.append((p, "basic", m))
        for p, pk in brand_pats:
            if pattern_rx(pk, LOOSE) is None and len(EC.loose_stem(pk)) >= 4 and kn.startswith(EC.loose_stem(pk)) \
                    and not any(x[0] is p for x in edges):
                edges.append((p, "basic", "es-pattern:undocumented-token"))
        if edges:
            e.__dict__["es_pattern_edges"] = [{"target": p, "role": role, "method": m, "parser": f"{parser}+{TRANSFORM}"} for p, role, m in edges]
            for _, _, m in edges:
                stats["es_pattern_edges:" + m] += 1
