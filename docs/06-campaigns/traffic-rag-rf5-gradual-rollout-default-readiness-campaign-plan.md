# Traffic Law RAG RF5 Gradual Rollout / Default Readiness Campaign Plan

Date: 2026-07-08

## 0. Campaign Goal

RF5 extends the RF4 controlled-canary evidence for:

```text
framework_scenario_candidate
```

RF4 finished with:

```text
decision: controlled_canary_observed_pass
observation_row_count: 26
router_access_row_count: 26
candidate_observation_count: 11
control_observation_count: 12
route_mismatch_count: 0
redaction_scan_violation_count: 0
safety_counter_total: 0
rollback_event_count: 3
```

RF5 evaluates whether the candidate is ready for a gradual rollout and whether
the evidence package is strong enough to declare default-promotion readiness.

Valid RF5 decisions:

```text
default_promotion_ready
gradual_rollout_observed_pass
keep_controlled_canary
blocked
```

Hard rule:

```text
RF5 must not change the production default.
RF5 may only declare default_promotion_ready.
Any actual default switch requires a separate explicit RF6 action/campaign.
```

Current protected routes:

```text
production default: bm25_safe_router
rollback route: bm25_safe_router
exact/validity route: bm25_validity_location_locked_candidate
scenario candidate: framework_scenario_candidate
```

## 1. Scope

RF5 is allowed to:

- freeze RF4 outputs;
- create RF5 owner approval artifacts;
- create rollout policy/config artifacts;
- add RF5 runtime/eval helpers if needed, default-off;
- add RF5 preflight, observation, regression, and decision gates;
- collect bounded staged rollout evidence;
- validate exact/validity protection, redaction, router join, rollback, and regressions;
- produce a default-readiness decision package.

RF5 is not allowed to:

- promote `framework_scenario_candidate` to production default;
- remove or weaken `bm25_safe_router`;
- change rollback route;
- route exact citation traffic through `framework_scenario_candidate`;
- route validity/effectivity traffic through `framework_scenario_candidate` unless a later strict campaign explicitly approves that route;
- reuse `TRAFFIC_RAG_LIVE_CANARY_*` for framework rollout;
- reuse RF3 or RF4 approval as RF5 approval;
- introduce LangGraph or Graphiti;
- redo OCR/corpus/chunk/index work;
- use offline/synthetic replay as rollout evidence.

## 2. Implementation Anchors

Existing RF4/RF route code to preserve:

```text
traffic_rag/runtime/framework_controlled_canary.py
traffic_eval/gates/rf4_preflight_gate.py
traffic_eval/gates/rf4_controlled_canary_observation_gate.py
traffic_eval/gates/rf4_controlled_canary_decision_gate.py
tests/test_rf4_controlled_canary.py
```

Existing production guard to preserve:

```text
traffic_rag/config.py::ProductionConfig.validate
```

The existing BM25 live-canary config still intentionally restricts
`live_canary_candidate_retriever` to:

```text
bm25_validity_location_locked_candidate
```

RF5 must not loosen this guard to accept `framework_scenario_candidate`.

## 3. Decision Definitions

### `default_promotion_ready`

Use only when all RF5 required checks pass:

- RF4 freeze is valid and RF4 decision is `controlled_canary_observed_pass`;
- RF5 owner approval is valid;
- staged rollout policy is valid;
- preflight passes;
- required staged observations pass;
- candidate/control observation thresholds pass;
- route mismatch count is zero;
- redaction violation count is zero;
- exact/validity protection passes;
- unsupported issue answer count is zero;
- cross-issue citation count is zero;
- hard reject violation count is zero;
- validity regression count is zero;
- exact citation mismatch count is zero;
- latency budgets pass;
- kill switch and rollback pass;
- RF5 regression gate passes;
- full suite is clean or officially waived;
- production default remains `bm25_safe_router`;
- rollback remains `bm25_safe_router`;
- no production default promotion occurred during RF5.

Meaning:

```text
The candidate is ready for a separate explicit default-promotion action/campaign.
```

It does not mean default has changed.

### `gradual_rollout_observed_pass`

Use when rollout evidence is clean, but default-readiness is incomplete.

Examples:

- Stage 1 passes but Stage 2 has not run;
- rollout evidence is clean but full-suite waiver is missing;
- counts are enough for rollout but not enough for default readiness;
- default readiness owner approval is incomplete but no safety issue exists.

