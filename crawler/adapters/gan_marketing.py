#!/usr/bin/env python3
"""GaN from the maker's own product title (r17 A2-reg). Extractor `gan_marketing@1`.

An overlay on the charger and power-bank maker stores (registry.iter_observations applies it to every parsed page of a source whose category
is chargers or power-banks). The charger row reader already previews a title-derived gen.gan; this extractor is the pinned, separately
allowlistable form. Rules (brief coord-2026-12-04-r17-A2-reg item 3):
  - the page's own marketing_name alias (the maker's product title on the maker's own store) names GaN outright: 'GaN', 'GaN II', 'GaN III',
    'GaNPrime'. value_raw = the literal phrase, locator.label = 'maker product title'.
  - affirmative only: value True, never False; a negated mention (non-GaN, no GaN, GaN-free, without GaN) emits nothing.
  - single-model page only: exactly one key identifier on the page; pages with none or several mint nothing.
  - 'GaN5', 'GaNFast', 'GaN Pro' style tokens that are not one of the four listed phrases are not read.
  - at most one claim per page; pages that already carry a gan_marketing claim are left alone (idempotent).
Marketing copy beyond the title is not in a ParseResult (parsers keep labelled rows only), so only the title is read.
"""
import re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _contract as C  # noqa: E402

ID, VERSION = "gan_marketing", 1
ADAPTER = f"{ID}@{VERSION}"
CATEGORIES = ("chargers", "power-banks")

PHRASE = re.compile(r"(?<![A-Za-z0-9])(GaNPrime|GaN\s?III|GaN\s?II|GaN)(?![A-Za-z0-9])")
NEG = re.compile(r"(?i)(?:\bnon[-\s]?|\bno\s+|\bnot\s+|\bwithout\s+|\bnever\s+)$")
NEG_AFTER = re.compile(r"(?i)^[-\s]?free\b")


def applies(source_id, meta):
    """Maker store sources of the two categories; support-article and CPSC recall sources are not product-title stores."""
    return meta.get("category") in CATEGORIES and not meta.get("legacy") and not re.search(r"support|cpsc", source_id)


def gan_phrase(title):
    """-> the literal affirmative GaN phrase in `title`, or None."""
    for m in PHRASE.finditer(title or ""):
        if NEG.search(title[:m.start()]) or NEG_AFTER.match(title[m.end():]):
            continue
        return m.group(1)
    return None


def apply(res, source_id=None):
    """res: a ParseResult dict (mutated and returned)."""
    keys = [i for i in res.get("identifiers") or [] if i.get("role") == "key"]
    if len(keys) != 1:
        return res
    if any((c.get("method") or {}).get("extractor") == ADAPTER for c in res.get("claims") or []):
        return res
    model = keys[0]["value"]
    for a in res.get("aliases") or []:
        if a.get("kind") != "marketing_name":
            continue
        ph = gan_phrase(a.get("text"))
        if ph:
            src = (res.get("claims") or [{}])[0].get("observed_at") or ""
            c = C.claim(model, "gen.gan", True, None, ph, "s1", ADAPTER, "adapter", src, locator={"model_code": model, "label": "maker product title"},
                        quote=f"the maker's own product title names {ph}: {a['text']}")
            res.setdefault("claims", []).append(c)
            break
    return res
