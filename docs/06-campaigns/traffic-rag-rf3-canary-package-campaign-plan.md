# Traffic Law RAG RF3 Canary Package Campaign Plan

Status: `implementation_package_prepared`
Date: `2026-07-08`

## Goal

RF3 prepares a controlled-canary package for:

```text
framework_scenario_candidate
```

Target state:

```text
prepare_canary_package -> ready_for_controlled_canary
```

RF3 does not start live canary traffic, does not promote the candidate to
production, and does not change the default retriever.

## Baseline From RF2

RF2 decision:

```text
decision: prepare_canary_package
candidate_required_fact_recall: 1.0
candidate_citation_recall: 1.0
candidate_citation_precision: 1.0
candidate_refusal_accuracy: 1.0
cross_issue_citation_count: 0
unsupported_issue_answer_count: 0
validity_case_failure_count: 0
exact_citation_set_mismatch_count: 0
redaction_scan_violation_count: 0
candidate_latency_p95_ms: 93.431
```

Route state that must remain true:

```text
production default: bm25_safe_router
rollback route: bm25_safe_router
exact/validity candidate: bm25_validity_location_locked_candidate
scenario candidate: framework_scenario_candidate
```

Relevant current code anchors:

- `traffic_eval/gates/rf2_decision_gate.py`
- `traffic_eval/gates/framework_scenario_candidate_gate.py`
- `traffic_eval/gates/bm25_location_locked_canary_gate.py`
- `traffic_eval/gates/bm25_location_locked_canary_observation_gate.py`
- `traffic_rag/config.py`
- `traffic_rag/runtime/live_canary_capture.py`
- `traffic_rag/runtime/retriever.py`
- `traffic_rag/query_understanding/scenario_router.py`
- `tests/test_rf2_decision_gate.py`
- `tests/test_framework_scenario_candidate.py`
- `tests/test_bm25_location_locked_canary_gate.py`
- `tests/test_bm25_location_locked_canary_observation_gate.py`

## Non-goals

- Do not enable live canary traffic.
- Do not promote `framework_scenario_candidate` to the production default.
- Do not change `bm25_safe_router`.
- Do not change `bm25_validity_location_locked_candidate`.
- Do not add LangGraph.
- Do not add Graphiti.
- Do not rebuild OCR, corpus, chunks, or indexes.
- Do not let framework routing override exact citation or validity routing.
- Do not reuse RF2 gold owner approval as RF3 canary approval.

## Implementation Principles

- Use artifact-driven gates, following RF2 and BM25 canary gate style.
- Default-off and fail-closed are required at every layer.
- Treat exact citation and validity queries as route-protected traffic. They must
  bypass framework canary assignment and be served by
  `bm25_validity_location_locked_candidate` or fall back to `bm25_safe_router`.
- Logs may contain hashes, counters, route labels, config fingerprints, and
  redacted issue metrics only. Logs must not contain raw query, answer text,
  prompts, provider payloads, raw chunk text, or direct user identifiers.
- Every readiness claim must say whether it is local rehearsal, package
  readiness, live observation, or production promotion. RF3 may only claim
  package readiness.

## Critical Review Notes To Incorporate Before Coding

1. Existing `traffic_rag/config.py` live-canary fields are scoped to
   `bm25_validity_location_locked_candidate`. RF3 must not reuse those fields
   as-is for framework scenario traffic.
2. New RF3 env names should follow the repo convention:
   `TRAFFIC_RAG_FRAMEWORK_SCENARIO_CANARY_*`, not unprefixed
   `FRAMEWORK_SCENARIO_CANARY_*`.
3. Current `framework_scenario_candidate` can internally delegate exact citation
   queries to location lock. RF3 needs a stricter canary policy: exact and
   validity requests should not be assigned to the framework candidate in the
   first place.
4. Any local rehearsal logs must include `capture_mode: local_rehearsal` or an
   equivalent marker so they cannot be mistaken for live canary evidence.
5. Owner approval must be schema-strict. Unknown fields and any approval of
   default promotion should block.
6. `config_fingerprint` must be computed from the effective canary config and
   must match owner approval, observation rows, router access rows, and rollback
   log.
7. Router access and observation logs must join on `request_id`, but neither log
   may include raw user/session identifiers.
8. Do not relax the existing `TRAFFIC_RAG_LIVE_CANARY_*` guard that limits the
   current live canary to `bm25_validity_location_locked_candidate`.
