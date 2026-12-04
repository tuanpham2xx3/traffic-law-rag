# Amendment relation closure — end-to-end plan

## Objective

### Worker allocation checkpoint — 2026-10-29

User requested that bulk review run through Gemini/9router to reduce Codex
usage. Local router port20128 is listening and lists ag/gemini-3.8-flash-high.
`tools/data/run_amendment_gemini_advisory.py` delegates the 12 existing appendix
composition groups in three bounded batches of four. Requests, raw responses,
reported usage and exact-quote/schema checks are saved create-only under
`amendment-harness-v1/gemini-composition-advisory-v1` (cached responses are reused).
Gemini output is advisory Silver only; no automatic source admission or closure.
Codex retains deterministic verification and integration. A timeout is not
evidence that all provider accounts have exhausted quota.

Worker execution completed: 3/3 requests succeeded; all 12 returned IDs and
quotes passed deterministic schema/substr checks. Provider-reported total
usage: 58,234 tokens (reasoning accounting preserved separately in raw replies).
See `gemini-composition-advisory-v1/summary.json`. These are advisory findings,
not full table verification or a completed legal-closure gate.

Build one auditable relation graph for every amendment/guidance marker and every
known amending instrument in the current 15-instrument TVPL expansion. Each edge
must be atomic, source-bound, edition-aware and temporal. This plan does not
silently rewrite OCR editions and does not admit anything to TRAIN.

## Verified starting point

- 15 scoped instruments; 18 physical PDFs; original OCR/source hashes pinned.
- 209 `amend-guidance` markers across 7 instruments.
- 27 structured relation observations: 4 source/scope verified, 23 blocked
  discovery rows, 0 admitted.
- Existing runtime `source_relation_obligations` is citation-advisory only. It
  cannot certify legal amendment truth or temporal validity.

## Atomic relation contract

One edge represents one operation on one target provision. Supported operations:
`amends`, `adds`, `replaces`, `repeals`, `guides`, `corrects`, `references`.
Supported scopes: provision, phrase, appendix, whole instrument, effective
status. Phrase replacement across N provisions becomes N edges. A mixed article
must be split before it can pass.

Every edge records source/target identity and edition; operative quote/hash;
snapshot or reviewed-image hashes; page where available; reviewer/provenance;
effective date; exceptions/transition; closure state; source group/split and
Gold-blocked impact. Unknown values remain null with a blocker, never invented.

## Execution state machine

### P0 — Harness and immutable baseline

1. Pin every input artifact used by the harness.
2. Normalize the three current schemas (BCA, BXD/BTC, ND) without changing them.
3. Inventory all markers and queues.
4. Run schema/hash/quote/type checks and export a create-only baseline.

PASS: all inputs are readable and pinned; every row/marker is accounted for.
Expected current result: `STOP_NOT_MET_RELATION_CLOSURE`, because blocked work is
known. A hash/quote/type failure is `STOP_NOT_MET_DATA_INTEGRITY` and must be
fixed before legal review proceeds.

### P1 — Atomize operative clauses

For each mixed or multi-target relation, split by operation and exact target:

- amendment/addition/replacement;
- full or partial repeal;
- phrase substitution at each listed provision;
- appendix addition/replacement/repeal;
- whole-instrument expiry with explicit exceptions.

If a heading or TVPL marker is the only evidence, route to P2; do not infer the
operation. PASS when no verified edge is mixed or multi-target.

### P2 — Source verification wave

Process every blocked relation and marker by source component:

1. Read the complete operative clause from verified TVPL body.
2. Bind it to official PDF/DOCX or reviewed source images and hashes.
3. Verify target identity/edition and exact provision.
4. Verify appendix/table structure from the source image, not flattened text.
5. Give every marker a disposition: verified edge(s), rejected editorial marker,
   duplicate, or blocked with a concrete reason.

PASS per instrument only when outgoing scan, incoming reverse search, marker
disposition and target canonicalization are complete and its queue is empty.

### P3 — Temporal and transition wave

Read commencement, expiry and transition clauses for every source instrument.
Model split schedules and exceptions explicitly, including:

- TT108 → TT12-BCA cessation with retained provisions and transition;
- TT117 → TT155 temporary exemption interval;
- ND220 existing-contract transition;
- later instruments partially repealing earlier amendments.

PASS when every normative edge has an effective date or a source-backed
conditional schedule, and no unresolved temporal conflict remains.

### P4 — Bidirectional graph closure

