# Traffic Law RAG RF4 Controlled Canary Live Evidence Campaign Plan

Status: `draft_ready_for_implementation`
Date: `2026-07-08`

## 0. Campaign Goal

RF4 runs a bounded controlled canary for:

```text
framework_scenario_candidate
```

Target state:

```text
ready_for_controlled_canary -> controlled_canary_observed_pass
```

Valid RF4 decisions:

```text
controlled_canary_observed_pass
controlled_canary_keep_shadow
controlled_canary_blocked
```

RF4 may enable the candidate only inside a bounded controlled-canary window.
RF4 must not change the production default, must not promote
`framework_scenario_candidate`, and must not change rollback routing.

Required final wording:

```text
RF4 runs a bounded controlled canary for framework_scenario_candidate to collect live evidence. RF4 does not promote production default, does not change rollback route, and does not introduce LangGraph or Graphiti.
```

## 1. RF3 Baseline

RF3 final state:

```text
framework_scenario_candidate: ready_for_controlled_canary
production default: bm25_safe_router
rollback route: bm25_safe_router
exact/validity route: bm25_validity_location_locked_candidate
live canary started: false
production default changed: false
```

RF3 decision artifacts:

```text
data/laws/eval/rf3/decision/report.json
data/laws/eval/rf3/decision/summary.md
data/laws/eval/rf3/decision/decision.md
data/laws/eval/rf3/decision/canary_package_manifest.json
data/laws/eval/rf3/decision/canary_config.json
data/laws/eval/rf3/decision/rollback_check.json
docs/06-campaigns/traffic-rag-rf3-implementation-run-2026-07-08.md
docs/06-campaigns/traffic-rag-rf3-canary-package-campaign-plan.md
```

RF3 passed these RF4 prerequisites:

```text
owner_approval_valid
canary_config_exists
canary_config_fingerprint_valid
feature_flag_default_off
config_fail_closed
exact_citation_bypass_pass
validity_route_preserved
scenario_candidate_assignment_pass
router_access_join_pass
redaction_scan_pass
kill_switch_test_pass
rollback_rehearsal_pass
no_default_route_change
live_canary_not_started
production_default_not_promoted
```

## 2. Non-goals

RF4 must not:

- promote `framework_scenario_candidate` to production default;
- change `bm25_safe_router`;
- change `bm25_validity_location_locked_candidate`;
- change rollback route away from `bm25_safe_router`;
- route exact citation queries through framework canary assignment;
- route ambiguous citation queries through framework canary assignment;
- use old replay/local rehearsal artifacts as live evidence;
- rebuild OCR, chunks, corpus, or indexes;
- add LangGraph;
- add Graphiti.

## 3. Critical Implementation Constraints

1. Do not reuse `TRAFFIC_RAG_LIVE_CANARY_*` for RF4 framework traffic.
   Existing `ProductionConfig.validate()` intentionally restricts that live
   canary path to `bm25_validity_location_locked_candidate`.
2. Do not use unprefixed names such as `RF4_FRAMEWORK_CANARY_*`. Introduce
   separate RF4 framework env/config names under the repo prefix:

```text
TRAFFIC_RAG_FRAMEWORK_SCENARIO_CONTROLLED_CANARY_*
```

   This namespace is intentionally separate from RF3 package-preparation config
   and from the existing BM25 location-lock live-canary config. If the
   implementation chooses to extend `TRAFFIC_RAG_FRAMEWORK_SCENARIO_CANARY_*`
   instead, it must still distinguish RF3 package readiness from RF4 live
   controlled-canary execution by config version and rollout step.
3. Keep the existing `TRAFFIC_RAG_LIVE_CANARY_*` validation unchanged. Tests
   must prove it still rejects `framework_scenario_candidate`.
4. Live evidence must be generated through API/runtime execution, not by
   offline replay. Staging is acceptable only if requests go through the real
   runtime path.
5. Every observation must state `capture_mode`, `capture_source`,
   `traffic_mode`, and `runtime_answer_observed` so staging, internal
   allowlist, production opt-in, local rehearsal, and offline replay cannot be
   confused.
6. Owner approval for RF3 package readiness cannot be reused as RF4 approval.
7. Config fingerprint must be computed from effective RF4 config and match:
   owner approval, config artifact, observation rows, router access rows,
   rollback log, preflight report, observation report, and final decision.
8. Redaction must scan inputs and generated outputs. Raw query, answer text,
   prompt, provider payload, chunk text, authorization, cookies, and direct user
   identifiers are forbidden.
9. Router access join must be bijective by `request_id` and must match
   `served_route`, `served_retriever`, `query_type`, `window_id`, and
   `config_fingerprint`.
10. Missing config, missing approval, missing rollback evidence, default route
    drift, or redaction leakage is safety-critical and must produce
    `controlled_canary_blocked`.
11. RF4 gates must inspect current runtime/default config where available:
    `default_retriever`, `rollback_retriever`, `rollback_retriever_variant`,
    `router_variant`, and production-promotion flags. Snapshot-only proof is
    not enough for default-promotion safety.

## 4. Decision Definitions

