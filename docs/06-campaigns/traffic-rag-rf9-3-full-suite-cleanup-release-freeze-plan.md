# RF9.3 Plan - Full-suite Cleanup and Release Freeze

RF9.3 resolves the RF9.2 waiver by triaging the full-suite failures, fixing legitimate regressions without route changes, rerunning verification, and creating a release checkpoint.

Preserved invariants:

- Natural scenario remains `langgraph_scenario_candidate` with Graphiti read-only sidecar.
- Exact and validity traffic remains `bm25_validity_location_locked_candidate`.
- Safe rollback remains `bm25_safe_router`.
- Graphiti is not source of truth, not a production retriever/default, not a citation generator, and has no online writes.

Final decisions are `release_freeze_complete`, `release_freeze_complete_with_external_dirty`, or `release_freeze_blocked`.

