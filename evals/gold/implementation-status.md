# Gold Question v2 implementation status

- Status: `gold_v2_approved`
- Dataset version: `2.0`
- Approved at: `2026-06-26`
- Approved by: `Tuan`
- Cases: `120`
- Final validator: pass
- Require-approval validator: pass
- Full tests: `82 passed`

Approved benchmark has been rerun. Decision: keep `bm25_baseline` as the best measured retrieval baseline.

Production retrieval switch note:

- Do not change production/default retrieval in this Gold v2 release task.
- Backlog for later production work: if the app/runtime still uses `bm25_safe_router`, create a separate implementation task to switch to `bm25_baseline` with regression tests and rollback notes.

Next recommended step in the overall plan: Phase 6 answer generation, citation, and refusal evaluation on top of the approved Gold v2 dataset.
