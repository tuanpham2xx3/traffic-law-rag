# Next-50 relation/split crosswalk v2

As of 2026-11-02; current controller remains `current-merged150-r7`.

## Result

- 15 instruments and 492 canonical article families mapped (4769 structural source-body rows; not semantic units).
- 0 families are in relation-map v2; 213 have a component in integrated-v10.
- Exact current r7 source-unit train witnesses: 0. New TRAIN admissions: 0.
- Integrated relation scan is incomplete: 100 discovery-blocked edges, 15 remaining source jobs, `instrument_scans_complete=False`, and 1 internal conflict.
- Source-block ledger matches are reported separately from Gold membership. A source-block row is not treated as a whole-family Gold verdict.
- Gold/test question text was not opened; provider calls: 0.

## Decision

STOP_NOT_MET_RELATION_CLOSURE_FOR_NEXT50
The mapped families are useful identity crosswalks, but the only exact split witnesses in current r7 do not bind these source units. The integrated relation scan is incomplete (15 jobs remain; 100 discovery-blocked edges and one source-internal conflict). Historical candidate/group flags are not current split evidence. No candidate from these families can be admitted to the next TRAIN wave yet.

## Next locked action

Finish the 15 source-scan jobs using the pinned 37-source inventory, review each amendment/repeal/replacement target and incoming/outgoing link, resolve the internal conflict, then rebuild hash-pinned relation components and exact split witnesses against Gold/validation/test/source-block registries. Revalidate the 34 nonduplicate historical amendment rows and 10 selected current-group source bodies; only then assemble the next 50, underfilling if fewer pass.

Family-level evidence and exact pins: `family-crosswalk.jsonl`; instrument rollup: `document-rollup.json`.
The prior v1 audit is preserved but invalidated because it conflated quarantined/source-block records with Gold scope and wrote JSON into `README.md`.
