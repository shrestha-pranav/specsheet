Reading additional input from stdin...
OpenAI Codex v0.164.0
--------
workdir: /home/pranavsh/projects/specsheet
model: gpt-6.1-sol
provider: openai
approval: on-request
sandbox: read-only
reasoning effort: none
reasoning summaries: none
session id: 01a28cad-312d-76c1-8fde-d8c0df415590
--------
user
Review this uncommitted diff in the specsheet repo (git diff). It makes scripts/import.py add_src carry sources[].linked_from so document_host sources (NETGEAR EOS CSV on assets.contentstack.io, adapter crawler/adapters/router_eol.py) get a source_links row (consumer ~line 1336) and pass source policy (data/source-policy*). Check correctness, any other adapter whose sources[] carry linked_from that would now change tier/publication unexpectedly, the setdefault-by-snapshot keying, and the test. Report P1/P2/P3 findings tersely, file:line.
warning: Configured value for `windows.sandbox` is disallowed by requirements; falling back to required value Some(Elevated). Details: invalid value for `windows.sandbox`: `None` is not in the allowed set [Elevated] (set by enterprise-managed requirements Baseline (regulated-workspace-default-fallback))
warning: Configured value for `approval_policy` is disallowed by requirements; falling back to required value OnRequest. Details: invalid value for `approval_policy`: `Never` is not in the allowed set [OnRequest, UnlessTrusted] (set by enterprise-managed requirements Baseline (regulated-workspace-default-fallback))
warning: Configured value for `windows.sandbox` is disallowed by requirements; falling back to required value Some(Elevated). Details: invalid value for `windows.sandbox`: `None` is not in the allowed set [Elevated] (set by enterprise-managed requirements Baseline (regulated-workspace-default-fallback))
codex
I’ll review the diff, trace source policy and snapshot deduplication, and check adapters that emit `sources[].linked_from`.
exec
/bin/bash -lc 'git diff -- scripts/import.py crawler/adapters/router_eol.py data/source-policy*; git status --short' in /home/pranavsh/projects/specsheet
 succeeded in 153ms:
diff --git a/scripts/import.py b/scripts/import.py
index 740d2d9f3..04090d8fb 100644
--- a/scripts/import.py
+++ b/scripts/import.py
@@ -178,7 +178,8 @@ def add_ident(e, i, role=None, level=None):
 def add_src(e, pr, rec, sid="s1"):
     s = next((x for x in pr["sources"] if x["id"] == sid), None) or {"id": sid, "url": rec["url"], "tier": "manufacturer"}
     e.srcs.setdefault(rec["snapshot"], {"url": s["url"], "tier": s.get("tier", "manufacturer"), "label": s.get("label") or s.get("title"),
-                                       "snapshot": rec["snapshot"], "retrieved_at": rec.get("fetched_at")})
+                                       "snapshot": rec["snapshot"], "retrieved_at": rec.get("fetched_at"),
+                                       **({"linked_from": s["linked_from"]} if s.get("linked_from") else {})})   # r23: document_host edge -> source_links
 
 
 def mark_delisted(worlds, listing, seen=None):
 M scripts/import.py
 M tests/test_a2_router_r22.py
?? reviews/2026-12-18-codex-review-r23.md
?? team/briefs/coord-2026-12-18-r23-A2-netgear.md
?? team/reports/2026-12-18-A2-netgear-r23.md

exec
/bin/bash -lc "rg --files -g AGENTS.md -g '*source*policy*' -g '*import*test*' -g '*test*import*'" in /home/pranavsh/projects/specsheet
 succeeded in 126ms:
data/source-policy.yaml
scripts/source_policy.py
tests/test_source_policy.py

exec
/bin/bash -lc "git diff; rg --files -g AGENTS.md -g '"'!node_modules'"' /home/pranavsh/projects 2>/dev/null | head -60" in /home/pranavsh/projects/specsheet
 succeeded in 374ms:
diff --git a/scripts/import.py b/scripts/import.py
index 740d2d9f3..04090d8fb 100644
--- a/scripts/import.py
+++ b/scripts/import.py
@@ -178,7 +178,8 @@ def add_ident(e, i, role=None, level=None):
 def add_src(e, pr, rec, sid="s1"):
     s = next((x for x in pr["sources"] if x["id"] == sid), None) or {"id": sid, "url": rec["url"], "tier": "manufacturer"}
     e.srcs.setdefault(rec["snapshot"], {"url": s["url"], "tier": s.get("tier", "manufacturer"), "label": s.get("label") or s.get("title"),
-                                       "snapshot": rec["snapshot"], "retrieved_at": rec.get("fetched_at")})
+                                       "snapshot": rec["snapshot"], "retrieved_at": rec.get("fetched_at"),
+                                       **({"linked_from": s["linked_from"]} if s.get("linked_from") else {})})   # r23: document_host edge -> source_links
 
 
 def mark_delisted(worlds, listing, seen=None):
diff --git a/tests/test_a2_router_r22.py b/tests/test_a2_router_r22.py
index c93aa86b2..d63b903af 100644
--- a/tests/test_a2_router_r22.py
+++ b/tests/test_a2_router_r22.py
@@ -64,6 +64,18 @@ class T(unittest.TestCase):
             self.assertNotIn("http", str(c.get("value")) + c["raw"])
         self.assertNotIn("linked_from", R.parse_bundle(snap(), {"maker": "glinet", "brand": "gl_inet", "model": "GL-AR750", "rows": [list(R.gl_rows(GL)[1])]}).sources[0])
 
+    def test_add_src_keeps_linked_from(self):      # r23 root cause: import.add_src dropped sources[].linked_from -> no source_links row -> withheld
+        import importlib.util
+        sp = importlib.util.spec_from_file_location("imp_r23", CODE / "scripts" / "import.py")
+        m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
+        class E: srcs = {}
+        rec = {"snapshot": "sha256:ab", "url": "https://x/doc", "fetched_at": "t"}
+        pr = {"sources": [{"id": "s1", "url": "https://x/doc", "tier": "manufacturer", "linked_from": R.NG_PAGE}]}
+        e = E(); e.srcs = {}; m.add_src(e, pr, rec)
+        self.assertEqual(e.srcs["sha256:ab"]["linked_from"], R.NG_PAGE)
+        e2 = E(); e2.srcs = {}; m.add_src(e2, {"sources": [{"id": "s1", "url": "https://x/doc"}]}, rec)
+        self.assertNotIn("linked_from", e2.srcs["sha256:ab"])
+
 
 if __name__ == "__main__":
     unittest.main()
/home/pranavsh/projects/xpadneo/misc/AGENTS.md
/home/pranavsh/projects/xpadneo/lib/AGENTS.md
/home/pranavsh/projects/xpadneo/hid-xpadneo/src/xpadneo/AGENTS.md
/home/pranavsh/projects/xpadneo/hid-xpadneo/src/AGENTS.md
/home/pranavsh/projects/xpadneo/hid-xpadneo/AGENTS.md
/home/pranavsh/projects/xpadneo/docs/licensing/AGENTS.md
/home/pranavsh/projects/xpadneo/docs/descriptors/AGENTS.md
/home/pranavsh/projects/xpadneo/docs/AGENTS.md
/home/pranavsh/projects/xpadneo/docs/heuristics/AGENTS.md
/home/pranavsh/projects/xpadneo/docs/reports/AGENTS.md
/home/pranavsh/projects/xpadneo/AGENTS.md

exec
/bin/bash -lc "rg -n 'linked_from|def add_src|source_links|document_host' scripts/import.py crawler/adapters data/source-policy* scripts/source_policy.py tests/test_a2_router_r22.py" in /home/pranavsh/projects/specsheet
 succeeded in 126ms:
tests/test_a2_router_r22.py:59:    def test_ng_linked_from_and_url_free(self):
tests/test_a2_router_r22.py:62:        self.assertEqual(pr.sources[0]["linked_from"], R.NG_PAGE)
tests/test_a2_router_r22.py:65:        self.assertNotIn("linked_from", R.parse_bundle(snap(), {"maker": "glinet", "brand": "gl_inet", "model": "GL-AR750", "rows": [list(R.gl_rows(GL)[1])]}).sources[0])
tests/test_a2_router_r22.py:67:    def test_add_src_keeps_linked_from(self):      # r23 root cause: import.add_src dropped sources[].linked_from -> no source_links row -> withheld
tests/test_a2_router_r22.py:73:        pr = {"sources": [{"id": "s1", "url": "https://x/doc", "tier": "manufacturer", "linked_from": R.NG_PAGE}]}
tests/test_a2_router_r22.py:75:        self.assertEqual(e.srcs["sha256:ab"]["linked_from"], R.NG_PAGE)
tests/test_a2_router_r22.py:77:        self.assertNotIn("linked_from", e2.srcs["sha256:ab"])
scripts/source_policy.py:40:KINDS = {"government", "certification", "maker", "retail_or_review", "document_host", "measurement", "crowd"}
scripts/source_policy.py:74:    """A URL that is itself a document (file), never a page: it cannot be an inheritance endpoint for a document_host document."""
scripts/source_policy.py:164:        if s.get("kind") == "document_host" or s.get("inherit") is not None:
scripts/source_policy.py:165:            if s.get("kind") != "document_host" or s.get("inherit") != "linking_page":
scripts/source_policy.py:166:                bad.append(f"{tag}: a document host needs kind: document_host AND inherit: linking_page")
scripts/source_policy.py:168:                bad.append(f"{tag}: document_host flags are the fallback for a document with no linking page and must all be false")
scripts/source_policy.py:170:                bad.append(f"{tag}: document_host takes the linking page's withhold_keys, not its own")
scripts/source_policy.py:232:        """A source reference is a URL, or {url, linked_from} for a document found on a maker page (document_host inheritance)."""
scripts/source_policy.py:234:            return ref.get("url"), ref.get("linked_from")
scripts/source_policy.py:237:    def disposition(self, url, linked_from=None):
scripts/source_policy.py:238:        """Per-host disposition. A host listed as `kind: document_host, inherit: linking_page` (shared CDNs: cdn.shopify.com serves many
scripts/source_policy.py:246:        linked_from = linked_from or lf
scripts/source_policy.py:249:        if s is not None and s.get("kind") == "document_host" and linked_from:
scripts/source_policy.py:250:            ph = host_of(linked_from)
scripts/source_policy.py:252:            if ps is not None and ps.get("kind") == "maker" and ph != h and not is_document_url(linked_from):
scripts/source_policy.py:256:                    base = self.disposition(linked_from)
scripts/source_policy.py:275:    def allowed(self, url, tier, key=None, linked_from=None):
scripts/source_policy.py:276:        d = self.disposition(url, linked_from)
scripts/source_policy.py:380:        return [dict(s, licence_grant=bool(self.disposition(s.get("url"), s.get("linked_from"))["licence_grant"])) for s in sources or []
scripts/source_policy.py:381:                if self.allowed(s.get("url"), tier, linked_from=s.get("linked_from"))]
scripts/source_policy.py:384:        """Document links of a record, one entry per linking edge {url, linked_from}: a document on a document_host inherits from its OWN
scripts/source_policy.py:385:        edge's linking page only (review 6 fix 3: never from the record's first source); an entry without linked_from keeps the host's
scripts/source_policy.py:387:        return [d for d in docs or [] if self.allowed(d.get("url"), tier, linked_from=d.get("linked_from"))]
scripts/source_policy.py:390:        """The record's own page: first source that is neither inherited (via) nor a document (linked_from) nor on a document host."""
scripts/source_policy.py:393:            if not s.get("via") and not s.get("linked_from") and not s.get("evidence") and not (e and e.get("kind") in ("document_host", "crowd")):
scripts/source_policy.py:403:        by = {s["id"]: {"url": s.get("url"), "linked_from": s.get("linked_from")} for s in rec.get("sources") or []}
scripts/source_policy.py:405:            self.note_unlisted({"url": s.get("url"), "linked_from": s.get("linked_from")}, "sources")
scripts/source_policy.py:407:            self.note_unlisted({"url": d.get("url"), "linked_from": d.get("linked_from")}, "documents")
scripts/source_policy.py:419:        if not self.identity_ok(({"url": s.get("url"), "linked_from": s.get("linked_from")} for s in srcs if not s.get("via")), tier):
scripts/source_policy.py:424:        url = {s["id"]: ({"url": s.get("url"), "linked_from": s["linked_from"]} if s.get("linked_from") else s.get("url")) for s in srcs}
data/source-policy.yaml:16:#   kind           government | certification | maker | retail_or_review | document_host | measurement (independent measured
data/source-policy.yaml:24:  - {version: "2026-12-18.1", by: A2-router r22, note: "A2-router r22 (brief coord-2026-12-18-r22-A2-router; robots read 2026-12-18 with the crawler UA before any request). Document hosts for router EOL/EOS lists, kind document_host, inherit linking_page, crawl agent: static.tp-link.com (robots 404 = unrestricted; TP-Link EOS list PDFs linked from tp-link.com/us/support/faq/3562), privacy.tp-link.com (robots 404; TP-Link End-of-Life Policy page), assets.contentstack.io (robots 404; NETGEAR EOS product list CSV linked from netgear.com/about/eos). Terms: parent makers (TP-Link, NETGEAR) already flipped to agent by 2026-12-01.2. Provisional."}
data/source-policy.yaml:36:  - {version: "2026-12-01.6", by: A2-support r15, note: "Coordinator ruling 2026-12-01: salesforce-knowledge-download.s3.us-west-2.amazonaws.com (Anker manual PDFs) human_only -> crawl agent, kind document_host inherit linking_page. Its robots.txt 403 AccessDenied is RFC 9309 unavailable (4xx) = allow; PDFs fetched only when linked from service.anker.com product pages (data/document-hubs.yaml); a 403/challenge on a PDF stops the host. Supersedes the stop recorded in 2026-12-01.5."}
data/source-policy.yaml:62:  - {version: "2026-11-24.8", by: coordinator, note: "Codex review-6 fix 3: images.salsify.com reclassified maker -> document_host (inherit: linking_page); a shared CDN must not carry an unconditional disposition or act as an inheritance endpoint."}
data/source-policy.yaml:64:  - {version: "2026-11-24.6", by: A3 document pipeline, note: "New kind document_host (inherit: linking_page): shared document CDNs carry the disposition of the maker page that linked the document (scripts/source_policy.py disposition(url, linked_from)); their own flags are the all-false fallback for a document with no linking page. Added cdn.shopify.com, cdn.shopifycdn.net and three per-customer CloudFront distributions seen hosting maker manuals (d2211byn0pk9fi, dix7fd4yse9rd, dz02g1kgtiysz). s3.belkin.com added as a Belkin maker host (maker default disposition)."}
data/source-policy.yaml:336:  - {domain: salesforce-knowledge-download.s3.us-west-2.amazonaws.com, match: exact, kind: document_host, inherit: linking_page, credit: "Anker support manual PDFs (S3 bucket, linked from service.anker.com product pages)", free: false, paid: false, licence_grant: false, crawl: agent,
data/source-policy.yaml:358:  - {domain: images.salsify.com, match: exact, kind: document_host, inherit: linking_page, credit: Salsify asset CDN (documents hosted for many makers), free: false, paid: false, licence_grant: false, evidence: {level: fetched, checked: 2026-11-26, refs: [robots.txt 404]}}
data/source-policy.yaml:402:  - {domain: cdn.shopify.com, match: exact, kind: document_host, inherit: linking_page, credit: Shopify file CDN (documents hosted for many makers), free: false, paid: false, licence_grant: false, evidence: {level: fetched, checked: 2026-11-26, refs: ['https://cdn.shopify.com/robots.txt (User-agent * allow)']}}
data/source-policy.yaml:403:  - {domain: cdn.shopifycdn.net, match: exact, kind: document_host, inherit: linking_page, credit: Shopify file CDN (documents hosted for many makers), free: false, paid: false, licence_grant: false, evidence: {level: fetched, checked: 2026-11-26, refs: ['https://cdn.shopifycdn.net/robots.txt (User-agent * allow)']}}
data/source-policy.yaml:404:  - {domain: d2211byn0pk9fi.cloudfront.net, match: exact, kind: document_host, inherit: linking_page, credit: CloudFront distribution hosting maker documents, free: false, paid: false, licence_grant: false, evidence: {level: fetched, checked: 2026-11-26, refs: ['robots.txt 403 S3 AccessDenied XML (missing object, not a WAF)']}}
data/source-policy.yaml:405:  - {domain: dix7fd4yse9rd.cloudfront.net, match: exact, kind: document_host, inherit: linking_page, credit: CloudFront distribution hosting maker documents, free: false, paid: false, licence_grant: false, evidence: {level: fetched, checked: 2026-11-26, refs: ['robots.txt 403 S3 AccessDenied XML (missing object, not a WAF)']}}
data/source-policy.yaml:406:  - {domain: dz02g1kgtiysz.cloudfront.net, match: exact, kind: document_host, inherit: linking_page, credit: CloudFront distribution hosting maker documents, free: false, paid: false, licence_grant: false, evidence: {level: fetched, checked: 2026-11-26, refs: ['robots.txt 403 S3 AccessDenied XML (missing object, not a WAF)']}}
data/source-policy.yaml:621:  - {domain: api-p1.phoenix.razer.com, match: exact, kind: document_host, inherit: linking_page, credit: "Razer product sitemap host (razer.com sitemap index points here)", free: false, paid: false, licence_grant: false, crawl: agent,
data/source-policy.yaml:623:  - {domain: a-us.storyblok.com, match: exact, kind: document_host, inherit: linking_page, credit: "Satechi quick-guide PDFs (Storyblok asset CDN, linked from satechi.com pages)", free: false, paid: false, licence_grant: false, crawl: agent,
data/source-policy.yaml:625:  - {domain: api.reliancecontrols.com, match: exact, kind: document_host, inherit: linking_page, credit: "EcoFlow transfer-switch installation PDF (linked from us.ecoflow.com)", free: false, paid: false, licence_grant: false, crawl: agent,
data/source-policy.yaml:627:  - {domain: media.warrantylife.com, match: exact, kind: document_host, inherit: linking_page, credit: "Belkin warranty-terms PDFs (Warranty Life, linked from belkin.com pages)", free: false, paid: false, licence_grant: false, crawl: agent,
data/source-policy.yaml:629:  - {domain: brochure.belkin.com, match: exact, kind: document_host, inherit: linking_page, credit: "Belkin product brochure / datasheet pages", free: false, paid: false, licence_grant: false, crawl: agent,
data/source-policy.yaml:631:  - {domain: eu.baseus.com, match: exact, kind: document_host, inherit: linking_page, credit: "Baseus EU store (images linked from baseus.com pages)", free: false, paid: false, licence_grant: false, crawl: agent,
data/source-policy.yaml:633:  - {domain: phyn.com, match: exact, kind: document_host, inherit: linking_page, credit: "Phyn (Belkin-owned) site pages and images linked from belkin.com pages", free: false, paid: false, licence_grant: false, crawl: agent,
data/source-policy.yaml:635:  - {domain: www.ecoflow.com, match: exact, kind: document_host, inherit: linking_page, credit: "EcoFlow global site (support pages linked from us.ecoflow.com)", free: false, paid: false, licence_grant: false, crawl: agent,
data/source-policy.yaml:637:  - {domain: www.synaptics.com, match: exact, kind: document_host, inherit: linking_page, credit: "Synaptics DisplayLink downloads page (linked from an Anker page)", free: false, paid: false, licence_grant: false, crawl: agent,
data/source-policy.yaml:651:  - {domain: static.tp-link.com, match: exact, kind: document_host, inherit: linking_page, credit: "TP-Link EOS list documents", categories: [routers], free: false, paid: false, licence_grant: false, crawl: agent,
data/source-policy.yaml:653:  - {domain: privacy.tp-link.com, match: exact, kind: document_host, inherit: linking_page, credit: "TP-Link End-of-Life Policy page", categories: [routers], free: false, paid: false, licence_grant: false, crawl: agent,
data/source-policy.yaml:655:  - {domain: assets.contentstack.io, match: exact, kind: document_host, inherit: linking_page, credit: "NETGEAR EOS product list (CDN asset)", categories: [routers], free: false, paid: false, licence_grant: false, crawl: agent,
scripts/import.py:178:def add_src(e, pr, rec, sid="s1"):
scripts/import.py:182:                                       **({"linked_from": s["linked_from"]} if s.get("linked_from") else {})})   # r23: document_host edge -> source_links
scripts/import.py:754:    e.documents += [dict(d, linked_from=d.get("linked_from") or page) for d in pr.get("documents", [])]
scripts/import.py:957:    CREATE TABLE source_links(entity_id TEXT, sid TEXT, linked_from TEXT);
scripts/import.py:965:    CREATE TABLE documents(entity_id TEXT, url TEXT, kind TEXT, label TEXT, linked_from TEXT);
scripts/import.py:1336:                if s.get("linked_from"):       # document sources: the page the document was linked from (source policy document_host inheritance)
scripts/import.py:1337:                    con.execute("INSERT INTO source_links VALUES (?,?,?)", (e.id, sids[snap], s["linked_from"]))
scripts/import.py:1418:            for d in e.documents:      # one row per linking edge (review 6 fix 3: the document_host policy reads each row's own linked_from)
scripts/import.py:1419:                if (d["url"], d.get("linked_from")) not in seen_d:
scripts/import.py:1420:                    seen_d.add((d["url"], d.get("linked_from")))
scripts/import.py:1421:                    con.execute("INSERT INTO documents VALUES (?,?,?,?,?)", (e.id, d["url"], d.get("kind"), d.get("label"), d.get("linked_from")))
crawler/adapters/samsung_datasheets.py:126:                refs.append(C.Ref(SOURCE, Path(name).stem.lower(), u, {"configs": configs, "linked_from": DOCS_PAGE}))
crawler/adapters/router_eol.py:148:    if maker == "netgear":      # CSV on assets.contentstack.io (document_host): inherit the linking page's disposition (source policy)
crawler/adapters/router_eol.py:149:        pr.sources[0]["linked_from"] = NG_PAGE

exec
/bin/bash -lc "sed -n '1,215p' scripts/import.py; sed -n '680,800p' scripts/import.py; sed -n '1280,1365p' scripts/import.py; cat tests/test_a2_router_r22.py; sed -n '1,205p' crawler/adapters/router_eol.py" in /home/pranavsh/projects/specsheet
 succeeded in 130ms:
#!/usr/bin/env python3
"""raw/ + data/ (decisions, id registry) -> working store state/specsheet.sqlite. ARCHITECTURE 15.4/15.5/15.8.

  python3 -I scripts/import.py [--db PATH] [--data DIR] [--reparse] [--source ID ... --db OTHER] [--seed-ids OLD.sqlite]

The sqlite is a PROJECTION: deleting it and re-running reproduces the same entity ids, links, claims and review states, because
the only other inputs are git-tracked: data/_ids/registry.jsonl (anchor -> id, append-only), data/_ids/tombstones.jsonl,
data/decisions/policies.yaml (versioned auto-accept policies) and data/decisions/ledger.jsonl (human decisions).
--source restricts ingestion and therefore REFUSES to overwrite the default store (write a scratch --db instead).

Identity (scripts/identity.py, review P0-3): matching on scoped keys (scheme, issuer, normalised value, market, level). A package
GTIN is an alias that never merges models/configurations; GTINs are check-digit validated (invalid -> raw alias only); a GTIN on
two unrelated entities is an identity_conflict (excluded from lookup). An observation whose keys hit two existing entities is
quarantined unless the ledger approved that merge. Every mint/attach/quarantine/proposal is an identity_events row.
Links: source-stated hierarchy (PSREF MT/product, ASUS model column, page-listed variants) is approved by policy
rel/source-stated-hierarchy@1; suffix inference (power-strip colour/pack/OEM suffixes) only PROPOSES a relation.
Claims (review P0-2): the full validated claim document is stored (`doc`), plus indexed key/conditions/kind/measurement, the
profile-normalised value (normalize.py; review P1-5) and review_state/decision from the ledger or a policy (decisions.py).
Claim ids are content hashes over stable evidence identity (source id, ref, locator, key, value, unit, conditions, kind,
measurement, extractor name) - not over record-local source tokens or the extractor version.
Regional Lenovo MTMs (review P1-6): every observed MTM is kept in `regional_observations` (+ `coverage`), evidence by reference
(snapshot + MTM in raw/); only US MTMs become published entities for now.
Review 2 (round 4): anchors carry the level (identity.py v2, legacy registry lines migrated by recorded kind; ambiguity, kind changes and
rebind attempts become identity_conflicts rows); policies are content-locked (decisions.py check_lock) and relation rules are checked
against the parser that produced the link; HTML entities in names/aliases/claim literals are decoded once here (dehtml); the meta table
records the release inputs (raw snapshot digest, parser fingerprints, profile/normaliser/code/policy/ledger/registry digests).
"""
import argparse, collections, hashlib, html, json, os, re, sqlite3, sys, time
from pathlib import Path

CODE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CODE / "crawler" / "adapters"))
sys.path.insert(0, str(CODE / "scripts"))
import catmeta  # noqa: E402
ROOT = catmeta.ROOT                  # data root (SPECSHEET_ROOT overrides it for fixture tests)
import jsonschema  # noqa: E402
import yaml  # noqa: E402
import _contract as C  # noqa: E402
import _cpu  # noqa: E402
import _lcell  # noqa: E402
import bundles as B  # noqa: E402
import tvcert as TC  # noqa: E402
import escover as EC  # noqa: E402
import escover_strict as ECS  # noqa: E402
import xwalk as XW  # noqa: E402
import docattach as DA  # noqa: E402
import docspec_attach as DS  # noqa: E402
import docspec_r3 as DS3  # noqa: E402
import docspec_r7tv as DS7  # noqa: E402
import imgattach as IA  # noqa: E402
import hubattach as HA  # noqa: E402
import usbif as UI  # noqa: E402
import corrections as CR  # noqa: E402
import registry  # noqa: E402
import identity as I  # noqa: E402
import normalize as N  # noqa: E402
from decisions import Decisions  # noqa: E402

DB_DEFAULT = ROOT / "state" / "specsheet.sqlite"
COLORS = ["DBL", "HPK", "BK", "GY", "WH", "PK", "TL", "BLK", "WHT"]
COLORS_TL = ["CW", "B", "W"]
PACKS = ["MP2", "MP3", "MP4", "2PK", "3PK", "4PK", "5PK", "6PK", "10PK"]
STAGE_FIX = {"mapping": "table", "html_table": "table", "spec_html": "table", "socrata_json": "feed", "psref_json": "feed", "next_data": "feed"}     # adapter-local stage names -> schema enum


def slug(v):
    return re.sub(r"[^a-z0-9]+", "-", str(v).lower()).strip("-")


def canon(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def canon_cond(c):
    return {k: (sorted(v, key=str) if isinstance(v, list) else v) for k, v in sorted((c or {}).items())}


class Ent:
    def __init__(self, category, kind, brand):
        self.id = None; self.idhint = None; self.category = category; self.kind = kind; self.brand = brand; self.name = None
        self.parent = None; self.family = None
        self.keys = set()        # scoped keys (identity.key tuples)
        self.idents = {}         # (scheme, norm|raw) -> ident dict (published identifiers, key + alias)
        self.aliases = {}
        self.claims = []         # (claim, obs) obs = (source_id, ref, snapshot)
        self.absences = []
        self.srcs = {}           # snapshot -> source dict
        self.extra = {}
        self.lifecycle = None
        self.documents = []
        self.obs = set()
        self.rels = []           # (type, target Ent, method)


class World:
    def __init__(self, category, dec, events, meta=None):
        self.category, self.dec, self.events, self.meta = category, dec, events, meta
        self.brand_names = {}
        self.ents, self.index = [], {}
        self.quarantine = []
        self.deferred = []       # observations whose adapter reported a page/label identity conflict (review 3): resolved after all sources
        self.id_review = []      # (entity, scheme, value, reason) -> identity_conflicts rows once ids exist

    def anchors(self, keys):
        return sorted(I.anchor(self.category, k) for k in keys)

    def get(self, kind, brand, keys, obs):
        """Scoped-key match at this level. Two different hits = conflicting strong identifiers -> quarantine (None)."""
        ks = [k for k in keys if k is not None]
        hits = []
        for k in ks:
            e = self.index.get(k)
            if e is not None and e not in hits:
                hits.append(e)
        if len(hits) > 1:
            allk = set(ks) | {k for h in hits for k in h.keys}
            if self.dec.merge_allowed(self.anchors(allk)):
                for h in hits[1:]:
                    self.merge(hits[0], h, obs)
                hits = hits[:1]
            else:
                q = {"kind": kind, "keys": self.anchors(ks), "hits": [self.anchors(h.keys) for h in hits], "obs": obs}
                self.quarantine.append(q)
                self.events.append(("quarantine", self.category, None, self.anchors(ks), obs, {"hits": q["hits"]}))
                return None
        if hits:
            e = hits[0]
            new = [k for k in ks if k not in e.keys]
            if new:
                self.events.append(("attach_key", self.category, e, self.anchors(new), obs, {}))
        else:
            e = Ent(self.category, kind, brand)
            self.ents.append(e)
            self.events.append(("create", self.category, e, self.anchors(ks), obs, {"kind": kind}))
        for k in ks:
            self.index[k] = e; e.keys.add(k)
        if obs:
            e.obs.add(obs)
        return e

    def merge(self, a, b, obs):
        """Ledger-approved merge only: fold b into a, keep b's attachments (reversible via a split decision + replay)."""
        self.events.append(("merge", self.category, a, self.anchors(b.keys), obs, {}))
        a.keys |= b.keys; a.obs |= b.obs
        for k, v in b.idents.items():
            a.idents.setdefault(k, v)
        a.aliases.update(b.aliases); a.claims += b.claims; a.absences += b.absences
        a.srcs.update(b.srcs); a.documents += b.documents; a.rels += b.rels
        for k, v in b.extra.items():
            a.extra.setdefault(k, v)
        a.parent = a.parent or b.parent; a.family = a.family or b.family; a.name = a.name or b.name
        for k in b.keys:
            self.index[k] = a
        self.ents.remove(b)


def K(scheme, value, brand, level, market=None):
    return I.key(scheme, value, brand, market, level)


def add_ident(e, i, role=None, level=None):
    scheme = i["scheme"]
    nv = I.norm_value(scheme, i["value"], e.brand)
    valid = nv is not None
    d = {"scheme": scheme, "value": nv if valid else str(i["value"]), "value_raw": str(i.get("value_raw", i["value"])),
         "issuer": "GS1" if scheme == "gtin" else (i.get("issuer") or e.brand), "market": i.get("market"),
         "package_level": level or i.get("package_level") or "unverified", "role": (role or i.get("role") or "alias") if valid else "alias",
         "valid": valid}
    if scheme == "gtin":
        d["package_level"] = "package"; d["role"] = "alias"     # a GTIN names a trade item (package), never the model/config
    k = (scheme, d["value"])
    old = e.idents.get(k)
    if old is None or (old["role"] == "alias" and d["role"] == "key"):
        e.idents[k] = d
    return k


def add_src(e, pr, rec, sid="s1"):
    s = next((x for x in pr["sources"] if x["id"] == sid), None) or {"id": sid, "url": rec["url"], "tier": "manufacturer"}
    e.srcs.setdefault(rec["snapshot"], {"url": s["url"], "tier": s.get("tier", "manufacturer"), "label": s.get("label") or s.get("title"),
                                       "snapshot": rec["snapshot"], "retrieved_at": rec.get("fetched_at"),
                                       **({"linked_from": s["linked_from"]} if s.get("linked_from") else {})})   # r23: document_host edge -> source_links


def mark_delisted(worlds, listing, seen=None):
    """r11: an entity every one of whose observations from some discovery source is a ref that source no longer lists keeps its claims
    (the last stored snapshot) and gets extra.listing = {state: delisted, since, sources}. Observations of other sources do not unmark it.
    A re-listed ref stays delisted here until its fresh fetch passed the identity check (crawler/adapters/_run.revalidate, review-11).
    seen: {(source_id, snapshot): fetched_at} -> listing.last_verified = date of the newest stored snapshot behind the delisted claims."""
    n = 0
    for w in worlds.values():
        for e in w.ents:
            by = collections.defaultdict(list)
            for sid, ref, _snap in e.obs:
                if (sid, ref) in listing:
                    by[sid].append(listing[(sid, ref)])
            gone = {sid: max(ds) for sid, ds in by.items() if ds and all(ds)}
            if gone:
                e.extra["listing"] = {"state": "delisted", "since": min(gone.values()), "sources": sorted(gone)}
                lv = [str(seen[(sid, snap)])[:10] for sid, _ref, snap in e.obs if sid in gone and (seen or {}).get((sid, snap))]
                if lv:
                    e.extra["listing"]["last_verified"] = max(lv)
                n += 1
    return n


def mark_delisted_configs(worlds, cfg_gone, seen=None):
    """r14 A3: a configuration the list API stopped giving for a page that IS still listed (asus.discover carry-forward: hints.configs[].delisted_at)
    keeps its record and claims but is not asserted current: extra.listing delisted (-> lifecycle unknown + last_verified, v1_publish.lifecycle_of).
    cfg_gone: {(source_id, PART_NO upper): delisted_at}. Only configuration entities with a mfr_sku key from a source that dropped that part number;
    a fresh list row clears the mark in discovery, so it clears here on the next import."""
    n = 0
    for w in worlds.values():
        for e in w.ents:
            if e.kind != "configuration" or "listing" in e.extra:
                link(rv, "variant_of", e, f"adapter:{sid}"); owners[lab] = rv
        elif sch == "gtin" and last_pkg is not None:
            add_ident(last_pkg, i, role="alias")
        else:
            add_ident(e, i, role="alias")
    by_code = {mi["value"]: e}
    by_rev = {k: v for k, v in owners.items() if v is not e}
    stats["revisions"] += len(by_rev)
    stats["claims_adapter"] += attach_claims(pr, rec, sid, lambda loc: by_rev.get(loc.get("hw_rev")) or by_code.get(loc.get("model_code")) or e, e)
    e.absences += [(a, ob) for a in pr["absences"]]
    stats["models"] += 1
    um = fp.get("unmapped") or {}
    if um and all(isinstance(v, dict) for v in um.values()):     # per-model-code unmapped rows (asus_monitors): this entity's own code only
        um = um.get(mi["value"]) or {}
    for lab in um:
        stats["labels"][(world.category, brand, lab)] += 1
        stats["label_example"].setdefault((world.category, brand, lab), str(um[lab])[:80])
        raw = " | ".join(map(str, um[lab])) if isinstance(um[lab], list) else str(um[lab])     # label-mapping.yaml input (A2 2026-11-24)
        stats["label_values"].setdefault((world.category, brand, lab), []).append((e, raw, ob, rec["fetched_at"]))


def stem_links(world, stats):
    """Cross-source PROPOSALS (never merges): models of one brand whose stems agree but whose normalised keys differ, and whose source sets
    differ -> `possible_match`, status proposed (no policy approves it). Exact normalised matches are already one entity (same scoped key)."""
    cfg = world.meta.get("stem") or {}
    groups = collections.defaultdict(list)
    for e in world.ents:
        if e.kind == "model":
            mk = next((v["value"] for (sch, _), v in sorted(e.idents.items()) if sch == "mfr_model" and v["role"] == "key"), None)
            if mk:
                groups[(e.brand, stem_of(mk, cfg))].append((mk, e))
    for (brand, st), members in sorted(groups.items()):
        if len(members) < 2 or len(st) < 4:
            continue
        members.sort(key=lambda t: t[0])
        for n, (ka, a) in enumerate(members):
            for kb, b in members[n + 1:]:
                sa, sb = getattr(a, "msrc", set()), getattr(b, "msrc", set())
                if sa == sb and len(sa) == 1 and not cfg.get("same_source"):
                    continue      # same single source: colour/market siblings of one maker page set, not a cross-source match
                link(b, "possible_match", a, f"stem:{brand}")
                world.events.append(("propose_relation", world.category, b, [], None, {"type": "possible_match", "stem": st}))
                stats["stem_proposals"] += 1


def do_strip(world, meta, sid, rec, pr, extra, stats):
    brand = meta["brand"]
    ob = obs_of(sid, rec)
    m = next((i for i in pr["identifiers"] if i["scheme"] == "mfr_model"), None)
    if m is None:
        stats["no_model"] += 1
        return
    ids = pr["identifiers"]
    cfgs, model_gtins, last = [], [], None
    for i in ids:
        if i["scheme"] == "mfr_sku" and i.get("package_level") == "configuration":
            cfgs.append([i, []]); last = cfgs[-1]
        elif i["scheme"] == "gtin":
            (last[1] if last is not None else model_gtins).append(i)
    e = world.get("model", brand, [K("mfr_model", m["value"], brand, "model")], ob)     # GTINs are NOT merge keys (package level)
    if e is None:
        return
    e.idhint = e.idhint or f"{brand}-{slug(m['value'])}"
    for i in ids:
        if i["scheme"] == "mfr_sku" and i.get("package_level") == "configuration":
            continue
        if i["scheme"] == "gtin" and cfgs and i not in model_gtins:
            continue
        add_ident(e, i, role="key" if i["scheme"] == "mfr_model" else "alias", level="model" if i["scheme"] == "mfr_model" else None)
    for a in pr["aliases"]:
        e.aliases.setdefault(a["text"], a["kind"])
    e.name = e.name or next((a["text"] for a in pr["aliases"] if a["kind"] == "marketing_name"), None) or m["value"]
    add_src(e, pr, rec)
    page = e.srcs.get(rec["snapshot"], {}).get("url") or rec["url"]      # review 6 fix 3: an adapter's document links carry their own page edge
    e.documents += [dict(d, linked_from=d.get("linked_from") or page) for d in pr.get("documents", [])]
    e.absences += [(a, ob) for a in pr["absences"]]
    if (extra or {}).get("discontinued") or str((pr.get("fingerprints") or {}).get("status", "")).upper() == "DISCONTINUED":    # r20 A2-strip: maker badge (leviton_strips)
        e.lifecycle = "discontinued"
    target = e
    for sku, gts in cfgs:
        ce = world.get("configuration", brand, [K("mfr_sku", sku["value"], brand, "configuration")], ob)
        if ce is None:
            continue
        ce.idhint = ce.idhint or f"{brand}-{slug(sku['value'])}"; ce.name = ce.name or e.name
        link(ce, "configuration_of", e, f"page-variants:{sid}")
        add_ident(ce, sku, role="key", level="configuration"); add_src(ce, pr, rec); ce.aliases.setdefault(e.name, "marketing_name")
        vi = (pr["fingerprints"].get("variants") or {}).get(sku["value"])
        if vi:
            ce.extra["variant"] = {"axis": vi["axis"], "value": vi["value"]}
        for g in gts:
            add_ident(ce, g)
        stats["configs"] += 1
        if (pr["fingerprints"] or {}).get("claims_on") == "configuration":
            target = ce; ce.extra["claims_own_page"] = True
    stats["claims_adapter"] += attach_claims(pr, rec, sid, lambda loc: target, target)
    for lab, raw in (pr["fingerprints"].get("unmapped") or {}).items():
        stats["labels"][(world.category, brand, lab)] += 1
        stats["label_example"].setdefault((world.category, brand, lab), str(raw)[:80])
        stats["label_values"].setdefault((world.category, brand, lab), []).append((e, str(raw), ob, rec["fetched_at"]))


# ----------------------------------------------------------------------------- label mapping (research/<cat>/label-mapping.yaml)
def _n(raw):
    m = re.search(r"-?\d[\d,]*\.?\d*", raw or "")
    if not m:
        return None
    v = float(m.group(0).replace(",", ""))
    return int(v) if v == int(v) else v


def _clean(raw):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", (raw or "").replace("&nbsp;", " "))).strip()


def _dims(raw, order):
    m = re.match(r"\s*([\d.]+)\s*x\s*([\d.]+)\s*x\s*([\d.]+)", raw or "")
    if not m:
        return None
    return dict(zip(order, [float(x) for x in m.groups()]), unit="in")


                    gt[(cat, v)].add(e)
    disputed, conflict_rows = set(), []
    for (cat, v), es in gt.items():
        if len(es) > 1:
            lineage = lambda e: {e.id} | ({e.parent.id} if e.parent else set())
            if any(not (lineage(x) & lineage(y)) for x in es for y in es if x is not y):
                disputed.add((cat, v))
                conflict_rows.append((cat, "gtin", v, json.dumps(sorted(x.id for x in es)), "one GTIN on unrelated entities: review"))
                events.append(("gtin_conflict", cat, None, [f"{cat}|gtin|GS1|{v}|"], None, {"ids": sorted(x.id for x in es)}))

    corr_stats = CR.apply(worlds, events, data)        # D9.2: data/corrections/*.yaml -> correction@1 claims (candidates until a ledger line decides)
    for w in worlds.values():
        B.finalize(w)               # package contents (entity ids now exist)
        TC.finalize(w, dec, {"add_src": add_src, "crosswalks": data / "decisions" / "tv-crosswalks.yaml"})   # r7: decided coverage edges -> allowlisted transfer
        XW.finalize(w, dec, {"add_src": add_src})       # r8: decided same_hardware_as edges -> certification-only transfer
        EC.finalize(w, dec)                             # r11: decided ES pattern coverage edges -> extra.certifications (no transfer)
    # ------------------------------------------------------------------ write
    dbp = Path(a.db); dbp.parent.mkdir(parents=True, exist_ok=True)
    tmp = dbp.with_suffix(".tmp")
    if tmp.exists():
        tmp.unlink()
    con = sqlite3.connect(tmp); schema(con)
    unmapped = collections.Counter(); unmapped_ex = {}
    invalid = collections.Counter(); invalid_ex = {}
    out_counts = collections.defaultdict(collections.Counter)
    review_counts = collections.defaultdict(collections.Counter)
    digest = hashlib.sha256()
    # Display name precedence (r19: the registry's last-listed "Philips Hue (Signify)" had leaked onto Philips monitors / TVs, brand id philips in all):
    # a source of THIS category (registry), then the category's own brand_names (research/<cat>/category.yaml), then the global registry map.
    cat_names = {(m["category"], m["brand"]): m["brand_name"] for m in registry.SOURCES.values()}
    brand_names = {m["brand"]: m["brand_name"] for m in registry.SOURCES.values()}
    for w in worlds.values():
        for b, n in w.brand_names.items():
            brand_names.setdefault(b, n)
    for cat in sorted(worlds):
        w = worlds[cat]
        _, keys, al = profiles[cat]
        U = unitsets[cat]
        single = psref[cat][0]
        for e in sorted(w.ents, key=lambda x: x.id):
            market = "US" if any(v["market"] == "US" for v in e.idents.values()) else None
            con.execute("INSERT INTO entities VALUES (?,?,?,?,?,?,?,?,?,?,?)", (e.id, cat, e.kind, e.brand, cat_names.get((cat, e.brand)) or metas[cat]["brand_names"].get(e.brand) or brand_names.get(e.brand, e.brand), e.name,
                        e.parent.id if e.parent else None, famid(e), e.lifecycle, market, json.dumps(e.extra, sort_keys=True)))
            out_counts[cat][e.kind] += 1
            digest.update(canon(["e", e.id, e.kind, e.parent.id if e.parent else None]).encode())
            for v in e.idents.values():
                con.execute("INSERT INTO identifiers VALUES (?,?,?,?,?,?,?,?,?,?)", (e.id, v["scheme"], v["value"], v["value_raw"], v["issuer"], v["market"],
                            v["package_level"], v["role"], int(v["valid"]), int((cat, v["value"]) in disputed and v["scheme"] == "gtin")))
            for t, k in e.aliases.items():
                con.execute("INSERT INTO aliases VALUES (?,?,?)", (e.id, t, k))
            for ob in sorted(e.obs):
                con.execute("INSERT INTO attachments VALUES (?,?,?,?)", (e.id,) + ob)
            sids = {}
            for snap, s in sorted(e.srcs.items(), key=lambda kv: (kv[1]["url"], kv[0])):
                sids[snap] = f"s{len(sids) + 1}"
                con.execute("INSERT INTO entity_sources VALUES (?,?,?,?,?,?,?)", (e.id, sids[snap], s["url"], s["tier"], s["label"], snap, s["retrieved_at"]))
                if s.get("linked_from"):       # document sources: the page the document was linked from (source policy document_host inheritance)
                    con.execute("INSERT INTO source_links VALUES (?,?,?)", (e.id, sids[snap], s["linked_from"]))
                if s.get("evidence"):          # corrections: the issue that cites this page (E2/E3)
                    con.execute("INSERT INTO source_evidence VALUES (?,?,?)", (e.id, sids[snap], s["evidence"]))
            tier_of = {snap: s["tier"] for snap, s in e.srcs.items()}
            seen, rows = set(), []
            work = list(e.claims)
            states, pdid = {}, {}
            cells = {(c.get("locator") or {}).get("column"): c.get("value") for c, ob in e.claims if ob[0] == "lenovo-psref" and (c.get("locator") or {}).get("column")}
            i = 0
            while i < len(work):
                c, ob = work[i]; i += 1
                sid, ref, snap = ob
                loc = c.get("locator") or {}
                k = c["key"]; mk = k if k in keys else al.get(k)
                if loc.get("column") in single and single[loc["column"]] != mk:
                    if mk is not None:
                        unmapped[(cat, f"{k} -> {single[loc['column']]}")] += 1; unmapped_ex.setdefault((cat, f"{k} -> {single[loc['column']]}"), "adapter key overridden by psref-mapping.yaml: " + loc["column"])
                    mk = single[loc["column"]]
                if mk is None:
                    unmapped[(cat, k)] += 1; unmapped_ex.setdefault((cat, k), (c.get("raw") or "")[:80])
                cid = c.get("_cid") or stable_cid(sid, ref, c, mk or k)
                if cid in seen:
                    continue
                seen.add(cid)
                spec = keys.get(mk) if mk else None
                ok, nv, nx = N.normalise(spec, c, U) if spec else (False, None, {})
                doc = {"id": cid, "key": mk or k, "status": c["status"], "kind": c.get("kind") or "official", "source": sids.get(snap, "s1"),
                       "method": {"stage": STAGE_FIX.get((c.get("method") or {}).get("stage"), (c.get("method") or {}).get("stage") or "adapter"),
                                  "extractor": (c.get("method") or {}).get("extractor") or "unknown@0"},
"""A2-router r22: router EOL/EOS adapter, pure parsers. No network.  python3 -m unittest tests.test_a2_router_r22"""
import sys, unittest
from pathlib import Path

CODE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CODE / "crawler" / "adapters"))
import _contract as C  # noqa: E402
import router_eol as R  # noqa: E402

GL = """<tr><td><a href="/x">GL-MT1300</a></td><td>4.3.25</td><td>Native OpenWrt</td><td>22.03.4</td><td class="td-status">Maintenance</td>
<td>June 9, 2026</td><td>June 8, 2028</td></tr>
<tr><td><a>GL-AR750</a></td><td>4.3.25</td><td>x</td><td>22.03.4</td><td class="td-status">Ended</td><td>N/A</td><td>N/A</td></tr>
<tr><td><a>GL-MT3000</a></td><td>4.9</td><td>x</td><td>21</td><td class="td-status">Active</td><td>N/A</td><td>N/A</td></tr>"""
CSV = """item_number,item_status,model,eos_date,comments
RAX120-100NAS,OBS,RAX120 V2,05-01-2026,The product reached EOS on 01-MAY-2026.  We encourage you
MK73-100NAS,OBS,MK73 V1,01-01-2031,The product is scheduled to reach EOS on 01-JAN-2031. We
RAX5-100PAS,ACT,RAX5 V1,,The product you searched has not yet reached the Last Sale Date
BAD-1,OBS,X,03-04-2026,The product reached EOS on 01-MAY-2026.
"""


def snap(url="https://x/doc"):
    return C.Snapshot("sha256:ab", C.Ref("router-eol", "k", url, {}), 200, "2026-12-18T00:00:00Z", url, {})


class T(unittest.TestCase):
    def test_gl_rows(self):
        r = R.gl_rows(GL)
        self.assertEqual(r[0], ("GL-MT1300", "Maintenance", "2026-06-09", "2028-06-08"))
        self.assertEqual(r[1][2:], (None, None))
        self.assertEqual(len(r), 3)

    def test_gl_claims(self):
        pr = R.parse_bundle(snap(), {"maker": "glinet", "brand": "gl_inet", "model": "GL-MT1300", "rows": [list(R.gl_rows(GL)[0])]})
        self.assertEqual({c["key"]: c["value"] for c in pr.claims}["sup.security_updates_until"], "2028-06-08")
        pr = R.parse_bundle(snap(), {"maker": "glinet", "brand": "gl_inet", "model": "GL-AR750", "rows": [list(R.gl_rows(GL)[1])]})
        self.assertEqual([c["key"] for c in pr.claims], ["sup.eol_policy"])      # Ended, no date: policy text only, never a date

    def test_ng_rows(self):
        r = R.ng_rows(CSV)
        self.assertEqual(r["RAX120-100NAS"][1], "2026-05-01")      # MM-DD-YYYY column cross-checked with the comment
        self.assertEqual(r["MK73-100NAS"][1], "2031-01-01")
        self.assertIsNone(r["RAX5-100PAS"][1])
        self.assertIsNone(r["BAD-1"][1])                              # column and comment disagree: dropped

    def test_ng_claims(self):
        h = {"maker": "netgear", "brand": "netgear", "model": "MK73", "rows": {"MK73-100NAS": ["OBS", "2031-01-01"]}}
        pr = R.parse_bundle(snap(), h)
        self.assertEqual({c["key"]: c["value"] for c in pr.claims}["sup.security_updates_until"], "2031-01-01")
        h["rows"]["MK73-100PAS"] = ["OBS", "2030-01-01"]               # SKUs disagree: nothing written
        self.assertEqual(R.parse_bundle(snap(), h).claims, [])
        h["rows"]["MK73-100PAS"] = ["ACT", None]                      # dated + undated SKU: abstain
        self.assertEqual(R.parse_bundle(snap(), h).claims, [])
        h["rows"]["MK73-100PAS"] = ["OBS", None]                      # dated + invalid date (dropped to None): abstain
        self.assertEqual(R.parse_bundle(snap(), h).claims, [])
        h["rows"]["MK73-100PAS"] = ["OBS", "2031-01-01"]              # all agree: written
        self.assertEqual(len(R.parse_bundle(snap(), h).claims), 2)

    def test_ng_linked_from_and_url_free(self):
        h = {"maker": "netgear", "brand": "netgear", "model": "MK73", "rows": {"MK73-100NAS": ["OBS", "2031-01-01"]}}
        pr = R.parse_bundle(snap(), h)
        self.assertEqual(pr.sources[0]["linked_from"], R.NG_PAGE)
        for c in pr.claims:
            self.assertNotIn("http", str(c.get("value")) + c["raw"])
        self.assertNotIn("linked_from", R.parse_bundle(snap(), {"maker": "glinet", "brand": "gl_inet", "model": "GL-AR750", "rows": [list(R.gl_rows(GL)[1])]}).sources[0])

    def test_add_src_keeps_linked_from(self):      # r23 root cause: import.add_src dropped sources[].linked_from -> no source_links row -> withheld
        import importlib.util
        sp = importlib.util.spec_from_file_location("imp_r23", CODE / "scripts" / "import.py")
        m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
        class E: srcs = {}
        rec = {"snapshot": "sha256:ab", "url": "https://x/doc", "fetched_at": "t"}
        pr = {"sources": [{"id": "s1", "url": "https://x/doc", "tier": "manufacturer", "linked_from": R.NG_PAGE}]}
        e = E(); e.srcs = {}; m.add_src(e, pr, rec)
        self.assertEqual(e.srcs["sha256:ab"]["linked_from"], R.NG_PAGE)
        e2 = E(); e2.srcs = {}; m.add_src(e2, {"sources": [{"id": "s1", "url": "https://x/doc"}]}, rec)
        self.assertNotIn("linked_from", e2.srcs["sha256:ab"])


if __name__ == "__main__":
    unittest.main()
#!/usr/bin/env python3
"""Router end-of-support adapter v1 (contract ARCHITECTURE 15.5), category routers. A2-router r22. Fills sup.eol_policy and
sup.security_updates_until ONLY where the maker states it for that model; silence stays unknown.

Sources (all through crawl.Net, 1 req/s, robots + data/source-policy.yaml, facts + source link only):
  GL.iNet  https://www.gl-inet.com/en-us/pages/firmware-versions : per model Status (Active / Maintenance / Ended), EOL Date, Supported Until.
           security_updates_until = the 'Supported Until' date, only when a date is printed. eol_policy = the printed status line
           (Ended = GL.iNet's security page: end of service life = no firmware updates incl. security patches). The PSTI page
           ('June 11, 2027 or later') is a floor, not a date: NOT mapped to security_updates_until (coordinator ruling r22).
  NETGEAR  https://www.netgear.com/about/eos/ links the EOS product list CSV (assets.contentstack.io). Rows are per orderable SKU
           (item_number); a model is matched ONLY when one of its stored SKUs equals an item_number exactly and the row prints an EOS date
           (comments 'reached / is scheduled to reach EOS on DD-MON-YYYY'; the eos_date column is MM-DD-YYYY, the comment is cross-checked).
           security_updates_until = that EOS date (NETGEAR EOS policy PDF: at EOS no firmware or security updates). Several matched SKUs
           must agree, else nothing is written. Rows without an EOS date (ACT / OPL: not yet at last sale date) stay unknown.
  TP-Link / ASUS: eol_policy only (no dates) -- not in this version (see report).
Matching: existing records only (state/specsheet.sqlite entities.identifiers, read-only); nothing is minted. One ref = one model
(the importer takes one primary model per parse), the evidence rows travel in the stored bundle, fetch makes no request.
"""
import csv, gzip, io, json, re, sqlite3, sys, time
from datetime import datetime
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import _contract as C
import _run

ID, VERSION, SOURCE = "router_eol", 1, "router-eol"
CATEGORIES = {"routers"}
ADAPTER = f"{ID}@{VERSION}"
DELAY = 1.0
GL_URL = "https://www.gl-inet.com/en-us/pages/firmware-versions"
NG_PAGE = "https://www.netgear.com/about/eos/"
NG_POLICY = "https://downloads1.netgear.com/files/netgear/pdfs/EOS-Policy-2025.pdf"
MON = {m: i for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split(), 1)}


def norm(m):
    return re.sub(r"[\s\-_]+", "", str(m or "")).upper()


def known_models(brand):
    """{norm(identifier): model entity's primary mfr_model} for one brand's existing router model entities (state db, read-only)."""
    p = C.ROOT / "state" / "specsheet.sqlite"
    out = {}
    if not p.exists():
        return out
    c = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    ents = {}
    for e, v, s in c.execute("select e.id, i.value_raw, i.scheme from identifiers i join entities e on e.id=i.entity_id "
                             "where e.category='routers' and e.kind='model' and e.brand=? and i.scheme in ('mfr_model','mfr_sku')", (brand,)):
        ents.setdefault(e, []).append((s, v))
    for e, ids in ents.items():
        models = sorted(v for s, v in ids if s == "mfr_model")
        if models:
            out[e] = {"model": models[0], "models": models, "skus": sorted(v for s, v in ids)}
    return out


def gl_rows(html):
    """[(model_token, status, eol_date_iso|None, supported_until_iso|None)] of every firmware-table row. Pure."""
    rows = []
    for tr in re.findall(r"<tr>(.*?)</tr>", html, re.S):
        tds = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", t)).strip() for t in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
        if len(tds) != 7 or not re.match(r"(GL-|microuter|VIXMINI)", tds[0]) or tds[4] not in ("Active", "Maintenance", "Ended"):
            continue
        rows.append((tds[0], tds[4], iso_long(tds[5]), iso_long(tds[6])))
    return rows


def iso_long(s):
    try:
        return datetime.strptime(s.strip(), "%B %d, %Y").strftime("%Y-%m-%d")
    except ValueError:
        return None


def ng_eos(comment):
    m = re.search(r"EOS on (\d\d)-([A-Z]{3})-(\d{4})", comment or "")
    return f"{m[3]}-{MON[m[2]]:02d}-{m[1]}" if m and m[2] in MON else None


def ng_rows(text):
    """{ITEM_NUMBER: (status, eos_iso|None)} from the EOS CSV; eos_date column (MM-DD-YYYY) must equal the comment's date. Pure."""
    out = {}
    for r in csv.DictReader(io.StringIO(text.lstrip("﻿"))):
        iso, col = ng_eos(r.get("comments")), (r.get("eos_date") or "").strip()
        if iso and col:
            try:
                if datetime.strptime(col, "%m-%d-%Y").strftime("%Y-%m-%d") != iso:
                    iso = None
            except ValueError:
                iso = None
        else:
            iso = None
        out[(r.get("item_number") or "").strip().upper()] = (r.get("item_status"), iso)
    return out


class RouterEol:
    id, version, source_id, categories = ID, VERSION, SOURCE, CATEGORIES

    def __init__(self):
        self.store = C.BlobStore(SOURCE)

    def discover(self, checkpoint, net):
        refs, stats = [], {}
        r = net.get(GL_URL, DELAY)
        if not hasattr(r, "status_code") or r.status_code != 200:
            return C.Discovery([], False, f"gl-inet firmware-versions {getattr(r, 'status_code', r)}", {})
        glr = gl_rows(r.text)
        for ent, k in sorted(known_models("gl_inet").items()):
            hit = [x for x in glr if any(norm(t) in {norm(m) for m in k["models"]} for t in x[0].split("/"))]
            if len({x[1:] for x in hit}) == 1:
                refs.append(C.Ref(SOURCE, ent, GL_URL, {"brand": "gl_inet", "model": k["model"], "maker": "glinet", "rows": [list(x) for x in hit[:1]]}))
        stats["gl_inet"] = len(refs)
        r = net.get(NG_PAGE, DELAY)
        m = re.search(r"https:\\u002F\\u002Fassets\.contentstack\.io[^\"]*?EOS-product-list[^\"]*?\.csv", r.text if hasattr(r, "text") else "")
        if not m:
            return C.Discovery(refs, False, "netgear eos page: no csv link", stats)
        url = json.loads('"' + m[0] + '"')
        c = net.get(url, DELAY)
        if not hasattr(c, "status_code") or c.status_code != 200:
            return C.Discovery(refs, False, f"netgear csv {getattr(c, 'status_code', c)}", stats)
        rows = ng_rows(c.content.decode("utf-8", "replace"))
        n0 = len(refs)
        for ent, k in sorted(known_models("netgear").items()):
            hit = {s.upper(): rows[s.upper()] for s in k["skus"] if s.upper() in rows}
            if any(v[1] for v in hit.values()):
                refs.append(C.Ref(SOURCE, ent, url, {"brand": "netgear", "model": k["model"], "maker": "netgear", "rows": hit}))
        stats["netgear"] = len(refs) - n0
        return C.Discovery(refs, True, None, stats)

    def fetch(self, ref, prior, net):
        now = time.strftime("%FT%TZ", time.gmtime())
        blob = gzip.compress(json.dumps(ref.hints, sort_keys=True).encode(), 6, mtime=0)
        s = C.Snapshot(self.store.put(blob, ".json.gz"), ref, 200, now, ref.url, {"etag": None, "last_modified": None})
        self.store.append(s, ADAPTER, ".json.gz")
        return s

    def parse(self, snap, blobs, profile):
        return parse_bundle(snap, json.loads(gzip.decompress(blobs.read(snap.snapshot, ".json.gz"))))


def parse_bundle(snap, b):
    pr = C.ParseResult()
    maker, brand, model, rows = b.get("maker"), b.get("brand"), b.get("model"), b.get("rows") or []
    title = {"glinet": "GL.iNet firmware versions and support status", "netgear": "NETGEAR end-of-service product list"}.get(maker, "router EOL source")
    pr.sources = [{"id": "s1", "url": snap.ref.url, "snapshot": snap.snapshot, "tier": "manufacturer", "source_id": SOURCE, "title": title}]
    if maker == "netgear":      # CSV on assets.contentstack.io (document_host): inherit the linking page's disposition (source policy)
        pr.sources[0]["linked_from"] = NG_PAGE
    pr.identifiers.append({"scheme": "mfr_model", "value": model, "value_raw": model, "issuer": brand, "market": None,
                           "package_level": "model", "role": "key", "sources": ["s1"]})
    loc = {"model_code": model, "doc": snap.ref.url}
    out = []

    def add(k, v, raw, q):
        pr.claims.append(C.claim(model, k, v, None, raw, "s1", ADAPTER, "adapter", snap.fetched_at, locator=loc, quote=q))
        out.append(k)
    if maker == "glinet" and len(rows) == 1:
        _, status, eol, until = rows[0]
        txt = f"GL.iNet firmware status: {status}" + (f"; EOL date {eol}" if eol else "") + (f"; supported until {until}" if until else "; no end date published")
        add("sup.eol_policy", txt, txt, txt)
        if until:
            add("sup.security_updates_until", until, f"{status}; supported until {until}", txt)
    elif maker == "netgear":
        dates = {v[1] for v in rows.values()}       # EVERY matched SKU must carry the same validated date (dated + undated / invalid => abstain)
        if rows and len(dates) == 1 and None not in dates:
            d, skus = next(iter(dates)), ", ".join(sorted(rows))
            txt = (f"NETGEAR End of Service {d}: no firmware or security updates after EOS (EOS product list, eos_date column, SKU {skus}; "
                   "NETGEAR EOS policy: EOS is 3 years after the last sale date)")
            add("sup.security_updates_until", d, f"EOS {d}", txt)
            add("sup.eol_policy", txt, txt, txt)
    if not out:
        pr.absences.append({"key": "*", "reason": "no maker-stated end-of-support date for this model (or conflicting SKU dates)", "source": "s1"})
    pr.fingerprints = {"raw": snap.snapshot, "keys": out}
    return pr


if __name__ == "__main__":
    _run.main(RouterEol())

exec
/bin/bash -lc "rg -n 'linked_from' crawler scripts tests | head -220; ls -la /home/pranavsh/AGENTS.md /home/pranavsh/projects/AGENTS.md /home/pranavsh/projects/specsheet/AGENTS.md" in /home/pranavsh/projects/specsheet
 exited 2 in 134ms:
scripts/zero_trace.py:65:    lf = {(e, s): l for e, s, l in con.execute("SELECT entity_id, sid, linked_from FROM source_links")}
scripts/import.py:182:                                       **({"linked_from": s["linked_from"]} if s.get("linked_from") else {})})   # r23: document_host edge -> source_links
scripts/import.py:754:    e.documents += [dict(d, linked_from=d.get("linked_from") or page) for d in pr.get("documents", [])]
scripts/import.py:957:    CREATE TABLE source_links(entity_id TEXT, sid TEXT, linked_from TEXT);
scripts/import.py:965:    CREATE TABLE documents(entity_id TEXT, url TEXT, kind TEXT, label TEXT, linked_from TEXT);
scripts/import.py:1336:                if s.get("linked_from"):       # document sources: the page the document was linked from (source policy document_host inheritance)
scripts/import.py:1337:                    con.execute("INSERT INTO source_links VALUES (?,?,?)", (e.id, sids[snap], s["linked_from"]))
scripts/import.py:1418:            for d in e.documents:      # one row per linking edge (review 6 fix 3: the document_host policy reads each row's own linked_from)
scripts/import.py:1419:                if (d["url"], d.get("linked_from")) not in seen_d:
scripts/import.py:1420:                    seen_d.add((d["url"], d.get("linked_from")))
scripts/import.py:1421:                    con.execute("INSERT INTO documents VALUES (?,?,?,?,?)", (e.id, d["url"], d.get("kind"), d.get("label"), d.get("linked_from")))
tests/test_hubattach.py:46:            self.assertEqual({k: c["locator"][k] for k in ("linked_from", "link_role", "identity_basis")}, {"linked_from": HUB, "link_role": "hub", "identity_basis": "document_quote"})
tests/test_hubattach.py:48:        self.assertEqual(src["linked_from"], HUB)
tests/test_hubattach.py:49:        self.assertEqual([x["linked_from"] for x in ents["401114325"].documents], [HUB])
scripts/v1_publish.py:223:    url = {eid: {s["sid"]: ({"url": s["url"], "linked_from": s["linked_from"]} if s.get("linked_from") else s["url"]) for s in srcs[eid]} for eid in ents}
scripts/v1_publish.py:270:            links = {(r["entity_id"], r["sid"]): r["linked_from"] for r in con.execute("SELECT * FROM source_links")}
scripts/v1_publish.py:276:                x["linked_from"] = links.get((eid_, x["sid"]))
scripts/v1_publish.py:304:        gone = {eid for eid in ents if not pol.identity_ok(({"url": s["url"], "linked_from": s.get("linked_from")} for s in srcs[eid]), "free")}
scripts/v1_publish.py:346:            """linked_from (documents); evidence = the correction issue citing this page; crowd values are excluded from any future
scripts/v1_publish.py:348:            return dict(({"linked_from": s["linked_from"]} if s.get("linked_from") else {}), **({"evidence": s["evidence"]} if s.get("evidence") else {}),
scripts/v1_publish.py:446:                                                       **({"linked_from": x["linked_from"]} if x.get("linked_from") else {})) for x in docs[eid] if x["url"]], "free"),
tests/test_imgattach.py:66:            self.assertEqual(c["locator"]["linked_from"], "https://www.anker.com/products/a2667")
tests/test_imgattach.py:68:        self.assertEqual((src["tier"], src["linked_from"]), ("manufacturer", "https://www.anker.com/products/a2667"))
scripts/imgattach.py:23:identity_scope: image, identity_variant}. Source = the image URL, tier manufacturer, linked_from = the linking page (one source entry per
scripts/imgattach.py:119:def image_source(e, img, linked_from):
scripts/imgattach.py:120:    h = hashlib.sha256(f"{img['url']}\0{linked_from}".encode()).hexdigest()[:12]
scripts/imgattach.py:123:                             "retrieved_at": img.get("retrieved_at"), "linked_from": linked_from})
scripts/imgattach.py:182:                    c["locator"]["linked_from"] = f["page_url"]
tests/test_zero_trace.py:39:        con.execute("CREATE TABLE source_links(entity_id TEXT, sid TEXT, linked_from TEXT)")
tests/test_a2_router_r22.py:59:    def test_ng_linked_from_and_url_free(self):
tests/test_a2_router_r22.py:62:        self.assertEqual(pr.sources[0]["linked_from"], R.NG_PAGE)
tests/test_a2_router_r22.py:65:        self.assertNotIn("linked_from", R.parse_bundle(snap(), {"maker": "glinet", "brand": "gl_inet", "model": "GL-AR750", "rows": [list(R.gl_rows(GL)[1])]}).sources[0])
tests/test_a2_router_r22.py:67:    def test_add_src_keeps_linked_from(self):      # r23 root cause: import.add_src dropped sources[].linked_from -> no source_links row -> withheld
tests/test_a2_router_r22.py:73:        pr = {"sources": [{"id": "s1", "url": "https://x/doc", "tier": "manufacturer", "linked_from": R.NG_PAGE}]}
tests/test_a2_router_r22.py:75:        self.assertEqual(e.srcs["sha256:ab"]["linked_from"], R.NG_PAGE)
tests/test_a2_router_r22.py:77:        self.assertNotIn("linked_from", e2.srcs["sha256:ab"])
scripts/docattach.py:25:their own source entries, claims (locator.linked_from) and documents[] entries ({url, kind, label, linked_from}). An edge whose
scripts/docattach.py:27:{document_kind, ocr?, ocr_conf? (lowest token confidence of the row), identity*}; locator {pdf_page, document, linked_from}; quote = the
scripts/docattach.py:420:def edge_source(e, doc, rec, page, linked_from):
scripts/docattach.py:422:    h = hashlib.sha256(f"{doc['norm_url']}\0{linked_from}".encode()).hexdigest()[:12]
scripts/docattach.py:426:                             "retrieved_at": rec.get("fetched_at"), "linked_from": linked_from})
scripts/docattach.py:430:def add_document(e, doc, linked_from):
scripts/docattach.py:431:    ent = {"url": doc["url"], "kind": doc["kind"], "label": (doc.get("link_text") or doc["kind"])[:120], "linked_from": linked_from}
scripts/docattach.py:432:    if not any(x.get("url") == ent["url"] and x.get("linked_from") == linked_from for x in e.documents):
scripts/docattach.py:495:                    c["locator"]["linked_from"] = f["page_url"]
scripts/source_policy.py:232:        """A source reference is a URL, or {url, linked_from} for a document found on a maker page (document_host inheritance)."""
scripts/source_policy.py:234:            return ref.get("url"), ref.get("linked_from")
scripts/source_policy.py:237:    def disposition(self, url, linked_from=None):
scripts/source_policy.py:246:        linked_from = linked_from or lf
scripts/source_policy.py:249:        if s is not None and s.get("kind") == "document_host" and linked_from:
scripts/source_policy.py:250:            ph = host_of(linked_from)
scripts/source_policy.py:252:            if ps is not None and ps.get("kind") == "maker" and ph != h and not is_document_url(linked_from):
scripts/source_policy.py:256:                    base = self.disposition(linked_from)
scripts/source_policy.py:275:    def allowed(self, url, tier, key=None, linked_from=None):
scripts/source_policy.py:276:        d = self.disposition(url, linked_from)
scripts/source_policy.py:380:        return [dict(s, licence_grant=bool(self.disposition(s.get("url"), s.get("linked_from"))["licence_grant"])) for s in sources or []
scripts/source_policy.py:381:                if self.allowed(s.get("url"), tier, linked_from=s.get("linked_from"))]
scripts/source_policy.py:384:        """Document links of a record, one entry per linking edge {url, linked_from}: a document on a document_host inherits from its OWN
scripts/source_policy.py:385:        edge's linking page only (review 6 fix 3: never from the record's first source); an entry without linked_from keeps the host's
scripts/source_policy.py:387:        return [d for d in docs or [] if self.allowed(d.get("url"), tier, linked_from=d.get("linked_from"))]
scripts/source_policy.py:390:        """The record's own page: first source that is neither inherited (via) nor a document (linked_from) nor on a document host."""
scripts/source_policy.py:393:            if not s.get("via") and not s.get("linked_from") and not s.get("evidence") and not (e and e.get("kind") in ("document_host", "crowd")):
scripts/source_policy.py:403:        by = {s["id"]: {"url": s.get("url"), "linked_from": s.get("linked_from")} for s in rec.get("sources") or []}
scripts/source_policy.py:405:            self.note_unlisted({"url": s.get("url"), "linked_from": s.get("linked_from")}, "sources")
scripts/source_policy.py:407:            self.note_unlisted({"url": d.get("url"), "linked_from": d.get("linked_from")}, "documents")
scripts/source_policy.py:419:        if not self.identity_ok(({"url": s.get("url"), "linked_from": s.get("linked_from")} for s in srcs if not s.get("via")), tier):
scripts/source_policy.py:424:        url = {s["id"]: ({"url": s.get("url"), "linked_from": s["linked_from"]} if s.get("linked_from") else s.get("url")) for s in srcs}
scripts/docspec_attach.py:14:edge_source / add_document): one source entry, claim (locator.linked_from) and documents[] entry {url, kind, label, linked_from} per
scripts/docspec_attach.py:145:                        c["locator"]["linked_from"] = f["page_url"]
scripts/docspec_r3.py:161:                        c["locator"]["linked_from"] = f["page_url"]
tests/test_documents.py:256:        self.assertEqual(src["linked_from"], "https://www.anker.com/products/a2667")
tests/test_documents.py:386:                lf = [c["locator"]["linked_from"] for c in self.got(ents["A1001"]) if c["key"] == "out.ports"]
tests/test_documents.py:428:        free_docs = sorted((d["url"], d["linked_from"]) for d in self.pol.documents(e.documents, "free"))
tests/test_documents.py:429:        free_srcs = sorted((s["url"], s["linked_from"]) for s in self.pol.source_entries(list(doc_srcs.values()), "free"))
tests/test_documents.py:432:        url_of = lambda sid: {"url": doc_srcs[sid]["url"], "linked_from": doc_srcs[sid]["linked_from"]}
tests/test_documents.py:434:        return e, doc_srcs, free_docs, free_srcs, (withheld, sorted(doc_srcs[s]["linked_from"] for s in g["sources"]))
tests/test_documents.py:441:            self.assertEqual(sorted(d["linked_from"] for d in e.documents), ["https://maker-b.example/p1", "https://www.anker.com/products/a1001"])
tests/test_documents.py:442:            self.assertEqual(len({s["linked_from"] for s in srcs.values()}), 2)               # one source entry per linking edge
tests/test_documents.py:469:        self.assertTrue(self.pol.allowed(s, "free", linked_from="https://www.anker.com/products/a1001"))
tests/test_documents.py:472:            self.assertFalse(self.pol.allowed(s, "free", linked_from=lf), lf)                 # missing / ambiguous / chained edges stay withheld
tests/test_documents.py:473:        rec_docs = [{"url": s, "kind": "manual"}, {"url": s, "kind": "manual", "linked_from": "https://www.anker.com/products/a1001"}]
tests/test_documents.py:489:        self.assertTrue(self.pol.allowed(u, "free", linked_from="https://www.anker.com/products/a2667"))
tests/test_documents.py:490:        self.assertTrue(self.pol.allowed({"url": u, "linked_from": "https://www.anker.com/products/a2667"}, "free"))
tests/test_documents.py:491:        self.assertFalse(self.pol.allowed(u, "free", linked_from="https://maker-b.example/p"))     # same CDN, other maker's disposition
tests/test_documents.py:492:        self.assertFalse(self.pol.allowed(u, "free", linked_from="https://cdn.shopify.com/other.pdf"))   # no chains
tests/test_documents.py:493:        self.assertFalse(self.pol.allowed(u, "paid", linked_from="https://www.anker.com/products/a2667"))
tests/test_documents.py:504:        urls = {"s1": "https://www.anker.com/p", "s2": {"url": "https://cdn.shopify.com/m.pdf", "linked_from": "https://maker-b.example/p"}}
tests/test_documents.py:507:        urls["s2"]["linked_from"] = "https://www.anker.com/p"
scripts/docspec_r7tv.py:145:                    c["locator"]["linked_from"] = f["page_url"]
scripts/hubattach.py:15:Provenance: locator {linked_from: hub URL, link_role: hub, identity_basis: document_quote}; source entry per document x page x hub edge
scripts/hubattach.py:16:(docattach.edge_source, linked_from = hub URL); documents[] entry with linked_from = hub URL. The document URL is on the maker's own host
scripts/hubattach.py:149:                    c["locator"].update(linked_from=f["page_url"], link_role="hub", identity_basis="document_quote")
scripts/hubattach.py:156:                                                                                 "link_role": "hub", "linked_from": f["page_url"],
crawler/adapters/samsung_datasheets.py:126:                refs.append(C.Ref(SOURCE, Path(name).stem.lower(), u, {"configs": configs, "linked_from": DOCS_PAGE}))
crawler/adapters/router_eol.py:149:        pr.sources[0]["linked_from"] = NG_PAGE
ls: cannot access '/home/pranavsh/AGENTS.md': No such file or directory
ls: cannot access '/home/pranavsh/projects/AGENTS.md': No such file or directory
ls: cannot access '/home/pranavsh/projects/specsheet/AGENTS.md': No such file or directory

exec
/bin/bash -lc "sed -n '1300,1360p' scripts/import.py; cat tests/test_a2_router_r22.py; sed -n '230,282p' scripts/source_policy.py; sed -n '1,200p' crawler/adapters/samsung_datasheets.py; sed -n '250,315p' scripts/v1_publish.py" in /home/pranavsh/projects/specsheet
 succeeded in 132ms:
        tmp.unlink()
    con = sqlite3.connect(tmp); schema(con)
    unmapped = collections.Counter(); unmapped_ex = {}
    invalid = collections.Counter(); invalid_ex = {}
    out_counts = collections.defaultdict(collections.Counter)
    review_counts = collections.defaultdict(collections.Counter)
    digest = hashlib.sha256()
    # Display name precedence (r19: the registry's last-listed "Philips Hue (Signify)" had leaked onto Philips monitors / TVs, brand id philips in all):
    # a source of THIS category (registry), then the category's own brand_names (research/<cat>/category.yaml), then the global registry map.
    cat_names = {(m["category"], m["brand"]): m["brand_name"] for m in registry.SOURCES.values()}
    brand_names = {m["brand"]: m["brand_name"] for m in registry.SOURCES.values()}
    for w in worlds.values():
        for b, n in w.brand_names.items():
            brand_names.setdefault(b, n)
    for cat in sorted(worlds):
        w = worlds[cat]
        _, keys, al = profiles[cat]
        U = unitsets[cat]
        single = psref[cat][0]
        for e in sorted(w.ents, key=lambda x: x.id):
            market = "US" if any(v["market"] == "US" for v in e.idents.values()) else None
            con.execute("INSERT INTO entities VALUES (?,?,?,?,?,?,?,?,?,?,?)", (e.id, cat, e.kind, e.brand, cat_names.get((cat, e.brand)) or metas[cat]["brand_names"].get(e.brand) or brand_names.get(e.brand, e.brand), e.name,
                        e.parent.id if e.parent else None, famid(e), e.lifecycle, market, json.dumps(e.extra, sort_keys=True)))
            out_counts[cat][e.kind] += 1
            digest.update(canon(["e", e.id, e.kind, e.parent.id if e.parent else None]).encode())
            for v in e.idents.values():
                con.execute("INSERT INTO identifiers VALUES (?,?,?,?,?,?,?,?,?,?)", (e.id, v["scheme"], v["value"], v["value_raw"], v["issuer"], v["market"],
                            v["package_level"], v["role"], int(v["valid"]), int((cat, v["value"]) in disputed and v["scheme"] == "gtin")))
            for t, k in e.aliases.items():
                con.execute("INSERT INTO aliases VALUES (?,?,?)", (e.id, t, k))
            for ob in sorted(e.obs):
                con.execute("INSERT INTO attachments VALUES (?,?,?,?)", (e.id,) + ob)
            sids = {}
            for snap, s in sorted(e.srcs.items(), key=lambda kv: (kv[1]["url"], kv[0])):
                sids[snap] = f"s{len(sids) + 1}"
                con.execute("INSERT INTO entity_sources VALUES (?,?,?,?,?,?,?)", (e.id, sids[snap], s["url"], s["tier"], s["label"], snap, s["retrieved_at"]))
                if s.get("linked_from"):       # document sources: the page the document was linked from (source policy document_host inheritance)
                    con.execute("INSERT INTO source_links VALUES (?,?,?)", (e.id, sids[snap], s["linked_from"]))
                if s.get("evidence"):          # corrections: the issue that cites this page (E2/E3)
                    con.execute("INSERT INTO source_evidence VALUES (?,?,?)", (e.id, sids[snap], s["evidence"]))
            tier_of = {snap: s["tier"] for snap, s in e.srcs.items()}
            seen, rows = set(), []
            work = list(e.claims)
            states, pdid = {}, {}
            cells = {(c.get("locator") or {}).get("column"): c.get("value") for c, ob in e.claims if ob[0] == "lenovo-psref" and (c.get("locator") or {}).get("column")}
            i = 0
            while i < len(work):
                c, ob = work[i]; i += 1
                sid, ref, snap = ob
                loc = c.get("locator") or {}
                k = c["key"]; mk = k if k in keys else al.get(k)
                if loc.get("column") in single and single[loc["column"]] != mk:
                    if mk is not None:
                        unmapped[(cat, f"{k} -> {single[loc['column']]}")] += 1; unmapped_ex.setdefault((cat, f"{k} -> {single[loc['column']]}"), "adapter key overridden by psref-mapping.yaml: " + loc["column"])
                    mk = single[loc["column"]]
                if mk is None:
                    unmapped[(cat, k)] += 1; unmapped_ex.setdefault((cat, k), (c.get("raw") or "")[:80])
                cid = c.get("_cid") or stable_cid(sid, ref, c, mk or k)
                if cid in seen:
                    continue
                seen.add(cid)
"""A2-router r22: router EOL/EOS adapter, pure parsers. No network.  python3 -m unittest tests.test_a2_router_r22"""
import sys, unittest
from pathlib import Path

CODE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CODE / "crawler" / "adapters"))
import _contract as C  # noqa: E402
import router_eol as R  # noqa: E402

GL = """<tr><td><a href="/x">GL-MT1300</a></td><td>4.3.25</td><td>Native OpenWrt</td><td>22.03.4</td><td class="td-status">Maintenance</td>
<td>June 9, 2026</td><td>June 8, 2028</td></tr>
<tr><td><a>GL-AR750</a></td><td>4.3.25</td><td>x</td><td>22.03.4</td><td class="td-status">Ended</td><td>N/A</td><td>N/A</td></tr>
<tr><td><a>GL-MT3000</a></td><td>4.9</td><td>x</td><td>21</td><td class="td-status">Active</td><td>N/A</td><td>N/A</td></tr>"""
CSV = """item_number,item_status,model,eos_date,comments
RAX120-100NAS,OBS,RAX120 V2,05-01-2026,The product reached EOS on 01-MAY-2026.  We encourage you
MK73-100NAS,OBS,MK73 V1,01-01-2031,The product is scheduled to reach EOS on 01-JAN-2031. We
RAX5-100PAS,ACT,RAX5 V1,,The product you searched has not yet reached the Last Sale Date
BAD-1,OBS,X,03-04-2026,The product reached EOS on 01-MAY-2026.
"""


def snap(url="https://x/doc"):
    return C.Snapshot("sha256:ab", C.Ref("router-eol", "k", url, {}), 200, "2026-12-18T00:00:00Z", url, {})


class T(unittest.TestCase):
    def test_gl_rows(self):
        r = R.gl_rows(GL)
        self.assertEqual(r[0], ("GL-MT1300", "Maintenance", "2026-06-09", "2028-06-08"))
        self.assertEqual(r[1][2:], (None, None))
        self.assertEqual(len(r), 3)

    def test_gl_claims(self):
        pr = R.parse_bundle(snap(), {"maker": "glinet", "brand": "gl_inet", "model": "GL-MT1300", "rows": [list(R.gl_rows(GL)[0])]})
        self.assertEqual({c["key"]: c["value"] for c in pr.claims}["sup.security_updates_until"], "2028-06-08")
        pr = R.parse_bundle(snap(), {"maker": "glinet", "brand": "gl_inet", "model": "GL-AR750", "rows": [list(R.gl_rows(GL)[1])]})
        self.assertEqual([c["key"] for c in pr.claims], ["sup.eol_policy"])      # Ended, no date: policy text only, never a date

    def test_ng_rows(self):
        r = R.ng_rows(CSV)
        self.assertEqual(r["RAX120-100NAS"][1], "2026-05-01")      # MM-DD-YYYY column cross-checked with the comment
        self.assertEqual(r["MK73-100NAS"][1], "2031-01-01")
        self.assertIsNone(r["RAX5-100PAS"][1])
        self.assertIsNone(r["BAD-1"][1])                              # column and comment disagree: dropped

    def test_ng_claims(self):
        h = {"maker": "netgear", "brand": "netgear", "model": "MK73", "rows": {"MK73-100NAS": ["OBS", "2031-01-01"]}}
        pr = R.parse_bundle(snap(), h)
        self.assertEqual({c["key"]: c["value"] for c in pr.claims}["sup.security_updates_until"], "2031-01-01")
        h["rows"]["MK73-100PAS"] = ["OBS", "2030-01-01"]               # SKUs disagree: nothing written
        self.assertEqual(R.parse_bundle(snap(), h).claims, [])
        h["rows"]["MK73-100PAS"] = ["ACT", None]                      # dated + undated SKU: abstain
        self.assertEqual(R.parse_bundle(snap(), h).claims, [])
        h["rows"]["MK73-100PAS"] = ["OBS", None]                      # dated + invalid date (dropped to None): abstain
        self.assertEqual(R.parse_bundle(snap(), h).claims, [])
        h["rows"]["MK73-100PAS"] = ["OBS", "2031-01-01"]              # all agree: written
        self.assertEqual(len(R.parse_bundle(snap(), h).claims), 2)

    def test_ng_linked_from_and_url_free(self):
        h = {"maker": "netgear", "brand": "netgear", "model": "MK73", "rows": {"MK73-100NAS": ["OBS", "2031-01-01"]}}
        pr = R.parse_bundle(snap(), h)
        self.assertEqual(pr.sources[0]["linked_from"], R.NG_PAGE)
        for c in pr.claims:
            self.assertNotIn("http", str(c.get("value")) + c["raw"])
        self.assertNotIn("linked_from", R.parse_bundle(snap(), {"maker": "glinet", "brand": "gl_inet", "model": "GL-AR750", "rows": [list(R.gl_rows(GL)[1])]}).sources[0])

    def test_add_src_keeps_linked_from(self):      # r23 root cause: import.add_src dropped sources[].linked_from -> no source_links row -> withheld
        import importlib.util
        sp = importlib.util.spec_from_file_location("imp_r23", CODE / "scripts" / "import.py")
        m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
        class E: srcs = {}
        rec = {"snapshot": "sha256:ab", "url": "https://x/doc", "fetched_at": "t"}
        pr = {"sources": [{"id": "s1", "url": "https://x/doc", "tier": "manufacturer", "linked_from": R.NG_PAGE}]}
        e = E(); e.srcs = {}; m.add_src(e, pr, rec)
        self.assertEqual(e.srcs["sha256:ab"]["linked_from"], R.NG_PAGE)
        e2 = E(); e2.srcs = {}; m.add_src(e2, {"sources": [{"id": "s1", "url": "https://x/doc"}]}, rec)
        self.assertNotIn("linked_from", e2.srcs["sha256:ab"])


if __name__ == "__main__":
    unittest.main()
    @staticmethod
    def split_ref(ref):
        """A source reference is a URL, or {url, linked_from} for a document found on a maker page (document_host inheritance)."""
        if isinstance(ref, dict):
            return ref.get("url"), ref.get("linked_from")
        return ref, None

    def disposition(self, url, linked_from=None):
        """Per-host disposition. A host listed as `kind: document_host, inherit: linking_page` (shared CDNs: cdn.shopify.com serves many
        makers) has no disposition of its own: the document gets the disposition of the page that linked it (its domain), so a maker's
        manual on a shared CDN is exactly as publishable as that maker's page. Without a linking page it falls back to the host's own
        (all-false) flags. No inheritance chains, independent of how the linking host is classified (review 6 fix 3): the linking page
        must be a listed `kind: maker` host other than the document's own host, and must not itself be a document URL (a PDF, a document
        handler); any other edge (another document host, a retail/unlisted host, a document on a maker host) is ineligible and the
        document keeps the all-false fallback."""
        url, lf = self.split_ref(url)
        linked_from = linked_from or lf
        h = host_of(url)
        s = self.entry_for(url) if h else None
        if s is not None and s.get("kind") == "document_host" and linked_from:
            ph = host_of(linked_from)
            ps = self.entry(ph) if ph else None
            if ps is not None and ps.get("kind") == "maker" and ph != h and not is_document_url(linked_from):
                ck = (h, ph)
                d = self._cache.get(ck)
                if d is None:
                    base = self.disposition(linked_from)
                    d = dict(base, host=h, domain=s["domain"], listed=base["listed"], inherited_from=base["host"])
                    self._cache[ck] = d
                return d
        ck = (h, s["path"]) if s is not None and s.get("match") == "path_prefix" else h
        d = self._cache.get(ck)
        if d is None:
            base = s if s is not None else self.unlisted_default
            d = {"free": base["free"], "paid": base["paid"], "licence_grant": base["licence_grant"],
                 "withhold_keys": list((s or {}).get("withhold_keys") or []), "domain": s["domain"] if s else None, "listed": s is not None,
                 "host": h}
            self._cache[ck] = d
        return d

    def crawl(self, url):
        """agent | human_only | none for the host of url (subdomain match as disposition). Unlisted = agent (robots.txt still governs)."""
        s = self.entry_for(self.split_ref(url)[0])
        return (s or {}).get("crawl", "agent")

    def allowed(self, url, tier, key=None, linked_from=None):
        d = self.disposition(url, linked_from)
        return bool(d[tier]) and (key is None or key not in d["withhold_keys"])

    def note_unlisted(self, url, what, n=1):
        d = self.disposition(url)
        if not d["listed"] and not d.get("inherited_from"):
            self.unlisted[d["host"] or "(no host)"][what] += n
#!/usr/bin/env python3
"""Samsung consumer internal-SSD datasheet adapter v1 (contract ARCHITECTURE 15.5), category ssds. Source = Samsung's own datasheet PDFs as
linked from its consumer-storage documents page (https://semiconductor.samsung.com/consumer-storage/support/documents/; robots.txt Allow: /;
PDFs on semiconductor.samsung.com and download.semiconductor.samsung.com, both in data/source-policy.yaml as maker).

Why (A2-ssd, 2026-11-25): a few samsung.com/us SKU pages print no DRAM row (980 PRO 1TB MZ-V8P1T0B/AM: the page's Controller cell carries the
cache string, which samsung_ssd guards and drops). The datasheet's spec table prints 'DRAM Cache Memory  512MB LPDDR4  1GB LPDDR4  2GB LPDDR4'.

discover : ONE request (the documents page); every /resources/data-sheet/*.pdf link whose file name names an internal NVMe / SATA SSD line
           (portable, card and UFD sheets skipped). Hints carry the configuration keys of the stored samsung-us-ssd discovery (offline), so a
           datasheet only ever attaches to a configuration samsung_ssd already minted.
fetch    : the linked PDF (redirect followed), stored only when the body is a PDF. 1 req/s, honest UA.
parse    : pure over `pdftotext -layout`. ONE key, hw.dram_type. The '(DRAM) Cache Memory' / 'DRAM' row (optionally after the table's
           left group label '(Hardware) Information'): its cells are read with _ssd.dram();
           a value is written only when EVERY cell gives the same hw.dram_type (e.g. every cell names an LPDDR4 size = dram; every cell HMB =
           dramless_hmb), so no column alignment is assumed. It applies to every model code printed in the document (MZ-xxxx, incl. /AM) whose
           normalised form equals a samsung-us-ssd configuration key; anything else writes nothing.
Traps    : cells that differ (one HMB, one LPDDR4) = per-capacity, nothing read. No row = silence. Never inferred from the controller.
v2 (A2-st r7, 2026-11-26): + hw.nand_type from the 'NAND Flash Memory' row, only when its value is ONE cell spanning the table (no 3+ space
           gap inside it: per-capacity cells are never read) that names exactly one cell type: 'V-NAND TLC' / '3bit MLC' = tlc, '4bit MLC' / QLC
           = qlc, '2bit MLC' / bare 'MLC' = mlc (_ssd.nand_type; the raw literal is kept). 'V-NAND' alone = nothing (bits per cell unstated);
           a cell naming two types = nothing. Never from the series name, the controller or prose. Same model-code binding as DRAM; DRAM
           claims byte-identical to v1.
"""
import json, re, subprocess, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _contract as C
import _ssd as S
import _lt as L
import _run

ID, VERSION, SOURCE = "samsung_datasheets", 2, "samsung-ssd-datasheets"
CATEGORIES = {"ssds"}
ADAPTER = f"{ID}@{VERSION}"
PAGES = "samsung-us-ssd"
DOCS_PAGE = "https://semiconductor.samsung.com/consumer-storage/support/documents/"
DELAY = 1.0
LINK = re.compile(r'(https://(?:download\.)?semiconductor\.samsung\.com/resources/data-sheet/[^"\'<>\s]+\.pdf)')
INTERNAL = re.compile(r"nvme|ssd_8[5-7]0|ssd_9[56]0|ssd_750", re.I)
SKIP = re.compile(r"portable|warranty|micro ?sd|sd_card|ufd|express", re.I)
CODE = re.compile(r"\bMZ-[A-Z0-9]{6,}(?:/[A-Z]{2})?")
ROW = re.compile(r"^\s*(?:(?:Hardware\s+)?Information\s{2,})?(?:DRAM\s+)?Cache\s+Memory\s{2,}(\S.*?)\s*$|^\s*DRAM\s{2,}(\S.*?)\s*$", re.I)


NAND_ROW = re.compile(r"^\s*(?:Hardware(?:\s+Information)?\s{2,}|Information\s{2,})?NAND\s+Flash(?:\s+Memory)?\s{2,}(\S.*?)\s*$", re.I)
TYPES = re.compile(r"\b(?:TLC|QLC|SLC|MLC)\b|\b[234][- ]?bit\b", re.I)


def nand_cell(txt):
    """-> (row literal, hw.nand_type or None) of the first 'NAND Flash Memory' row. One spanning cell, exactly one cell type named."""
    for ln in txt.splitlines():
        m = NAND_ROW.match(ln)
        if m:
            cell = m[1]
            if re.search(r"\S\s{3,}\S", cell):              # several cells across columns = per-capacity: not read
                return ln.strip(), None
            kinds = {S.nand_type(t) for t in TYPES.findall(cell)}
            if re.search(r"\b[234][- ]?bit\s+MLC\b", cell, re.I):     # Samsung 'N-bit MLC' is ONE statement (bits per cell), not 'MLC' + N
                kinds = {S.nand_type(cell)}
            return ln.strip(), (kinds.pop() if len(kinds) == 1 and None not in kinds else None)
    return None, None


def norm(s):
    return re.sub(r"[^A-Z0-9]", "", s.upper())


def pdf_to_text(path):
    return subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True, text=True).stdout


def dram_cells(txt):
    """-> (row literal, [cells]) of the first DRAM / cache-memory row, else (None, [])."""
    for ln in txt.splitlines():
        m = ROW.match(ln)
        if m:
            cell = m[1] or m[2]
            return ln.strip(), [c for c in re.split(r"\s{2,}", cell) if c.strip()]
    return None, []


def dram_value(cells):
    vals = {dict(S.dram(c)).get("hw.dram_type") for c in cells}
    return vals.pop() if len(vals) == 1 and None not in vals else None


def parse_text(snap, txt):
    pr = C.ParseResult()
    pr.sources = [{**L.source(snap, "Samsung SSD datasheet " + snap.ref.key), "url": snap.final_url or snap.ref.url}]
    known = set((snap.ref.hints or {}).get("configs") or [])
    raw, cells = dram_cells(txt)
    v = dram_value(cells)
    nraw, nv = nand_cell(txt)
    codes = list(dict.fromkeys(CODE.findall(txt)))
    tied = [c for c in codes if norm(c) in known]
    for code in tied:
        pr.identifiers.append(L.ident("mfr_sku", code, "configuration", "samsung"))
        if v:
            S.add(pr, ADAPTER, snap, "hw.dram_type", v, raw, "sku", code, "DRAM cache (datasheet spec table)")
        if nv:
            S.add(pr, ADAPTER, snap, "hw.nand_type", nv, nraw, "sku", code, "NAND flash memory (datasheet spec table)")
    if not tied:
        pr.absences.append({"key": "*", "reason": "no model code tied to a samsung-us-ssd configuration", "source": "s1"})
    pr.fingerprints = {"raw": snap.snapshot, "row": raw, "cells": cells, "codes": codes, "tied": tied, "nand_row": nraw}
    return pr


class SamsungDatasheets:
    id, version, source_id, categories = ID, VERSION, SOURCE, CATEGORIES

    def __init__(self):
        self.store = C.BlobStore(SOURCE)

    def discover(self, checkpoint, net):
        ps = C.BlobStore(PAGES)
        configs = sorted({norm(r["key"]) for r in json.loads((ps.dir / "discovery.json").read_text())["refs"]})
        r = net.get(DOCS_PAGE, DELAY)
        if r is None or isinstance(r, str) or r.status_code != 200:
            return C.Discovery([], False, None, {"error": str(getattr(r, "status_code", r))})
        refs = []
        for u in sorted(set(LINK.findall(r.text))):
            name = u.rsplit("/", 1)[-1]
            if INTERNAL.search(name) and not SKIP.search(name):
                refs.append(C.Ref(SOURCE, Path(name).stem.lower(), u, {"configs": configs, "linked_from": DOCS_PAGE}))
        return C.Discovery(refs, True, None, {"datasheets": len(refs)})

    def fetch(self, ref, prior, net):
        now = time.strftime("%FT%TZ", time.gmtime())
        r = net.get(ref.url, DELAY)
        if r is None or isinstance(r, str) or r.status_code != 200 or r.content[:4] != b"%PDF":
            st = r if (r is None or isinstance(r, str)) else (r.status_code if r.status_code != 200 else "not_pdf")
            s = C.Snapshot("sha256:", ref, st or "breaker", now, ref.url, {})
            self.store.append(s, ADAPTER, ".pdf")
            return s
        s = C.Snapshot(self.store.put(r.content, ".pdf"), ref, 200, now, r.url, {})
        self.store.append(s, ADAPTER, ".pdf")
        return s

    def parse(self, snap, blobs, profile):
        return parse_text(snap, pdf_to_text(blobs.path(snap.snapshot, ".pdf")))


if __name__ == "__main__":
    _run.main(SamsungDatasheets())
    manifest_cats, categories, lookup = [], [], collections.defaultdict(set)
    cats = [r[0] for r in con.execute("SELECT DISTINCT category FROM entities ORDER BY 1")]
    for cat in cats:
        cfg = catmeta.load(cat)
        p = cfg["profile"]
        sch = schema_doc(cat, p, cfg)
        specdefs = {s["key"]: s for s in p["specs"]}
        fields = {f["key"]: f for f in sch["fields"]}
        ents = {r["id"]: dict(r) for r in con.execute("SELECT * FROM entities WHERE category=?", (cat,))}
        idents, aliases, srcs, docs, rels = (collections.defaultdict(list) for _ in range(5))
        claims = collections.defaultdict(lambda: collections.defaultdict(list)); absn = collections.defaultdict(lambda: collections.defaultdict(list))
        corr_ok, corr_src, corr_pending = (collections.defaultdict(set) for _ in range(3))
        for r in con.execute("SELECT i.* FROM identifiers i JOIN entities e ON e.id=i.entity_id WHERE e.category=?", (cat,)):
            idents[r["entity_id"]].append(dict(r))
        for r in con.execute("SELECT a.* FROM aliases a JOIN entities e ON e.id=a.entity_id WHERE e.category=?", (cat,)):
            aliases[r["entity_id"]].append(dict(r))
        for r in con.execute("SELECT s.* FROM entity_sources s JOIN entities e ON e.id=s.entity_id WHERE e.category=? ORDER BY s.entity_id, CAST(substr(s.sid,2) AS INT)", (cat,)):
            srcs[r["entity_id"]].append(dict(r))
        links = {}
        if con.execute("SELECT 1 FROM sqlite_master WHERE name='source_links'").fetchone():     # document sources -> linking page (document_host policy)
            links = {(r["entity_id"], r["sid"]): r["linked_from"] for r in con.execute("SELECT * FROM source_links")}
        evid = {}
        if con.execute("SELECT 1 FROM sqlite_master WHERE name='source_evidence'").fetchone():     # corrections: the issue citing an E2/E3 page
            evid = {(r["entity_id"], r["sid"]): r["evidence"] for r in con.execute("SELECT * FROM source_evidence")}
        for eid_, ss in srcs.items():
            for x in ss:
                x["linked_from"] = links.get((eid_, x["sid"]))
                x["evidence"] = evid.get((eid_, x["sid"]))
        for r in con.execute("SELECT r.* FROM relations r JOIN entities e ON e.id=r.entity_id WHERE e.category=?", (cat,)):
            rels[r["entity_id"]].append(dict(r))
        for r in con.execute("SELECT c.id, c.entity_id, c.mapped_key, c.status, c.kind, c.cond, c.mmode, c.norm_ok, c.norm_value, c.display, c.raw, c.source, "
                             "c.review, c.supersedes FROM claims c JOIN entities e ON e.id=c.entity_id WHERE e.category=? AND c.mapped_key IS NOT NULL", (cat,)):
            if r["id"].startswith("c_corr_"):       # D9.2: a correction publishes only once a ledger line accepts it; open ones show a notice (preview)
                (corr_ok if r["review"] == "accepted" else corr_src)[r["entity_id"]].add(r["source"])
                if r["review"] != "accepted":
                    if r["review"] == "candidate":
                        corr_pending[r["entity_id"]].add((r["mapped_key"], r["id"].split("_")[2]))
                    continue
            claims[r["entity_id"]][r["mapped_key"]].append({
                "id": r["id"], "status": r["status"], "kind": r["kind"], "cond": json.loads(r["cond"] or "{}"), "mmode": r["mmode"], "ok": bool(r["norm_ok"]),
                "value": json.loads(r["norm_value"]) if r["norm_value"] is not None else None, "nx": json.loads(r["display"]) if r["display"] else {},
                "raw": r["raw"], "source": r["source"], "review": r["review"], "supersedes": r["supersedes"]})
        for eid_, drop in corr_src.items():          # the source of an undecided/rejected correction is never listed
            drop = drop - corr_ok[eid_]
            if drop:
                srcs[eid_] = [x for x in srcs[eid_] if x["sid"] not in drop]
        for r in con.execute("SELECT a.* FROM absences a JOIN entities e ON e.id=a.entity_id WHERE e.category=?", (cat,)):
            absn[r["entity_id"]][r["key"]].append(dict(r))
        for r in con.execute("SELECT d.* FROM documents d JOIN entities e ON e.id=d.entity_id WHERE e.category=?", (cat,)):
            docs[r["entity_id"]].append(dict(r))
        parent_of = {eid: e["parent_id"] for eid, e in ents.items() if e["parent_id"] in ents}

        trusted, cyc = view(ents, claims, absn, specdefs, parent_of, {"accepted"}, p.get("identity"))
        preview, _ = view(ents, claims, absn, specdefs, parent_of, {"accepted", "candidate"}, p.get("identity"))
        gone = {eid for eid in ents if not pol.identity_ok(({"url": s["url"], "linked_from": s.get("linked_from")} for s in srcs[eid]), "free")}
        gone_all += len(gone)
        withheld = gate_view(pol, trusted, ents, srcs, claims, {"accepted"}, gone)
        gate_view(pol, preview, ents, srcs, claims, {"accepted", "candidate"}, gone)

        def selectable(eid, specs):
            if ents[eid]["kind"] == "revision" and not cfg.get("revision_rows"):
                return False        # revisions are published inside their model's detail (and as their own detail file); index rows are opt-in
            return eid not in gone and ents[eid]["kind"] != "family" and any(has_value(r) for r in specs.values()) \
                and catmeta.passes_market_filter(cfg, idents[eid])

        rows_t = [eid for eid in sorted(ents) if selectable(eid, trusted[eid])]

exec
/bin/bash -lc "rg -n 'def attach_claims|add_src\\(|snapshot.*sha256|sha256.*snapshot' scripts/import.py crawler/adapters/_contract.py; rg -n 'source|snapshot|linked_from' crawler/adapters/_contract.py | head -65; sed -n '1,100p' reviews/2026-12-18-codex-review-r23.md; ls raw/router_eol raw/router-eol state 2>/dev/null" in /home/pranavsh/projects/specsheet
 exited 2 in 157ms:
scripts/import.py:178:def add_src(e, pr, rec, sid="s1"):
scripts/import.py:246:def attach_claims(pr, rec, sid, resolve, default=None):
scripts/import.py:252:        add_src(e, pr, rec)
scripts/import.py:300:    fam.name = title; fam.idhint = f"{brand}-{slug(pk['value'])}"; fam.aliases[title] = "marketing_name"; add_src(fam, pr, rec)
scripts/import.py:311:            add_ident(mt, i, role="key", level="model"); add_src(mt, pr, rec); mts[i["value"]] = mt
scripts/import.py:327:            e.lifecycle = "current"; e.aliases[title] = "marketing_name"; add_src(e, pr, rec)
scripts/import.py:362:    fam.idhint = f"{brand}-{slug(rec['ref'])}"; fam.name = title; fam.aliases[title] = "marketing_name"; add_src(fam, pr, rec)
scripts/import.py:374:                add_ident(e, i, role="key", level="model"); add_src(e, pr, rec); e.aliases[title] = "marketing_name"
scripts/import.py:386:                add_ident(e, i, role="key", level="configuration"); add_src(e, pr, rec); e.aliases[title] = "marketing_name"
scripts/import.py:406:    e.idhint = f"{brand}-{slug(models[0]['value'])}"; e.name = title; e.lifecycle = "current"; e.aliases[title] = "marketing_name"; add_src(e, pr, rec)
scripts/import.py:527:                fam.idhint = fam.idhint or f"{brand}-{slug(series)}"; fam.name = fam.name or title; add_src(fam, pr, rec)
scripts/import.py:535:            add_ident(e, i, role="key", level="model"); add_src(e, pr, rec)
scripts/import.py:549:            add_ident(e, i, role="key", level="configuration"); add_src(e, pr, rec)
scripts/import.py:642:    add_ident(e, mi, role="key", level="model"); add_src(e, pr, rec)
scripts/import.py:668:            add_ident(pk, i, role="key", level="package"); add_src(pk, pr, rec)
scripts/import.py:679:                add_ident(rv, dict(i, market=i.get("market") or mi.get("market")), role="key", level="revision"); add_src(rv, pr, rec)   # a revision is sold where its model is
scripts/import.py:752:    add_src(e, pr, rec)
scripts/import.py:765:        add_ident(ce, sku, role="key", level="configuration"); add_src(ce, pr, rec); ce.aliases.setdefault(e.name, "marketing_name")
6:Adapter contract (ARCHITECTURE.md section 15.5) + shared helpers: dataclasses, append-only snapshot
9:raw/<source>/snapshots.jsonl   append-only {snapshot, ref, url, final_url, status, fetched_at, etag, last_modified, adapter, blob}
10:raw/<source>/blobs/<sha256><ext>  content addressed, never overwritten
11:raw/<source>/parsed/<key>.json    derived ParseResult (rebuildable from blobs; not authoritative)
12:raw/<source>/discovery.json       latest Discovery (refs + checkpoint)
28:    source_id: str
44:    snapshot: str
63:    sources: list = field(default_factory=list)   # extension: record-level sources[] that claims' "s1" point at
68:    def __init__(self, source_id):
69:        self.dir = ROOT / "raw" / source_id
71:        self.log = self.dir / "snapshots.jsonl"
81:    def path(self, snapshot: str, ext: str) -> Path:
82:        return self.blobs / f"{snapshot.split(':', 1)[1]}{ext}"
84:    def read(self, snapshot: str, ext: str) -> bytes:
85:        return self.path(snapshot, ext).read_bytes()
88:        rec = {"snapshot": snap.snapshot, "ref": asdict(snap.ref)["key"], "url": snap.ref.url, "final_url": snap.final_url,
90:               "last_modified": snap.headers.get("last_modified"), "adapter": adapter, "blob": f"blobs/{snap.snapshot.split(':',1)[1]}{ext}"}
94:    def snapshots(self):
100:        for s in self.snapshots():
106:        """Body of a snapshot-log record (ext is whatever the record's blob path says)."""
110:def http_snapshot(store, ref, url, delay, ext, adapter, headers=None, store_body=True):
111:    """GET through shared Net; append snapshot record + blob. Non-200 still logged (status), no blob."""
129:def claim(entity, key, value, unit, raw, source, adapter, stage, observed, locator=None, quote=None, conditions=None, status="known"):
130:    cid = "c_" + hashlib.sha256("|".join(map(str, (entity, key, json.dumps(value), json.dumps(conditions), source, adapter))).encode()).hexdigest()[:16]
132:         "source": "s1", "method": {"stage": stage, "extractor": adapter}, "observed_at": observed, "review": {"state": "candidate"}}
Reading additional input from stdin...
OpenAI Codex v0.164.0
--------
workdir: /home/pranavsh/projects/specsheet
model: gpt-6.1-sol
provider: openai
approval: on-request
sandbox: read-only
reasoning effort: none
reasoning summaries: none
session id: 01a28cad-312d-76c1-8fde-d8c0df415590
--------
user
Review this uncommitted diff in the specsheet repo (git diff). It makes scripts/import.py add_src carry sources[].linked_from so document_host sources (NETGEAR EOS CSV on assets.contentstack.io, adapter crawler/adapters/router_eol.py) get a source_links row (consumer ~line 1336) and pass source policy (data/source-policy*). Check correctness, any other adapter whose sources[] carry linked_from that would now change tier/publication unexpectedly, the setdefault-by-snapshot keying, and the test. Report P1/P2/P3 findings tersely, file:line.
warning: Configured value for `windows.sandbox` is disallowed by requirements; falling back to required value Some(Elevated). Details: invalid value for `windows.sandbox`: `None` is not in the allowed set [Elevated] (set by enterprise-managed requirements Baseline (regulated-workspace-default-fallback))
warning: Configured value for `approval_policy` is disallowed by requirements; falling back to required value OnRequest. Details: invalid value for `approval_policy`: `Never` is not in the allowed set [OnRequest, UnlessTrusted] (set by enterprise-managed requirements Baseline (regulated-workspace-default-fallback))
warning: Configured value for `windows.sandbox` is disallowed by requirements; falling back to required value Some(Elevated). Details: invalid value for `windows.sandbox`: `None` is not in the allowed set [Elevated] (set by enterprise-managed requirements Baseline (regulated-workspace-default-fallback))
codex
I’ll review the diff, trace source policy and snapshot deduplication, and check adapters that emit `sources[].linked_from`.
exec
/bin/bash -lc 'git diff -- scripts/import.py crawler/adapters/router_eol.py data/source-policy*; git status --short' in /home/pranavsh/projects/specsheet
 succeeded in 153ms:
diff --git a/scripts/import.py b/scripts/import.py
index 740d2d9f3..04090d8fb 100644
--- a/scripts/import.py
+++ b/scripts/import.py
@@ -178,7 +178,8 @@ def add_ident(e, i, role=None, level=None):
 def add_src(e, pr, rec, sid="s1"):
     s = next((x for x in pr["sources"] if x["id"] == sid), None) or {"id": sid, "url": rec["url"], "tier": "manufacturer"}
     e.srcs.setdefault(rec["snapshot"], {"url": s["url"], "tier": s.get("tier", "manufacturer"), "label": s.get("label") or s.get("title"),
-                                       "snapshot": rec["snapshot"], "retrieved_at": rec.get("fetched_at")})
+                                       "snapshot": rec["snapshot"], "retrieved_at": rec.get("fetched_at"),
+                                       **({"linked_from": s["linked_from"]} if s.get("linked_from") else {})})   # r23: document_host edge -> source_links
 
 
 def mark_delisted(worlds, listing, seen=None):
 M scripts/import.py
 M tests/test_a2_router_r22.py
?? reviews/2026-12-18-codex-review-r23.md
?? team/briefs/coord-2026-12-18-r23-A2-netgear.md
?? team/reports/2026-12-18-A2-netgear-r23.md

