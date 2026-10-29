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

### Final integrated checkpoint

### Superseding checkpoint — integrated-v9 (2026-10-29)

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
