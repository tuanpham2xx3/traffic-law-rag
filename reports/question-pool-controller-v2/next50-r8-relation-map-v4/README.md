# Next-50 relation/split crosswalk v4

As of 2026-11-02; current controller remains `current-merged150-r7`.

## Result

- 15 target instruments, 492 canonical article families, and 4,769 structural source-body rows (not semantic answer units).
- All 492 family rows reconcile exact source-unit IDs and chunk hashes to the pinned source-body inventory. Inventory eligibility/split values remain full labels; physical PDF part IDs are mapped from source Markdown filename stems. These are inventory mappings only, not split admission.
- 0 target families appear in relation-map v2; 213 have an integrated-v10 component. Direct Gold-family hits, known Gold-component hits, quarantine/scope flags, and source-block matches are separate measures.
- Exact current r7 source-unit witnesses for this 15-instrument expansion inventory: 0. New TRAIN admissions: 0. This does not imply unmatched families are train-safe.
- Integrated-v10 audit snapshot: 15 queue records, 100 discovery-blocked edges, and one internal source conflict. Later final-acceptance-v13 dispositions: 15 scoped obligations, 4 resolved for their limited scope and 11 still blocked for exact source/edition, payload, or reverse-closure evidence. The two ledgers are distinct.
- Gold/test question text was not opened; provider calls: 0.

## Decision

`STOP_NOT_MET_RELATION_CLOSURE_FOR_NEXT50` ? no candidate from the expanded inventory can be admitted. Historical candidate/group flags are not current exact split witnesses.

## Next locked action

Resolve the 11 blocked final-acceptance obligations using pinned source evidence, rebuild relation closure in a new revision, reconcile Gold/validation/test/source-block registries, then issue exact question-scoped split witnesses. Re-review historical candidates only after those gates pass. Continue the next 50 under frozen quotas; underfill if fewer pass.

Family evidence: `family-crosswalk.jsonl`; instrument counts: `document-rollup.json`. V1 is invalidated for protected-scope overcount and README format error; v2 for malformed crosswalk fields/ambiguous queue wording; v3 for inheriting malformed crosswalk fields.