exec
/bin/bash -lc "rg --files -g AGENTS.md -g '*source*policy*' -g '*import*test*' -g '*test*import*'" in /home/pranavsh/projects/specsheet
 succeeded in 126ms:
data/source-policy.yaml
scripts/source_policy.py
tests/test_source_policy.py

exec
/bin/bash -lc "git diff; rg --files -g AGENTS.md -g '"'!node_modules'"' /home/pranavsh/projects 2>/dev/null | head -60" in /home/pranavsh/projects/specsheet
 succeeded in 374ms:
diff --git a/scripts/import.py b/scripts/import.py
index 740d2d9f3..04090d8fb 100644
--- a/scripts/import.py
+++ b/scripts/import.py
@@ -178,7 +178,8 @@ def add_ident(e, i, role=None, level=None):
 def add_src(e, pr, rec, sid="s1"):
     s = next((x for x in pr["sources"] if x["id"] == sid), None) or {"id": sid, "url": rec["url"], "tier": "manufacturer"}
     e.srcs.setdefault(rec["snapshot"], {"url": s["url"], "tier": s.get("tier", "manufacturer"), "label": s.get("label") or s.get("title"),
-                                       "snapshot": rec["snapshot"], "retrieved_at": rec.get("fetched_at")})
+                                       "snapshot": rec["snapshot"], "retrieved_at": rec.get("fetched_at"),
+                                       **({"linked_from": s["linked_from"]} if s.get("linked_from") else {})})   # r23: document_host edge -> source_links
 
 
 def mark_delisted(worlds, listing, seen=None):
