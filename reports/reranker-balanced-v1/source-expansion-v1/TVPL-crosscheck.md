# Secondary web text cross-check — 2026-10-29

User requests searching thuvienphapluat.vn for cleaner web text. Initial search
found the following matching instrument pages; this is not a completed15-source
coverage or semantic equivalence audit.

- TT12/2025/TT-BCA: https://thuvienphapluat.vn/van-ban/Giao-thong-Van-tai/Thong-tu-12-2025-TT-BCA-sat-hach-cap-giay-phep-lai-xe-su-dung-giay-phep-lai-xe-quoc-te-645271.aspx
- TT14/2025/TT-BXD: https://thuvienphapluat.vn/van-ban/Giao-thong-Van-tai/Thong-tu-14-2025-TT-BXD-dao-tao-lai-xe-boi-duong-kiem-tra-kien-thuc-phap-luat-giao-thong-duong-bo-664151.aspx
- ND158/2024/ND-CP: https://thuvienphapluat.vn/van-ban/Giao-thong-Van-tai/Decree-158-2024-ND-CP-Road-Transport-644980.aspx
- ND218/2026/ND-CP amendment candidate: https://thuvienphapluat.vn/van-ban/Giao-thong-Van-tai/Nghi-dinh-218-2026-ND-CP-sua-doi-Nghi-dinh-158-2024-ND-CP-hoat-dong-van-tai-duong-bo-711730.aspx

TT12 andTT14 pages were opened successfully. Presence of web text does not
establish every appendix/table is HTML text. Next: verify original vs amended
edition, complete section/appendix coverage, and quote-level discrepancies
against official PDF. Preserve URL/access date and page mapping. Use secondary
text to diagnose OCR; do not silently replace an original edition with amended
or consolidated text or remove source-legibility blocks from search snippets.
No corpus edits or source promotion performed by this lookup.

## Free public amendment lookup — ND151 Article7

Official Gazette PDF for ND184/2025:
https://congbaocdn.chinhphu.vn/CongBaoCP/CongBao/2025/7/45447/57471-1-927-928.pdf
Search evidence identifies Article27(1) amending the title of ND151 Article7
to add vocational education establishments, and Article27(2) replacing
Article7(2) including that education scope. This verifies a specific amendment
behind the combined amend-guidance marker; the marker alone is not evidence.

Further amendment source:
https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-236-2026-nd-cp-469899.htm
Official page confirms ND236/2026 amends ND151 as amended by ND184/2025,
issued2026-06-26/effective2026-07-01. This does NOT establish ND236 amends
Article7 specifically or that the amendment chain is exhaustive.
Retain original and amending instruments separately; create a derived
effective-text edition with paragraph-level sources/dates only after complete
clause and temporal verification. Do not overwrite OCR source editions.

## Reusable skill checkpoint — 2026-10-29

Created `.codex/skills/tvpl-legal-text-crosscheck/` to preserve the approved
workflow: exact instrument identity, TVPL article text, DOM marker discovery,
bidirectional amendment/guidance closure, official-source verification,
edition-aware OCR diff, provenance hashes, and Gold-blocked/component gates.
The skill includes a dependency-free marker extractor and artifact schema.
Validation passed against the supplied `data-type="amend-guidance"` example.
This checkpoint creates no corpus, Gold, TRAIN, or OCR-edition mutation.

## Approved full intake execution — 2026-10-29

Scope: all 15 new legal instruments represented by 18 physical PDFs and 1154
pages in `full-source-review-input-v2/full-source-review-manifest.json`.
Execution artifacts: `tvpl-crosscheck-v1/`, split into BCA, BXD and decree
tracks. Existing source editions and their manual-review gate stay immutable.

Checkpoints, in order:
1. Pin all 18 OCR draft/PDF hashes against the existing review manifest.
2. Search all 15 instruments on TVPL; record query/results/disposition.
3. Save accessible HTML, text and amendment/guidance marker inventory per
   instrument, distinguishing unavailable pages and edition uncertainty.
4. Trace markers through operative amendment/guidance clauses and official
   sources; retain unverified relation edges and queued searches explicitly.
5. Compare aligned legal articles against OCR, preserving original page map;
   proposed corrections require official evidence and a new revision.
6. Aggregate all tracks, verify saved hashes and report per-instrument gates.

PASS requires every instrument's required gates and source verification to be
complete. STOP_NOT_MET_EXTERNAL_SOURCE_ACCESS applies only after public search,
direct fetch and browser alternatives have been tried and inaccessible source
content prevents verification; record exact URLs/errors and remaining work.
Source legibility/manual approval remains a separate S3 STOP and cannot be
cleared by web text alone. A partial lookup is not full completion.

### CloakBrowser bounded test