9. If RF3 tests claim `router_access_join_pass`, they must exercise the same row
   builder used by the API/router-access path or call the router-access recorder
   directly. A direct runtime-only observation test is not enough.
10. Proxy metrics such as `required_fact_recall_proxy` and
   `citation_recall_proxy` are schema fields only unless they are computed from
   deterministic local rehearsal labels. They must not become readiness gates
   without that definition.

## New Artifacts

```text
data/laws/eval/rf3/
data/laws/eval/rf3/freeze/rf2_artifact_manifest.json
data/laws/eval/rf3/freeze/rf2_decision_snapshot.json
data/laws/eval/rf3/freeze/route_baseline.json
data/laws/eval/rf3/owner_approval/framework_scenario_canary_owner_approval.json
data/laws/eval/rf3/canary_capture/canary_config.json
data/laws/eval/rf3/canary_capture/observation_log.jsonl
data/laws/eval/rf3/canary_capture/router_access_log.jsonl
data/laws/eval/rf3/canary_capture/rollback_log.json
data/laws/eval/rf3/decision/report.json
data/laws/eval/rf3/decision/metrics.json
data/laws/eval/rf3/decision/summary.md
data/laws/eval/rf3/decision/decision.md
data/laws/eval/rf3/decision/failures.jsonl
data/laws/eval/rf3/decision/input_artifacts.json
data/laws/eval/rf3/decision/canary_package_manifest.json
data/laws/eval/rf3/decision/redaction_scan.json
data/laws/eval/rf3/decision/route_audit.jsonl
data/laws/eval/rf3/decision/route_mismatches.jsonl
data/laws/eval/rf3/decision/canary_config.json
data/laws/eval/rf3/decision/rollback_check.json
```

## New Code And Tests

Primary implementation:

```text
traffic_rag/runtime/framework_canary.py
traffic_eval/gates/rf3_canary_package_gate.py
```

Optional guarded production config touch:

```text
traffic_rag/config.py
```

Do not use this touch to repurpose existing `TRAFFIC_RAG_LIVE_CANARY_*`
fields. Any RF3 config fields must default off and leave current live-canary
validation for the BM25 location-locked candidate intact.

Tests:

```text
tests/test_rf3_framework_canary_config.py
tests/test_rf3_framework_canary_routing_policy.py
tests/test_rf3_canary_observability_redaction.py
tests/test_rf3_kill_switch_rollback_rehearsal.py
tests/test_rf3_canary_package_gate.py
```

Regression subset:

```text
tests/test_rf2_decision_gate.py
tests/test_framework_scenario_candidate.py
tests/test_retriever_runtime.py
tests/test_phase8_router.py
tests/test_traffic_rag_config.py
```

## WP0 - Freeze RF2 Baseline

Goal: snapshot RF2 inputs so RF3 cannot drift from the approved RF2 basis.

Inputs:

```text
docs/06-campaigns/traffic-rag-rf2-wp6-decision-plan.md
docs/06-campaigns/traffic-rag-rf2-implementation-run-2026-07-07.md
data/laws/eval/rf2/decision/
tests/fixtures/framework-scenario-answer-real-corpus-gold-v1.yaml
```

Tasks:

- Create `data/laws/eval/rf3/freeze/`.
- Write `rf2_artifact_manifest.json` with path, exists, sha256, campaign, and
  decision where available.
- Write `rf2_decision_snapshot.json` from RF2 decision outputs.
- Write `route_baseline.json`:

```json
{
  "production_default": "bm25_safe_router",
  "rollback_route": "bm25_safe_router",
  "exact_validity_candidate": "bm25_validity_location_locked_candidate",
  "scenario_candidate": "framework_scenario_candidate",
  "rf2_decision": "prepare_canary_package",
  "live_canary_started": false,
  "production_default_changed": false
}
```

Acceptance:

```text
rf2_freeze_valid = true
no_default_route_change = true
rf2_decision = prepare_canary_package
```

## WP1 - RF3 Owner Approval

Goal: require a canary-package-specific approval, separate from RF2 gold review.

Artifact:

```text
data/laws/eval/rf3/owner_approval/framework_scenario_canary_owner_approval.json
```

Schema:

