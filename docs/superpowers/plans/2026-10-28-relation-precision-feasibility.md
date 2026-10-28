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