diff --git a/tests/test_a2_router_r22.py b/tests/test_a2_router_r22.py
index c93aa86b2..d63b903af 100644
--- a/tests/test_a2_router_r22.py
+++ b/tests/test_a2_router_r22.py
@@ -64,6 +64,18 @@ class T(unittest.TestCase):
             self.assertNotIn("http", str(c.get("value")) + c["raw"])
         self.assertNotIn("linked_from", R.parse_bundle(snap(), {"maker": "glinet", "brand": "gl_inet", "model": "GL-AR750", "rows": [list(R.gl_rows(GL)[1])]}).sources[0])
 
+    def test_add_src_keeps_linked_from(self):      # r23 root cause: import.add_src dropped sources[].linked_from -> no source_links row -> withheld
+        import importlib.util
+        sp = importlib.util.spec_from_file_location("imp_r23", CODE / "scripts" / "import.py")
+        m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
+        class E: srcs = {}
+        rec = {"snapshot": "sha256:ab", "url": "https://x/doc", "fetched_at": "t"}
+        pr = {"sources": [{"id": "s1", "url": "https://x/doc", "tier": "manufacturer", "linked_from": R.NG_PAGE}]}
+        e = E(); e.srcs = {}; m.add_src(e, pr, rec)
+        self.assertEqual(e.srcs["sha256:ab"]["linked_from"], R.NG_PAGE)
+        e2 = E(); e2.srcs = {}; m.add_src(e2, {"sources": [{"id": "s1", "url": "https://x/doc"}]}, rec)
+        self.assertNotIn("linked_from", e2.srcs["sha256:ab"])
+
 
 if __name__ == "__main__":
     unittest.main()