```json
{
  "campaign": "RF3",
  "candidate_route": "framework_scenario_candidate",
  "approval_type": "canary_only",
  "decision_requested": "ready_for_controlled_canary",
  "approved_by": "owner",
  "owner_id": "runtime-owner",
  "rollback_owner": "retrieval-owner",
  "approved_at": "YYYY-MM-DDTHH:mm:ss+07:00",
  "approval_scope": [
    "bounded_controlled_canary_preparation",
    "observability",
    "kill_switch",
    "rollback_rehearsal"
  ],
  "explicit_non_approval": [
    "production_default_promotion",
    "unbounded_live_rollout",
    "langgraph_enablement",
    "graphiti_enablement"
  ],
  "canary_config_fingerprint": "sha256",
  "notes": "Owner approves preparing the controlled canary package only."
}
```

Gate rules:

- File must exist.
- Unknown fields block.
- `candidate_route` must be `framework_scenario_candidate`.
- `approval_type` must be `canary_only`.
- `decision_requested` must be `ready_for_controlled_canary`.
- `owner_id` and `rollback_owner` must be present.
- `approved_at` must be an ISO-8601 timestamp.
- `explicit_non_approval` must include production/default promotion and
  unbounded rollout.
- `canary_config_fingerprint` must match the effective RF3 canary config.

Acceptance:

```text
owner_approval_valid = true
default_promotion_approved = false
```

## WP2 - Feature Flag And Config Fail-Closed

Goal: prepare an explicit opt-in config path for the framework canary while
keeping default behavior safe.

Suggested env names:

```text
TRAFFIC_RAG_FRAMEWORK_SCENARIO_CANARY_ENABLED=false
TRAFFIC_RAG_FRAMEWORK_SCENARIO_CANARY_PERCENT=0
TRAFFIC_RAG_FRAMEWORK_SCENARIO_CANARY_LOG_DIR=data/laws/eval/rf3/canary_capture
TRAFFIC_RAG_FRAMEWORK_SCENARIO_CANARY_CONFIG_VERSION=rf3-framework-scenario-canary-v1
TRAFFIC_RAG_FRAMEWORK_SCENARIO_CANARY_CONFIG_FINGERPRINT=
TRAFFIC_RAG_FRAMEWORK_SCENARIO_CANARY_KILL_SWITCH=false
TRAFFIC_RAG_FRAMEWORK_SCENARIO_CANARY_CANDIDATE_DISABLED=false
```

Implementation notes:

- Add a pure runtime helper in `traffic_rag/runtime/framework_canary.py` rather
  than modifying the default retrieval path first.
- The first RF3 implementation may keep all canary config as a pure helper and
  artifact contract. Wire to `ProductionConfig` only after tests prove it is
  default-off and independent from existing `TRAFFIC_RAG_LIVE_CANARY_*`.
- Keep `ProductionConfig.default_retriever == "bm25_safe_router"`.
- Keep `ProductionConfig.validate()` guard that rejects live-canary candidates
  other than `bm25_validity_location_locked_candidate`.
- Validate percent as `0 <= percent <= 5`.
- If enabled config is incomplete or invalid, return a disabled/fail-closed
  config with sanitized error code and serve `bm25_safe_router`.
- If kill switch or candidate disabled is true, serve `bm25_safe_router`.

Fail-closed cases:

- enabled is true but percent missing or invalid;
- percent exceeds 5;
- log dir missing when capture is requested;
- fingerprint missing or mismatched;
- kill switch true;
- candidate disabled true;
- unknown candidate route;
- exact/validity query attempts framework assignment.

Acceptance:

```text
feature_flag_default_off = true
config_fail_closed = true
kill_switch_disables_candidate = true
candidate_disabled_disables_candidate = true
no_default_route_change = true
```

## WP3 - Canary Routing Policy

Goal: define deterministic request assignment without allowing protected traffic
to pass through framework canary.

Policy:

```text
exact_citation_lookup:
  served_route = bm25_validity_location_locked_candidate
  framework_canary_eligible = false

validity_lookup:
  served_route = bm25_validity_location_locked_candidate
  framework_canary_eligible = false

natural_scenario_lookup:
  eligible for framework_scenario_candidate only if enabled, assigned, not killed,
  and scenario_route.decision == scenario_decomposed

ambiguous:
  served_route = bm25_safe_router

low_confidence_parser:
  served_route = bm25_safe_router

kill_switch:
  served_route = bm25_safe_router
```

Assignment fields:

```text
request_id
subject_sha256
assignment_bucket
assignment_percent
assignment_reason
query_type
served_route
served_retriever
candidate_assigned
config_fingerprint
kill_switch_active
```

No raw query or raw subject may be emitted.

Subject identity rule:

```text
assignment_subject = stable caller-supplied subject id
local_rehearsal_subject = case_id or request_id from the local fixture
emitted_subject = subject_sha256 only
assignment_key = config_version + rollout_step + subject_sha256
```