### `keep_controlled_canary`

Use when there is no safety-critical failure, but evidence is incomplete:

- traffic sample too small;
- window too short;
- candidate/control imbalance;
- stage sequencing incomplete;
- latency budget breach without correctness/safety failure;
- more canary traffic is needed.

### `blocked`

Use for safety-critical failure:

- production default changed during RF5;
- rollback route changed;
- exact citation routed through framework;
- validity route regressed;
- redaction leak;
- unsupported issue answer;
- cross-issue citation;
- hard reject violation;
- router/observation attribution mismatch;
- config/fingerprint mismatch;
- kill switch failure;
- rollback failure;
- owner approval missing or invalid.

## 4. Artifact Layout

Create:

```text
data/laws/eval/rf5/
  freeze/
  owner_approval/
  rollout_config/
  preflight/
  live_capture/
  observation/
  regression/
  decision/
```

Expected artifacts:

```text
data/laws/eval/rf5/freeze/rf4_artifact_manifest.json
data/laws/eval/rf5/freeze/rf4_decision_snapshot.json

data/laws/eval/rf5/owner_approval/rf5_rollout_owner_approval.json

data/laws/eval/rf5/rollout_config/rollout_policy.json
data/laws/eval/rf5/rollout_config/effective_rollout_config.json
data/laws/eval/rf5/rollout_config/config_fingerprint.json
data/laws/eval/rf5/rollout_config/allowlist.json

data/laws/eval/rf5/preflight/preflight_report.json
data/laws/eval/rf5/preflight/preflight_summary.md
data/laws/eval/rf5/preflight/preflight_failures.jsonl

data/laws/eval/rf5/live_capture/live_observation_log.jsonl
data/laws/eval/rf5/live_capture/router_access_log.jsonl
data/laws/eval/rf5/live_capture/live_rollback_log.json

data/laws/eval/rf5/observation/observation_report.json
data/laws/eval/rf5/observation/observation_summary.md
data/laws/eval/rf5/observation/observation_failures.jsonl
data/laws/eval/rf5/observation/route_audit.jsonl
data/laws/eval/rf5/observation/route_mismatches.jsonl

data/laws/eval/rf5/regression/regression_report.json
data/laws/eval/rf5/regression/regression_summary.md
data/laws/eval/rf5/regression/regression_failures.jsonl
data/laws/eval/rf5/regression/full_suite_waiver.json

data/laws/eval/rf5/decision/report.json
data/laws/eval/rf5/decision/summary.md
data/laws/eval/rf5/decision/decision.md
data/laws/eval/rf5/decision/failures.jsonl
data/laws/eval/rf5/decision/default_readiness_manifest.json
```

Docs:

```text
docs/06-campaigns/traffic-rag-rf5-gradual-rollout-default-readiness-campaign-plan.md
docs/06-campaigns/traffic-rag-rf5-implementation-run-2026-07-08.md
```

## 5. Config Namespace

RF5 must use a dedicated namespace. Do not use:

```text
TRAFFIC_RAG_LIVE_CANARY_*
TRAFFIC_RAG_FRAMEWORK_SCENARIO_CANARY_*
TRAFFIC_RAG_FRAMEWORK_SCENARIO_CONTROLLED_CANARY_*
```

Use:

```text
TRAFFIC_RAG_FRAMEWORK_SCENARIO_ROLLOUT_ENABLED=false
TRAFFIC_RAG_FRAMEWORK_SCENARIO_ROLLOUT_STAGE=disabled|stage_1|stage_2
TRAFFIC_RAG_FRAMEWORK_SCENARIO_ROLLOUT_PERCENT=0
TRAFFIC_RAG_FRAMEWORK_SCENARIO_ROLLOUT_MAX_PERCENT=10
TRAFFIC_RAG_FRAMEWORK_SCENARIO_ROLLOUT_MODE=staging|production_opt_in
TRAFFIC_RAG_FRAMEWORK_SCENARIO_ROLLOUT_LOG_DIR=data/laws/eval/rf5/live_capture
TRAFFIC_RAG_FRAMEWORK_SCENARIO_ROLLOUT_WINDOW_ID=<window-id>
TRAFFIC_RAG_FRAMEWORK_SCENARIO_ROLLOUT_CONFIG_FINGERPRINT=<hash>
TRAFFIC_RAG_FRAMEWORK_SCENARIO_ROLLOUT_KILL_SWITCH=false
TRAFFIC_RAG_FRAMEWORK_SCENARIO_ROLLOUT_ALLOWLIST_PATH=data/laws/eval/rf5/rollout_config/allowlist.json
```

