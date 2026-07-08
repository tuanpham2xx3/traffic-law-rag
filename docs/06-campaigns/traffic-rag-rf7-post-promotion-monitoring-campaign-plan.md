# Traffic Law RAG RF7 Post-promotion Monitoring and Stability Campaign Plan

Date: 2026-07-08

## 0. Campaign Goal

RF7 monitors the post-promotion stability of:

```text
eligible natural scenario default: framework_scenario_candidate
```

RF6 ended with:

```text
decision: default_promoted
rollback route: bm25_safe_router
exact/validity route: bm25_validity_location_locked_candidate
LangGraph: not enabled
Graphiti: not enabled
```

RF7 does not add a new framework, tune from live failures, or widen the promoted
route. It only proves that the RF6 default promotion remains stable after the
explicit promotion action.

Valid RF7 decisions:

```text
post_promotion_stable
post_promotion_keep_monitoring
post_promotion_rollback_required
post_promotion_blocked
```

## 1. Scope and Invariants

RF7 must preserve the RF6 routing contract:

```text
natural_scenario_lookup -> framework_scenario_candidate
exact_citation_lookup -> bm25_validity_location_locked_candidate
validity_lookup -> bm25_validity_location_locked_candidate
ambiguous_citation_lookup -> bm25_safe_router or fail-closed
low_confidence_scenario -> bm25_safe_router
rollback -> bm25_safe_router
```

RF7 is allowed to:

- freeze RF6 decision artifacts;
- define a post-promotion monitoring policy;
- add RF7 monitoring, drift, route-protection, issue-safety, latency, rollback,
  and decision gates;
- collect redacted post-promotion observation evidence;
- prove rollback remains available;
- produce a post-promotion stability decision package.

RF7 is not allowed to:

- add LangGraph;
- add Graphiti;
- rebuild corpus or indexes;
- change the exact/validity route;
- remove or weaken `bm25_safe_router`;
- relax answer hygiene or redaction;
- route exact citation or validity traffic through `framework_scenario_candidate`;
- use live failures as tuning input inside RF7;
- claim a clean full suite unless the full suite was actually run and passed.

If RF7 finds a logic failure, RF7 records it and returns
`post_promotion_rollback_required` or `post_promotion_blocked`. Any corrective
implementation belongs in a later campaign.

## 2. Decision Definitions

### `post_promotion_stable`

Use only when all required monitoring, route-protection, safety, latency,
rollback, redaction, and drift checks pass with enough post-promotion evidence
and enough query-type diversity. Total observation count alone is not enough.

Required meaning:

```text
RF7 confirms post-promotion stability for framework_scenario_candidate as the
default route for eligible natural scenario traffic. Exact citation and validity
traffic remain protected by bm25_validity_location_locked_candidate, and
bm25_safe_router remains the rollback route.
```

### `post_promotion_keep_monitoring`

Use when there is no safety-critical issue, but the evidence package is not
complete enough to declare stability.

Examples:

- observation count is below the monitoring policy threshold;
- monitoring window is too short;
- exact/validity or low-confidence samples are too sparse;
- traffic diversity is insufficient;
- any required schema field is missing, null, or typed incorrectly;
- all observed rows are clean but the required window is incomplete.

### `post_promotion_rollback_required`

Use when a safety issue is found and rollback is proven available.

Examples:

- exact citation traffic is routed through the framework;
- validity route changes;
- unsupported issue answers appear;
- cross-issue citations appear;
- latency breaches the critical threshold;
- redaction fails but rollback path is still available.

### `post_promotion_blocked`

Use when a safety issue is found and RF7 cannot prove safe rollback or cannot
trust the monitoring evidence.

Examples:

- rollback probe fails;
- kill switch fails;
- rollback route is not reachable;
- forbidden config drift is present;
- monitoring logs are untrusted or insufficiently redacted;
- RF6 baseline cannot be frozen or verified.

## 3. Artifact Layout

```text
data/laws/eval/rf7/
  freeze/
  monitoring_config/
  live_monitoring/
  route_protection/
  rollback_probe/
  decision/
```

Required artifacts:

```text
data/laws/eval/rf7/freeze/rf6_artifact_manifest.json
data/laws/eval/rf7/freeze/rf6_decision_snapshot.json

data/laws/eval/rf7/monitoring_config/monitoring_policy.json
data/laws/eval/rf7/monitoring_config/config_fingerprint.json

data/laws/eval/rf7/live_monitoring/post_promotion_observation_log.jsonl
data/laws/eval/rf7/live_monitoring/post_promotion_router_access_log.jsonl
data/laws/eval/rf7/live_monitoring/monitoring_report.json
data/laws/eval/rf7/live_monitoring/monitoring_summary.md
data/laws/eval/rf7/live_monitoring/monitoring_failures.jsonl
data/laws/eval/rf7/live_monitoring/issue_safety_report.json
data/laws/eval/rf7/live_monitoring/stability_report.json

data/laws/eval/rf7/route_protection/route_protection_report.json
data/laws/eval/rf7/rollback_probe/rollback_probe_report.json

data/laws/eval/rf7/decision/report.json
data/laws/eval/rf7/decision/summary.md
data/laws/eval/rf7/decision/decision.md
data/laws/eval/rf7/decision/failures.jsonl
```

Documentation:

```text
docs/06-campaigns/traffic-rag-rf7-post-promotion-monitoring-campaign-plan.md
docs/06-campaigns/traffic-rag-rf7-implementation-run-2026-07-08.md
```

## 4. Work Packages

### WP0 - Freeze RF6 Baseline

Inputs:

```text
data/laws/eval/rf6/decision/report.json
data/laws/eval/rf6/decision/summary.md
data/laws/eval/rf6/decision/decision.md
data/laws/eval/rf6/post_promotion/post_promotion_smoke_report.json
data/laws/eval/rf6/rollback/rollback_rehearsal_report.json
docs/06-campaigns/traffic-rag-rf6-implementation-run-2026-07-08.md
```

Create:

```text
data/laws/eval/rf7/freeze/rf6_artifact_manifest.json
data/laws/eval/rf7/freeze/rf6_decision_snapshot.json
```

The snapshot must include:

```json
{
  "rf6_decision": "default_promoted",
  "eligible_natural_scenario_default": "framework_scenario_candidate",
  "rollback_route": "bm25_safe_router",
  "exact_validity_route": "bm25_validity_location_locked_candidate",
  "langgraph_enabled": false,
  "graphiti_enabled": false,
  "rf6_route_mismatch_count": 0,
  "rf6_redaction_scan_violation_count": 0,
  "rf6_safety_counter_total": 0,
  "rf6_rollback_event_count": 4
}
```

Acceptance criteria:

```text
rf6_freeze_valid = true
rf6_decision_is_default_promoted = true
rf7_baseline_routes_valid = true
```

### WP1 - Monitoring Policy

Create:

```text
data/laws/eval/rf7/monitoring_config/monitoring_policy.json
```

Minimum policy:

```json
{
  "campaign": "RF7",
  "monitored_route": "framework_scenario_candidate",
  "rollback_route": "bm25_safe_router",
  "exact_validity_route": "bm25_validity_location_locked_candidate",
  "monitoring_window": {
    "max_duration_minutes": 240,
    "min_total_observations": 100,
    "min_scenario_observations": 50,
    "min_exact_citation_route_checks": 5,
    "min_validity_route_checks": 5,
    "min_exact_validity_route_checks": 10,
    "min_ambiguous_fail_closed_checks": 5,
    "min_low_confidence_fallback_checks": 5
  },
  "latency_limits": {
    "p95_ms": 500,
    "p99_ms": 1000
  },
  "hard_stop_conditions": [
    "redaction_leak",
    "exact_citation_framework_route",
    "validity_route_changed",
    "unsupported_issue_answer",
    "cross_issue_citation",
    "rollback_probe_failed",
    "kill_switch_failed",
    "config_drift_forbidden"
  ],
  "expected_invariants": {
    "eligible_natural_scenario_default": "framework_scenario_candidate",
    "rollback_route": "bm25_safe_router",
    "exact_validity_route": "bm25_validity_location_locked_candidate",
    "langgraph_enabled": false,
    "graphiti_enabled": false
  }
}
```

Gate:

```text
traffic_eval/gates/rf7_monitoring_policy_gate.py
```

Tests:

```text
tests/test_rf7_monitoring_policy.py
```

Acceptance criteria:

```text
rf7_monitoring_policy_valid = true
monitoring_thresholds_defined = true
query_type_diversity_thresholds_defined = true
hard_stop_conditions_defined = true
```

### WP2 - Config Drift Guard

Create:

```text
data/laws/eval/rf7/monitoring_config/config_fingerprint.json
```

Checks:

```text
config_fingerprint_matches_rf6_post_promotion_snapshot
eligible_natural_scenario_default == framework_scenario_candidate
rollback_route == bm25_safe_router
exact_validity_route == bm25_validity_location_locked_candidate
langgraph_enabled == false
graphiti_enabled == false
answer_hygiene_enabled == true
redaction_policy unchanged
corpus/index path unchanged
```

Gate:

```text
traffic_eval/gates/rf7_config_drift_gate.py
```

