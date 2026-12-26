"""Document claims r3 (2026-11-25): TV / router / laptop spec-sheet rows -> entities. Transform `docspec-attach-r3@2` (r6: router@2), extractors
`docspec-tv@1`, `docspec-router@2`, `docspec-laptop@1` (crawler/adapters/_docspec_{tv,router,laptop}.py). Called by scripts/import.py right
after docspec_attach.apply (same inputs: raw/_documents/discovery.json, snapshots.jsonl, text/<sha>.json; nothing from the network).

Why a separate transform and not a hook inside docspec_attach.py: docspec-attach@2 is fingerprint-pinned by the approved
claim/document-spec-r2@2 (its fingerprint hashes docspec_attach.py itself), so any edit there drifts that policy under --strict-parsers and
would need a reissue (pending) that withholds today's accepted SSD/monitor claims until approval. This module reuses its helpers unchanged.

Identity (review 6 rules, same as docspec-attach@2): a document attaches only along a verified linking edge (DA.edges_of / edge_verified:
the page URL equals the entity's own observation), only when the document text quotes one of that entity's own mfr_model / mfr_sku (or its
6+ char base SKU, DS.named), and never when it also names an identifier of a same-brand catalogued entity that is NOT observed on any of its
linking pages (multi_model_other_page; no sibling bypass). The quoted identifiers ride on every claim as locator.identifiers; conditions carry the docattach@2 identity trust
(text_layer, document scope, exact or model_only when only the base SKU is printed). Facts are
single spanning cells (per-size / per-column cells are never read, see _docspec_tv), so they hold for every model the document names.
Affirmative only; text layer only.

r6 (docspec-attach-r3@2, router documents only; TV / laptop binding unchanged):
  - only datasheet / spec_sheet documents are read for routers (user manuals and QSGs cover model families and are skipped);
  - multi-model sheets bind row-scoped: when the document also names another catalogued same-brand entity (even one linked from the same
    page, which @1 let through at document scope), a fact attaches only if its own row (docspec-router@2 `row`: the bullet item / cell
    group it was read from) quotes this entity's identifier and no sibling's. Such claims carry identity_scope=row.

r44: docspec-attach-r3@4 = @3 + docspec-router-um@2 (follow-bullet radio check anchored to the bullet start; nothing else changes).

r43 (docspec-attach-r3@3, A2-ngdoc; rulings team/briefs/coord-2026-12-25-r41-A2-ngdoc-scoping.md): router user manuals (kind `manual`) are
read, by the separate extractor docspec-router-um@1 (crawler/adapters/_docspec_routerum.py) and for the per-radio rate keys only
(UM_KEYS). Datasheet / spec sheet reading and every TV / laptop path are byte-for-byte the @2 behaviour. A manual binds:
  - only along a verified linking edge (found_on = the entity's own page), exactly as @2;
  - only when it is a series document for the entity (series_ok): every same-brand model token the text names (a token whose letter prefix
    is the prefix of some catalogued same-brand mfr_model, e.g. RBE / RBK / RS) shares one series stem (letters + first two digits:
    RBE771 / RBE770 -> RBE77) and that stem is the entity's own (RBE773 -> RBE77; RBE973SB -> RBE97). A manual naming any out-of-series
    same-brand token binds nobody;
  - only to a system entity (unit_role, coordinator ruling r43): the radio list is the mesh SYSTEM's, so an entity whose own page title is an
    add-on satellite / extender gets nothing, and one whose title names neither a satellite nor a system / router / pack gets nothing;
  - multi_model_other_page unchanged (a catalogued same-brand entity named in the text and not linked from the document's pages blocks);
  - an entity whose own mfr_model / mfr_sku is quoted keeps identity=text_layer (exact / model_only, as @2); a kit that the series names
    only through its stem gets identity=series_document, identity_variant=series, locator.identifiers = the series tokens printed, and
    locator.linked_from (as every claim). No row scoping for manuals: the radio sentences describe the series' radios and name no model.
"""
import hashlib, json, sys
from collections import Counter
from pathlib import Path

CODE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CODE / "crawler" / "adapters"))
sys.path.insert(0, str(CODE / "scripts"))
import _docspec_tv as TV  # noqa: E402
import _docspec_router as RT  # noqa: E402
import _docspec_laptop as LP  # noqa: E402
import _docspec_routerum as UM  # noqa: E402
import re  # noqa: E402
import docattach as DA  # noqa: E402
import docspec_attach as DS  # noqa: E402

