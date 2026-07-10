# RF13 Rollout Playbook

## Stage 0: Default Off

Entry: RF12.2 stable baseline is active.

Exit: Inventory and flag rollback gates pass.

Rollback: Keep `TRAFFIC_RAG_RF13_ENABLED=false`.

Owner approval: Engineering owner.

## Stage 1: Shadow Mode

Entry: Live logging and redaction gates pass.

Exit: `shadow_request_count >= 50`, zero route mismatch, zero invented citations, zero RF11 audit failures, zero redaction violations.

Rollback: Set `TRAFFIC_RAG_SHADOW_MODE=false` and keep `TRAFFIC_RAG_RF13_ENABLED=false`.

Duration: One observation window.

## Stage 2: 5 Percent Canary

Entry: Shadow gate passes and rollback rehearsal passes.

Exit: Candidate and control counts are each at least 20 with zero hard failures.

Rollback: Set `TRAFFIC_RAG_KILL_SWITCH=true` and `TRAFFIC_RAG_ROLLBACK_ROUTE=bm25_safe_router`.

Duration: Bounded observation window approved by owner.

## Stage 3: 25 Percent Canary

Entry: RF13.5 passes with live Supabase evidence and no warnings.

Exit: Same hard safety metrics remain zero with enough candidate/control observations for the larger traffic slice.

Rollback: Kill switch to `bm25_safe_router`.

## Stage 4: 100 Percent Limited Scope

Entry: Explicit owner approval after Stage 3.

Scope: Legal-location/enumeration only.

Rollback: Kill switch to `bm25_safe_router`.

## Stage 5: Optional All-Legal Expansion

Entry: Separate benchmark and separate approval.

Rollback: Return to limited-scope RF13 or RF12.2 stable baseline.