Route audit rule:

```text
route policy pass must inspect:
  filters.scenario_route.decision
  filters.scenario_route.delegated_variant
  filters.delegated_filters.router
  filters.delegated_filters.fallback

retriever_variant alone is not enough to prove exact/validity bypass.
```

Acceptance:

```text
exact_citation_bypass_pass = true
validity_route_preserved = true
scenario_candidate_assignment_pass = true
low_confidence_fallback_pass = true
ambiguous_fallback_pass = true
kill_switch_routing_pass = true
```

## WP4 - Observability And Redaction

Goal: prepare local rehearsal logs and schema validation for a future controlled
canary.

Observation log:

```text
data/laws/eval/rf3/canary_capture/observation_log.jsonl
```

Allowed fields:

```json
{
  "schema_version": "rf3-framework-scenario-canary-observation-v1",
  "capture_mode": "local_rehearsal",
  "request_id": "string",
  "timestamp": "ISO-8601",
  "campaign": "RF3",
  "served_route": "framework_scenario_candidate | bm25_safe_router | bm25_validity_location_locked_candidate",
  "served_retriever": "string",
  "query_type": "natural_scenario_lookup | exact_citation_lookup | validity_lookup | ambiguous",
  "candidate_assigned": true,
  "fallback_used": false,
  "fallback_reason": "string|null",
  "issue_count": 2,
  "supported_issue_count": 2,
  "unsupported_issue_count": 0,
  "cross_issue_citation_count": 0,
  "required_fact_recall_proxy": 1.0,
  "citation_recall_proxy": 1.0,
  "citation_precision_proxy": 1.0,
  "latency_ms": 93.4,
  "config_fingerprint": "sha256",
  "redaction_version": "rf3"
}
```

Router access log:

```text
data/laws/eval/rf3/canary_capture/router_access_log.jsonl
```

Allowed fields:

```json
{
  "schema_version": "rf3-framework-scenario-router-access-v1",
  "capture_mode": "local_rehearsal",
  "request_id": "string",
  "timestamp": "ISO-8601",
  "campaign": "RF3",
  "route_decision": "string",
  "served_route": "string",
  "assignment_bucket": 3,
  "assignment_percent": 5,
  "assignment_reason": "deterministic_hash",
  "subject_sha256": "sha256",
  "config_fingerprint": "sha256",
  "kill_switch_active": false
}
```

Disallowed keys and text:

```text
raw_query
retrieval_query
retrieval_queries
full_answer
answer
answer_text
source_span
raw_chunk_text
provider_payload
providerPayload
rawQuery
userQuery
rawAnswer
answerText
messages
prompt
user_id
email
phone
ip_address
```

Acceptance:

```text
observation_schema_valid = true
router_access_schema_valid = true
router_access_join_pass = true
redaction_scan_violation_count = 0
config_fingerprint_match = true
capture_mode_local_rehearsal = true
live_canary_started = false
```

Router access join rule:

```text
router_access_join_pass requires matching request_id across observation and
router_access rows, matching config_fingerprint, and matching served_route.
Tests must cover the same builder/recorder that the API path uses for router
access evidence.
```

## WP5 - Kill Switch And Rollback Rehearsal

Goal: prove candidate exposure can be stopped immediately and routed to
`bm25_safe_router`.

Rollback artifact:

```text
data/laws/eval/rf3/canary_capture/rollback_log.json
```

Schema:

```json
{
  "schema_version": "rf3-framework-scenario-rollback-v1",
  "capture_mode": "local_rehearsal",
  "campaign": "RF3",
  "candidate_route": "framework_scenario_candidate",
  "rollback_route": "bm25_safe_router",
  "config_fingerprint": "sha256",
  "events": [
    {
      "event": "pre_rollback_candidate_probe",
      "timestamp": "ISO-8601",
      "served_route": "framework_scenario_candidate",
      "pass": true
    },
    {
      "event": "kill_switch_enabled",
      "timestamp": "ISO-8601",
      "pass": true
    },
    {
      "event": "post_rollback_safe_router_probe",
      "timestamp": "ISO-8601",
      "served_route": "bm25_safe_router",
      "pass": true
    }
  ]
}
```

Optional events:

```text
candidate_disabled
config_reloaded
operator_acknowledged
```

Acceptance:

```text
kill_switch_test_pass = true
rollback_rehearsal_pass = true
post_rollback_route = bm25_safe_router
candidate_disabled_after_kill_switch = true
```