TRANSFORM = "docspec-attach-r3@4"
SOURCE_ID = DA.SOURCE_ID
KEYS = {
    "tvs": {"hdmi.count", "hdmi.earc", "hdmi.has_4k120", "hdmi.ports_4k120", "refresh.native_hz", "panel.backlight", "panel.lcd_type",
            "vrr.supported"},
    "routers": {"wifi.generation", "wifi.band_count", "wifi.has_6ghz", "port.lan_count", "port.wan_speed_mbps", "port.lan_max_mbps",
                "hw.cpu_cores", "hw.cpu_ghz", "hw.soc_vendor"},
    "laptops": {"mem.soldered", "mem.slots", "mem.max", "pwr.max_pd_in"},
}
PARSERS = {"tvs": (TV, TV.tv), "routers": (RT, RT.router), "laptops": (LP, LP.laptop)}
KINDS = {"routers": {"datasheet", "spec_sheet"}}          # r6: categories whose documents are read only for these kinds
ROW_SCOPED = {"routers"}                                  # r6: multi-model sheets bind row-scoped
MANUALS = {"routers": (UM, UM.rates)}                     # r43: user manuals, per-radio rate sentences only, series binding
UM_KEYS = {"routers": {"wifi.rate_24_mbps", "wifi.rate_5_mbps", "wifi.rate_5_2_mbps", "wifi.rate_6_mbps"}}
TOKEN = re.compile(r"(?<![A-Za-z0-9])([A-Za-z]{2,5})(\d{2,4})([A-Za-z]{0,3})(?![A-Za-z0-9])")    # Codex r43 P2-1: any case, '-'-prefixed too


def extractor(cat, manual=False):
    m = (MANUALS if manual else PARSERS)[cat][0]
    return f"{m.NAME}@{m.VERSION}"


def stem(v):
    """Series stem of a model token: letters + first two digits ('RBE773' -> 'RBE77', 'RBE973SB' -> 'RBE97'); None when not that shape."""
    m = re.match(r"^([A-Z]{2,5})(\d{2})\d{0,2}[A-Z]{0,3}$", str(v).upper())
    return m[1] + m[2] if m else None


def unit_role(e):
    """r43 coordinator ruling (2026-12-26): role of the entity's own page, from its stored title (e.name) only -> 'satellite' (add-on satellite /
    extender page), 'system' (a mesh system / router system / router / N-pack page) or None (undetermined: nothing is emitted)."""
    t = e.name or ""
    if re.search(r"(?i)\bsatellites?\b|\bextenders?\b|\badd-?on\b", t):
        return "satellite"
    if re.search(r"(?i)\bmesh\s+(?:router\s+)?system\b|\b\d-pack\b|\b\d\s+pack\b|\brouter\b", t):
        return "system"
    return None


def series_ok(e, w, text):
    """r43 ruling 1(b): -> the series tokens printed when every same-brand model token in the text shares the entity's own stem, else None."""
    prefixes = {re.match(r"^[A-Z]+", v)[0] for o in w.ents if o.brand == e.brand for v in DA.model_values(o) if re.match(r"^[A-Z]+", v)}
    toks = sorted({m[0].upper() for m in TOKEN.finditer(text) if m[1].upper() in prefixes})
    own = {stem(v) for v in DA.model_values(e)} - {None}
    if not toks or not own or {stem(t) for t in toks} - own or len({stem(t) for t in toks}) != 1:
        return None
    return toks


def fingerprint():
    h = hashlib.sha256()
    for p in (Path(__file__), CODE / "crawler/adapters/_docspec_tv.py", CODE / "crawler/adapters/_docspec_router.py",
              CODE / "crawler/adapters/_docspec_laptop.py", CODE / "scripts/docspec_attach.py", CODE / "scripts/docattach.py",
              CODE / "crawler/adapters/_docspec_routerum.py"):
        h.update(p.name.encode() + b"\0" + p.read_bytes() + b"\0")
    return "sha256:" + h.hexdigest()[:20]


def parsed(d, sha, cat, fp, manual=False):
    h = sha.split(":", 1)[-1]
    cp = d / "parsed-spec" / f"{h}.r3.{cat}{'.um' if manual else ''}.json"
    if cp.exists():
        try:
            c = json.loads(cp.read_text())
            if c.get("fingerprint") == fp:
                return c["result"]
        except ValueError:
            pass
    tp = d / "text" / f"{h}.json"
    if not tp.exists():
        return None
    doc = json.loads(tp.read_text())
    res = {"facts": (MANUALS if manual else PARSERS)[cat][1](doc), "text": "\n".join(p.get("text", "") for p in doc["pages"] if p.get("method") == "text_layer")}
    cp.parent.mkdir(parents=True, exist_ok=True)
    tmp = cp.with_suffix(".tmp"); tmp.write_text(json.dumps({"fingerprint": fp, "result": res})); tmp.replace(cp)
    return res


def claim(f, cat, dkind, url, ident, exact, scope="document", series=False, manual=False):
    return {"key": f["key"], "status": "known", "kind": "official", "value": f["value"], "unit": None, "raw": f["raw"], "quote": f["quote"],
            "conditions": {"document_kind": dkind, "identity": "series_document" if series else "text_layer", "identity_scope": scope,
                           "identity_variant": "series" if series else "exact" if exact else "model_only"},
            "locator": {"pdf_page": f["page"], "document": url, "identifiers": ident},
            "method": {"stage": "pdf_text", "extractor": extractor(cat, manual)}, "review": {"state": "candidate"}}