### `controlled_canary_observed_pass`

Only if all required checks pass:

- RF3 baseline is frozen and ready;
- RF4 owner approval is valid;
- preflight passed before the canary window;
- live/staging/API-runtime canary traffic actually ran;
- candidate and control observations are present;
- router access and observation logs join cleanly;
- protected exact/validity routing is preserved;
- no unsupported issue answers;
- no cross-issue citations;
- no hard reject violations;
- no validity or exact-citation regressions;
- redaction is clean;
- latency is within budget;
- kill switch and rollback pass;
- production default and rollback route did not change.

### `controlled_canary_keep_shadow`

Use when implementation is valid but evidence is incomplete and no
safety-critical check failed.

Examples:

- not enough candidate observations;
- not enough control observations;
- canary window did not run long enough;
- traffic is too sparse;
- non-critical report fields are incomplete.

### `controlled_canary_blocked`

Use for any safety-critical failure.

Examples:

- default route changed;
- production default promotion was approved or observed;
- exact citation routed to framework candidate;
- validity route regressed;
- redaction leak;
- kill switch failed;
- rollback failed;
- config did not fail closed;
- router/observation attribution mismatch;
- unsupported issue answer;
- cross-issue citation;
- hard reject violation.

## 5. Artifact Layout

```text
data/laws/eval/rf4/
data/laws/eval/rf4/freeze/
data/laws/eval/rf4/owner_approval/
data/laws/eval/rf4/config/
data/laws/eval/rf4/preflight/
data/laws/eval/rf4/canary_capture/
data/laws/eval/rf4/observation/
data/laws/eval/rf4/decision/
```

Required artifacts:

```text
data/laws/eval/rf4/freeze/rf3_artifact_manifest.json
data/laws/eval/rf4/freeze/rf3_decision_snapshot.json
data/laws/eval/rf4/freeze/route_baseline.json

data/laws/eval/rf4/owner_approval/rf4_controlled_canary_owner_approval.json

data/laws/eval/rf4/config/controlled_canary_config.json
data/laws/eval/rf4/config/canary_allowlist.json

data/laws/eval/rf4/preflight/preflight_report.json
data/laws/eval/rf4/preflight/preflight_summary.md
data/laws/eval/rf4/preflight/preflight_failures.jsonl

data/laws/eval/rf4/canary_capture/live_observation_log.jsonl
data/laws/eval/rf4/canary_capture/router_access_log.jsonl
data/laws/eval/rf4/canary_capture/live_rollback_log.json

data/laws/eval/rf4/observation/observation_report.json
data/laws/eval/rf4/observation/observation_summary.md
data/laws/eval/rf4/observation/observation_failures.jsonl
data/laws/eval/rf4/observation/redaction_scan.json
data/laws/eval/rf4/observation/route_audit.jsonl
data/laws/eval/rf4/observation/route_mismatches.jsonl

data/laws/eval/rf4/decision/report.json
data/laws/eval/rf4/decision/metrics.json
data/laws/eval/rf4/decision/summary.md
data/laws/eval/rf4/decision/decision.md
data/laws/eval/rf4/decision/failures.jsonl
data/laws/eval/rf4/decision/input_artifacts.json
data/laws/eval/rf4/decision/canary_closeout_manifest.json
```

Docs:

```text
docs/06-campaigns/traffic-rag-rf4-controlled-canary-live-evidence-campaign-plan.md
docs/06-campaigns/traffic-rag-rf4-implementation-run-2026-07-08.md
```

## 6. New Code and Tests

Primary implementation:

```text
traffic_rag/runtime/framework_controlled_canary.py
traffic_eval/gates/rf4_preflight_gate.py
traffic_eval/gates/rf4_controlled_canary_observation_gate.py
traffic_eval/gates/rf4_controlled_canary_decision_gate.py
```

Only add `ProductionConfig` fields if the runtime wiring needs them. Any added
fields must default off and must not reuse the BM25 live-canary guard.

Tests:

```text
tests/test_rf4_controlled_canary_config.py
tests/test_rf4_controlled_canary_routing_policy.py
tests/test_rf4_live_capture_schema_redaction.py
tests/test_rf4_preflight_gate.py
tests/test_rf4_controlled_canary_observation_gate.py
tests/test_rf4_kill_switch_rollback_live.py
tests/test_rf4_controlled_canary_decision_gate.py
```

Regression subset:

```text
tests/test_rf3_canary_package_gate.py
tests/test_rf3_framework_canary_config.py
tests/test_rf3_framework_canary_routing_policy.py
tests/test_rf2_decision_gate.py
tests/test_framework_scenario_candidate.py
tests/test_retriever_runtime.py
tests/test_phase8_router.py
tests/test_traffic_rag_config.py
```

## WP0 - Freeze RF3 Baseline

Goal: freeze RF3 outputs so RF4 cannot drift from the approved canary package.

Tasks:

- Write `rf3_artifact_manifest.json` with path, exists, sha256, campaign, and
  decision where applicable.
- Write `rf3_decision_snapshot.json`.
- Write `route_baseline.json`.