Default config must be:

```text
enabled=false
stage=disabled
percent=0
production default unchanged
rollback unchanged
```

Fail-closed cases:

- enabled but stage missing;
- unknown stage;
- percent does not match stage policy;
- percent exceeds max percent;
- max percent exceeds owner-approved max;
- log dir missing;
- window id missing;
- config fingerprint missing/mismatch;
- unknown mode;
- production opt-in without allowlist;
- invalid allowlist;
- kill switch active;
- candidate disabled;
- candidate route unknown;
- rollback route not `bm25_safe_router`;
- exact/validity route not `bm25_validity_location_locked_candidate`.

## 6. Rollout Policy

File:

```text
data/laws/eval/rf5/rollout_config/rollout_policy.json
```

Schema:

```json
{
  "campaign": "RF5",
  "policy_version": "rf5-framework-scenario-rollout-v1",
  "candidate_route": "framework_scenario_candidate",
  "control_route": "bm25_safe_router",
  "rollback_route": "bm25_safe_router",
  "exact_validity_route": "bm25_validity_location_locked_candidate",
  "default_route_must_remain": "bm25_safe_router",
  "mode": "staging",
  "max_candidate_percent": 10,
  "stages": [
    {
      "stage": "stage_1",
      "candidate_percent": 5,
      "min_candidate_observations": 25,
      "min_control_observations": 25,
      "max_duration_minutes": 120,
      "latency_p95_ms_limit": 500,
      "latency_p99_ms_limit": 1000
    },
    {
      "stage": "stage_2",
      "candidate_percent": 10,
      "min_candidate_observations": 50,
      "min_control_observations": 50,
      "max_duration_minutes": 120,
      "latency_p95_ms_limit": 500,
      "latency_p99_ms_limit": 1000,
      "requires_previous_stage": "stage_1"
    }
  ],
  "hard_stop_conditions": [
    "redaction_leak",
    "exact_citation_framework_route",
    "validity_regression",
    "cross_issue_citation",
    "unsupported_issue_answer",
    "hard_reject_violation",
    "router_join_failure",
    "rollback_failure",
    "kill_switch_failure",
    "default_route_changed"
  ],
  "forbidden_claims": [
    "production_default_changed",
    "candidate_is_default",
    "rollback_route_changed",
    "langgraph_enabled",
    "graphiti_enabled"
  ]
}
```

Stage 2 can run only after Stage 1 passes.

## 7. Work Packages

### WP0 - Freeze RF4 Baseline

Goal: freeze RF4 outputs so RF5 cannot drift from the approved controlled canary.

Inputs:

```text
data/laws/eval/rf4/decision/decision_report.json
data/laws/eval/rf4/decision/decision.md
data/laws/eval/rf4/decision/canary_closeout_manifest.json
data/laws/eval/rf4/preflight/preflight_report.json
data/laws/eval/rf4/observation/observation_report.json
docs/06-campaigns/traffic-rag-rf4-implementation-run-2026-07-08.md
```

Outputs:

```text
data/laws/eval/rf5/freeze/rf4_artifact_manifest.json
data/laws/eval/rf5/freeze/rf4_decision_snapshot.json
```

Snapshot must include:

```json
{
  "campaign": "RF5",
  "rf4_decision": "controlled_canary_observed_pass",
  "scenario_candidate": "framework_scenario_candidate",
  "production_default": "bm25_safe_router",
  "rollback_route": "bm25_safe_router",
  "exact_validity_route": "bm25_validity_location_locked_candidate",
  "route_mismatch_count": 0,
  "redaction_scan_violation_count": 0,
  "safety_counter_total": 0,
  "rollback_event_count": 3,
  "production_default_changed": false
}
```

Acceptance:

```text
rf4_freeze_valid = true
rf4_decision_is_controlled_canary_observed_pass = true
no_default_route_change = true
```

### WP1 - RF5 Owner Approval

Goal: RF5 must have separate approval for gradual rollout/default-readiness.

File:

```text
data/laws/eval/rf5/owner_approval/rf5_rollout_owner_approval.json
```

Schema:

```json
{
  "campaign": "RF5",
  "candidate_route": "framework_scenario_candidate",
  "approval_type": "gradual_rollout_default_readiness_only",
  "decision_requested": "gradual_rollout_default_readiness",
  "approved_by": "owner",
  "owner_id": "runtime-owner",
  "rollback_owner": "retrieval-owner",
  "approved_at": "2026-07-08T09:00:00Z",
  "approval_scope": [
    "extended_controlled_rollout",
    "live_observation_capture",
    "router_access_capture",
    "kill_switch_rehearsal",
    "rollback_rehearsal",
    "default_promotion_readiness_assessment"
  ],
  "bounded_exposure": {
    "allowed_subjects": "internal_allowlist_or_opt_in",
    "max_candidate_percent": 10,
    "max_total_duration_minutes": 240,
    "stages": [
      {
        "stage": "stage_1",
        "candidate_percent": 5,
        "max_duration_minutes": 120,
        "min_candidate_observations": 25,
        "min_control_observations": 25
      },
      {
        "stage": "stage_2",
        "candidate_percent": 10,
        "max_duration_minutes": 120,
        "min_candidate_observations": 50,
        "min_control_observations": 50
      }
    ]
  },
  "explicit_non_approval": [
    "automatic_default_promotion",
    "unbounded_rollout",
    "langgraph_enablement",
    "graphiti_enablement",
    "removing_bm25_safe_router",
    "changing_rollback_route"
  ],
  "rollout_policy_fingerprint": "<sha256>",
  "notes": "Owner approves gradual rollout/default-readiness assessment only; no automatic default promotion."
}
```

Unknown fields must block.

Acceptance:

```text
rf5_owner_approval_valid = true
bounded_rollout_approved = true
automatic_default_promotion_excluded = true
rollback_route_change_excluded = true
```

### WP2 - RF5 Rollout Config Helper

Add if needed:

```text
traffic_rag/runtime/framework_rollout.py
```

Responsibilities:

- default-off RF5 config dataclass;
- effective config fingerprint;
- fail-closed env parsing under RF5 namespace;
- rollout policy validation;
- allowlist validation;
- stage-aware deterministic assignment;
- protected exact/validity bypass;
- live observation/router row builders;
- redaction scanner;
- rollback validator;
- runtime default guard.

Do not wire into `ProductionConfig.default_retriever` in RF5.

Tests:

```text
tests/test_rf5_rollout_config.py
tests/test_rf5_rollout_routing_policy.py
```

Acceptance:

```text
rf5_rollout_default_off = true
rf5_config_fail_closed = true
rf5_stage_policy_valid = true
rf5_percent_guard_pass = true
rf5_no_default_route_change = true
```

### WP3 - Routing Policy Preservation

Routing rules:

```text
exact citation query -> bm25_validity_location_locked_candidate
partial/ambiguous citation query -> bm25_safe_router or protected route, never framework
validity/effectivity query -> bm25_validity_location_locked_candidate
natural scenario query -> eligible for framework_scenario_candidate only when assigned
low-confidence parser -> bm25_safe_router
kill switch active -> bm25_safe_router
config invalid -> bm25_safe_router
```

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
```

### WP4 - Full Suite Cleanup or Waiver Gate

Before declaring `default_promotion_ready`, RF5 must either have full-suite pass
or a formal waiver for known unrelated failures.

Waiver file:

```text
data/laws/eval/rf5/regression/full_suite_waiver.json
```

Schema:

```json
{
  "campaign": "RF5",
  "waiver_type": "known_unrelated_full_suite_failures",
  "approved_by": "owner",
  "approved_at": "2026-07-08T09:00:00Z",
  "failures": [
    {
      "test": "tests/production/test_be11_chat_history.py",
      "reason": "unrelated_to_framework_scenario_candidate",
      "risk": "low",
      "owner_accepts_risk": true
    }
  ],
  "explicit_scope_limit": [
    "does_not_approve_default_promotion_action",
    "only_allows_default_readiness_assessment"
  ]
}
```

Gate rule:

```text
full_suite_clean_or_waived = full_suite_pass OR full_suite_waiver_valid
```

Tests:

```text
tests/test_rf5_full_suite_waiver_gate.py
```

### WP5 - Preflight Gate

New gate:

```text
traffic_eval/gates/rf5_preflight_gate.py
```

Inputs:

```text
data/laws/eval/rf5/freeze/rf4_artifact_manifest.json
data/laws/eval/rf5/freeze/rf4_decision_snapshot.json
data/laws/eval/rf5/owner_approval/rf5_rollout_owner_approval.json
data/laws/eval/rf5/rollout_config/rollout_policy.json
data/laws/eval/rf5/rollout_config/effective_rollout_config.json
data/laws/eval/rf5/rollout_config/config_fingerprint.json
data/laws/eval/rf5/regression/full_suite_waiver.json
```

Checks:

```text
rf4_freeze_valid
rf4_decision_is_controlled_canary_observed_pass
rf5_owner_approval_valid
bounded_rollout_approved
rollout_policy_valid
config_fingerprint_valid
feature_flag_default_off
config_fail_closed
log_dir_writable
redaction_scanner_available
kill_switch_currently_false
exact_citation_bypass_dry_run_pass
validity_route_dry_run_pass
scenario_assignment_dry_run_pass
rollback_route_reachable
runtime_default_config_guard_pass
full_suite_clean_or_waived
no_default_route_change
```

Outputs:

```text
data/laws/eval/rf5/preflight/preflight_report.json
data/laws/eval/rf5/preflight/preflight_summary.md
data/laws/eval/rf5/preflight/preflight_failures.jsonl
```

Decision:

```text
rf5_preflight_pass
rf5_preflight_keep_controlled_canary
rf5_preflight_blocked
```

Tests:

```text
tests/test_rf5_preflight_gate.py
```

### WP6 - Extended Rollout Evidence

Evidence must represent live runtime/API path, not synthetic replay.

Required flow:

```text
API/runtime request
-> rollout router decision
-> served route
-> retrieval/answer path
-> live observation log
-> router access log
```

Required logs:

```text
data/laws/eval/rf5/live_capture/live_observation_log.jsonl
data/laws/eval/rf5/live_capture/router_access_log.jsonl
data/laws/eval/rf5/live_capture/live_rollback_log.json
```

Required fields for observation rows:

```text
schema_version
capture_mode
capture_source
traffic_mode
runtime_answer_observed
campaign
stage
window_id
request_id
timestamp
served_route
served_retriever
query_type
route_decision
candidate_assigned
control_assigned
fallback_used
fallback_reason
issue_count
supported_issue_count
unsupported_issue_count
unsupported_issue_answer_count
cross_issue_citation_count
hard_reject_violation_count
validity_case_failure_count
exact_citation_set_mismatch_count
citation_precision_proxy
latency_ms
config_fingerprint
redaction_version
```

Required fields for router access rows:

```text
schema_version
capture_mode
capture_source
traffic_mode
runtime_answer_observed
campaign
stage
window_id
request_id
timestamp
route_decision
served_route
served_retriever
assignment_bucket
assignment_percent
assignment_reason
subject_sha256
query_type
config_fingerprint
kill_switch_active
framework_rollout_eligible
protected_route_bypass
```

Disallowed fields:

```text
raw_query
retrieval_query
full_answer
answer_text
source_span
raw_chunk_text
provider_payload
providerPayload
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

Acceptance:

```text
stage_1_candidate_observation_count >= 25
stage_1_control_observation_count >= 25
stage_2_candidate_observation_count >= 50 if stage_2 runs
stage_2_control_observation_count >= 50 if stage_2 runs
router_access_join_pass = true
redaction_scan_violation_count = 0
route_mismatch_count = 0
```

### WP7 - Rollout Observation Gate

New gate:

```text
traffic_eval/gates/rf5_rollout_observation_gate.py
```

Inputs:

```text
data/laws/eval/rf5/preflight/preflight_report.json
data/laws/eval/rf5/live_capture/live_observation_log.jsonl
data/laws/eval/rf5/live_capture/router_access_log.jsonl
data/laws/eval/rf5/rollout_config/rollout_policy.json
```

Join must be bijective and must match:

```text
request_id
stage
window_id
served_route
served_retriever
query_type
config_fingerprint
runtime_answer_observed
```

Checks:

```text
preflight_pass
live_logs_exist
stage_window_valid
candidate_observation_count_min_pass
control_observation_count_min_pass
router_access_join_pass
route_mismatch_count == 0
served_retriever_mismatch_count == 0
config_fingerprint_match
redaction_scan_violation_count == 0
exact_citation_bypass_observed_or_dry_run_pass
validity_route_preserved_observed_or_dry_run_pass
unsupported_issue_answer_count == 0
cross_issue_citation_count == 0
hard_reject_violation_count == 0
validity_case_failure_count == 0
exact_citation_set_mismatch_count == 0
latency_p95_ms <= stage limit
latency_p99_ms <= stage limit
fallback_rate_reasonable
```

