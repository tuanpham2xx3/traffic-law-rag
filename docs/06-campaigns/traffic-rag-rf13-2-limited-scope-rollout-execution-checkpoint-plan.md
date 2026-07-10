# RF13.2 Limited-Scope Rollout Execution Checkpoint Plan

## Goal

Turn the RF13.1 limited-scope readiness decision into an operator-ready execution package without enabling production traffic or inventing human/live evidence.

## Baseline

- RF12.2: `rf12_2_all_flow_stability_pass_context_limited`
- RF13: `rf13_ready_for_extended_canary`
- RF13.1: `rf13_1_ready_for_limited_scope_rollout`
- Context remains limited: `context_limited_caveat=true`

## Scope

Candidate traffic is restricted to legal-location lookup, violation enumeration, and explicit point/clause/article/validity lookup. Smalltalk, broad scenarios, procedure guidance, ambiguous or low-confidence requests, and out-of-scope traffic remain on the stable route.

The 100 percent rollout value means 100 percent of allowlisted eligible traffic, never 100 percent of all traffic. RF11 remains legal-location only.

## Phases

1. Inventory prior decisions, runtime helpers, redaction, rollback, observation, and the rollout playbook.
2. Freeze the flag matrix, config fingerprint, scope allowlist, and scope blocklist.
3. Rehearse kill-switch rollback from 100 percent eligible traffic to `bm25_safe_router`.
4. Freeze monitoring metrics, zero-tolerance safety thresholds, checklists, and a 24-hour/100-request observation policy.
5. Generate the owner approval requirement and template without creating approval evidence.
6. Produce the execution checkpoint decision and freeze summary without creating live rollout evidence.

## Decision Policy

The expected local outcome is `rf13_2_ready_for_owner_approval`. A later operator-provided human approval may advance the checkpoint to execution readiness. Only separately supplied, valid live execution evidence may advance it to pending observation.

Unsafe scope config, omitted context caveat, rollback failure, redaction violation, fake approval, fake live evidence, or any hard safety failure blocks execution or requires rollback.

## Verification

Run the six RF13.2 test modules, execute gates in dependency order, run the RF13.1/RF13/RF12.2/RF11 regression subset, and update the project graph.