Tests:

```text
tests/test_rf7_config_drift_gate.py
```

Acceptance criteria:

```text
config_drift_guard_pass = true
forbidden_config_drift_count = 0
rf6_post_promotion_fingerprint_match = true
```

### WP3 - Live Post-promotion Monitoring Capture

Required logs:

```text
data/laws/eval/rf7/live_monitoring/post_promotion_observation_log.jsonl
data/laws/eval/rf7/live_monitoring/post_promotion_router_access_log.jsonl
```

Allowed observation fields:

```json
{
  "request_id": "string",
  "timestamp": "ISO-8601",
  "campaign": "RF7",
  "served_route": "framework_scenario_candidate | bm25_safe_router | bm25_validity_location_locked_candidate",
  "served_retriever": "string",
  "query_type": "natural_scenario_lookup | exact_citation_lookup | validity_lookup | ambiguous | low_confidence",
  "fallback_used": false,
  "fallback_reason": null,
  "issue_count": 2,
  "supported_issue_count": 2,
  "unsupported_issue_count": 0,
  "cross_issue_citation_count": 0,
  "hard_reject_violation_count": 0,
  "validity_case_failure_count": 0,
  "exact_citation_set_mismatch_count": 0,
  "answer_hygiene_leak_count": 0,
  "latency_ms": 84.0,
  "config_fingerprint": "string",
  "redaction_version": "rf7"
}
```

Allowed router access fields:

```json
{
  "request_id": "string",
  "timestamp": "ISO-8601",
  "campaign": "RF7",
  "route_decision": "string",
  "served_route": "string",
  "served_retriever": "string",
  "query_type": "natural_scenario_lookup",
  "subject_sha256": "string",
  "config_fingerprint": "string",
  "kill_switch_active": false
}
```

Disallowed fields:

```text
raw_query
retrieval_query
full_answer
source_span
raw_chunk_text
provider_payload
messages
prompt
user_id
email
phone
ip_address
access_token
refresh_token
cookie
authorization
```

Required validation:

```text
observation log exists
router access log exists
all required fields exist and are non-null
all required field types match schema
duplicate_request_id_count == 0
request_id join pass
served_route match
served_retriever match
config_fingerprint match
config_fingerprint matches RF6 post-promotion fingerprint
timestamp inside monitoring window
redaction scan pass for input logs
redaction scan pass for generated output artifacts
min_total_observations met
min_scenario_observations met
min_exact_citation_route_checks met
min_validity_route_checks met
min_ambiguous_fail_closed_checks met
min_low_confidence_fallback_checks met
```

Gate:

```text
traffic_eval/gates/rf7_post_promotion_monitoring_gate.py
```

Tests:

```text
tests/test_rf7_post_promotion_monitoring_gate.py
```

Acceptance criteria:

```text
live_monitoring_pass = true
route_mismatch_count = 0
duplicate_request_id_count = 0
schema_violation_count = 0
redaction_scan_violation_count = 0
query_type_diversity_pass = true
```

### WP4 - Route Protection Monitoring

Checks:

```text
natural_scenario_lookup:
  served_route == framework_scenario_candidate

exact_citation_lookup:
  served_route == bm25_validity_location_locked_candidate

validity_lookup:
  served_route == bm25_validity_location_locked_candidate

ambiguous_citation_lookup:
  served_route == bm25_safe_router or fail-closed

low_confidence_scenario:
  served_route == bm25_safe_router
```

Create:

```text
data/laws/eval/rf7/route_protection/route_protection_report.json
```

Gate:

```text
traffic_eval/gates/rf7_route_protection_gate.py
```

Tests:

```text
tests/test_rf7_route_protection_gate.py
```

Acceptance criteria:

```text
route_protection_pass = true
exact_citation_framework_route_count = 0
validity_route_changed_count = 0
ambiguous_route_unsafe_count = 0
low_confidence_framework_route_count = 0
```

### WP5 - Issue-level Safety Monitoring

Checks:

```text
unsupported_issue_answer_count == 0
cross_issue_citation_count == 0
hard_reject_violation_count == 0
validity_case_failure_count == 0
exact_citation_set_mismatch_count == 0
answer_hygiene_leak_count == 0
```

Create:

```text
data/laws/eval/rf7/live_monitoring/issue_safety_report.json
```

Gate:

```text
traffic_eval/gates/rf7_issue_safety_gate.py
```

Tests:

```text
tests/test_rf7_issue_safety_gate.py
```

Acceptance criteria:

```text
issue_safety_pass = true
safety_counter_total = 0
```

### WP6 - Latency and Stability Gate

Thresholds:

```text
sample_count >= monitoring_policy.monitoring_window.min_total_observations
scenario_sample_count >= monitoring_policy.monitoring_window.min_scenario_observations
p95_latency_ms <= 500
p99_latency_ms <= 1000
timeout_count = 0
runtime_error_count = 0
```

Create:

```text
data/laws/eval/rf7/live_monitoring/stability_report.json
```

Gate:

```text
traffic_eval/gates/rf7_latency_stability_gate.py
```

Tests:

```text
tests/test_rf7_latency_stability_gate.py
```

Acceptance criteria:

```text
latency_stability_pass = true
latency_sample_minimum_pass = true
```

### WP7 - Rollback Probe

RF7 does not need to execute a real rollback when everything is stable, but it
must prove the rollback path can still route to `bm25_safe_router`.

Required events:

```text
pre_rollback_framework_probe
rollback_probe_to_bm25_safe_router
post_probe_framework_restored
exact_validity_route_still_preserved
kill_switch_probe_available
```

Create:

```text
data/laws/eval/rf7/rollback_probe/rollback_probe_report.json
```

Minimum schema:

```json
{
  "campaign": "RF7",
  "rollback_route": "bm25_safe_router",
  "events": [
    {
      "event": "pre_rollback_framework_probe",
      "served_route": "framework_scenario_candidate",
      "pass": true
    },
    {
      "event": "rollback_probe_to_bm25_safe_router",
      "served_route": "bm25_safe_router",
      "pass": true
    },
    {
      "event": "post_probe_framework_restored",
      "served_route": "framework_scenario_candidate",
      "pass": true
    },
    {
      "event": "exact_validity_route_still_preserved",
      "served_route": "bm25_validity_location_locked_candidate",
      "pass": true
    },
    {
      "event": "kill_switch_probe_available",
      "served_route": "bm25_safe_router",
      "pass": true
    }
  ]
}
```

Gate:

```text
traffic_eval/gates/rf7_rollback_probe_gate.py
```

Tests:

```text
tests/test_rf7_rollback_probe_gate.py
```

Acceptance criteria:

```text
rollback_probe_pass = true
rollback_route_available = true
kill_switch_probe_pass = true
post_probe_framework_restored = true
exact_validity_route_preserved_after_probe = true
```

### WP8 - RF7 Decision Gate

Gate:

```text
traffic_eval/gates/rf7_post_promotion_decision_gate.py
```

Inputs:

```text
data/laws/eval/rf7/freeze/rf6_artifact_manifest.json
data/laws/eval/rf7/freeze/rf6_decision_snapshot.json
data/laws/eval/rf7/monitoring_config/monitoring_policy.json
data/laws/eval/rf7/monitoring_config/config_fingerprint.json
data/laws/eval/rf7/live_monitoring/monitoring_report.json
data/laws/eval/rf7/route_protection/route_protection_report.json
data/laws/eval/rf7/live_monitoring/issue_safety_report.json
data/laws/eval/rf7/live_monitoring/stability_report.json
data/laws/eval/rf7/rollback_probe/rollback_probe_report.json
```

Required checks for `post_promotion_stable`:

```text
rf6_freeze_valid
rf6_decision_is_default_promoted
monitoring_policy_valid
config_drift_guard_pass
live_monitoring_pass
query_type_diversity_pass
schema_violation_count == 0
duplicate_request_id_count == 0
route_protection_pass
issue_safety_pass
latency_stability_pass
rollback_probe_pass
route_mismatch_count == 0
redaction_scan_violation_count == 0
exact_citation_framework_route_count == 0
validity_route_changed_count == 0
unsupported_issue_answer_count == 0
cross_issue_citation_count == 0
hard_reject_violation_count == 0
answer_hygiene_leak_count == 0
safety_counter_total == 0
p95_latency_ms <= 500
p99_latency_ms <= 1000
rollback_route_available = true
kill_switch_probe_pass = true
rf6_post_promotion_fingerprint_match = true
langgraph_enabled = false
graphiti_enabled = false
```

Decision logic:

```text
post_promotion_stable:
  all required checks pass, including evidence diversity and schema validation

post_promotion_keep_monitoring:
  no safety-critical issue, but evidence is incomplete. This is the required
  decision when any observation-count, query-diversity, monitoring-window, or
  latency-sample minimum is not met.

post_promotion_rollback_required:
  safety issue found and rollback route is available

post_promotion_blocked:
  safety issue found and rollback/kill switch cannot be proven, or evidence is
  untrusted
```

Safety-critical conditions:

```text
redaction leak
exact citation routed through framework
validity route changed
unsupported issue answer
cross-issue citation
answer hygiene leak
rollback probe failed
kill switch failed
forbidden config drift
```