Decisions:

```text
rf5_rollout_observation_pass
rf5_rollout_observation_keep_controlled_canary
rf5_rollout_observation_blocked
```

Safety-critical failures must block, not keep.

Outputs:

```text
data/laws/eval/rf5/observation/observation_report.json
data/laws/eval/rf5/observation/observation_summary.md
data/laws/eval/rf5/observation/observation_failures.jsonl
data/laws/eval/rf5/observation/route_audit.jsonl
data/laws/eval/rf5/observation/route_mismatches.jsonl
```

Tests:

```text
tests/test_rf5_rollout_observation_gate.py
```

### WP8 - Kill Switch and Rollback

Required rollback events:

```text
pre_rollback_candidate_probe
kill_switch_enabled
post_rollback_safe_router_probe
candidate_disabled
```

Optional events:

```text
kill_switch_disabled_after_rehearsal
config_reloaded
operator_acknowledged
```

Rollback log must include:

```text
schema_version
capture_mode
capture_source
runtime_answer_observed
campaign
stage
window_id
candidate_route
rollback_route
config_fingerprint
events
```

Rules:

- unknown rollback events block;
- wrong event order blocks;
- boolean-only rollback evidence blocks;
- post rollback route must be `bm25_safe_router`;
- rollback probe request ids must join router access rows;
- config fingerprint must match effective RF5 config.

Tests:

```text
tests/test_rf5_kill_switch_rollback.py
```

Acceptance:

```text
kill_switch_test_pass = true
rollback_rehearsal_pass = true
post_rollback_route = bm25_safe_router
candidate_disabled_after_kill_switch = true
```

### WP9 - Default Readiness Regression Gate

New gate:

```text
traffic_eval/gates/rf5_default_readiness_regression_gate.py
```

Required regression scope:

```text
tests/test_rf4_controlled_canary.py
tests/test_rf3_canary_package_gate.py
tests/test_rf2_decision_gate.py
tests/test_framework_scenario_candidate.py
tests/test_retriever_runtime.py
tests/test_bm25_validity_answer_hygiene_gate.py
tests/test_bm25_location_locked_canary_observation_gate.py
```

Full suite:

```text
py -3 -m pytest -q
```

For `default_promotion_ready`, require:

```text
full_suite_pass = true OR full_suite_waiver_valid = true
```

Checks:

```text
rf2_regression_pass
rf3_regression_pass
rf4_regression_pass
framework_scenario_regression_pass
retriever_runtime_regression_pass
exact_citation_regression_count == 0
validity_regression_count == 0
answer_hygiene_leak_count == 0
redaction_regression_count == 0
fallback_regression_count == 0
full_suite_clean_or_waived = true
```

Outputs:

```text
data/laws/eval/rf5/regression/regression_report.json
data/laws/eval/rf5/regression/regression_summary.md
data/laws/eval/rf5/regression/regression_failures.jsonl
```

Tests:

```text
tests/test_rf5_default_readiness_regression_gate.py
```

### WP10 - RF5 Decision Gate

New gate:

```text
traffic_eval/gates/rf5_default_promotion_readiness_gate.py
```

Inputs:

```text
data/laws/eval/rf5/freeze/rf4_artifact_manifest.json
data/laws/eval/rf5/freeze/rf4_decision_snapshot.json
data/laws/eval/rf5/owner_approval/rf5_rollout_owner_approval.json
data/laws/eval/rf5/rollout_config/rollout_policy.json
data/laws/eval/rf5/preflight/preflight_report.json
data/laws/eval/rf5/observation/observation_report.json
data/laws/eval/rf5/regression/regression_report.json
data/laws/eval/rf5/live_capture/live_rollback_log.json
data/laws/eval/rf5/live_capture/router_access_log.jsonl
```

Required checks for `default_promotion_ready`:

```text
rf4_freeze_valid
rf4_decision_is_controlled_canary_observed_pass
rf5_owner_approval_valid
bounded_rollout_approved
rollout_policy_valid
preflight_pass
stage_1_observation_pass
stage_2_observation_pass_or_not_required
candidate_observation_count_min_pass
control_observation_count_min_pass
router_access_join_pass
route_mismatch_count == 0
served_retriever_mismatch_count == 0
redaction_scan_violation_count == 0
unsupported_issue_answer_count == 0
cross_issue_citation_count == 0
hard_reject_violation_count == 0
validity_case_failure_count == 0
exact_citation_set_mismatch_count == 0
latency_budget_pass
kill_switch_test_pass
rollback_rehearsal_pass
rollback_probe_router_join_pass
rf5_regression_pass
full_suite_clean_or_waived
runtime_default_config_guard_pass
no_default_route_change
production_default_not_promoted_during_rf5
```

Decision logic:

```text
if all required checks pass:
  decision = default_promotion_ready
elif rollout evidence passes but readiness checks are incomplete and no safety-critical failures:
  decision = gradual_rollout_observed_pass
elif evidence is incomplete and no safety-critical failures:
  decision = keep_controlled_canary
else:
  decision = blocked
```

Safety-critical block conditions:

```text
redaction leak
exact citation routed through framework
validity regression
cross-issue citation
unsupported issue answer
hard reject violation
router join failure
rollback failure
kill switch failure
default route changed
production default promoted during RF5
owner approval invalid
config fingerprint mismatch
```

Outputs:

```text
data/laws/eval/rf5/decision/report.json
data/laws/eval/rf5/decision/summary.md
data/laws/eval/rf5/decision/decision.md
data/laws/eval/rf5/decision/failures.jsonl
data/laws/eval/rf5/decision/default_readiness_manifest.json
data/laws/eval/rf5/decision/redaction_scan.json
```

CLI:

```text
--require-default-promotion-ready
```

`--ci` must return non-zero on `blocked`.

`--require-default-promotion-ready` must return non-zero unless decision is
`default_promotion_ready`.

Tests:

```text
tests/test_rf5_default_promotion_readiness_gate.py
```

### WP11 - Documentation and Run Report

Run report:

```text
docs/06-campaigns/traffic-rag-rf5-implementation-run-2026-07-08.md
```

Report must include:

- RF4 baseline summary;
- RF5 scope and non-goals;
- owner approval result;
- rollout policy fingerprint;
- stage 1 / stage 2 config;
- observation counts;
- candidate/control counts;
- exact/validity bypass result;
- redaction result;
- router join result;
- issue-level safety result;
- latency p95/p99;
- kill switch result;
- rollback result;
- regression result;
- full-suite result or waiver;
- final RF5 decision;
- explicit statement: production default not changed;
- explicit statement: rollback route not changed;
- explicit statement: LangGraph/Graphiti not enabled.

Required wording:

```text
RF5 evaluates gradual rollout and default-promotion readiness for framework_scenario_candidate. RF5 does not itself promote the production default router. Any default switch must require a separate explicit approval/action.
```

## 8. Test Matrix

Targeted RF5 tests:

```powershell
py -3 -m pytest `
  tests/test_rf5_rollout_config.py `
  tests/test_rf5_rollout_routing_policy.py `
  tests/test_rf5_full_suite_waiver_gate.py `
  tests/test_rf5_preflight_gate.py `
  tests/test_rf5_rollout_observation_gate.py `
  tests/test_rf5_kill_switch_rollback.py `
  tests/test_rf5_default_readiness_regression_gate.py `
  tests/test_rf5_default_promotion_readiness_gate.py `
  -q
```

Regression subset:

```powershell
py -3 -m pytest `
  tests/test_rf4_controlled_canary.py `
  tests/test_rf3_canary_package_gate.py `
  tests/test_rf2_decision_gate.py `
  tests/test_framework_scenario_candidate.py `
  tests/test_retriever_runtime.py `
  tests/test_bm25_validity_answer_hygiene_gate.py `
  tests/test_bm25_location_locked_canary_observation_gate.py `
  -q
```

Full suite:

```powershell
py -3 -m pytest -q
```

## 9. Gate Commands

RF5 preflight:

```powershell
py -3 -m traffic_eval.gates.rf5_preflight_gate `
  --out-dir data/laws/eval/rf5/preflight `
  --rf4-freeze data/laws/eval/rf5/freeze/rf4_artifact_manifest.json `
  --rf4-decision data/laws/eval/rf5/freeze/rf4_decision_snapshot.json `
  --owner-approval data/laws/eval/rf5/owner_approval/rf5_rollout_owner_approval.json `
  --rollout-policy data/laws/eval/rf5/rollout_config/rollout_policy.json `
  --effective-config data/laws/eval/rf5/rollout_config/effective_rollout_config.json `
  --config-fingerprint data/laws/eval/rf5/rollout_config/config_fingerprint.json `
  --ci