Installed cloakbrowser0.6.4 in isolated `.venv-cloak-test`, using the available
free Chromium146 binary; latest155 requires GitHub login/free key and was not
tested. Command: `.venv-cloak-test/Scripts/python.exe tools/ops/test_cloak_tvpl.py`.
Evidence: `tvpl-crosscheck-v1/cloak-test-v1/result.json` plus per-document HTML,
text and marker snapshots/hashes. Headless default/no proxy test:2/3 bodies
retrieved. TT14BXD197147 characters/33amend-guidance markers; TT12BCA79348
characters/0observed markers; ND184 remained challenge with no legal body.
TT14 initial HTTP403 was followed by successful DOM content; record initial
status separately from final DOM availability. Zero observed markers does not
certify complete relation closure. No corpus corrections/promotions performed.
Next: use successful snapshots for comparison; keep failed-source browser
retry/manual verification separate. This sample does not prove universal access.

### User-verified browser capture

User completed browser verification. Preserved project-only profile outside
the repository under LOCALAPPDATA/GP; no cookie/key stored in report. Captured
all15 TVPL page DOMs with `tools/ops/capture_tvpl_verified_profile.py` into
`tvpl-crosscheck-v1/verified-browser-v1/`:15/15 body-accessible snapshots,
1738303characters and209observed amend-guidance markers. These are raw DOM
access counts, not semantic or language verification. ND158 snapshot is English
and must be replaced by verified Vietnamese text; ND151 DOM contains mixed
language anchors requiring section isolation. Therefore no full OCR diff or
relation closure PASS yet. All original18 PDF/draft hashes verified unchanged.

User explicitly requested persistent login profile. Opened headed CloakBrowser
using LOCALAPPDATA/GP/tvpl-browser-profile-v1, session93565, waiting on context
close without automatic timeout. User can log in directly; no credentials are
requested or captured. Keep this session open. Initial native launch with CDP
was rejected by execution policy; standard persistent-context launch succeeded.

User reports TVPL login completed in session93565; process check confirms the
browser context remains open. Authenticated account state has not been
independently inspected. Preserve the live profile and do not launch another
browser concurrently against it. Current launcher waits for close; automated
control attachment remains pending. Existing snapshots support independent
OCR comparison. BXD101/101 articles and ND21839/39, ND15629/29, ND1769/9,
ND6778/78 are aligned diagnostically, not certified semantically.

### Resume checkpoint: language binding and verified omission

Derived `tvpl-crosscheck-v1/vietnamese-bodies-v1` from original full pageHTML:
15/15 unique Vietnamese `.content1` sections,1682153 characters,209 markers.
ND158 Vietnamese content was already present beside English in the savedDOM;
the previous body-only English rejection remains preserved, now superseded by
this language-bound revision. No extra site request or logged-in profile change.

Codex directly inspected ND184 officialPDF physicalpage34. Confirmed missing
reference chain in OCR Article20(28)d: Articles54,55,56,60 and the leading
clause of85. Verdict/quote/source hashes saved in
`bca/nd184-article20-source-verdict-v1.json`. Revision and manual review required;
original edition unchanged. Other numeric differences remain unverified.

All three delegated follow-up turns returned actual usage-limit errors before
completion. Do not treat unfinished agent tasks as completed or infer Gemini
quota exhaustion. Parent continued deterministic language derivation and direct
source-image review. Full semantic diff, relation closure and source promotion
remain locked; next is source-bound correction revision plus remaining numeric
image review and official relation mapping.

User clarification: TVPL text is accepted for OCR cross-check/correction
proposals. Official source remains necessary when edition, legal-number/scope
conflicts or table structure cannot be resolved from TVPL. Do not require an
official quote for every orthographic cleanup. Record TVPL-derived provenance
honestly; manual promotion and current-law timeline remain separate gates.

### Full15-document OCR versus TVPL comparison

Command `python tools/data/compare_all_tvpl_ocr.py` completed into create-only
`tvpl-crosscheck-v1/all-document-comparison-v1`. All492TVPL article anchors
aligned with OCR across15instruments.248articles exactly match after formatting
normalization;244retain3449difference spans. These are diagnostic counts, not
3449confirmed OCR errors; table order, signatures, edition and paragraph
boundaries still require classification. Per-document JSON includes quote
hashes, OCR/PDF binding, physical starting page, both difference texts and
contexts. One combined `review.html` shows document/article-level differences.

`tools/data/build_tvpl_correction_review.py` produced correction-review-v2:
18PDF/1154page draft revision with22source-reviewed corrections (21page-header
number removals and one ND184Article20 reference-chain restoration). Original
draft/PDF hashes and page marker sequences were verified unchanged. V1 failed
before completion because findings offsets were newline-normalized while raw
bytes contained CRLF; preserved incomplete v1, fixed coordinate contract to
read_text normalization and reran as v2. Never apply normalized offsets to raw
bytes. Correction13 l/1 remains unmodified pending individual review.

Review publication is not full semantic/relationship completion. Remaining
244article differences, appendix/table fidelity and relation queue are explicit;
TRAIN/source promotion stays false. Continue classification before marking
the full plan PASS.

User identified noisy review rows: hoá/hóa, spaced Vietnamese letters and lone
periods. Revised comparator uses NFC, conservative tone-placement equivalence,
whitespace joining and cosmetic quote/period classification; raw differences
remain in JSON. New create-only all-document-comparison-v2 automatically hides
3154/3449 cosmetic spans, leaving295content-review spans. Examples supplied by
user pass; numeric1→2, negation removal and decimal0,25→0.25 remain reviewable.
This is review-noise reduction, not semantic certification or OCR replacement.