## WP6 - RF3 Canary Package Gate

Goal: issue the RF3 readiness decision from frozen RF2 evidence, RF3 approval,
config, local rehearsal logs, redaction checks, and rollback rehearsal.

Gate:

```text
traffic_eval/gates/rf3_canary_package_gate.py
```

Inputs:

```text
data/laws/eval/rf3/freeze/rf2_artifact_manifest.json
data/laws/eval/rf3/freeze/rf2_decision_snapshot.json
data/laws/eval/rf3/freeze/route_baseline.json
data/laws/eval/rf3/owner_approval/framework_scenario_canary_owner_approval.json
data/laws/eval/rf3/canary_capture/canary_config.json
data/laws/eval/rf3/canary_capture/observation_log.jsonl
data/laws/eval/rf3/canary_capture/router_access_log.jsonl
data/laws/eval/rf3/canary_capture/rollback_log.json
```

Required checks:

```text
rf2_freeze_valid
rf2_decision_prepare_canary_package
canary_config_exists
canary_config_fingerprint_valid
owner_approval_valid
feature_flag_default_off
config_fail_closed
exact_citation_bypass_pass
validity_route_preserved
scenario_candidate_assignment_pass
low_confidence_fallback_pass
ambiguous_fallback_pass
observation_schema_valid
router_access_schema_valid
router_access_join_pass
redaction_scan_pass
kill_switch_test_pass
rollback_rehearsal_pass
latency_budget_pass
no_default_route_change
capture_mode_local_rehearsal
live_canary_not_started
production_default_not_promoted
```

Decisions:

```text
ready_for_controlled_canary
keep_prepare_canary_package
blocked
```

Decision logic:

- `ready_for_controlled_canary`: all required checks pass.
- `keep_prepare_canary_package`: implementation exists but non-critical
  evidence is incomplete.
- `blocked`: any safety-critical check fails.

Safety-critical blockers:

- default route changed;
- production/default promotion approved or observed;
- exact citation assigned to framework candidate;
- validity query assigned to framework candidate;
- redaction violation;
- rollback failed;
- kill switch failed;
- owner approval invalid;
- config does not fail closed;
- config fingerprint mismatch;
- live canary evidence appears during RF3.

Outputs:

```text
data/laws/eval/rf3/decision/report.json
data/laws/eval/rf3/decision/metrics.json
data/laws/eval/rf3/decision/summary.md
data/laws/eval/rf3/decision/decision.md
data/laws/eval/rf3/decision/failures.jsonl
data/laws/eval/rf3/decision/input_artifacts.json
data/laws/eval/rf3/decision/canary_package_manifest.json
data/laws/eval/rf3/decision/redaction_scan.json
data/laws/eval/rf3/decision/route_audit.jsonl
data/laws/eval/rf3/decision/route_mismatches.jsonl
data/laws/eval/rf3/decision/canary_config.json
data/laws/eval/rf3/decision/rollback_check.json
```

CLI contract:

```powershell
py -3 -m traffic_eval.gates.rf3_canary_package_gate `
  --out-dir data/laws/eval/rf3/decision `
  --rf2-freeze data/laws/eval/rf3/freeze/rf2_artifact_manifest.json `
  --rf2-decision data/laws/eval/rf3/freeze/rf2_decision_snapshot.json `
  --route-baseline data/laws/eval/rf3/freeze/route_baseline.json `
  --owner-approval data/laws/eval/rf3/owner_approval/framework_scenario_canary_owner_approval.json `
  --canary-config data/laws/eval/rf3/canary_capture/canary_config.json `
  --observation-log data/laws/eval/rf3/canary_capture/observation_log.jsonl `
  --router-access-log data/laws/eval/rf3/canary_capture/router_access_log.jsonl `
  --rollback-log data/laws/eval/rf3/canary_capture/rollback_log.json `
  --ci `
  --require-ready-for-controlled-canary