Traverse both outgoing and incoming directions with visited key
`(symbol, provision, direction)`. Continue until the queue is empty. Detect
cycles, same-target/time conflicts and edition mismatches. Reaching maximum
depth with a non-empty queue remains blocked.

### P5 — Gold/source-group/split impact

Rebuild connected source components and compare the Gold-blocked registry.
Any sample newly connected to Gold/heldout is removed from TRAIN regardless of
quote correctness. Model contamination is not asserted without training-lineage
evidence. Pin the rebuilt registry and its hash.

### P6 — Current-law materialization and regression

Create a new graph/metadata revision; keep old editions immutable. Run the full
case matrix: amend, add, replace, partial/full repeal, phrase replacement,
appendix, guidance, correction, transition, whole expiry with exceptions,
multi-hop, generic reference, unknown marker and edition conflict. Only then may
the revision be considered for corpus admission and live current-law answers.

## Required artifacts

Each harness run is create-only and contains:

- `normalized-registry.json`
- `edge-results.jsonl`
- `marker-results.jsonl`
- `queue.jsonl`
- `summary.json`
- `review.html`

Later waves add `timeline.jsonl`, `components.json`,
`gold-split-impact.json` and the immutable revision manifest.

## Done / stop rules

`PASS_AMENDMENT_CLOSURE` requires all instruments/components PASS, zero queue,
zero unresolved marker/edge, verified timelines and appendix/table obligations,
Gold/split impact pinned, test matrix green and old editions unchanged.

Allowed controlled stops:

- `STOP_NOT_MET_DATA_INTEGRITY`: source/hash/quote/schema drift.
- `STOP_NOT_MET_RELATION_CLOSURE`: unresolved marker, target, operation, source,
  appendix/table or temporal clause.
- `STOP_NOT_MET_GOLD_SPLIT_IMPACT`: relation graph changed but split/Gold impact
  has not been rebuilt and pinned.
- `STOP_NOT_MET_SOURCE_INTERNAL_REFERENCE_CONFLICT`: the authoritative source's
  literal reference and described subject conflict; preserve the source and
  block applying a guessed correction/date to the affected clause.

A routine test failure is not a stop condition: diagnose, add regression,
repair and rerun the same checkpoint.

## Execution checkpoint — 2026-10-29

P0 completed. P1 expanded the original 27 aggregate observations to 489
operation/target records: 101 BCA, 49 BXD/BTC, 339 ND. P2/P3 have source-bound
packets and temporal quotes but remain incomplete where target editions,
appendix payloads or source bindings are unresolved. P4 reverse discovery is
not complete. P5 conservative component impact was computed against the
existing component/split registry and pinned Gold contamination registry;
zero existing TRAIN rows require removal in this revision. This does not
authorize the new sources for training.

Current integration: `amendment-harness-v1/integrated-v3`. 18 original PDF/draft
pairs were rehashed unchanged; 390 records have source/scope verification and
99 remain explicitly blocked. Full closure remains zero. 129 marker links are
article-level candidate associations, not exact marker dispositions. 80 markers
require finer mapping/discovery. There are 78 appendix/table obligations and
41 BCA records awaiting physical-page binding. Dedicated image review is in
progress because ND236 PDF pages are image-only.

Important corrections: TT108 retained exceptions include 20 units, including
the nine Mẫu01–03 mụcD entries of Phụ lục IV/V/VI. ND236 repeal of ND184 is
limited to Điều27(3),(4). TT19 QR commencement and TT117 conditional temporary
exemption are preserved. ND218 full text creates further ND144 repeal and
transition obligations beyond the original one-edge inventory.

Harness hardening adds nonempty inventory, pinned Gold report, bidirectional
scan evidence, effective quote visibility, PDF text page bounds and exact
target verification gates. Combined existing relation/current-law/temporal
tests and new harness tests: 209 PASS before final integration checks.

Source-image review found a potential internal-reference conflict in ND236
Điều18(3): its described foreign-vehicle travel procedure points literally to
Điều12, while the corresponding source content appears under a different
article. Preserve the source wording and block temporal application for that
clause pending an authoritative clarification/correction. This is not labelled
an OCR error. Final evidence and gate will be appended to this checkpoint.

### Superseding source-fidelity decision — ND236 (2026-10-30)

User accepted the literal source wording where the official PDF and saved TVPL
snapshot agree. Keep `Điều 12` and the printed dates exactly; do not infer a
replacement reference from subject similarity. The earlier suspicion remains
historical evidence but must no longer be the sole source/OCR blocking reason.
Current-law applicability remains a separate temporal/authority gate. Next
revision must encode this as a hash-pinned source-fidelity resolution without
mutating historical artifacts.