### TVPL HTML serializer revision

User identified that the TVPL side itself contained broken words such as
`t à ng` and `N ế u`. Root cause was verified in
`derive_tvpl_vietnamese_bodies.py` and `compare_all_tvpl_ocr.py`: both used
`BeautifulSoup.get_text('\n', strip=True)`, which inserts the separator between
inline text nodes as documented by Beautiful Soup. Generic extractors were
evaluated on the 15 saved legal bodies. Trafilatura is suitable for generic
main-content discovery, but its Markdown extraction retained less normalized
text on these already-scoped legal fragments and may flatten legal tables.

Implemented `tools/data/tvpl_html_to_text.py` with lxml and a block-aware
serializer. Inline nodes are concatenated without an invented separator;
paragraph/block boundaries become lines; table rows retain ` | ` cell
boundaries; scripts, styles and HTML comments are excluded. Four regression
tests pass. Create-only revision `vietnamese-bodies-v3` contains all 15 bodies,
209 markers and 1,677,564 characters. Against the previous extraction, all 15
documents are identical after removing whitespace and the newly explicit table
cell separators; therefore no legal characters were dropped or invented by
the serializer.

Rebuilt create-only `all-document-comparison-v4`: 492/492 articles remain
aligned; exact normalized articles increase 248→266; raw diff spans fall
3449→695; after conservative cosmetic filtering, review spans fall 295→254.
The reported examples `t à ng`, `N ế u` and the hidden TVPL comment payload no
longer occur in review output. This fixes HTML serialization only; the remaining
254 spans still require semantic/table/edition classification and no source has
been promoted to TRAIN.

### Amendment relation harness baseline

Plan: `docs/superpowers/plans/2026-10-29-amendment-relation-closure.md`.
Implemented offline, create-only harness in
`tools/data/amendment_relation_harness.py`, deliberately separate from runtime
`source_relation_obligations` because that module is citation-advisory and does
not prove inter-instrument legal amendment truth.

The harness normalizes the current BCA, BXD/BTC and ND review schemas; pins 18
input artifacts; verifies hashes, quote provenance, strict booleans, atomic
source/target identity, evidence mode, dates, transition shape, appendix/table
obligations, marker disposition, queue closure and Gold/split state. Its case
matrix covers amend, add, replace, repeal, phrase, appendix, whole-instrument
status, guidance, correction and reference edges. It fails closed on mixed or
multi-target edges and does not admit data.

`amendment-harness-v1/baseline-v3` is the current baseline. It accounts for all
27 structured relations and 209 markers: 4 edges retain source/scope-verified
provenance, 23 are discovery-blocked, but 0/27 pass full closure because
atomization, temporal closure and Gold/split impact remain unfinished. All 209
markers remain undisposed and the explicit queue has 11 items. Gate is
`STOP_NOT_MET_RELATION_CLOSURE`; integrity errors are zero. The first baseline
revision exposed a newline-sensitive text-hash contract mismatch and is
superseded by v2, which validates the recorded normalized UTF-8 text hash.

Regression: 23 harness tests plus the existing relation/current-law/temporal
suite pass (204 tests in the final combined run after adding the inventory
test). Baseline v1 failed the normalized-text hash contract and v2 was the
corrected run; v3 adds explicit verified-scope/discovery counts without changing
the legal gate. This establishes the harness, not amendment closure completion.

### Operative waves and integrated source review

The approved amendment plan progressed from27aggregate observations to489
operation/target records acrossBCA101,BXD/BTC49,ND339. Latest create-only output:
`amendment-harness-v1/integrated-v5`; includes normalized registry, per-edge
audit, timeline, blocked-review, conservative Gold/split impact, components and
searchable reviewHTML. 390records have source/scope-reviewed provenance,
99remain blocked; fullclosure remains0. All18originalPDF/draft pairs rehashed
unchanged. 210related regression tests pass.

Resolved41previously missing ND236source-page bindings through independent
visual review of officialPDFpages1–14, preserving quote origin asTVPL where
applicable. Marker audit recovered30non-article links:159/209markers have
candidate associations,50require further mapping/source discovery. All209
remain blocked for full incoming/outgoing legal closure. 78appendix/table
payload obligations and71potential same-target/time overlaps remain; overlap
counts are not verified legal contradictions. Gold/split impact is pinned,
0existingTRAINrows require removal, and new sources remain unadmitted.

SourcePDFphysical14 contains a literal reference conflict inND236Article18(3).
Main agent inspected the image. Preserve original wording; do not silently
changeArticle12to13/14 or infer its delayed temporal application. Bounded
correction search found no resolving authoritative correction in its results.
Gate:`STOP_NOT_MET_SOURCE_INTERNAL_REFERENCE_CONFLICT`. Detailed evidence and
resume steps are in the single amendment plan; current-law materialization
stays locked while independent closure tasks remain recorded.
