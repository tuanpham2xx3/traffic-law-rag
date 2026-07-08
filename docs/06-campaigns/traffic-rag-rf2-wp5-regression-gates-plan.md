# RF2 WP5 - Regression Gates

Date: 2026-07-07

Status: `implemented`

## Objective

Add a promotion-readiness regression gate after RF2 WP4 has passed. WP5 does
not promote the `framework_scenario_candidate`; it only verifies that the
candidate remains safe enough for WP6 decision review.

## Inputs

WP5 reads existing RF2 artifacts:

```text
data/laws/eval/rf2/scenario_answer_gold/report.json
data/laws/eval/rf2/scenario_answer_gold/candidate_strict_shadow/issue_evidence_report.json
data/laws/eval/rf2/scenario_answer_gold/candidate_strict_shadow/answer_eval_report.json
data/laws/eval/rf2/scenario_answer_gold/redaction_scan.json
```

It is intentionally artifact-driven so it can be rerun quickly in CI without
recomputing answer generation.

## Gate Contract

WP5 passes only when all of these hold:

1. WP4 decision is `rf2_answer_gold_pass`.
2. Strict-shadow WP3 issue evidence decision is `rf2_issue_evidence_shadow_pass`.
3. Candidate answer quality remains at the RF2 frozen-gold ceiling:
   required fact recall, citation recall, citation precision, and refusal
   accuracy are all at least the configured minimum, default `1.0`.
4. Regression counters are zero:
   exact citation, validity, case-level, group-level, route, issue-route,
   unsupported issue answer, strict false negative, cross-issue citation,
   missing response, response cardinality, runtime error.
5. Answer hygiene is clean:
   forbidden claim rate is `0`, internal-term leak rate is `0`, and answer
   hygiene leak count is `0`.
6. Redaction is clean:
   candidate payload redacted, artifact redaction passed, redaction violations
   `0`.
7. Latency remains inside both the WP4 computed budget and the absolute RF2
   threshold, default `500ms` p95.
8. Absolute per-case checks pass in the answer eval artifact:
   exact citation set mismatch `0`, validity case failures `0`, refusal case
   failures `0`, answer eval failure buckets `0`.
9. The WP4 redaction scan artifact reports no raw query or forbidden-key
   violations.

## Artifacts

```text
data/laws/eval/rf2/regression/report.json
data/laws/eval/rf2/regression/metrics.json
data/laws/eval/rf2/regression/failures.jsonl
data/laws/eval/rf2/regression/summary.md
data/laws/eval/rf2/regression/decision.md
```

## Implementation

Implemented:

- `traffic_eval/gates/rf2_regression_gate.py`
- `tests/test_rf2_regression_gate.py`

## Verification

```text
python -m pytest tests/test_rf2_regression_gate.py -q
39 passed

python -m traffic_eval.gates.rf2_regression_gate --ci
decision: rf2_regression_gate_pass
```

## Interpretation

`rf2_regression_gate_pass` means RF2 may move to WP6 decision review.
It does not mean production canary or default promotion is approved.