/home/pranavsh/projects/xpadneo/misc/AGENTS.md
/home/pranavsh/projects/xpadneo/lib/AGENTS.md
/home/pranavsh/projects/xpadneo/hid-xpadneo/src/xpadneo/AGENTS.md
/home/pranavsh/projects/xpadneo/hid-xpadneo/src/AGENTS.md
/home/pranavsh/projects/xpadneo/hid-xpadneo/AGENTS.md
/home/pranavsh/projects/xpadneo/docs/licensing/AGENTS.md
/home/pranavsh/projects/xpadneo/docs/descriptors/AGENTS.md
/home/pranavsh/projects/xpadneo/docs/AGENTS.md
/home/pranavsh/projects/xpadneo/docs/heuristics/AGENTS.md
/home/pranavsh/projects/xpadneo/docs/reports/AGENTS.md
/home/pranavsh/projects/xpadneo/AGENTS.md
raw/router-eol:
blobs
discovery.json
parsed
snapshots.jsonl

state:
r2-snapshots
specsheet.sqlite

exec
/bin/bash -lc "rg -n 'def source' crawler/adapters/_*.py; sed -n '235,262p' scripts/import.py; sed -n '1,100p' team/reports/2026-12-18-A2-netgear-r23.md; sed -n '1,85p' tests/test_source_policy.py; sed -n '1,60p' tests/test_documents.py; sed -n '1,100p' scripts/source_policy.py; rg -n 'netgear.com' data/source-policy.yaml" in /home/pranavsh/projects/specsheet
 succeeded in 161ms:
crawler/adapters/_charger.py:37:def source(snap, title):
crawler/adapters/_lt.py:33:def source(snap, title):
                lv = [str(seen[(sid, snap)])[:10] for sid, _r, snap in e.obs if (seen or {}).get((sid, snap))]
                e.extra["recall_only"] = {"last_verified": max(lv)} if lv else {}
                e.lifecycle = None
                n += 1
    return n


def obs_of(sid, rec):
    return (sid, str(rec["ref"]), rec["snapshot"])


def attach_claims(pr, rec, sid, resolve, default=None):
    n = 0
    for c in pr["claims"]:
        e = resolve(c.get("locator") or {}) or default
        if e is None:
            continue
        add_src(e, pr, rec)
        e.claims.append((c, obs_of(sid, rec)))
        n += 1
    return n


PARSER = {"current": None}       # parser (id@version) of the observation being imported: relation policies are pinned to it


def link(child, typ, parent, method):
    if child is not None and parent is not None and child is not parent and not any(r[0] == typ and r[1] is parent for r in child.rels):
# A2-netgear r23 report (2026-12-18). No commits, no network, no import run.
Root cause: scripts/import.py add_src() copied only url/tier/label/snapshot/retrieved_at from the adapter's sources[] entry, dropping `linked_from`. So
state db had the 9 contentstack sources (netgear-mk73, mk73s, ms70, rax120, rax36, rax40v2, rax41, rbk852, rbse960) with NO source_links row; policy then saw a bare
assets.contentstack.io document_host URL (free:false) -> "withheld: no source allowed in this tier". Adapter (router_eol.py) and policy were correct.
Verified with scripts/source_policy.load(): allowed(url,"free") False without linked_from, True with linked_from=https://www.netgear.com/about/eos/ (inherited_from www.netgear.com).
Fix: scripts/import.py add_src now carries `linked_from` when present. Only router_eol emits sources[].linked_from (grep of crawler/), so no other adapter changes behaviour.
Policy semantics unchanged. Tests: tests/test_a2_router_r22.py +1 test (add_src keeps linked_from), 6 pass.
Needed: coordinator re-run import (+build/release) under lock. Expected: 9 NETGEAR models publish sup.eol_policy + sup.security_updates_until (claims still require claim/router-eol@2 approved, already done in r22).
Files: scripts/import.py, tests/test_a2_router_r22.py, this report.
"""Licensing gate (scripts/source_policy.py over data/source-policy.yaml): fixtures F1-F16 of team/briefs/pm-2026-11-24-licensing-gate.md.

An end-to-end fixture (throwaway SPECSHEET_ROOT, real scripts/import.py + v1_publish.publish + build.policy_outputs + build_r2.py for both
tiers) plus unit cases on the gate. Fixture policies: tests/fixtures/source-policy/.

  python3 -I tests/test_source_policy.py
"""
import gzip, json, os, re, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

CODE = Path(__file__).resolve().parent.parent
FX = CODE / "tests" / "fixtures" / "source-policy"
sys.path.insert(0, str(CODE / "scripts"))
import source_policy as SP  # noqa: E402

PROFILE = """
profile_format: specsheet.category-profile/1
category: widgets
version: 0.1.0
label: Widgets
identity: {levels: [family, model, revision, package], primary_key: manufacturer model number}
groups: [{id: general, label: General}]
index_rows: {substantive_keys: [gen.size, gen.kind, gen.color, gen.note], certification_keys: [cert.tier]}
specs:
  - {key: gen.size, label: Size, group: general, type: number, unit: in, tier: core, level: model, facet: {kind: range, bins: [20]}, sources: [x]}
  - {key: gen.kind, label: Kind, group: general, type: enum, enum: [alpha, beta], tier: core, level: model, facet: true, sources: [x]}
  - {key: gen.color, label: Colour, group: general, type: enum, enum: [teal, red], tier: core, level: model, facet: true, sources: [x]}
  - {key: gen.note, label: Note, group: general, type: text, tier: detail, level: model, sources: [x]}
  - {key: cert.tier, label: Certification tier, group: general, type: enum, enum: [gold, silver], tier: core, level: model, facet: true, sources: [x]}
"""
CATEGORY = "name: Widgets\ndescription: Fixture.\ncolumns: [gen.size, gen.kind, gen.color, cert.tier]\nidentity_scope: {cross_market_brands: \"*\", market_scoped_brands: []}\n"
# source id -> (url base, tier, extractor, keys)
SRC = {"maker-us": ("https://www.maker.example/p/", "manufacturer", "maker@1", ["gen.size", "gen.kind", "gen.note"]),
       "shop": ("https://www.shop.example/item/", "retailer", "shop@1", ["gen.size", "gen.color", "cert.tier"]),
       "cert": ("https://data.cert.example/r/", "certifier", "cert@1", ["cert.tier", "gen.size"]),
       "ref": ("https://ref.maker.example/", "manufacturer", "ref@1", ["gen.size", "gen.kind"]),
       "unk": ("https://unknown.example/", "manufacturer", "unk@1", ["gen.size"]),
       "hold": ("https://www.hold.example/", "manufacturer", "hold@1", ["gen.size", "gen.kind"])}
NOTE = 'See <a href="https://www.maker.example/docks">docks</a>'
ITEMS = {   # source -> [(model, {key: value})]
    "maker-us": [("W-100", {"gen.size": 12, "gen.kind": "alpha", "gen.note": NOTE})],
    "shop": [("W-100", {"gen.size": 12, "gen.color": "teal"}),      # F2 same value as maker; F1 gen.color only from a free:false domain
             ("W-200", {"gen.size": 22, "gen.color": "teal"}),      # F8 identity only from the free:false domain
             ("W-800", {"cert.tier": "gold"})],                     # F14 would be a certification-only row
    "cert": [("W-100", {"cert.tier": "gold", "gen.size": 12}),      # F5 granted source beside the maker
             ("W-700", {"cert.tier": "silver"})],                   # F14 granted certification-only row
    "ref": [("W-300", {"gen.size": 30, "gen.kind": "beta"})],       # F4 free but not paid
    "unk": [("W-400", {"gen.size": 40})],                           # F6 unlisted domain
    "hold": [("W-500", {"gen.size": 50, "gen.kind": "beta"})],      # F9 withhold_keys [gen.kind]
}


def run(args, env=None, ok=True):
    e = {k: v for k, v in os.environ.items() if k != "RELEASE"}
    e.update(env or {})
    r = subprocess.run([sys.executable, "-I"] + [str(a) for a in args], env=e, capture_output=True, text=True)
    if ok:
        assert r.returncode == 0, r.stderr[-3000:]
    return r


def tree_text(*dirs):
    out = []
    for d in dirs:
        for p in ([Path(d)] if Path(d).is_file() else Path(d).rglob("*")):
            if p.is_file():
                b = p.read_bytes()
                out.append(gzip.decompress(b).decode() if p.suffix == ".gz" else b.decode())
    return "\n".join(out)


class Fixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = t = Path(tempfile.mkdtemp(prefix="specsheet-policy-"))
        os.symlink(CODE / "schemas", t / "schemas")
        (t / "research" / "widgets").mkdir(parents=True)
        (t / "research" / "widgets" / "spec-profile.yaml").write_text(PROFILE)
        (t / "research" / "widgets" / "category.yaml").write_text(CATEGORY)
        (t / "data" / "decisions").mkdir(parents=True)
        pols = ["format: specsheet.policies/1", "claim_policies:"]
        for sid, (_, tier, ext, keys) in SRC.items():
            pols += [f"  - id: claim/{sid}@1", '    since: "2026-11-24"', "    rationale: fixture", '    approval: {state: approved, by: fixture-approver, at: \"2026-11-26\"}',
                     f"    match: {{extractors: [{ext}], source_ids: [{sid}], kinds: [official], tiers: [{tier}], statuses: [known], keys: [{', '.join(keys)}]}}"]
        pols += ["relation_policies: []"]
#!/usr/bin/env python3
"""Document pipeline fixtures (A3 document pipeline 2026-11-24): crawler/documents.py (classification, decisions), crawler/adapters/_docparse.py
(PDO/PPS rows), scripts/docattach.py (identity guard, port attribution, claims), scripts/resolve.py (provenance conditions, item merge, gate
support), scripts/source_policy.py (document_host inheritance), policy pinning.

Cases required by the brief: the A2667 manual (PPS recorded per port only where the manual attributes it), a multi-model manual, an OCR doc,
a non-English duplicate, a document whose model text does not match the linking page."""
import json, os, sys, tempfile, unittest
from pathlib import Path

CODE = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(CODE / "scripts"), str(CODE / "crawler"), str(CODE / "crawler" / "adapters")]
import importlib  # noqa: E402
import documents as D  # noqa: E402
import _docparse as X  # noqa: E402
import docattach as DA  # noqa: E402
import docspec_attach as DS  # noqa: E402
import resolve as R  # noqa: E402
import source_policy as SP  # noqa: E402
import yaml  # noqa: E402

FIX = CODE / "tests" / "fixtures" / "documents"
A2667 = json.loads((FIX / "a2667-manual.json").read_text())
PAGE_PORTS = [{"name": "USB-C 1", "type": "usb_c", "direction": "out", "max_w": 65, "fixed_pdos": None, "pps": None},
              {"name": "USB-C 2", "type": "usb_c", "direction": "out", "max_w": 65, "fixed_pdos": None, "pps": None},
              {"name": "USB-A", "type": "usb_a", "direction": "out", "max_w": 22.5, "fixed_pdos": None, "pps": None}]


IDC = {"identity": "text_layer", "identity_scope": "document", "identity_variant": "exact"}


def page(n, lines, method="text_layer", conf=None, tok=None):
    """tok (OCR pages): one token confidence for every word, or {word: conf} overrides on top of `conf` (the word-level sidecar)."""
    p = {"n": n, "method": method, "text": "\n".join(lines), "blocks": [] if method == "ocr" else [{"lines": lines}]}
    if conf is not None:
        p["ocr_conf"] = conf
    if method == "ocr" and tok is not None:
        over = tok if isinstance(tok, dict) else {}
        base = tok if not isinstance(tok, dict) else conf
        p["tokens"] = [[[w, over.get(w, base)] for w in l.split(" ") if w] for l in lines]
    return p


def parsed(doc):
    return {"power": X.power_output(doc), "text": X.full_text(doc), "id_pages": DA._id_pages(doc), "pages": len(doc["pages"]), "ocr_pages": 0}


def pports(rows):
    return [(r["name"], [t for t in DA.P.port_tokens(r["name"]) if t], r) for r in rows]


class A2667Manual(unittest.TestCase):
    def test_single_port_rows_only(self):
        rows = {r["name"]: r for r in X.power_output(A2667)["ports"]}
        self.assertEqual(set(rows), {"USB-C1 / USB-C2", "USB-A"})          # combination sections ('Use Two Ports') never set a port
        c = rows["USB-C1 / USB-C2"]
        self.assertEqual((c["mode"], c["pps"], c["max_w"]), ("single", "3.3-16V 3.25A", 65))
        self.assertEqual(c["fixed_pdos"], "5V3A 9V3A 15V3A 20V3.25A")
        self.assertIsNone(rows["USB-A"]["pps"])