### Final integrated checkpoint

### Superseding checkpoint — integrated-v9 (2026-10-29)

### Final acceptance campaign — user authorized all remaining review

Human acceptance closed: `human-acceptance-v1` records explicit user PASS for
all79appendix-scope relation records (not79unique tables). This is human
acceptance provenance, not independent machine-certified layout/current law.
User chose d for ND151 Article12(8). New source revision changes exactly one
unique anchored phrase; inverse patch reconstructs original bytes. All18pinned
PDF/draft pairs rehashed unchanged. Manual-review gate PASS_USER_REVIEW_COMPLETE;
zero pending user requests. Sixteen focused tests PASS. Other598historical
hunk/alignment dispositions stay agent-owned, including preserve-and-block
where evidence is absent. No production/TRAIN change. Next agent-only action:
bind revised source/affected labels and continue legal closure when provider
recovers; prior upstream404 evidence remains controlled blocker for Gemini work.
ND236 conflicting reference remains unchanged and isolated from human approval.

ND151 d/đ manual item location verified visually: original signed PDF physical
page14 (printed14), Article12 clause8, immediately above clause9. Rendered
tmp/nd151-page14-review.png from original source; PDF is image-only for this
search so text search alone returned no match. Human review location is no
longer unknown. User can open original PDF with #page=14.

User corrected allocation: ONLY legal locator d/đ is manual. New dedicated
`dd-only-review-v1/review.html` has1unique case (3affected source packets),
ND151 điểm d/đ khoản5. All other retained raw hunk records and unaligned payload
obligations have Codex-owned dispositions in agent-decisions.json: preserve
source punctuation, lexical revision proposal, or preserve-and-block unverified
content/alignment. This is ownership/triage, not a fake clean/admission gate.
Old general51-case human queue is superseded; user need only return
`dd-review-decisions.json`. Two focused tests PASS. No new Gemini call required.

User-delegated lexical triage v13:64occurrences across25distinct contexts
classified by Codex using narrow phrase pairs and supplied saved-TVPL context
(e.g. chỉ phí→chi phí, số gốc→sổ gốc). Source bytes remain immutable; these are
review decisions, not promoted corpus corrections. Full per-hunk before/after,
context, reviewer and source_modified=false saved in agent-lexical-decisions.json.
Manual display decreased147to83hunks. d/đ locator difference remains visible;
numbers, negation, units and uncertain source text are not auto-corrected.
Fourteen focused tests PASS; browser confirms manual d/đ still present,
51decision controls unchanged and no desktop overflow. No successful new Gemini
call claimed; provider404 blockage from prior checkpoint still applies.
Current review URL is final-acceptance-v13/review.html. Next action: manual
semantic/locator review only; do not re-request approval of basic lexical items.

Human-review boundary clarified: d/đ as legal point identifiers is manual,
not automatic Vietnamese spelling normalization. User delegates ordinary
unambiguous lexical corrections; preserve source revisions and audit decisions.
The observed ND151 “điểm b, điểm đ khoản5” versus “điểm b, điểm d khoản5”
must stay visible, unchanged, in the manual review queue.

Whole-view formatting sweep: final-acceptance-v12 is current. Reviewed all176
pair items plus separate ND236 source-reference warning. Two-end text anchors
trim full-article context for display diff; numeric/polarity/operator tests stay
green. Legacy packets had flattened Markdown table rows into single lines;
explicit separator-row recognition now removes presentation pipes while keeping
column boundaries as spaces (1|2 never becomes12). Diff spans fell527to147;
not a claim that147source errors remain. Browser177panels:2equivalent,
101content-difference candidates,74not aligned. No source/hash/verdict changes.
Twelve focused tests PASS;51 decisions retained; desktop no overflow.

Gemini attempt is BLOCKED_PROVIDER_UPSTREAM_404:10requests to3.8-medium failed,
one small3.7-high probe also404; router log confirms upstream generateContent
404, not proven quota exhaustion. No successful new Gemini review or reported
token usage. Do not call these cases Gemini-approved. Original raw responses
remain content-audit-v1; deterministic next revision supersedes only display
normalization. Remaining semantic/source-alignment review stays blocked rather
than being suppressed by guessed equivalence. Next action: provider recovery
then bounded59unique-hunk-group review, without replaying failed whole batches.

