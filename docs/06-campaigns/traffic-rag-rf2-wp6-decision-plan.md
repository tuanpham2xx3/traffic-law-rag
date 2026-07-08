# Traffic Law RAG RF2 WP6 Decision Plan

Status: `implemented`
Date: `2026-07-07`

## Goal

Issue the explicit RF2 decision after WP0-WP5, without silently converting
evaluation success into release approval.

Allowed decisions:

```text
keep_experimental
prepare_canary_package
reject_framework_candidate
invalid_run
```

## Decision Semantics

`keep_experimental` is the default when evidence is incomplete but no hard
legal-answer regression requires rejection.

`prepare_canary_package` means RF2 artifacts are strong enough to prepare a
separate canary/release campaign. It does not enable canary traffic, production
traffic, or default promotion.

`reject_framework_candidate` means hard legal-answer safety regressions appeared
and the candidate should be rejected or redesigned.

`invalid_run` means required decision inputs are missing or invalid.

## Required Inputs

- `data/laws/eval/rf2/wp0_rf1_freeze/report.json`
- `data/laws/eval/rf2/gold_integrity/report.json`
- `data/laws/eval/rf2/owner_review/report.json`
- `data/laws/eval/rf2/scenario_answer_gold/candidate_strict_shadow/issue_evidence_report.json`
- `data/laws/eval/rf2/scenario_answer_gold/report.json`
- `data/laws/eval/rf2/regression/report.json`
- `data/laws/eval/rf2/scenario_answer_gold/per_group_metrics.csv`
- `docs/06-campaigns/traffic-rag-rf2-wp6-rollback-rehearsal-plan.md`

## Prepare Canary Package Requirements

- WP0 freeze pass.
- Gold integrity pass.
- Owner review pass.
- Strict issue-level evidence shadow pass.
- Scenario answer gold pass.
- Regression gate pass.
- At least 50 frozen owner-approved cases.
- Candidate not below control on overall fact/citation recall.
- Candidate margin passes each critical taxonomy group, except groups where
  control is already high.
- Critical violations equal zero.
- p95 latency within the approved threshold.
- Rollback rehearsal plan written and names `bm25_safe_router`.
- Runtime and production defaults remain `bm25_safe_router`.
- Live canary remains disabled by default.

## Hard Reject Triggers

- exact citation regression;
- validity regression;
- unsupported issue answer;
- cross-issue citation;
- strict filter false negative;
- redaction violation;
- answer hygiene leak.

## Implementation

- Gate: `traffic_eval/gates/rf2_decision_gate.py`
- Tests: `tests/test_rf2_decision_gate.py`
- Output directory: `data/laws/eval/rf2/decision/`
- Audit manifest: `data/laws/eval/rf2/decision/input_artifacts.json`
- Canary package manifest: `data/laws/eval/rf2/decision/canary_package_manifest.json`

## Verification

```powershell
python -m pytest tests/test_rf2_decision_gate.py -q
python -m traffic_eval.gates.rf2_decision_gate --ci
```

Expected current decision:

```text
prepare_canary_package
```

## Scope Guard

This WP6 decision does not approve production, canary launch, or default
promotion. If the decision is `prepare_canary_package`, the next work must be a
separate canary/release campaign with its own owner approval, observability,
kill switch, rollback rehearsal, and production gate.