#!/usr/bin/env python3
"""The ONE reader of data/source-policy.yaml (PM D1.3; team/briefs/pm-2026-11-24-licensing-gate.md). Gates the free static build
(scripts/build.py via v1_publish.py), the Worker query pack (scripts/build_r2.py --tier free) and the paid export (build_r2.py --tier paid).

  load(path=None) -> Policy          validate + load (SystemExit on an invalid file); path default: $SPECSHEET_SOURCE_POLICY,
                                     else <SPECSHEET_ROOT>/data/source-policy.yaml, else the repo's data/source-policy.yaml
  Policy.disposition(url)            {free, paid, licence_grant, withhold_keys, domain, listed}
  Policy.gate(record, tier)          published record -> gated record | None (tier: free | paid)
  Policy.gate_spec(key, spec, tier, url_of, support)   one resolved spec (used by v1_publish before the source table is remapped)
  Policy.crawl(url)                  agent | human_only | none: may OUR crawler fetch this host (D9, policy 2026-11-25.1)
  python3 -I scripts/source_policy.py [check|unlisted DOCS_API]

Gate semantics (per value, per tier): a source the tier disallows, or whose `withhold_keys` contains the key, is removed. The value is
kept iff a REMAINING source independently supports it (its own claim for that key equals the published value: `support`, from the
claims; without `support` the spec's sources[] are trusted to list supporters only, which is what this gate outputs). Otherwise the value
becomes {status: not_published, value: null, sources: []}. A record none of whose own sources is allowed is omitted from the tier.
Every kept sources[] entry carries licence_grant (a value is under our grant iff one of its sources has licence_grant: true).
Expression guard: string values carrying markup or URLs (copied page text) are never published, names lose markup.

Crawl permission (D9, 2026-11-25.1) is separate from publication: `crawl: agent` = our crawler may fetch it (robots still apply), `human_only` =
agents never fetch it, a person may read it and cite it through the corrections flow (D9.2), `none` = excluded (nobody cites it; requires
free: false). Absent = agent (a listed maker/government host, unchanged). Kind `measurement` = an independent measuring source (D10): it must
state `crawl`, and its values are free, linked facts only (paid and licence_grant false).
"""
import copy, hashlib, json, os, re, sys, urllib.parse
from collections import Counter, defaultdict
from pathlib import Path

import yaml

CODE = Path(__file__).resolve().parent.parent
TIERS = ("free", "paid")
LICENSE = {"license": "ODbL-1.0", "license_url": "https://opendatacommons.org/licenses/odbl/1-0/",
           "license_scope": "compilation + values whose sources[] include licence_grant:true; other values are facts with links, not licensed by us"}
TOP_KEYS = {"policy_version", "changelog", "defaults", "record_rules", "sources"}
DEFAULT_KEYS = {"unlisted", "fail_release_on_unlisted"}
RULE_KEYS = {"drop_record_fields", "exclude_demo_records", "exclude_categories", "withheld_status"}
SOURCE_KEYS = {"domain", "match", "kind", "credit", "free", "paid", "licence_grant", "evidence", "withhold_keys", "categories", "conditions",
               "to_clear", "audit_ref", "inherit", "crawl", "path"}
KINDS = {"government", "certification", "maker", "retail_or_review", "document_host", "measurement", "crowd"}
MATCH = ("exact", "subdomains", "path_prefix")     # path_prefix (corrections flow, 2026-11-25.2): `path` under the domain or a subdomain of it
CRAWL = ("agent", "human_only", "none")
EVIDENCE_KEYS = {"level", "refs", "checked", "note"}
LEVELS = {"fetched", "search", "blocked", "none"}
FLAGS = ("free", "paid", "licence_grant")
EXPR = re.compile(r"<\s*/?\s*[a-zA-Z][^>]*>|https?://|\bwww\.[a-z0-9-]+\.[a-z]")
TAG = re.compile(r"<\s*/?\s*[a-zA-Z][^>]*>")
WITHHELD_NOTE = "withheld: no source allowed in this tier supports this value (data/source-policy.yaml)"
EXPR_NOTE = "withheld: source text, not a fact (expression guard)"


def default_path():
    if os.environ.get("SPECSHEET_SOURCE_POLICY"):
        return Path(os.environ["SPECSHEET_SOURCE_POLICY"])
    root = os.environ.get("SPECSHEET_ROOT")
    if root and (Path(root) / "data" / "source-policy.yaml").exists():
        return Path(root) / "data" / "source-policy.yaml"
    return CODE / "data" / "source-policy.yaml"


def host_of(url):
    """Hostname of a source URL: lowercased, trailing dot and port stripped; userinfo never counts (urllib .hostname)."""
    try:
        h = urllib.parse.urlsplit(str(url or "").strip()).hostname or ""
    except ValueError:
        return ""
    return h.lower().rstrip(".")


DOC_URL = re.compile(r"\.(?:pdf|docx?|xlsx?|zip|png|jpe?g|webp)$|documentrequesthandler", re.I)


def is_document_url(url):
    """A URL that is itself a document (file), never a page: it cannot be an inheritance endpoint for a document_host document."""
    try:
        path = urllib.parse.urlsplit(str(url or "")).path
    except ValueError:
        return True
    return bool(DOC_URL.search(path))


def is_expression(v):
    if isinstance(v, str):
        return bool(EXPR.search(v))
    if isinstance(v, list):
        return any(is_expression(x) for x in v)
    if isinstance(v, dict):
        return any(is_expression(x) for x in v.values())
    return False


def _canon(v):
    return json.dumps(v, sort_keys=True, ensure_ascii=False)


ANY = object()


class PolicyError(SystemExit):
    pass
24:  - {version: "2026-12-18.1", by: A2-router r22, note: "A2-router r22 (brief coord-2026-12-18-r22-A2-router; robots read 2026-12-18 with the crawler UA before any request). Document hosts for router EOL/EOS lists, kind document_host, inherit linking_page, crawl agent: static.tp-link.com (robots 404 = unrestricted; TP-Link EOS list PDFs linked from tp-link.com/us/support/faq/3562), privacy.tp-link.com (robots 404; TP-Link End-of-Life Policy page), assets.contentstack.io (robots 404; NETGEAR EOS product list CSV linked from netgear.com/about/eos). Terms: parent makers (TP-Link, NETGEAR) already flipped to agent by 2026-12-01.2. Provisional."}
40:  - {version: "2026-12-01.2", by: owner, note: "OWNER OVERRIDE 2026-12-01 (chat: \"For any manufacturer we've skipped for this reason, let's go ahead and collect their specs too\", following \"Specs should be public data\"): every kind:maker host that was crawl human_only because of its TERMS (automated-collection / scraping / personal non-commercial clauses; audit r11 bases A/R/X/B, A2 lane flips .6/.7/.9, Samsung/Apple .6 ruling, LG .8, APC .2, AOC .4/.5) -> crawl agent: www.lg.com, www.asus.com, www.samsung.com, www.tp-link.com, rog.asus.com, us.tcl.com, www.ecovacs.com, www.netgear.com, www.belkin.com, www.bluettipower.com, www.goalzero.com, us.ecoflow.com, www.ankersolix.com, sharge.com, www.jackery.com, levoit.com, www.choetech.com, satechi.net, www.hypershop.com, www.aukey.com, byjasco.com, support.apple.com, austere.com, plugable.com, www.nekteck.com, www.downloads.netgear.com, downloads1.netgear.com, images.samsung.com, www.apple.com, apple.com, www.se.com, www.apc.com, us.eufy.com, us.switch-bot.com, www.lefant.com, www.yeedi.com, www.proscenic.com, www.tapo.com, www.dji.com, zendure.com, www.dabbsson.com, vtoman.com, www.fossibot.com, www.aoc.com, www.otterbox.com, www.esrtech.com, gonimble.com, www.lention.com, www.creelighting.com, www.gelighting.com, www.ledvanceus.com, us.govee.com, nanoleaf.me, www.feit.com, us.sengled.com, www.kasasmart.com, us.narwal.com, www.wyze.com, www.hp.com. www.aoc.com free false -> true (storage clause overridden). NOT flipped: hosts whose robots.txt opts out Claude/AI crawlers by name (www.viewsonic.com, www.bissell.com, www.winixamerica.com, www.ledvance.com: our UA token differs, so robots.py would not stop us; the site's stated wish governs) and evidence-blocked hosts (403/Akamai/reset: cyberpowersystems, assets.tripplite, kingston, sharkclean, acer, gigabyte, eaton, cync, lifx, www.sengled.com; no workaround). robots.txt + Crawl-delay still apply on every hop; honest UA; facts + link only; free yes, paid no, licence_grant no unchanged. Reversible per host on any objection (takedowns.md)."}
46:  - {version: "2026-11-26.10", by: coordinator, note: "Terms audit r11 (A5, team/queue/terms-audit-r11.yaml) applied: 22 hosts crawl human_only on basis A/R/X (www.asus.com, www.cyberpowersystems.com, assets.tripplite.com, www.tp-link.com, rog.asus.com, www.kingston.com, us.tcl.com, www.netgear.com, www.winixamerica.com, levoit.com, amazon.com, bhphotovideo.com, slickdeals.net, techradar.com, androidauthority.com, gizmochina.com, the-gadgeteer.com, 9to5toys.com, switchchargers.com, furper.com, byjasco.com, austere.com). 11 basis-B-only hosts (personal non-commercial licence, no automated-access clause) stay agent with to_clear LICENSING, deferred per owner 2026-11-26 (www.sandisk.com, www.gl-inet.com, www.vizio.com, www.dreametech.com, us.mova.tech, www.irobot.com, www.dell.com, www.microsoft.com, learn.microsoft.com, www.razer.com, documents.sandisk.com). NETGEAR s12 ruling covers all 3 netgear hosts. Stored values unchanged (parked (a))."}
57:  - {version: "2026-11-25.5", by: A2-hosts, note: "Document hosts from doc parsers r3 (robots + terms read 2026-11-25, refs per entry). crawl agent, robots allow us, terms have no automated-access clause: www.downloads.netgear.com + downloads1.netgear.com (NETGEAR; the crawler clause binds subscription Services only), dl.ui.com + www.ui.com (Ubiquiti), static.gl-inet.com (GL.iNet), download.microsoft.com (Microsoft; the scraping clause binds AI services only), i.dell.com + www.delltechnologies.com (Dell). All kind maker, maker default disposition (free yes, paid no, no licence grant). crawl human_only (maker facts may be cited by a person, our agents do not fetch): images.samsung.com (Samsung terms: may not 'collect or harvest any information or data from our Sites'), www.apple.com + apple.com (Apple site terms forbid any 'robot, spider' to access or copy the Site). Excluded (free false, crawl none): principledtechnologies.com (vendor-commissioned competitive marketing, not a maker or independent measurement; robots disallow ClaudeBot/anthropic-ai/Claude-Web, * ai-train=no, use=reference). Open: www.samsung.com and support.apple.com stay crawl agent pending coordinator review (same terms as above)."}
208:  - {domain: www.netgear.com, match: exact, kind: maker, credit: NETGEAR official specification pages, categories: [routers], free: true, paid: false, licence_grant: false, evidence: {level: fetched, checked: 2026-11-26, refs: ['https://www.netgear.com/about/terms-and-conditions/ (s12: ''YOU WILL NOT USE THE SERVICES THROUGH ANY AUTOMATED TOOLS ... (INCLUDING SCRIPTS OR WEB CRAWLERS)''; the Terms cover ''websites (including netgear.com ...)'' as Products)']}, crawl: agent, to_clear: 'CONTESTED: 2026-11-25.5 read this clause as binding subscription Services only and set www.downloads.netgear.com (180 values) + downloads1.netgear.com agent. s12 names NETGEAR WEBSITES. The coordinator should rule once for all three hosts. Terms/robots audit r11 (basis A). Stored values stay published pending owner decision (parked (a)); no new agent fetches.'}
365:  - {domain: www.downloads.netgear.com, match: exact, kind: maker, credit: "NETGEAR datasheets", categories: [routers], free: true, paid: false, licence_grant: false, crawl: agent, to_clear: "Coordinator ruling r11: NETGEAR terms s12 bars automated tools/web crawlers on NETGEAR websites (supersedes the 2026-11-25.5 subscription-only reading). Stored values stay published pending owner decision (parked (a)).",
366:     evidence: {level: fetched, checked: 2026-11-25, refs: ["https://www.downloads.netgear.com/robots.txt (403 S3 AccessDenied = no robots file, RFC 9309 4xx: unrestricted)",
367:       "https://www.netgear.com/about/terms-and-conditions/ (s.12 no crawlers binds the subscription Services, s.5.1; no clause on the website or downloads)"]}}
368:  - {domain: downloads1.netgear.com, match: exact, kind: maker, credit: "NETGEAR documents", categories: [routers], free: true, paid: false, licence_grant: false, crawl: agent, to_clear: "Coordinator ruling r11: NETGEAR terms s12 bars automated tools/web crawlers on NETGEAR websites (supersedes the 2026-11-25.5 subscription-only reading). Stored values stay published pending owner decision (parked (a)).",
369:     evidence: {level: fetched, checked: 2026-11-25, refs: ["robots.txt 403 S3 AccessDenied (no robots file)", "terms: see www.downloads.netgear.com"]}}

exec
/bin/bash -lc 'python3 -B -m unittest tests.test_a2_router_r22 tests.test_source_policy' in /home/pranavsh/projects/specsheet
 exited 1 in 1316ms:
......E...
======================================================================
ERROR: setUpClass (tests.test_source_policy.Fixture)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/home/pranavsh/projects/specsheet/tests/test_source_policy.py", line 75, in setUpClass
    cls.tmp = t = Path(tempfile.mkdtemp(prefix="specsheet-policy-"))
                       ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3.12/tempfile.py", line 512, in mkdtemp
    prefix, suffix, dir, output_type = _sanitize_params(prefix, suffix, dir)
                                       ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3.12/tempfile.py", line 265, in _sanitize_params
    dir = gettempdir()
          ^^^^^^^^^^^^
  File "/usr/lib/python3.12/tempfile.py", line 454, in gettempdir
    return _os.fsdecode(_gettempdir())
                        ^^^^^^^^^^^^^
  File "/usr/lib/python3.12/tempfile.py", line 447, in _gettempdir
    tempdir = _get_default_tempdir()
              ^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3.12/tempfile.py", line 362, in _get_default_tempdir
    raise FileNotFoundError(_errno.ENOENT,
FileNotFoundError: [Errno 2] No usable temporary directory found in ['/tmp', '/var/tmp', '/usr/tmp', '/home/pranavsh/projects/specsheet']

----------------------------------------------------------------------
Ran 9 tests in 0.815s

FAILED (errors=1)

exec
/bin/bash -lc 'python3 -B -m unittest tests.test_a2_router_r22 tests.test_source_policy' in /home/pranavsh/projects/specsheet
2026-12-19T05:02:03.932362Z ERROR codex_app_server::bespoke_event_handling: request failed with client error: JSONRPCErrorError { code: -32000, data: None, message: "command execution approval is not supported in exec mode for thread `01a28cad-312d-76c1-8fde-d8c0df415590`" }
 exited 1:
2026-12-19T05:02:03.933572Z ERROR codex_core::tools::router: error=exec_command failed: CreateProcess { message: "Rejected(\"approval request failed\")" }
codex
Only `router_eol` emits `sources[].linked_from`; Samsung carries it in discovery hints but does not copy it into sources. The six router tests pass. The broader policy suite needs temporary files, which the read-only sandbox blocked; approval for the rerun was unavailable. I’m checking whether snapshot deduplication can affect the NETGEAR path.
exec
/bin/bash -lc "sed -n '25,45p' crawler/adapters/_lt.py; sed -n '28,48p' crawler/adapters/_charger.py; sed -n '68,85p' crawler/adapters/_contract.py; rg -n 'router-eol|router_eol' scripts/import.py scripts/registry.py; rg -n 'class ' tests/test_source_policy.py; rg -n --glob '*.py' 'sources.*hints|hints.*sources|sources.*\\*\\*' crawler/adapters" in /home/pranavsh/projects/specsheet
 succeeded in 172ms:


def ident(scheme, value, level, issuer, role="key", market="US", **extra):
    d = {"scheme": scheme, "value": value, "value_raw": value, "issuer": issuer, "market": market, "package_level": level, "role": role, "sources": ["s1"]}
    d.update(extra)
    return d


def source(snap, title):
    return {"id": "s1", "url": snap.ref.url, "snapshot": snap.snapshot, "tier": "manufacturer", "title": title}


def add(pr, adapter, snap, key, value, raw, loc_kind, loc_val, label, entity=None):
    if value in (None, "", []):
        return
    pr.claims.append(C.claim(entity or loc_val, key, value, None, raw if isinstance(raw, str) else " | ".join(raw), "s1", adapter, "adapter",
                             snap.fetched_at, locator={loc_kind: loc_val, "label": label}))


def mapped(pr, adapter, snap, labelmap, label, ls, loc_kind, loc_val):
    """Emit claims for one labelled cell. labelmap[label] = key | [keys] | callable(lines)->[(key, value)]."""
    s = re.sub(r"</(li|p|div|tr|h\d|dd|dt)>|<br\s*/?>|<li[^>]*>|\n", "\n", s)
    out = []
    for ln in s.split("\n"):
        t = clean(ln)
        if t:
            out.append(t)
    return out


def source(snap, title):
    return {"id": "s1", "url": snap.ref.url, "snapshot": snap.snapshot, "tier": "manufacturer", "title": title}


def ident(scheme, value, level, issuer, role="key", market="US", **extra):
    d = {"scheme": scheme, "value": value, "value_raw": value, "issuer": issuer, "market": market, "package_level": level, "role": role, "sources": ["s1"]}
    d.update({k: v for k, v in extra.items() if v is not None})
    return d


KIND_NOT = re.compile(r"wireless|magsafe|magnetic|\bqi2?\b|power ?bank|battery pack|\bhub\b|docking station|charg(?:er|ing) cable|^\W*(?:usb[- ]?c )?cable\b|\bstand\b|"
                      r"\b\d\s*-?\s*pack\b|\bbundle\b|power strip|surge|outlet extender|\b[23]-in-1\b", re.I)    # 2/3-in-1 = wireless phone+watch+earbuds sets
    def __init__(self, source_id):
        self.dir = ROOT / "raw" / source_id
        self.blobs = self.dir / "blobs"
        self.log = self.dir / "snapshots.jsonl"
        self.blobs.mkdir(parents=True, exist_ok=True)

    def put(self, body: bytes, ext: str) -> str:
        h = hashlib.sha256(body).hexdigest()
        p = self.blobs / f"{h}{ext}"
        if not p.exists():
            p.write_bytes(body)
        return f"sha256:{h}"

    def path(self, snapshot: str, ext: str) -> Path:
        return self.blobs / f"{snapshot.split(':', 1)[1]}{ext}"

    def read(self, snapshot: str, ext: str) -> bytes:
        return self.path(snapshot, ext).read_bytes()
rg: scripts/registry.py: No such file or directory (os error 2)
72:class Fixture(unittest.TestCase):
410:class TestTuvRule(unittest.TestCase):
420:        class Blobs:
crawler/adapters/samsung_datasheets.py:91:    pr.sources = [{**L.source(snap, "Samsung SSD datasheet " + snap.ref.key), "url": snap.final_url or snap.ref.url}]
crawler/adapters/sandisk_datasheets.py:113:    pr.sources = [{**L.source(snap, "SanDisk/WD datasheet " + snap.ref.key), "url": snap.final_url or snap.ref.url}]
crawler/adapters/benq_monitors.py:108:                           "role": "key", "sources": ["s1"], "series": snap.ref.hints.get("line")})
crawler/adapters/cyberpower.py:208:            lit = (ref.hints["item"].get("acf") or {}).get("resources_literature") or ""