Content-only UI revision `final-acceptance-v10`: normalized display diff uses
existing conservative cosmetic_key (keeps digit separators, numbers, units,
operators and negation); shows changed spans with readable source context,
raw full panels collapsed. No sources/verdicts/decisions changed. ND236 conflict
panel has0content hunks and explicit equivalent-in-compared-scope status;
its reference logic warning is separately labelled, not OCR error. Current177
panels:1equivalent,61content-difference candidates,115not aligned for comparison.
The115 are not declared equal or content errors. Appendix contexts are not
aligned payload pairs, so no fake table diff is generated. Nine focused tests
PASS including numeric, polarity, operator and digit-separator regressions.
Browser desktop: no overflow,51decision controls preserved. Gemini not called
for deterministic formatting diff; no extra provider spend required.

Six empty panel investigation: TT13 replacement forms01/73,02/73,03/73,05/73
are absent from the18-source expansion manifest, not absent from all local OCR.
Historical `tmp/appendix-before/TT-13-2025-BCA-P1.clean.md` has unique form
headings. v8 copies/hash-pins that historical snapshot for DISPLAY ONLY, labels
it pre-clean/unadmitted, and extracts each form until next form heading.
ND220 appendixIII/form3appendixX had no OCR draft in this manifest; official
DOCX extracted text exists, now displayed explicitly as whole-document text,
not OCR and not an aligned payload. New display data never changes prior Gemini
packets or verdicts. v8 display-source-bindings.json records all6 mappings.
Browser scan:0empty comparison panels,4historical OCR labels,2DOCX-not-OCR
labels,51decisions unchanged;4focused testsPASS. Existing legal gates unchanged.

OCR viewer correction: final-acceptance-v7 supersedes v6. ND236 conflict panel
was empty because manifest ID ND-236-2026-PART1 did not equal base symbol.
Exact base-ID matching now strips only a terminal -PART<number>, with regression
test. Browser confirmed811 OCR characters, Article18 and clause3 present from
the pinned original draft; no TVPL substitution. Seven focused tests PASS.
All-panel scan still finds6 absent bound OCR excerpts (four TT13 replacement
forms, two ND220 appendix items); these remain explicitly missing/blocked,
not called repaired or verified. All51 review selections retain existing key.

Restart recovery: server relaunched on127.0.0.1:5508 after machine restart;
v6 review verified HTTP200. Default-browser shell launch was blocked by tool
policy; browser automation used instead. No source regeneration/provider call.

UI superseded by `final-acceptance-v6/review.html`: three explicit source
columns OCR / saved TVPL / embedded original PDF. All177 review cases (including
the source conflict) have PDF frames. Source-role labels corrected: amendment
directives are separate from TVPL payload text; missing TVPL snapshots and
unmatched/truncated scopes are explicit. ND105 text extracted from PDF is not
called reviewed OCR. Exact vs candidate PDF pages remain labelled distinctly.
Official ND220 PDF captured separately for viewer-only use:37 physical pages,
identity/article chain checked, bytes pinned; no corpus admission. Choices use
the existing v2 storage key/schema so prior selections carry forward.
QA:6 focused tests PASS,754 link/frame destinations and16 PDFs checked, zero
missing paths/page-bound errors/hash drift. Desktop1600 has3 columns; mobile390
has1, no horizontal overflow. PDF lazy activation/unload verified. The risk
inventory and51 selectable decisions are unchanged; no new model API calls.

Campaign COMPLETE for final human-review handoff:175/175 advisory packets now
have validated IDs/quotes after36 bounded requests. Counts61low/64medium/50high;
add one ND105 appendix visual check =51 selectable HIGH-risk items in10document
groups. ND236 literal-reference conflict is a separate prominent notice.
Final UI: `amendment-harness-v1/final-acceptance-v2/review.html`; report:
`amendment-harness-v1/FINAL_ACCEPTANCE.md`. All533 relation dispositions and15
queue dispositions are included;4 scoped obligations resolved,11 remain blocked.
Integrated-v10 removes one false table requirement for ND218 plain instructions;
74 real table gates remain, not75. No new source/edition/TRAIN admission.

QA:242testsPASS; desktop1440/mobile390 no overflow;51decision rows persist and
export;399links and15PDF page bounds checked with zero errors. Manifest inputs
and outputs rehashed with zero drift. Gemini reports879,797tokens this campaign;
timed-out upstream usage remains unknown. Batch28 individually valid reviews
were consolidated across preserved raw responses with per-item hash provenance.
Source captures now include ND105 part2 (93pages), proving AppendixVI ends in
part1 before AppendixVII in part2; ND135,ND38 and NQ66.22 dependencies pinned.
Stop is the user-requested final HIGH-risk acceptance handoff, not legal closure
PASS. Next locked action: validate returned `amendment-review-decisions.json`
against pinned IDs/editions; do not promote on acknowledgement alone.

