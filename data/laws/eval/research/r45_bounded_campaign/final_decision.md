# R45 Bounded Campaign Decision

- Status: `keep_bm25_safe_router`
- Phase 4: `not_promoted` after 3 rounds.
- Phase 5: `stopped_early` after 2 non-improving rounds.
- Variant evaluations: `9/14`.
- Final answer/holdout gate: not run because no retrieval candidate qualified.

## Decision

Keep `bm25_safe_router` as production control. Do not open another Phase 6.x.
Carry unresolved cases as known limitations or a separately approved future campaign.
