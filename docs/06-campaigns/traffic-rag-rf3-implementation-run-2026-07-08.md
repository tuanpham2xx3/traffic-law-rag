# Traffic Law RAG RF3 Implementation Run - 2026-07-08

Status: `ready_for_controlled_canary`

RF3 prepares the `framework_scenario_candidate` for a future controlled canary. It does not start canary traffic and does not change the production default router.

## Scope

- Candidate route: `framework_scenario_candidate`
- Production default: `bm25_safe_router`
- Rollback route: `bm25_safe_router`
- Exact/validity route: `bm25_validity_location_locked_candidate`
- Live canary started: `false`
- Production default changed: `false`

## Implementation

- Added `traffic_rag/runtime/framework_canary.py` with default-off RF3 config, fail-closed env parsing, effective-config fingerprinting, deterministic assignment, protected exact/validity bypass, low-confidence safe fallback, redacted observation/router row builders, strict owner approval validation, artifact redaction scanning, and rollback rehearsal validation.
- Added `traffic_eval/gates/rf3_canary_package_gate.py` with RF2 freeze checks, RF3 owner/config/routing/schema/join/redaction/rollback checks, readiness decisions, package manifest outputs, and `--require-ready-for-controlled-canary`.
- Added targeted RF3 tests covering config defaults and fail-closed behavior, protected routing, observability join/redaction, rollback event order, and gate decisions.
- Added RF3 local rehearsal artifacts under `data/laws/eval/rf3/`.

## Evidence Package

- `data/laws/eval/rf3/freeze/rf2_artifact_manifest.json`
- `data/laws/eval/rf3/freeze/rf2_decision_snapshot.json`
- `data/laws/eval/rf3/freeze/route_baseline.json`
- `data/laws/eval/rf3/owner_approval/framework_scenario_canary_owner_approval.json`
- `data/laws/eval/rf3/canary_capture/canary_config.json`
- `data/laws/eval/rf3/canary_capture/observation_log.jsonl`
- `data/laws/eval/rf3/canary_capture/router_access_log.jsonl`
- `data/laws/eval/rf3/canary_capture/rollback_log.json`

Config fingerprint:

```text
46509fc3789e9330e56a678d1466e72e34dace5ace7bb19ee080eab13ae57b3d
```

## Local Smoke Check

PowerShell JSON/JSONL parsing passed for all RF3 input artifacts.

Artifact invariant smoke-check result:

```json
{
  "fingerprint_match": true,
  "owner_fingerprint_match": true,
  "observation_rows": 4,
  "router_rows": 4,
  "join_ok": true,
  "protected_bypass_ok": true,
  "scenario_assignment_ok": true,
  "ambiguous_safe_ok": true,
  "local_rehearsal_only": true,
  "rollback_sequence_ok": true
}
```

## Verification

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

Result:

```text
25 passed in 1.33s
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

Result:

```text
decision: ready_for_controlled_canary
all 22 RF3 checks passed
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

Result:

```text
51 passed in 18.03s
```

Full suite:

```powershell
py -3 -m pytest -q
```

Result:

```text
879 passed, 6 failed in 169.95s
```

The 6 full-suite failures were in production test areas outside RF3:

```text
tests/production/test_be11_chat_history.py
tests/production/test_be12a_product_analytics.py
tests/production/test_be17_plan_catalog.py
tests/production/test_session_revocation.py
```

## Decision State

RF3 is marked `ready_for_controlled_canary` by `data/laws/eval/rf3/decision/report.json`.

No canary traffic was started. No production default promotion happened. LangGraph and Graphiti remain out of scope.