Run `python -m tools.data.run_amendment_final_review`: all102 unresolved target
differences and73 replacement-payload items receive source-bound advisory
packets (175total), max36requests, two Gemini/9router workers,120s/request.
Existing snapshots/editions remain immutable. Packet excerpts explicitly mark
truncation and absent authoritative full-table context; a model cannot certify
table cells from these excerpts. Remaining two table-gate items and15 queue
entries must receive explicit dispositions in the final acceptance bundle.
Human review is HIGH risk only, grouped by document/cause with exact source
links and pages. Completion requires every packet success or explicit failed
disposition, tests, immutable source checks, consolidated risk HTML/report and
commit. Full legal promotion remains blocked where evidence is incomplete.

Review allocation updated by user: human reviews HIGH risk only. Agent owns
low/medium investigation with 9router plus deterministic source checks. The75
appendix/table flags are not75 established high-risk errors; triage before
presenting a human queue. Confirmed high-risk conflict currently: ND236
Article18(3), physical PDF page14, literal Article12 reference versus described
subject under Articles13/14. Human review may confirm disposition but cannot
substitute an authoritative correction. No whole-plan PASS is claimed.

TVPL confirmation for the high-risk ND236 reference: saved Vietnamese body
`vietnamese-bodies-v3/ND-236-2026/body.html` also literally contains
“tại Điều 12 Nghị định này” and 01 July2027. Thus this reference mismatch is
not unique to local OCR; both saved TVPL text and reviewed official PDF carry
the literal reference. This is a saved-snapshot check, not a fresh web fetch or
proof that no later correction exists. Binding pins the parent HTML SHA256
06807d29f900fcccbc23882d20f4cc231514a78747f76278135d3f0c1b488db6.

The older integrated-v5 figures below are historical. Current create-only
revision is `amendment-harness-v1/integrated-v9`:

- 533 atomic operation/target records; 433 source/scope reviewed, 100 explicitly
  blocked observations. Full legal closure remains 0; scope review is not admission.
- 264 exact/cosmetic-equivalent target bindings. Cosmetic rules preserve
  numbers, units, negation and operators; 7 cosmetic differences resolved.
- 71 original coarse overlap flags have source-bound dispositions; none remains
  as an unresolved overlap flag. This does not verify appendix/table fidelity.
- 75 appendix/table gates remain. 167/209 markers have candidate associations,
  42 lack links; all markers remain blocked for exact legal closure.
- Added 18 ND105/ND319 operations and 26 ND184 Article21 operations. The latter
  explicitly targets ND135 as amended by ND38/2024; no original-edition shortcut.
- All 18 original PDF/draft pairs retain their pinned hashes. Gold impact rebuilt;
  zero existing TRAIN rows to remove; no new data admitted.
- Combined relation/current-law/temporal suites: 236 PASS. Review HTML checked
  at 390px and 1440px: 533 rows, no horizontal overflow after grid fix.

Integration caught a text-hash contract mismatch (universal-newline UTF-8 hash
versus raw bytes), not source corruption. Verification now checks the stored
normalized-text hash AND official DOCX byte hash; failed v7 remains preserved.
ND105 v2 was a six-page website-print PDF, rejected in capture dispositions;
only the actual 101-page attachment revision v3 feeds the new operation wave.
This attachment does not certify all later appendices were captured.

Gemini/9router completed 12/12 independent appendix-composition advisory reviews,
all quotes schema-checked, 58,234 reported tokens. These are Silver opinions,
not complete table-layout reviews. A subsequent 26-edge request timed out at
180s; a bounded four-edge medium-thinking recovery is logged separately.
No Codex review is relabelled as Gemini and no timeout is called global quota.

End condition remains `STOP_NOT_MET_SOURCE_INTERNAL_REFERENCE_CONFLICT`:
ND236 Article18(3) has a literal internal-reference conflict. P6 materialization
and source promotion stay locked. Fifteen queue items retain independent work
on exact target editions, appendix fidelity and bidirectional discovery. This
is a controlled stop with preserved evidence, not full-plan PASS. Next action
is authoritative clarification of the conflicting reference and bounded
source-bound review of the remaining queue; do not guess corrected legal dates.

