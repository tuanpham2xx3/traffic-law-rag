# Relation precision and feasibility checkpoint

Approved continuation of the balanced dataset plan after
`STOP_NOT_MET_FEASIBILITY_DEFAULT_CAP`. Existing editions remain immutable.

## Objective

Determine whether conservative source-relation edges require a more precise
reviewed revision before spending resources on bulk proposition extraction.
The largest P1-v2 component has 407 source nodes and 110 explicit Gold members.
This alone does not prove over-blocking: each proposed correction needs source
evidence. Gold bans and exact/near-duplicate constraints remain in force.

## Bounded execution

1. Verify P1-v2 manifest and candidate source hashes read-only.
2. Select 12 deterministic internal-article/document-symbol witnesses.
3. Use Gemini through 9router for an advisory review and an independent call;
   maximum 4 requests and 100,000 reported tokens, 180 seconds/request.
4. Validate exact case IDs, source packets, enum/schema and request provenance.
   Save raw responses and actual usage. No review result automatically changes
   a source group, split, edge or eligibility.
5. Codex inspects representative disagreements and all proposed changes before
   defining a new relation contract. Retain unresolved cases as quarantined.

## Decision and stopping condition

- If source-backed false edges exist, produce a precise revision proposal with
  required regression witnesses. Keep bulk authoring locked until a new graph
  and independent leakage audit pass.
- If the sample cannot support a safe correction, record
  `STOP_NOT_MET_RELATION_PRECISION` with raw evidence and retain P1-v2.
- Provider/budget failure records its real status and locks further calls.
- Completion of this checkpoint means evidence and a next action are recorded,
  not that the 350-unit/550-query dataset is train-ready.

## Source-backed revision requirements

The following cases were checked directly against candidate-v5 text by Codex:

- `08-VBHN-BTC-2023::dieu_3::0007` says `Điều 1 Thông tư số
  55/2022/TT-BTC`. Its current internal edge targets the consolidated document's
  own Article 1; a revised resolver must identify TT55 as the named target.
- `LAW-DUONGBO-2024::dieu_84::khoan_4::0748` says `Điều 51 của Luật
  Điện lực số 28/2004/QH11`. Its current internal edge targets Road Law
  Article 51; the named Electricity Law is outside this candidate inventory.
  Record an external dependency and keep affected data quarantined.

A new resolver must test explicit foreign-document scope before treating a
number as a same-document reference. Repeated article numbers inside quoted
amendment text require the enclosing amendment target, not the hosting law.
Unresolved scope remains quarantined. Generic document mentions are advisory
review candidates; their removal requires a reviewed, precise contract and a
fresh split audit. Existing prior groups, explicit Gold bans, exact duplicates
and verified amendment dependencies must remain preserved.

No source/corpus text is changed by this revision proposal. This is a relation
mapping issue, not a verified OCR-content defect.

## Authorized implementation and harness continuation

Execute the scoped resolver as revision v3 with regression tests for both
verified wrong-target cases. Preserve all metadata amendment dependencies,
prior groups and duplicate controls; generic document-scope closures remain
conservative until separately reviewed. Do not use the twelve advisory labels
as a global edge-removal rule.

Use `tools/ops/balanced_dataset_pipeline_v3.json`, separate P0/P1-v3 outputs,
and `execution-ledger-v3.json`. Run inventory -> split -> structural capacity
preflight in one invocation. A new explicit capacity stage precedes proposition
authoring. It consumes only verified split outputs and preserves the active
cap policy. Gate `STOP_NOT_MET_FEASIBILITY_DEFAULT_CAP` is the controlled end
of this branch if fewer than 350 slots can exist under unexcepted cap6; record
the actual bound and do not redefine it as corpus semantic exhaustion.

If the structural gate requires semantic assessment instead, keep authoring
locked and run the already budgeted bounded source review. Only verified
proposition evidence can justify cap exceptions. If capacity, source split,
independent validation/test and budget all pass, continue the parent plan.

Completion: independent code review, regressions, actual harness gate and
artifact hashes recorded, changes committed. No smoke-only completion claim.