exec
/bin/bash -lc "python3 -B -c 'import json,pathlib,collections,sqlite3,sys; sys.path.insert(0,\"scripts\"); import source_policy as SP; p=SP.load(); rows=[json.loads(x) for x in pathlib.Path(\"raw/router-eol/snapshots.jsonl\").read_text().splitlines()]; print(\"router snapshots\",len(rows),\"unique\",len({r[\"snapshot\"] for r in rows})); print(\"source links in parsed:\"); n=0
for f in pathlib.Path(\"raw/router-eol/parsed\").glob(\"*.json\"):
 d=json.loads(f.read_text()); ss=d.get(\"sources\",[])
 for s in ss:
  if s.get(\"linked_from\"):
   n+=1; print(f.stem,s[\"snapshot\"],p.disposition(s[\"url\"],s[\"linked_from\"]))
print(\"count\",n)
c=sqlite3.connect(\"file:state/specsheet.sqlite?mode=ro\",uri=True); print(\"document_host db sources\",list(c.execute(\"select entity_id,sid,snapshot from entity_sources where url like ?\",(\"%assets.contentstack.io%\",))))'" in /home/pranavsh/projects/specsheet
 succeeded in 566ms:
router snapshots 41 unique 41
source links in parsed:
count 0
document_host db sources [('netgear-mk73', 's1', 'sha256:5cf823f319ab8b1d74a43d16126e91184cfb6b96e579b2daf931b7778c364490'), ('netgear-mk73s', 's1', 'sha256:aa0c5ca649306c6d943431f64877d21fc29f3bbc838f3fa3c13d74fe9aab3ab4'), ('netgear-ms70', 's1', 'sha256:3f0b93279a86242dfafd79f8d444c3bc2ac0c7049317da92b1dc76f25e7c97e6'), ('netgear-rax120', 's1', 'sha256:88c2308c9dde7a9d15089840b1b5595c37dd59afbf79267d2f5cf4325a4d0c05'), ('netgear-rax36', 's1', 'sha256:179677857bdbe6fe8f83f9e2e13cfd860838b72ab1be63303ae4543bb3ef732c'), ('netgear-rax40v2', 's1', 'sha256:30144833320aca5492d52628f3b30901727d3397b5b86ba07183112977f35b4a'), ('netgear-rax41', 's1', 'sha256:dd869321c1843355e9597561824218069d0acb8587fec3ad1b97ff69cd3daf4f'), ('netgear-rbk852', 's1', 'sha256:92bb13f64712480448d42735a1d965a17bad2f49fc89c8fd044a3885cc5c01bf'), ('netgear-rbse960', 's1', 'sha256:6bdd8568c61f436162e30b372f405c2b734bb69bb78fbabd413f7c2bb2427eb8')]

exec
/bin/bash -lc "rg -n 'parsed|reparse|parse\\(' scripts/import.py scripts/registry* crawler/registry* crawler/adapters/registry*; ls raw/router-eol/parsed; sed -n '1090,1195p' scripts/import.py; sed -n '410,465p' tests/test_source_policy.py; rg -n 'def load|def identity_ok' scripts/source_policy.py" in /home/pranavsh/projects/specsheet
 succeeded in 147ms:
rg: scripts/registry*: No such file or directory (os error 2)
rg: crawler/registry*: No such file or directory (os error 2)
crawler/adapters/registry.py:4:- class adapters (lenovo_psref, asus, apple; runner _run.py): parse(snap, blobs, profile) is called directly.
crawler/adapters/registry.py:6:- default reads the derived raw/<src>/parsed/<key>.json cache (rebuildable) ONLY when it was written for this snapshot by this exact
crawler/adapters/registry.py:8:  edit, version bump or snapshot change is a cache miss: the snapshot is re-parsed and the cache rewritten (review 2, SSD hazard).
crawler/adapters/registry.py:9:  reparse=True re-parses every snapshot and rewrites the cache too.
crawler/adapters/registry.py:13:- lenovo-psref is always re-parsed from blobs through a US-only view of the bundle (a full run is ~1M MTMs; the catalogue is US-market),
crawler/adapters/registry.py:15:Nothing here writes to raw/ except the derived parsed/ cache.
crawler/adapters/registry.py:211:        pr = ad.parse(snap, UsBlobs(fb), None)
crawler/adapters/registry.py:304:def _iter_observations(source_id, reparse=False, stats=None):
crawler/adapters/registry.py:305:    """stats (optional dict) receives cache_hits / cache_misses / reparsed counters."""
crawler/adapters/registry.py:314:    except ModuleNotFoundError:     # fixture sources (sources.extra.json, module "none"): pre-parsed results only, no parser to validate
crawler/adapters/registry.py:316:            p = store.dir / "parsed" / (safe(key) + ".json")
crawler/adapters/registry.py:343:        p = store.dir / "parsed" / (safe(key) + ".json")
crawler/adapters/registry.py:344:        hit = None if reparse else cache_read(p, parser, fp, rec["snapshot"])
crawler/adapters/registry.py:353:            res = dataclasses.asdict(ad.parse(snap, store, None))
crawler/adapters/registry.py:362:def iter_observations(source_id, reparse=False, stats=None):
crawler/adapters/registry.py:366:    for rec, res, extra in _iter_observations(source_id, reparse=reparse, stats=stats):
scripts/import.py:4:  python3 -I scripts/import.py [--db PATH] [--data DIR] [--reparse] [--source ID ... --db OTHER] [--seed-ids OLD.sqlite]
scripts/import.py:880:            st["label_example"][(c, brand, label)] = "value not parsed by transform " + r["transform"] + ": " + st["label_example"].get((c, brand, label), "")
scripts/import.py:993:    parts = _cpu.parse(c.get("value"))
scripts/import.py:1086:    ap.add_argument("--reparse", action="store_true")
scripts/import.py:1154:        for rec, pr, extra in registry.iter_observations(sid, reparse=a.reparse, stats=cstats):
gl-inet-gl-a1300.json
gl-inet-gl-ap1300.json
gl-inet-gl-ar150.json
gl-inet-gl-ar300m16.json
gl-inet-gl-ar750.json
gl-inet-gl-ax1800.json
gl-inet-gl-axt1800.json
gl-inet-gl-b1300.json
gl-inet-gl-b2200.json
gl-inet-gl-b3000.json
gl-inet-gl-be10000.json
gl-inet-gl-be3600.json
gl-inet-gl-be6500.json
gl-inet-gl-be9300.json
gl-inet-gl-e750v2.json
gl-inet-gl-mg1300.json
gl-inet-gl-mt1300.json
gl-inet-gl-mt2500.json
gl-inet-gl-mt3000.json
gl-inet-gl-mt300n-v2.json
gl-inet-gl-mt3600be.json
gl-inet-gl-mt5000.json
gl-inet-gl-mt6000.json
gl-inet-gl-mv1000.json
gl-inet-gl-sf1200.json
gl-inet-gl-sft1200.json
gl-inet-gl-x1200.json
gl-inet-gl-x2000.json
gl-inet-gl-x3000.json
gl-inet-gl-x300b.json
gl-inet-gl-xe300.json
gl-inet-gl-xe3000.json
netgear-mk73.json
netgear-mk73s.json
netgear-ms70.json
netgear-rax120.json
netgear-rax36.json
netgear-rax40v2.json
netgear-rax41.json
netgear-rbk852.json
netgear-rbse960.json
    ap.add_argument("--reverse-sources", action="store_true", help="test: ingest sources in reverse order (ids must not change)")
    ap.add_argument("--no-mint", action="store_true", help="test: never append to the id registry (replay must not need new ids)")
    ap.add_argument("--strict-parsers", action="store_true", help="release: fail when a policy's audited parser fingerprint differs from the code")
    a = ap.parse_args()
    if a.source and Path(a.db).resolve() == DB_DEFAULT.resolve():
        raise SystemExit("--source builds a partial store; it may not replace state/specsheet.sqlite. Pass --db <scratch path>.")
    t0 = time.time()
    data = Path(a.data)
    dec = Decisions(data)
    locked_new, policy_lock_digest = dec.check_lock(write=not (bool(a.source) or a.no_mint))
    parsers = {sid: registry.parser_info(sid) for sid, m in registry.SOURCES.items()}
    current_fp = {v["parser"]: v["fingerprint"] for v in parsers.values() if v["parser"]}
    current_fp.update({B.TRANSFORM: B.fingerprint(), TC.TRANSFORM: TC.fingerprint(), XW.TRANSFORM: XW.fingerprint(), DA.TRANSFORM: DA.fingerprint(), DS.TRANSFORM: DS.fingerprint(), DS3.TRANSFORM: DS3.fingerprint(), DS7.TRANSFORM: DS7.fingerprint(), IA.TRANSFORM: IA.fingerprint(), HA.TRANSFORM: HA.fingerprint()})     # r7: shared transforms are pinned like parsers
    current_fp[EC.TRANSFORM] = EC.fingerprint()            # r11 A2-appl: ES pattern coverage transform, pinned like a parser
    current_fp[ECS.TRANSFORM] = ECS.fingerprint()          # r13 A2-cov: strict-letter ES coverage (freezers / washers / dryers)
    current_fp[UI.TRANSFORM] = UI.fingerprint()            # r12 A2-usbif: USB-IF certified-product overlay, pinned like a parser
    current_fp.update(registry.supplement_parsers())       # r7: legacy-store supplement extractors (crawlpy_strips_belkin) pinned like parsers
    current_fp[PSPLIT] = "sha256:" + hashlib.sha256(Path(_lcell.__file__).read_bytes()).hexdigest()[:20]       # psref-split cell parser, pinned like a parser
    drift = dec.parser_drift(current_fp)
    for pid, ex, old, new in drift:
        print(f"PARSER DRIFT: {pid} audited {ex} at {old}, code is now {new}: re-audit + new policy id", file=sys.stderr)
    if drift and a.strict_parsers:
        raise SystemExit(f"--strict-parsers: {len(drift)} audited parser(s) changed since their policy audit")
    reg = I.IdRegistry(data / "_ids" / "registry.jsonl", data / "_ids" / "tombstones.jsonl", readonly=bool(a.source) or a.no_mint)
    cats = sorted({m["category"] for m in registry.SOURCES.values() if (ROOT / "research" / m["category"] / "spec-profile.yaml").exists()})
    profiles = {c: load_profile(c) for c in cats}
    metas = {c: catmeta.load(c) for c in cats}
    unitsets = {c: N.units(profiles[c][0]) for c in cats}
    psref = {c: load_psref(c, profiles[c][1]) for c in cats}       # only categories with research/<cat>/psref-mapping.yaml have columns
    import lenovo_psref
    emitted = set(lenovo_psref.COLMAP)
    stats, worlds, obs_rows, events = {}, {}, [], []
    raw_digest_rows, parse_cache = [], collections.Counter()
    cat_stats = collections.defaultdict(lambda: collections.defaultdict(int))     # category-level (post-ingest) counters
    srcs = [(k, m) for k, m in registry.SOURCES.items() if m["category"] in cats]
    if a.reverse_sources:
        srcs.reverse()
    listing = {}         # (source_id, ref) -> delisted_at | None (listed), for sources with a discovery.json
    cfg_gone = {}        # (source_id, PART_NO) -> delisted_at, configs carried forward by discover (hints.configs[].delisted_at)
    for sid, meta in srcs:
        if a.source and sid not in a.source:
            continue
        st = collections.defaultdict(int)
        st["regional"] = []; st["psref_cols"] = collections.Counter(); st["labels"] = collections.Counter(); st["label_example"] = {}; st["label_values"] = {}
        stats[sid] = st
        cat = meta["category"]
        w = worlds.setdefault(cat, World(cat, dec, events, metas[cat]))
        w.psref, w.psref_emitted = psref[cat][0], emitted
        disc = {}
        dp = ROOT / "raw" / sid / "discovery.json"
        if dp.exists():
            d = json.loads(dp.read_text())
            disc = {r["key"]: dict(r, **(r.get("hints") or {})) for r in d.get("refs", [])}
            st["discovery_complete"] = int(bool(d.get("complete")))
            for k_, r_ in disc.items():    # r11 delisting safety: refs a later discovery stopped listing stay (crawler/adapters/_run.carry_delisted)
                listing[(sid, k_)] = r_.get("delisted_at") if r_.get("listing") == "delisted" else None
            st["delisted_refs"] = sum(1 for k_ in disc if listing[(sid, k_)])
            for r_ in disc.values():
                for c_ in r_.get("configs") or []:
                    if isinstance(c_, dict) and c_.get("delisted_at") and c_.get("part_no"):
                        cfg_gone[(sid, str(c_["part_no"]).upper())] = c_["delisted_at"]
        n = 0
        cstats = {}
        PARSER["current"] = parsers[sid]["parser"]
        for rec, pr, extra in registry.iter_observations(sid, reparse=a.reparse, stats=cstats):
            n += 1
            st["html_entities_decoded"] += dehtml(pr)
            raw_digest_rows.append((sid, str(rec["ref"]), rec["snapshot"]))
            if sid == "cyberpower":
                extra = {"discontinued": bool((disc.get(rec["ref"]) or {}).get("discontinued"))}
            fn = IMPORTERS[meta.get("importer", "generic")]
            fn(w, meta, sid, rec, pr, extra, st)
            obs_rows.append((rec["snapshot"], sid, str(rec["ref"]), rec["adapter"], rec["fetched_at"], rec["url"], len(pr["claims"]), len(pr["identifiers"])))
        st["observations"] = n
        for k_, v_ in cstats.items():
            st[k_] = v_; parse_cache[k_] += v_
        print(f"{sid}: {n} observations {cstats or ''}", file=sys.stderr)
    for w in worlds.values():       # review 3: contradictory pages after every corroborated page of every source
        for sev, sid, ref, meta, rec, pr, extra, st in sorted(w.deferred, key=lambda t: t[:3]):
            IMPORTERS[meta.get("importer", "generic")](w, meta, sid, rec, pr, extra, st)
    for cat, w in worlds.items():   # r6: corroborated bundle SKUs -> package entities (contains -> member models); needs every model of the category
        if "bundle_packages" in metas[cat]["features"]:
            B.mint(w, cat_stats[cat], {"K": K, "add_ident": add_ident, "add_src": add_src, "link": link, "parser": PARSER, "slug": slug})
        if "es_cert_scopes" in metas[cat]["features"]:      # r7: certification scopes + declared-alias audit + reviewed crosswalks (scripts/tvcert.py)
            TC.apply(w, cat_stats[cat], {"link": link, "parser": PARSER, "crosswalks": data / "decisions" / "tv-crosswalks.yaml"})
        XW.apply(w, cat_stats[cat], {"link": link, "parser": PARSER, "decisions": data / "decisions"})     # r8: crosswalks + same_hardware_as
        if "es_pattern_entities" in metas[cat]["features"]:      # r11 A2-appl: concrete model -> ES pattern entity coverage edges (scripts/escover.py)
            esp = metas[cat]["es_patterns"]      # r13 A2-cov: wildcard strict_letter -> scripts/escover_strict.py (escover@1 unchanged)
            (ECS if esp.get("wildcard") == "strict_letter" else EC).apply(w, cat_stats[cat], parsers[esp["source"]]["parser"])
    doc_stats = DA.apply(worlds, events, {})        # document pipeline: linked manuals/datasheets -> claims on the linking page's entity (scripts/docattach.py)
    DS.apply(worlds, events, doc_stats)            # r2: SSD datasheet rows (scripts/docspec_attach.py, separate transform: docattach@1 stays pinned)
    DS3.apply(worlds, events, doc_stats)           # r3: TV / router / laptop spec-sheet rows (scripts/docspec_r3.py; docspec-attach@2 stays pinned)
    DS7.apply(worlds, events, doc_stats, trusted=trusted_probe(dec, profiles, unitsets, psref))   # r7: TV per-port HDMI rates from quick start guides (scripts/docspec_r7tv.py; r3@2 stays pinned)
    IA.apply(worlds, events, doc_stats)            # maker spec images (OCR) -> claims on the linking page's entity (scripts/imgattach.py)
    HA.apply(worlds, events, doc_stats)            # kind: hub pages (data/document-hubs.yaml) -> bound only by the document's own text (scripts/hubattach.py)
    usbif_stats = UI.apply(worlds, events, collections.Counter())      # r12: USB-IF listing -> cert.usb_if on existing entities, exact maker model (scripts/usbif.py)
    raw_digest_rows += UI.digest_rows(); print(f"usbif: {dict(sorted(usbif_stats.items()))}", file=sys.stderr)
    seen_ = {(r[1], r[0]): r[4] for r in obs_rows}
    mark_delisted(worlds, listing, seen_)
    mark_delisted_configs(worlds, cfg_gone, seen_)
    mark_recall_only(worlds, seen_)
    ignored_rows = []
    rules = {c: load_label_rules(c) for c in worlds}
    for sid, st in stats.items():
        cat = registry.SOURCES[sid]["category"]
        if rules.get(cat):
class TestTuvRule(unittest.TestCase):
    """derive/tuv-eye-comfort-5star@1 (lenovo_monitors@4): only the exact Eye Comfort 5-star line maps to flk.pwm none, kind derived."""
    @staticmethod
    def parse(certs):
        sys.path.insert(0, str(CODE / "crawler" / "adapters"))
        import lenovo_monitors as LM, _contract as C
        feats = [{"FName": "Other Certifications", "FVs": [{"FVGs": [{"FVGItem": [{"AttV": c} for c in certs]}]}]}]
        blob = {"product_key": "ThinkVision_T27_40_Monitor", "info": {"ProductName": "ThinkVision T27-40"}, "models": [],
                "platform_spec": {"GeneralSpecData": [{"GeneralSpecJson": json.dumps({"data": {"SpecData": [{"L2": [{"Features": feats}]}]}})}]}}

        class Blobs:
            def read(self, sha, ext):
                return gzip.compress(json.dumps(blob).encode())
        snap = C.Snapshot("sha256:x", C.Ref("lenovo-psref-monitors", "ThinkVision_T27_40_Monitor", "https://psref.lenovo.com/Product/x"), 200,
                          "2026-11-25T00:00:00Z", "https://psref.lenovo.com/Product/x", {})
        return [c for c in LM.LenovoMonitors().parse(snap, Blobs(), None).claims if c["key"] == "flk.pwm"]

    def test_five_star_maps(self):
        cs = self.parse(["TÜV Rheinland® Low Blue Light (Hardware Solution)", "TÜV Rheinland® Eye Comfort Certification (5-star)"])
        self.assertEqual(len(cs), 1)
        c = cs[0]
        self.assertEqual((c["value"], c["kind"], c["conditions"], c["locator"]["derivation"]), ("none", "derived", {"basis": "certification"}, "tuv-eye-comfort-5star@1"))
        self.assertIn("0217009904", c["locator"]["rule_ref"])
        self.assertEqual(c["raw"], "TÜV Rheinland® Eye Comfort Certification (5-star)")

    def test_never_maps(self):
        for cert in ("TÜV Rheinland® Eye Comfort Certification (4-star)", "TÜV Rheinland® Eye Comfort Certification (3-star)",
                     "TÜV Rheinland® Eye Comfort Certification", "TÜV Rheinland® Eye Comfort Certification 2.0",
                     "TÜV Rheinland® 5-Star Native Gaming Performance Certification", "TÜV Rheinland® Perceptual Color Volume (5-star)",
                     "TÜV Rheinland® Flicker Free"):
            self.assertEqual(self.parse([cert]), [], cert)

    def test_policy_accepts_only_derived(self):
        sys.path.insert(0, str(CODE / "scripts"))
        import decisions as D
        pol = max((p for p in D.Decisions(CODE / "data").claim_policies if p["id"].startswith("claim/derive-tuv-eye-comfort-5star@")), key=lambda p: int(p["id"].rsplit("@", 1)[1]))  # latest active version (re-pins bump it)
        ctx = {"source_id": "lenovo-psref-monitors", "extractor": "lenovo_monitors@7", "key": "flk.pwm", "kind": "derived", "tier": "manufacturer",
               "status": "known", "normalized": True}
        self.assertTrue(D.Decisions._match(pol, ctx))
        self.assertFalse(D.Decisions._match(pol, dict(ctx, kind="official")))
        self.assertFalse(D.Decisions._match(pol, dict(ctx, key="flk.cert")))
        a = pol["approval"]; self.assertIn(a["state"], ("pending", "approved")); self.assertTrue(a["state"] == "pending" or (a.get("by") and a.get("at")))  # human-approved 2026-11-25


if __name__ == "__main__":
    unittest.main()
397:    def identity_ok(self, own_urls, tier):
507:def load(path=None):

exec
/bin/bash -lc "python3 -B -c 'import sys,importlib.util,dataclasses,json,gzip,pathlib; sys.path[:0]=[\"crawler/adapters\",\"scripts\"]; import router_eol as R,_contract as C,source_policy as SP; sp=importlib.util.spec_from_file_location(\"review_import\",\"scripts/import.py\"); m=importlib.util.module_from_spec(sp); sp.loader.exec_module(m); p=SP.load(); n=0
for line in pathlib.Path(\"raw/router-eol/snapshots.jsonl\").read_text().splitlines():
 r=json.loads(line); b=json.loads(gzip.decompress((pathlib.Path(\"raw/router-eol\")/r[\"blob\"]).read_bytes()))
 if b.get(\"maker\")"'!="netgear": continue
 snap=C.Snapshot(r["snapshot"],C.Ref("router-eol",r["ref"],r["url"],{}),200,r["fetched_at"],r.get("final_url"),{}); pr=dataclasses.asdict(R.parse_bundle(snap,b)); e=m.Ent("routers","model","netgear"); m.add_src(e,pr,r); s=e.srcs[r["snapshot"]]; assert s["linked_from"]==R.NG_PAGE; assert p.allowed(s,"free"); assert not p.allowed(s,"paid"); assert not p.disposition(s)["licence_grant"]; m.add_src(e,pr,r); assert len(e.srcs)==1; n+=1
print("Verified actual NETGEAR snapshots:",n)'"'" in /home/pranavsh/projects/specsheet
 succeeded in 705ms:
Verified actual NETGEAR snapshots: 9

codex
No P1/P2/P3 findings.

- [scripts/import.py:180](/home/pranavsh/projects/specsheet/scripts/import.py:180): Correctly preserves the edge for the existing `source_links` consumer. All nine actual NETGEAR snapshots pass free policy; paid/licence flags remain false.
- Only `router_eol` emits `sources[].linked_from`; no other adapter’s publication changes.
- Snapshot `setdefault` remains first-wins. Conflicting edges could collide generally, but current NETGEAR snapshots are distinct and use one linking page.
- [tests/test_a2_router_r22.py:67](/home/pranavsh/projects/specsheet/tests/test_a2_router_r22.py:67): Valid regression test; all six pass. It doesn’t cover SQL/policy integration. Broader policy fixtures were blocked by sandbox temporary-file restrictions; escalation was unavailable.
tokens used
63,193
No P1/P2/P3 findings.

- [scripts/import.py:180](/home/pranavsh/projects/specsheet/scripts/import.py:180): Correctly preserves the edge for the existing `source_links` consumer. All nine actual NETGEAR snapshots pass free policy; paid/licence flags remain false.
- Only `router_eol` emits `sources[].linked_from`; no other adapter’s publication changes.
- Snapshot `setdefault` remains first-wins. Conflicting edges could collide generally, but current NETGEAR snapshots are distinct and use one linking page.
- [tests/test_a2_router_r22.py:67](/home/pranavsh/projects/specsheet/tests/test_a2_router_r22.py:67): Valid regression test; all six pass. It doesn’t cover SQL/policy integration. Broader policy fixtures were blocked by sandbox temporary-file restrictions; escalation was unavailable.