9router recovery completed all26 ND184 observations in four smaller medium
requests: 29,607 reported tokens, plus unknown upstream cost of the timed-out
request. All26 IDs and quote substrings passed. First advisory verdicts were
19 agree, 4 insufficient, 3 disagree. The packet omitted `scope_kind` and
inherited parent heading: the four insufficient rows lacked their Article18
heading, while three disagrees incorrectly interpreted phrase deletion as
whole-provision repeal. A seven-row rejudge receives the exact parent heading,
full rows and explicit operation/scope contract; raw first opinions remain
immutable. Do not count initial opinions as seven proven source errors.

Rejudge completed: 7/7 agree with complete scope contract; IDs and exact quotes
pass. Successful ND184 requests report41,555 tokens total; composition plus
ND184 report99,789 tokens total. Timed-out upstream usage is unknown and excluded,
not reported as zero. No legal-closure/admission gate changed from these opinions.

Current immutable output is `amendment-harness-v1/integrated-v5`. All 41
previously unbound ND236 edges now have independently reviewed PDF images,
physical pages and hashes, validated by the main integration. Four edges retain
an explicit obligation to split the delayed database phrases; three edges are
affected by the source-internal reference conflict. Main agent visually checked
the source's physical page14 and confirmed the literal reference. A bounded
correction search is saved in `nd236-conflict-search-v1.json`; no resolving
authoritative correction was found in the returned results.

Marker gap audit covers all80 previously unlinked markers; 30 non-article links
were recovered. Current candidate marker associations:159linked/50unlinked;
none is declared full legal closure from an article-level association.

Final metrics:489operation/target records (35adds,178amends,46repeals,
230replaces);390source/scope-reviewed,99blocked observations;78appendix/table
obligations;71same-target/time overlap flags require semantic review, not
71proven contradictions. 18originalPDF/draft pairs remain unchanged. Gold/split
impact artifacts are pinned and show zero existingTRAIN rows to remove; all new
data remains unadmitted. 210related tests PASS.

Final gate:`STOP_NOT_MET_SOURCE_INTERNAL_REFERENCE_CONFLICT`, with independent
closure work still recorded in12queue items: exact target-edition verification,
appendix payload fidelity, temporal phrase splitting and reverse source
discovery. P6current-law materialization is locked. Do not report this plan as
fully PASS or these records as production-ready. Resume from the explicit
blocked-review/timeline/marker-gap artifacts, not from the old27row baseline.

## 2026-11-02 resume checkpoint — ND135 edition chain

- Verified official ND38/2024 Article 60 and Appendix X against captured official PDF, SHA-256 `80a149fd8bfe178523f21ee91f7266e0a8784277c8997e60741fc5e69650d08e`, 71 pages (PDF pp. 69, 71). It amends ND135/2021, effective 2024-05-20.
- Verified official ND184/2025 Article 21 names ND135 as amended by ND38 and changes Articles 9, 12, 15, and 18. Official Công báo PDF printed pp. 39–41 reviewed; corpus PDF hash `39b1de0315d85dd4ba33cc91c03a5c3480d0fcb204f52c0b77037b9785cb8048`. Local text extraction of this clause was not independently matched in this checkpoint.
- Verified official ND61/2026 Article 23 against captured official PDF, SHA-256 `95c4c955fb70d8a9f27446b0be8bb059a8cbf91c4a715b447346c181db832668`, 34 pages (PDF p. 21 / printed p. 23): from 2026-04-01 it repeals ND135, Article 60 of ND38, and Article 21 of ND184.
- Receipt/verifier: `reports/unified37-33-relation-closure-audit-v3/ND-135-closure/`; `py -3 reports/unified37-33-relation-closure-audit-v3/ND-135-closure/verify_evidence.py` → PASS.
- Disposition: exact ND135 chain is scoped-verified, but 33-instrument bidirectional closure remains blocked. Do not present historical ND135/ND38/ND184 as current after 2026-04-01. No split/question/TRAIN admission; provider calls 0. Continue with remaining closure obligations and protected-family/split reconciliation.
- Plan-gate correction: the older `STOP_NOT_MET_SOURCE_INTERNAL_REFERENCE_CONFLICT` was superseded by the user's 2026-10-30 decision to preserve the literal ND236 reference where official PDF and TVPL agree. Keep that as historical; it is no longer the active stop gate. The active blockers are the remaining source-closure/payload and protected-split obligations below.