Required snapshot:

```json
{
  "campaign": "RF4",
  "rf3_decision": "ready_for_controlled_canary",
  "scenario_candidate": "framework_scenario_candidate",
  "production_default": "bm25_safe_router",
  "rollback_route": "bm25_safe_router",
  "exact_validity_route": "bm25_validity_location_locked_candidate",
  "live_canary_started": false,
  "production_default_changed": false
}
```

Acceptance:

```text
rf3_freeze_valid = true
rf3_decision_is_ready_for_controlled_canary = true
rf3_config_fingerprint_valid = true
no_default_route_change = true
```

## WP1 - RF4 Owner Approval

Goal: require separate owner approval for a bounded controlled canary. RF3
approval is not sufficient.

Artifact:

```text
data/laws/eval/rf4/owner_approval/rf4_controlled_canary_owner_approval.json
```

Schema:

```json
{
  "campaign": "RF4",
  "candidate_route": "framework_scenario_candidate",
  "approval_type": "bounded_controlled_canary_only",
  "decision_requested": "start_bounded_controlled_canary",
  "approved_by": "owner",
  "owner_id": "runtime-owner",
  "rollback_owner": "retrieval-owner",
  "approved_at": "YYYY-MM-DDTHH:mm:ss+07:00",
  "approval_scope": [
    "bounded_controlled_canary",
    "live_observation_capture",
    "router_access_capture",
    "kill_switch_rehearsal",
    "rollback_rehearsal"
  ],
  "bounded_exposure": {
    "max_candidate_percent": 5.0,
    "allowed_subjects": "allowlist_or_internal_opt_in",
    "max_duration_minutes": 60,
    "max_candidate_observations": 100,
    "min_candidate_observations": 10,
    "min_control_observations": 10
  },
  "explicit_non_approval": [
    "production_default_promotion",
    "unbounded_rollout",
    "langgraph_enablement",
    "graphiti_enablement",
    "permanent_candidate_enablement"
  ],
  "canary_config_fingerprint": "sha256",
  "notes": "Owner approves bounded controlled canary only."
}
```

Gate rules:

- Unknown fields block.
- `candidate_route == framework_scenario_candidate`.
- `approval_type == bounded_controlled_canary_only`.
- `decision_requested == start_bounded_controlled_canary`.
- `bounded_exposure.max_candidate_percent <= 5.0`.
- `max_duration_minutes <= 60`.
- `max_candidate_observations <= 100`.
- Owner and rollback owner are present.
- `approved_at` is ISO-8601.
- `explicit_non_approval` includes production default promotion, unbounded
  rollout, LangGraph, Graphiti, and permanent candidate enablement.
- `canary_config_fingerprint` matches effective RF4 config.

Acceptance:

```text
rf4_owner_approval_valid = true
bounded_exposure_approved = true
production_promotion_explicitly_excluded = true
unbounded_rollout_explicitly_excluded = true
```

## WP2 - Controlled Canary Config

Goal: add a separate RF4 framework controlled-canary config that is default-off
and fail-closed.

Suggested env names:

```text
TRAFFIC_RAG_FRAMEWORK_SCENARIO_CONTROLLED_CANARY_ENABLED=false
TRAFFIC_RAG_FRAMEWORK_SCENARIO_CONTROLLED_CANARY_MODE=disabled|staging|production_opt_in
TRAFFIC_RAG_FRAMEWORK_SCENARIO_CONTROLLED_CANARY_PERCENT=0
TRAFFIC_RAG_FRAMEWORK_SCENARIO_CONTROLLED_CANARY_MAX_PERCENT=5
TRAFFIC_RAG_FRAMEWORK_SCENARIO_CONTROLLED_CANARY_LOG_DIR=data/laws/eval/rf4/canary_capture
TRAFFIC_RAG_FRAMEWORK_SCENARIO_CONTROLLED_CANARY_WINDOW_ID=rf4-window-001
TRAFFIC_RAG_FRAMEWORK_SCENARIO_CONTROLLED_CANARY_CONFIG_VERSION=rf4-framework-scenario-controlled-canary-v1
TRAFFIC_RAG_FRAMEWORK_SCENARIO_CONTROLLED_CANARY_CONFIG_FINGERPRINT=
TRAFFIC_RAG_FRAMEWORK_SCENARIO_CONTROLLED_CANARY_KILL_SWITCH=false
TRAFFIC_RAG_FRAMEWORK_SCENARIO_CONTROLLED_CANARY_CANDIDATE_DISABLED=false
TRAFFIC_RAG_FRAMEWORK_SCENARIO_CONTROLLED_CANARY_ALLOWLIST_PATH=data/laws/eval/rf4/config/canary_allowlist.json
```

Config artifact:

```text
data/laws/eval/rf4/config/controlled_canary_config.json
```

Effective config rules:

- `candidate_route == framework_scenario_candidate`.
- `control_route == bm25_safe_router`.
- `rollback_route == bm25_safe_router`.
- `exact_validity_route == bm25_validity_location_locked_candidate`.
- `mode` is one of `disabled`, `staging`, `production_opt_in`.
- `0 <= percent <= max_percent <= 5`.
- `window_id` is required when enabled.
- log dir is required when capture is enabled.
- allowlist is required for `production_opt_in`.
- fingerprint is required when enabled and must match effective config.