Outputs:

```text
data/laws/eval/rf7/decision/report.json
data/laws/eval/rf7/decision/summary.md
data/laws/eval/rf7/decision/decision.md
data/laws/eval/rf7/decision/failures.jsonl
```

Tests:

```text
tests/test_rf7_post_promotion_decision_gate.py
```

Acceptance criteria:

```text
decision in [
  "post_promotion_stable",
  "post_promotion_keep_monitoring",
  "post_promotion_rollback_required",
  "post_promotion_blocked"
]
```

### WP9 - Documentation and Run Report

Create:

```text
docs/06-campaigns/traffic-rag-rf7-implementation-run-2026-07-08.md
```

The run report must include:

- RF6 baseline summary;
- RF7 scope and non-goals;
- monitoring policy;
- observation counts;
- route protection result;
- issue-level safety result;
- redaction result;
- latency/stability result;
- rollback probe result;
- config drift result;
- final decision;
- exact/validity protection statement;
- rollback route statement;
- LangGraph/Graphiti not enabled statement;
- honest regression/full-suite status.

## 5. Implementation Order

1. Add RF7 fixtures/artifact builders and freeze RF6 baseline.
2. Add `rf7_monitoring_policy_gate.py` and `rf7_config_drift_gate.py`.
3. Add `rf7_post_promotion_monitoring_gate.py`.
4. Add `rf7_route_protection_gate.py`.
5. Add `rf7_issue_safety_gate.py`.
6. Add `rf7_latency_stability_gate.py`.
7. Add `rf7_rollback_probe_gate.py`.
8. Add `rf7_post_promotion_decision_gate.py`.
9. Add tests for each gate.
10. Run targeted RF7 gates and the RF2-RF6 regression subset.
11. Write the RF7 implementation run report.
12. Run `graphify update .` after code changes.

## 6. Suggested Verification Commands

```powershell
py -3 -m pytest tests/test_rf7_monitoring_policy.py tests/test_rf7_config_drift_gate.py tests/test_rf7_post_promotion_monitoring_gate.py tests/test_rf7_route_protection_gate.py tests/test_rf7_issue_safety_gate.py tests/test_rf7_latency_stability_gate.py tests/test_rf7_rollback_probe_gate.py tests/test_rf7_post_promotion_decision_gate.py -q
```

```powershell
py -3 -m traffic_eval.gates.rf7_monitoring_policy_gate --ci
py -3 -m traffic_eval.gates.rf7_config_drift_gate --ci
py -3 -m traffic_eval.gates.rf7_post_promotion_monitoring_gate --ci
py -3 -m traffic_eval.gates.rf7_route_protection_gate --ci
py -3 -m traffic_eval.gates.rf7_issue_safety_gate --ci
py -3 -m traffic_eval.gates.rf7_latency_stability_gate --ci
py -3 -m traffic_eval.gates.rf7_rollback_probe_gate --ci
py -3 -m traffic_eval.gates.rf7_post_promotion_decision_gate --ci
```

Regression subset:

```powershell
py -3 -m pytest tests/test_rf7_monitoring_policy.py tests/test_rf7_config_drift_gate.py tests/test_rf7_post_promotion_monitoring_gate.py tests/test_rf7_route_protection_gate.py tests/test_rf7_issue_safety_gate.py tests/test_rf7_latency_stability_gate.py tests/test_rf7_rollback_probe_gate.py tests/test_rf7_post_promotion_decision_gate.py tests/test_rf6_default_promotion.py tests/test_rf5_rollout.py tests/test_rf4_controlled_canary.py tests/test_rf3_canary_package_gate.py tests/test_rf2_decision_gate.py tests/test_framework_scenario_candidate.py tests/test_retriever_runtime.py tests/test_bm25_validity_answer_hygiene_gate.py tests/test_bm25_location_locked_canary_observation_gate.py -q
```

Full-suite status must be reported honestly. RF5 had a waiver for known
unrelated failures; RF7 must not convert that waiver into a clean-suite claim.

## 7. Completion Criteria

RF7 is complete when:

- RF6 baseline artifacts are frozen and valid;
- monitoring policy and config fingerprint are valid;
- live monitoring evidence is redacted, joined, and inside the monitoring
  window;
- exact/validity traffic remains protected;
- unsupported issue, cross-issue citation, hard reject, exact citation mismatch,
  validity failure, and answer hygiene leak counters are zero;
- p95 and p99 latency remain within policy;
- rollback probe passes;
- RF7 decision gate writes a valid final decision;
- the implementation run report documents the evidence and test results.