```

RF5 observation:

```powershell
py -3 -m traffic_eval.gates.rf5_rollout_observation_gate `
  --out-dir data/laws/eval/rf5/observation `
  --preflight-report data/laws/eval/rf5/preflight/preflight_report.json `
  --observation-log data/laws/eval/rf5/live_capture/live_observation_log.jsonl `
  --router-access-log data/laws/eval/rf5/live_capture/router_access_log.jsonl `
  --rollout-policy data/laws/eval/rf5/rollout_config/rollout_policy.json `
  --ci
```

RF5 regression:

```powershell
py -3 -m traffic_eval.gates.rf5_default_readiness_regression_gate `
  --out-dir data/laws/eval/rf5/regression `
  --ci
```

RF5 decision:

```powershell
py -3 -m traffic_eval.gates.rf5_default_promotion_readiness_gate `
  --out-dir data/laws/eval/rf5/decision `
  --rf4-freeze data/laws/eval/rf5/freeze/rf4_artifact_manifest.json `
  --rf4-decision data/laws/eval/rf5/freeze/rf4_decision_snapshot.json `
  --owner-approval data/laws/eval/rf5/owner_approval/rf5_rollout_owner_approval.json `
  --rollout-policy data/laws/eval/rf5/rollout_config/rollout_policy.json `
  --preflight-report data/laws/eval/rf5/preflight/preflight_report.json `
  --observation-report data/laws/eval/rf5/observation/observation_report.json `
  --regression-report data/laws/eval/rf5/regression/regression_report.json `
  --rollback-log data/laws/eval/rf5/live_capture/live_rollback_log.json `
  --router-access-log data/laws/eval/rf5/live_capture/router_access_log.jsonl `
  --ci
```

Strict readiness mode:

```powershell
py -3 -m traffic_eval.gates.rf5_default_promotion_readiness_gate `
  --require-default-promotion-ready `
  --ci
```

## 10. Success Criteria

For `default_promotion_ready`:

```text
decision = default_promotion_ready
rf5_owner_approval_valid = true
rf5_preflight_pass = true
rf5_rollout_observation_pass = true
rf5_regression_pass = true
full_suite_clean_or_waived = true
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
production_default_not_promoted_during_rf5 = true
```

RF5 must not claim:

```text
production default changed
candidate is already default
rollback route changed
LangGraph enabled
Graphiti enabled
```

Final expected state when `default_promotion_ready`:

```text
framework_scenario_candidate: default_promotion_ready
production default: bm25_safe_router
rollback route: bm25_safe_router
exact/validity route: bm25_validity_location_locked_candidate
actual default promotion: requires separate explicit RF6 action/campaign
```

## 11. Recommended Next Campaign

If RF5 reaches:

```text
default_promotion_ready
```

then open:

```text
RF6 - Explicit Default Promotion Action
```

RF6 is the first campaign allowed to change the default route, and only with
explicit owner approval.

If RF5 does not reach `default_promotion_ready`, do not open RF6.

LangGraph and Graphiti remain separate future experiments and must not be mixed
into RF5 default-readiness.

## 12. Implementation Order

1. Add RF5 runtime/config helper tests.
2. Add RF5 runtime/config helper or extend RF4 helper only if separation remains clear.
3. Add RF5 freeze and rollout config artifacts.
4. Add RF5 owner approval artifact.
5. Add RF5 preflight gate and tests.
6. Add RF5 observation gate and tests.
7. Add RF5 rollback tests.
8. Add RF5 regression/waiver gate and tests.
9. Add RF5 decision gate and tests.
10. Generate RF5 artifacts.
11. Run targeted RF5 tests.
12. Run RF2/RF3/RF4 regression subset.
13. Run full suite or produce approved waiver.
14. Run RF5 gates.
15. Write RF5 implementation run report.
16. Run `graphify update .`.

One-line summary:

```text
RF5 extends RF4 controlled-canary evidence into staged rollout/default-readiness assessment for framework_scenario_candidate, while preserving bm25_safe_router as production default and rollback, keeping exact/validity routing protected, and requiring separate RF6 approval before any actual default switch.
```