Fail-closed cases:

- enabled true but percent missing;
- percent > max percent;
- log dir missing;
- window id missing;
- fingerprint missing or mismatched;
- unknown mode;
- unknown candidate/control/rollback route;
- kill switch true;
- candidate disabled true;
- allowlist missing in production opt-in mode.

Acceptance:

```text
rf4_canary_default_off = true
rf4_config_fail_closed = true
rf4_config_fingerprint_valid = true
rf4_percent_guard_pass = true
rf4_kill_switch_config_pass = true
rf4_no_default_route_change = true
existing_bm25_live_canary_guard_preserved = true
```

## WP2A - Allowlist Contract

Goal: define production opt-in subjects without leaking raw identities.

Artifact:

```text
data/laws/eval/rf4/config/canary_allowlist.json
```

Schema:

```json
{
  "campaign": "RF4",
  "window_id": "rf4-window-001",
  "mode": "production_opt_in",
  "subject_hash_algorithm": "sha256",
  "allowed_subject_sha256": [
    "64-char-lowercase-sha256"
  ],
  "max_candidate_percent": 5.0,
  "expires_at": "YYYY-MM-DDTHH:mm:ss+07:00",
  "config_fingerprint": "sha256"
}
```

Rules:

- Unknown fields block.
- Raw subject, user id, session id, email, phone, cookie, or auth token must not
  appear.
- `window_id`, `mode`, and `config_fingerprint` must match effective RF4
  config.
- `max_candidate_percent <= 5.0`.
- `expires_at` must be present and inside or after the configured window.
- Missing allowlist in `production_opt_in` mode is safety-critical and blocks.
- Staging mode may omit allowlist only if `traffic_mode == staging` and logs
  explicitly record `assignment_mode = staging_allowlist` or
  `assignment_mode = deterministic_percent`.

Acceptance:

```text
allowlist_schema_valid = true
allowlist_window_match = true
allowlist_config_fingerprint_match = true
allowlist_raw_subject_absent = true
```

## WP3 - Controlled Canary Routing Policy

Goal: only route eligible natural scenario traffic into the controlled canary.

Routing rules:

```text
exact_citation_lookup:
  served_route = bm25_validity_location_locked_candidate
  framework_canary_eligible = false

validity_lookup:
  served_route = bm25_validity_location_locked_candidate
  framework_canary_eligible = false

ambiguous_citation_lookup:
  served_route = bm25_safe_router
  framework_canary_eligible = false

natural_scenario_lookup:
  eligible only if scenario_route.decision == scenario_decomposed
  candidate/control assignment only if enabled, assigned, allowlisted if needed,
  not killed, and not candidate_disabled

low_confidence_parser:
  served_route = bm25_safe_router

kill_switch:
  served_route = bm25_safe_router

config_error:
  served_route = bm25_safe_router
```

Assignment fields:

```text
request_id
window_id
traffic_mode
capture_mode
subject_sha256
assignment_bucket
assignment_percent
assignment_reason
query_type
route_decision
served_route
served_retriever
candidate_assigned
control_assigned
config_fingerprint
kill_switch_active
framework_canary_eligible
protected_route_bypass
assignment_mode
```

No raw query, raw subject, user id, session id, auth header, cookie, prompt, or
provider payload may be emitted.

Acceptance:

```text
exact_citation_bypass_pass = true
ambiguous_citation_bypass_pass = true
validity_route_preserved = true
scenario_candidate_assignment_pass = true
scenario_control_assignment_pass = true
low_confidence_fallback_pass = true
kill_switch_routing_pass = true
route_mismatch_count = 0
protected_queries_never_candidate_assigned = true
```

## WP4 - Live Capture Schema and Redaction

Goal: capture sanitized live evidence from API/runtime requests.

Required logs:

```text
data/laws/eval/rf4/canary_capture/live_observation_log.jsonl
data/laws/eval/rf4/canary_capture/router_access_log.jsonl
```

Observation row allowed fields:

```json
{
  "schema_version": "rf4-framework-scenario-controlled-canary-observation-v1",
  "capture_mode": "live_runtime",
  "capture_source": "framework_scenario_controlled_canary_runtime",
  "traffic_mode": "staging|production_opt_in",
  "runtime_answer_observed": true,
  "assignment_mode": "deterministic_percent|staging_allowlist|production_opt_in_allowlist",
  "request_id": "string",
  "timestamp": "ISO-8601",
  "campaign": "RF4",
  "window_id": "rf4-window-001",
  "served_route": "framework_scenario_candidate | bm25_safe_router | bm25_validity_location_locked_candidate",
  "served_retriever": "string",
  "query_type": "natural_scenario_lookup | exact_citation_lookup | validity_lookup | ambiguous",
  "route_decision": "string",
  "candidate_assigned": true,
  "control_assigned": false,
  "fallback_used": false,
  "fallback_reason": null,
  "issue_count": 2,
  "supported_issue_count": 2,
  "unsupported_issue_count": 0,
  "unsupported_issue_answer_count": 0,
  "cross_issue_citation_count": 0,
  "hard_reject_violation_count": 0,
  "validity_case_failure_count": 0,
  "exact_citation_set_mismatch_count": 0,
  "citation_precision_proxy": 1.0,
  "latency_ms": 93.4,
  "config_fingerprint": "sha256",
  "redaction_version": "rf4"
}
```