```

`--ci` should fail for `blocked`. `--require-ready-for-controlled-canary` should
fail unless the decision is `ready_for_controlled_canary`.

Acceptance:

```text
rf3_decision in ["ready_for_controlled_canary", "keep_prepare_canary_package", "blocked"]
ready_for_controlled_canary only when all required checks pass
blocked on safety-critical failures
```

## WP7 - Documentation And Run Report

Docs:

```text
docs/06-campaigns/traffic-rag-rf3-canary-package-campaign-plan.md
docs/06-campaigns/traffic-rag-rf3-implementation-run-2026-07-08.md
```

Run report must include:

- RF2 baseline summary;
- RF3 scope and non-goals;
- route state;
- owner approval result;
- feature flag/fail-closed result;
- routing policy result;
- observability/redaction result;
- kill switch/rollback rehearsal result;
- RF3 decision;
- explicit statement that no canary traffic started;
- explicit statement that production/default promotion did not happen.

Required final status wording:

```text
RF3 prepares the framework_scenario_candidate for a future controlled canary. It does not start canary traffic and does not change the production default router.
```

## Implementation Order

1. Add tests for config defaults, fail-closed cases, and kill switch.
2. Add `traffic_rag/runtime/framework_canary.py` or an RF3 eval helper with
   config, fingerprint, deterministic assignment, route policy, redacted row
   builders, and rollback rehearsal helpers.
3. Add minimal `ProductionConfig` fields only if needed, defaulting off and
   preserving the existing BM25 live-canary guard.
4. Add tests for exact/validity bypass, low-confidence fallback, ambiguous
   fallback, deterministic assignment, and hashed subject.
5. Add redaction/schema tests for observation, router access, and rollback logs.
6. Add `traffic_eval/gates/rf3_canary_package_gate.py`.
7. Generate RF3 local rehearsal artifacts.
8. Run targeted RF3 tests and regression subset.
9. Write `traffic-rag-rf3-implementation-run-2026-07-08.md`.

## Verification Commands

Targeted RF3 tests:

```powershell
py -3 -m pytest `
  tests/test_rf3_framework_canary_config.py `
  tests/test_rf3_framework_canary_routing_policy.py `
  tests/test_rf3_canary_observability_redaction.py `
  tests/test_rf3_kill_switch_rollback_rehearsal.py `
  tests/test_rf3_canary_package_gate.py `
  -q
```

RF3 gate:

```powershell
py -3 -m traffic_eval.gates.rf3_canary_package_gate `
  --out-dir data/laws/eval/rf3/decision `
  --rf2-freeze data/laws/eval/rf3/freeze/rf2_artifact_manifest.json `
  --rf2-decision data/laws/eval/rf3/freeze/rf2_decision_snapshot.json `
  --route-baseline data/laws/eval/rf3/freeze/route_baseline.json `
  --owner-approval data/laws/eval/rf3/owner_approval/framework_scenario_canary_owner_approval.json `
  --canary-config data/laws/eval/rf3/canary_capture/canary_config.json `
  --observation-log data/laws/eval/rf3/canary_capture/observation_log.jsonl `
  --router-access-log data/laws/eval/rf3/canary_capture/router_access_log.jsonl `
  --rollback-log data/laws/eval/rf3/canary_capture/rollback_log.json `
  --ci `
  --require-ready-for-controlled-canary
```

Regression subset:

```powershell
py -3 -m pytest `
  tests/test_rf2_decision_gate.py `
  tests/test_framework_scenario_candidate.py `
  tests/test_retriever_runtime.py `
  tests/test_phase8_router.py `
  tests/test_traffic_rag_config.py `
  -q
```

Full suite:

```powershell
py -3 -m pytest -q
```

Known unrelated failures may remain, but the RF3 run report must list them if
they still fail.

## Final RF3 Success Criteria

RF3 succeeds only if:

```text
rf3_decision = ready_for_controlled_canary
owner_approval_valid = true
feature_flag_default_off = true
config_fail_closed = true
exact_citation_bypass_pass = true
validity_route_preserved = true
redaction_scan_violation_count = 0
router_access_join_pass = true
kill_switch_test_pass = true
rollback_rehearsal_pass = true
no_default_route_change = true
live_canary_started = false
production_default_changed = false
```

RF3 must not claim:

```text
canary started
production enabled
default promoted
LangGraph enabled
Graphiti enabled
```

Final expected state if RF3 passes:

```text
framework_scenario_candidate: ready_for_controlled_canary
bm25_safe_router: production default + rollback
bm25_validity_location_locked_candidate: exact/validity route
live canary: not started
production promotion: not allowed
```

Final expected state if RF3 does not pass:

```text
framework_scenario_candidate: keep_prepare_canary_package
or
framework_scenario_candidate: blocked
```

## One-line Summary

RF3 packages `framework_scenario_candidate` for a future controlled canary by
validating owner approval, feature flags, fail-closed config, protected-route
bypass, observability, redaction, kill switch, rollback rehearsal, and readiness
gates, without starting canary traffic or changing production default.