def apply(worlds, events, stats, root=None):
    docs, latest, d = DA._load_docs(root)
    fp = fingerprint()
    by_obs = {}
    for cat, w in worlds.items():
        if cat in KEYS:
            for e in w.ents:
                for ob in e.obs:
                    by_obs.setdefault((cat, ob[0], ob[1]), []).append(e)
    st = Counter()
    for doc in docs:
        cats = [c for c in doc.get("categories") or [] if c in KEYS and c in worlds]
        if not cats or doc.get("decision") != "fetch":
            continue
        rec = latest.get(doc["norm_url"])
        if rec is None:
            st["r3_docs_not_fetched"] += 1
            continue
        for cat in cats:
            manual = cat in MANUALS and doc.get("kind") == "manual"           # r43: series user manual, rate sentences only
            if cat in KINDS and doc.get("kind") not in KINDS[cat] and not manual:
                st[f"r3_kind_skipped:{cat}"] += 1
                continue
            res = parsed(d, rec["snapshot"], cat, fp, manual)
            if res is None:
                st["r3_docs_not_extracted"] += 1
                continue
            st[f"r3_docs_parsed:{cat}{':manual' if manual else ''}"] += 1
            if not res["facts"]:
                continue
            text, w = res["text"], worlds[cat]
            linked = [x for x in doc["found_on"] if x.get("category") == cat and x.get("source_id")]
            local = {id(e) for x in linked for e in by_obs.get((cat, x["source_id"], x["ref"]), [])}
            for _, e, fs in DA.edges_of(doc, [cat], by_obs).values():
                mine = DS.named(e, text)
                ob = (SOURCE_ID, doc["norm_url"], rec["snapshot"])
                series = False
                if manual:                                 # r43 ruling 1: a manual binds only as a series document of this entity's own stem
                    r = unit_role(e)
                    if r != "system":                      # r43 coordinator ruling: system radio list, never a per-unit satellite rate
                        st[f"r3_um_role_{r or 'unknown'}"] += 1
                        continue
                    toks = series_ok(e, w, text)
                    if toks is None:
                        st["r3_um_not_series"] += 1
                        continue
                own = mine                                 # the overlap exemption below covers the entity's own quoted identifiers only
                if manual and not mine:
                    mine, series = toks, True
                if not mine:
                    st["r3_proposal_model_not_named"] += 1
                    continue
                others = sorted({v for o in w.ents if id(o) not in local and o.brand == e.brand
                                 for v in DS.named(o, text) if not any(v in m or m in v for m in own)})
                if others:
                    events.append(("document_proposal", cat, e, w.anchors(e.keys), ob, {"reason": "multi_model_other_page", "url": doc["url"], "others": others[:8]}))
                    st["r3_proposal_multi_model"] += 1
                    continue
                facts = [x for x in res["facts"] if x["key"] in (UM_KEYS if manual else KEYS)[cat]]
                scope = "document"
                if cat in ROW_SCOPED and not manual:
                    sibs = [o for o in w.ents if o is not e and o.brand == e.brand
                            and any(not any(v in m or m in v for m in mine) for v in DS.named(o, text))]
                    if sibs:                       # multi-model sheet: a fact binds only through its own row
                        scope = "row"
                        keep = []
                        for x in facts:
                            row = x.get("row") or x["quote"]
                            if DS.named(e, row) and not any(v for o in sibs for v in DS.named(o, row) if not any(v in m or m in v for m in mine)):
                                keep.append(x)
                        st["r3_row_scoped_dropped"] += len(facts) - len(keep)
                        facts = keep
                if not facts:
                    continue
                edges = 0
                for f in fs:
                    if not DA.edge_verified(e, f):
                        st["r3_edges_unverified"] += 1
                        continue
                    edges += 1
                    DA.add_document(e, doc, f["page_url"])
                    for x in facts:
                        c = claim(x, cat, doc["kind"], doc["url"], mine, bool(set(mine) & set(DA.ident_values(e))), scope, series, manual)
                        snap = DA.edge_source(e, doc, rec, c["locator"]["pdf_page"], f["page_url"])
                        c["locator"]["linked_from"] = f["page_url"]
                        c["observed_at"] = rec.get("fetched_at") or "1970-01-01T00:00:00Z"
                        e.claims.append((c, (SOURCE_ID, doc["norm_url"], snap)))
                        st[f"r3_claims:{cat}:{c['key']}"] += 1
                if not edges:
                    continue
                e.obs.add(ob)
                events.append(("document_attach", cat, e, w.anchors(e.keys), ob, {"url": doc["url"], "identifiers": mine, "claims": len(facts),
                                                                                 "edges": edges, "transform": TRANSFORM,
                                                                                 **({"identity": "series_document"} if series else {})}))
                st["r3_attached"] += 1
    for k, v in st.items():
        stats[k] = stats.get(k, 0) + v
    return st
