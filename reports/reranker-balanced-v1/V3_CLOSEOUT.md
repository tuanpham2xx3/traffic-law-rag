# Scoped reference revision v3 — controlled closeout

Date: 2026-10-28. Status: `STOP_NOT_MET_FEASIBILITY_DEFAULT_CAP`.
This closes the reference-repair branch, not the full dataset/model plan.

Command: Python 3.12 `tools/ops/balanced_dataset_supervisor.py run --json`,
default registry `tools/ops/balanced_dataset_pipeline_v3.json`.
Actual harness sequence: inventory PASS -> split PASS -> capacity STOP.
Ledger: `execution-ledger-v3.json`. Authoring never launched.

| Measure | v2 | v3 |
|---|---:|---:|
| Corpus rows | 5616 | 5616 |
| Canonical families | 507 | 507 |
| Gold blocked | 410 | 408 |
| Quarantine | 76 | 76 |
| Train families | 16 | 18 |
| Validation / test families | 2 / 3 | 2 / 3 |
| Default-cap query bound | 96 | 108 |
| Relation edges | 13640 | 13484 |
| Unresolved witnesses | 489 | 1064 |

Unresolved witnesses increased because grouped foreign-document references and
unverified enclosing amendment scopes are explicitly recorded. All 582 table
rows remain in 41 source groups; none is eligible for train in this split.

The TT55 Article 1 and Electricity Law Article 51 wrong-target regressions are
fixed. Metadata amendment dependencies, old groups, explicit Gold bans,
duplicates and conservative generic document/table closures remain retained.
No source text was changed; this was a relation mapping defect.

Verification: 58 tests passed. Independent review found two Important residuals
(enclosing amendment scope and grouped article scope); both had observed
RED->GREEN regressions. All 15 declared output hashes across P0/P1/P2-v3 match
manifests. Old editions remain immutable. No extra provider requests this
branch; prior Gemini pilots total 4 requests / 79,526 reported tokens.

## Controlled stop

18 eligible articles * default maximum 6 queries/article = 108 slots, below
the 350 queries necessary to cover 350 distinct units. No cap exceptions are
approved and no train table group adds capacity. This is a bound under the
current policy, not semantic corpus exhaustion. No bulk authoring, model
training or deployment occurred.

Next locked action: separately review generic document/table closures and
quarantine with source evidence, or concrete cap exceptions; preserve all
Gold/heldout, amendment and duplicate constraints, then recompute feasibility.
The original dataset target remains unmet.