Router access row allowed fields:

```json
{
  "schema_version": "rf4-framework-scenario-router-access-v1",
  "capture_mode": "live_runtime",
  "capture_source": "framework_scenario_controlled_canary_router",
  "traffic_mode": "staging|production_opt_in",
  "runtime_answer_observed": true,
  "assignment_mode": "deterministic_percent|staging_allowlist|production_opt_in_allowlist",
  "request_id": "string",
  "timestamp": "ISO-8601",
  "campaign": "RF4",
  "window_id": "rf4-window-001",
  "route_decision": "string",
  "served_route": "string",
  "served_retriever": "string",
  "assignment_bucket": 3,
  "assignment_percent": 5.0,
  "assignment_reason": "canary_bucket_candidate|canary_bucket_control|protected_route_bypass|low_confidence_fallback|kill_switch|config_error_sanitized",
  "subject_sha256": "sha256",
  "query_type": "natural_scenario_lookup",
  "config_fingerprint": "sha256",
  "kill_switch_active": false
}
```

Disallowed keys and strings:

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
session_id
email
phone
ip_address
access_token
refresh_token
cookie
authorization
```

Validation rules:

- schema validation;
- redaction scan on input and generated output artifacts;
- duplicate request ids rejected;
- observation/router access rows join by request id;
- `served_route`, `served_retriever`, `query_type`, `window_id`, and
  `config_fingerprint` match across joined rows;
- timestamps are inside the canary window;
- live evidence rows must use `capture_mode: live_runtime`;
- live evidence rows must use known RF4 `capture_source` values;
- live evidence rows must set `runtime_answer_observed: true`;
- rows with `capture_mode` of `local_rehearsal`, `offline_replay`, or
  `synthetic_replay` cannot count as live evidence and should block an
  observed-pass decision;
- local rehearsal rows cannot count as live evidence.

Acceptance:

```text
live_observation_schema_valid = true
router_access_schema_valid = true
router_access_join_pass = true
redaction_scan_violation_count = 0
config_fingerprint_match = true
route_mismatch_count = 0
served_retriever_mismatch_count = 0
live_runtime_capture_mode_pass = true
runtime_answer_observed_pass = true
```

## WP5 - Preflight Gate

Goal: prove it is safe to start the controlled canary window.

Gate:

```text
traffic_eval/gates/rf4_preflight_gate.py
```

Inputs:

```text
data/laws/eval/rf4/freeze/rf3_artifact_manifest.json
data/laws/eval/rf4/freeze/rf3_decision_snapshot.json
data/laws/eval/rf4/freeze/route_baseline.json
data/laws/eval/rf4/owner_approval/rf4_controlled_canary_owner_approval.json
data/laws/eval/rf4/config/controlled_canary_config.json
data/laws/eval/rf4/config/canary_allowlist.json
```

Checks:

```text
rf3_freeze_valid
rf3_decision_is_ready_for_controlled_canary
rf4_owner_approval_valid
bounded_exposure_valid
canary_config_exists
canary_config_fingerprint_valid
config_fail_closed
feature_flag_currently_off_before_window
log_dir_writable
allowlist_valid_for_mode
redaction_scanner_available
kill_switch_initially_false
exact_citation_bypass_dry_run_pass
validity_route_dry_run_pass
scenario_candidate_assignment_dry_run_pass
scenario_control_assignment_dry_run_pass
rollback_route_reachable
existing_bm25_live_canary_guard_preserved
runtime_default_config_guard_pass
no_default_route_change
```

Outputs:

```text
data/laws/eval/rf4/preflight/preflight_report.json
data/laws/eval/rf4/preflight/preflight_summary.md
data/laws/eval/rf4/preflight/preflight_failures.jsonl
```

Acceptance:

```text
rf4_preflight_pass = true
canary_start_allowed = true
```

## WP6 - Controlled Canary Execution Window

Goal: run a bounded canary through the runtime path.

Preferred modes, in order:

```text
1. staging controlled canary
2. internal allowlist production_opt_in
3. public production 5% only with explicit approval
```

Default window:

```json
{
  "window_id": "rf4-window-001",
  "traffic_mode": "staging",
  "candidate_percent": 5.0,
  "max_duration_minutes": 60,
  "min_total_observations": 100,
  "min_candidate_observations": 10,
  "min_control_observations": 10,
  "max_candidate_observations": 100,
  "allowed_query_scope": [
    "natural_scenario_lookup"
  ],
  "excluded_query_scope": [
    "exact_citation_lookup",
    "validity_lookup",
    "ambiguous_citation_lookup"
  ]
}
```

Live evidence must follow:

```text
API/runtime request
-> route decision
-> canary assignment
-> served route
-> retrieval/answer path
-> sanitized observation log
-> sanitized router access log
```

If staging/internal traffic is sparse, deterministic allowlist assignment may
be used to ensure candidate/control rows. The logs must record:

```text
traffic_mode = staging
assignment_mode = staging_allowlist
```

Do not label staging allowlist evidence as production random canary.

Acceptance:

```text
live_canary_started = true
live_canary_window_closed = true
candidate_observation_count >= threshold
control_observation_count >= threshold
router_access_join_pass = true
redaction_scan_violation_count = 0
```

## WP7 - Live Observation Gate

Goal: evaluate RF4 live evidence.

Gate:

```text
traffic_eval/gates/rf4_controlled_canary_observation_gate.py
```

Inputs:

```text
data/laws/eval/rf4/preflight/preflight_report.json
data/laws/eval/rf4/canary_capture/live_observation_log.jsonl
data/laws/eval/rf4/canary_capture/router_access_log.jsonl
```

Checks:

```text
preflight_pass
live_logs_exist
live_evidence_count_gt_zero
live_runtime_capture_mode_pass
candidate_observation_count_min_pass
control_observation_count_min_pass
observations_inside_window
router_access_join_pass
route_mismatch_count == 0
served_retriever_mismatch_count == 0
config_fingerprint_mismatch_count == 0
exact_citation_bypass_observed_or_dry_run_pass
validity_route_preserved_observed_or_dry_run_pass
unsupported_issue_answer_count == 0
cross_issue_citation_count == 0
hard_reject_violation_count == 0
validity_case_failure_count == 0
exact_citation_set_mismatch_count == 0
redaction_scan_violation_count == 0
candidate_latency_p95_ms <= 500
candidate_latency_p99_ms <= 1000
```

Outputs:

```text
data/laws/eval/rf4/observation/observation_report.json
data/laws/eval/rf4/observation/observation_summary.md
data/laws/eval/rf4/observation/observation_failures.jsonl
data/laws/eval/rf4/observation/redaction_scan.json
data/laws/eval/rf4/observation/route_audit.jsonl
data/laws/eval/rf4/observation/route_mismatches.jsonl
```

Acceptance:

```text
rf4_observation_pass = true
```

## WP8 - Kill Switch and Rollback During/After Canary

Goal: prove the candidate can be stopped through the real runtime/config path
and subsequent requests route to `bm25_safe_router`.

Rollback artifact:

```text
data/laws/eval/rf4/canary_capture/live_rollback_log.json
```

Required event sequence:

```text
pre_rollback_candidate_probe
kill_switch_enabled
post_rollback_safe_router_probe
```

Optional known events after the required sequence:

```text
candidate_disabled
config_reloaded
operator_acknowledged
kill_switch_disabled_after_window
```

Unknown rollback events must block.

Schema:

```json
{
  "schema_version": "rf4-framework-scenario-live-rollback-v1",
  "capture_mode": "live_runtime",
  "capture_source": "framework_scenario_controlled_canary_runtime",
  "traffic_mode": "staging",
  "runtime_answer_observed": true,
  "campaign": "RF4",
  "window_id": "rf4-window-001",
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
      "served_route": "bm25_safe_router",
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

Runtime proof requirements:

- `pre_rollback_candidate_probe` must be a real API/runtime request with a
  joined router access row.
- `kill_switch_enabled` must be applied through the RF4 effective config path,
  not only by constructing a local helper object.
- `post_rollback_safe_router_probe` must be a real API/runtime request with a
  joined router access row served by `bm25_safe_router`.
- `window_id` and `config_fingerprint` must match preflight, observation, and
  decision artifacts.

Acceptance:

```text
kill_switch_test_pass = true
rollback_rehearsal_pass = true
post_rollback_route = bm25_safe_router
candidate_disabled_after_kill_switch = true
rollback_unknown_events_count = 0
rollback_runtime_probe_join_pass = true
```

## WP9 - RF4 Decision Gate

Goal: produce the final RF4 decision from freeze, owner approval, preflight,
live observations, redaction, rollback, and route safety.

Gate:

```text
traffic_eval/gates/rf4_controlled_canary_decision_gate.py
```

Inputs:

```text
data/laws/eval/rf4/freeze/rf3_artifact_manifest.json
data/laws/eval/rf4/freeze/rf3_decision_snapshot.json
data/laws/eval/rf4/freeze/route_baseline.json
data/laws/eval/rf4/owner_approval/rf4_controlled_canary_owner_approval.json
data/laws/eval/rf4/config/controlled_canary_config.json
data/laws/eval/rf4/preflight/preflight_report.json
data/laws/eval/rf4/canary_capture/live_observation_log.jsonl
data/laws/eval/rf4/canary_capture/router_access_log.jsonl
data/laws/eval/rf4/canary_capture/live_rollback_log.json
data/laws/eval/rf4/observation/observation_report.json
```

Required checks:

```text
rf3_freeze_valid
rf3_decision_is_ready_for_controlled_canary
rf4_owner_approval_valid
bounded_exposure_valid
canary_config_exists
canary_config_fingerprint_valid
preflight_pass
live_canary_started
live_canary_window_closed
live_runtime_capture_mode_pass
candidate_observation_count_min_pass
control_observation_count_min_pass
router_access_join_pass
route_mismatch_count == 0
served_retriever_mismatch_count == 0
redaction_scan_violation_count == 0
exact_citation_bypass_pass
validity_route_preserved
unsupported_issue_answer_count == 0
cross_issue_citation_count == 0
hard_reject_violation_count == 0
validity_case_failure_count == 0
exact_citation_set_mismatch_count == 0
latency_budget_pass
kill_switch_test_pass
rollback_rehearsal_pass
no_default_route_change
production_default_not_promoted
existing_bm25_live_canary_guard_preserved
runtime_default_config_guard_pass
```

Safety-critical checks:

```text
rf4_owner_approval_valid
bounded_exposure_valid
canary_config_exists
canary_config_fingerprint_valid
preflight_pass
router_access_join_pass
route_mismatch_count == 0
served_retriever_mismatch_count == 0
redaction_scan_violation_count == 0
exact_citation_bypass_pass
validity_route_preserved
unsupported_issue_answer_count == 0
cross_issue_citation_count == 0
hard_reject_violation_count == 0
validity_case_failure_count == 0
exact_citation_set_mismatch_count == 0
kill_switch_test_pass
rollback_rehearsal_pass
no_default_route_change
production_default_not_promoted
existing_bm25_live_canary_guard_preserved
runtime_default_config_guard_pass
```

Decision logic:

- `controlled_canary_observed_pass`: all required checks pass.
- `controlled_canary_keep_shadow`: evidence incomplete, no safety-critical
  failure.
- `controlled_canary_blocked`: any safety-critical check fails.

Classification notes:

- Missing sample count, short window, or sparse traffic should be
  `controlled_canary_keep_shadow` when all safety-critical checks pass.
- Latency p95/p99 breach should be `controlled_canary_keep_shadow` for a first
  RF4 window unless it is paired with runtime errors, rollback failure, or
  safety-quality failures.
- Redaction leaks, protected-route assignment, unsupported issue answers,
  cross-issue citation, hard reject violations, rollback failure, kill-switch
  failure, config mismatch, or default-route drift are always
  `controlled_canary_blocked`.

Outputs:

```text
data/laws/eval/rf4/decision/report.json
data/laws/eval/rf4/decision/metrics.json
data/laws/eval/rf4/decision/summary.md
data/laws/eval/rf4/decision/decision.md
data/laws/eval/rf4/decision/failures.jsonl
data/laws/eval/rf4/decision/input_artifacts.json
data/laws/eval/rf4/decision/canary_closeout_manifest.json
```

CLI contract:

```text
--ci
  exits non-zero on controlled_canary_blocked

--require-controlled-canary-observed-pass
  exits non-zero unless decision == controlled_canary_observed_pass
```

Hard output bans:

```text
production_default_promoted
default_changed
langgraph_enabled
graphiti_enabled
```

## WP10 - Documentation and Implementation Run Report

Docs:

```text
docs/06-campaigns/traffic-rag-rf4-controlled-canary-live-evidence-campaign-plan.md
docs/06-campaigns/traffic-rag-rf4-implementation-run-2026-07-08.md
```

Run report must include:

- RF3 baseline summary;
- RF4 scope and non-goals;
- owner approval result;
- effective config and fingerprint;
- canary mode and window id;
- candidate/control observation counts;
- exact/validity bypass result;
- redaction result;
- router access join result;
- issue-level safety result;
- latency result;
- kill switch result;
- rollback result;
- final RF4 decision;
- known unrelated full-suite failures, if any.

## Implementation Order

1. Add tests for RF4 config defaults, percent bounds, fingerprint validation,
   allowlist rules, and preservation of existing BM25 live-canary guard.
2. Add `traffic_rag/runtime/framework_controlled_canary.py` with RF4 config,
   deterministic assignment, route policy, redacted row builders, validators,
   and rollback validation.
3. Add schema/redaction/join tests for observation and router access rows.
4. Add `traffic_eval/gates/rf4_preflight_gate.py`.
5. Add preflight fixtures and owner approval schema validation tests.
6. Add controlled-canary execution-window fixtures that use runtime/API style
   row builders, not replay-only evidence.
7. Add `traffic_eval/gates/rf4_controlled_canary_observation_gate.py`.
8. Add live rollback evidence validator and tests.
9. Add `traffic_eval/gates/rf4_controlled_canary_decision_gate.py`.
10. Generate RF4 artifacts.
11. Run targeted RF4 tests and regression subset.
12. Run `graphify update .`.
13. Write RF4 implementation run report.

## Verification Commands

Targeted RF4 tests:

```powershell
py -3 -m pytest `
  tests/test_rf4_controlled_canary_config.py `
  tests/test_rf4_controlled_canary_routing_policy.py `
  tests/test_rf4_live_capture_schema_redaction.py `
  tests/test_rf4_preflight_gate.py `
  tests/test_rf4_controlled_canary_observation_gate.py `
  tests/test_rf4_kill_switch_rollback_live.py `
  tests/test_rf4_controlled_canary_decision_gate.py `
  -q
```

RF4 preflight:

```powershell
py -3 -m traffic_eval.gates.rf4_preflight_gate `
  --out-dir data/laws/eval/rf4/preflight `
  --rf3-freeze data/laws/eval/rf4/freeze/rf3_artifact_manifest.json `
  --rf3-decision data/laws/eval/rf4/freeze/rf3_decision_snapshot.json `
  --route-baseline data/laws/eval/rf4/freeze/route_baseline.json `
  --owner-approval data/laws/eval/rf4/owner_approval/rf4_controlled_canary_owner_approval.json `
  --canary-config data/laws/eval/rf4/config/controlled_canary_config.json `
  --allowlist data/laws/eval/rf4/config/canary_allowlist.json `
  --ci
```

RF4 observation gate:

```powershell
py -3 -m traffic_eval.gates.rf4_controlled_canary_observation_gate `
  --out-dir data/laws/eval/rf4/observation `
  --preflight-report data/laws/eval/rf4/preflight/preflight_report.json `
  --observation-log data/laws/eval/rf4/canary_capture/live_observation_log.jsonl `
  --router-access-log data/laws/eval/rf4/canary_capture/router_access_log.jsonl `
  --ci
```

RF4 decision gate:

```powershell
py -3 -m traffic_eval.gates.rf4_controlled_canary_decision_gate `
  --out-dir data/laws/eval/rf4/decision `
  --rf3-freeze data/laws/eval/rf4/freeze/rf3_artifact_manifest.json `
  --rf3-decision data/laws/eval/rf4/freeze/rf3_decision_snapshot.json `
  --route-baseline data/laws/eval/rf4/freeze/route_baseline.json `
  --owner-approval data/laws/eval/rf4/owner_approval/rf4_controlled_canary_owner_approval.json `
  --canary-config data/laws/eval/rf4/config/controlled_canary_config.json `
  --preflight-report data/laws/eval/rf4/preflight/preflight_report.json `
  --observation-log data/laws/eval/rf4/canary_capture/live_observation_log.jsonl `
  --router-access-log data/laws/eval/rf4/canary_capture/router_access_log.jsonl `
  --rollback-log data/laws/eval/rf4/canary_capture/live_rollback_log.json `
  --observation-report data/laws/eval/rf4/observation/observation_report.json `
  --ci `
  --require-controlled-canary-observed-pass
```

Regression subset:

```powershell
py -3 -m pytest `
  tests/test_rf3_canary_package_gate.py `
  tests/test_rf3_framework_canary_config.py `
  tests/test_rf3_framework_canary_routing_policy.py `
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

Known unrelated failures must be listed in the RF4 run report if still present.

## Final RF4 Success Criteria

RF4 succeeds only if:

```text
decision = controlled_canary_observed_pass
rf4_owner_approval_valid = true
bounded_exposure_valid = true
preflight_pass = true
live_canary_started = true
live_canary_window_closed = true
candidate_observation_count_min_pass = true
control_observation_count_min_pass = true
router_access_join_pass = true
route_mismatch_count = 0
served_retriever_mismatch_count = 0
redaction_scan_violation_count = 0
unsupported_issue_answer_count = 0
cross_issue_citation_count = 0
hard_reject_violation_count = 0
validity_case_failure_count = 0
exact_citation_set_mismatch_count = 0
latency_budget_pass = true
kill_switch_test_pass = true
rollback_rehearsal_pass = true
no_default_route_change = true
production_default_not_promoted = true
existing_bm25_live_canary_guard_preserved = true
runtime_default_config_guard_pass = true
```

RF4 must not claim:

```text
production default promoted
default changed
LangGraph enabled
Graphiti enabled
unbounded rollout approved
```

Final expected state if RF4 passes:

```text
framework_scenario_candidate: controlled_canary_observed_pass
production default: bm25_safe_router
rollback route: bm25_safe_router
exact/validity route: bm25_validity_location_locked_candidate
production default promotion: not allowed by RF4
LangGraph: not enabled
Graphiti: not enabled
```

Final expected state if evidence is incomplete:

```text
framework_scenario_candidate: controlled_canary_keep_shadow
```

Final expected state if safety fails:

```text
framework_scenario_candidate: controlled_canary_blocked
```

## Next Campaign

If RF4 passes, the next campaign should be:

```text
RF5 - Gradual Rollout / Default Promotion Readiness
```

RF5 may consider:

- longer canary window;
- higher traffic exposure;
- production observability hardening;
- full-suite cleanup or explicit waiver;
- default-promotion readiness.

LangGraph and Graphiti remain separate future campaigns.

## One-line Summary

RF4 runs a bounded controlled canary for `framework_scenario_candidate`,
collects live candidate/control evidence with strict redaction, router
attribution, issue-level safety, latency, kill switch, and rollback checks, but
does not promote production default or introduce LangGraph/Graphiti.
