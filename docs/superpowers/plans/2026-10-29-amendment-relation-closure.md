# Amendment relation closure — end-to-end plan

## Objective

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

A routine test failure is not a stop condition: diagnose, add regression,
repair and rerun the same checkpoint.
