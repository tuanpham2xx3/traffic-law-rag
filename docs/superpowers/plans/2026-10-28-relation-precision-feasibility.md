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
