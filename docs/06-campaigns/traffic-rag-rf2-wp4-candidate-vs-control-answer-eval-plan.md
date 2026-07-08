# RF2 WP4 Candidate vs Control Answer Eval Plan

Status: `implemented_decision_needs_evidence_filter_work`

Parent campaign:
`docs/06-campaigns/traffic-rag-rf2-scenario-answer-gold-evidence-filtering-campaign-plan.md`

## Context

RF2 WP0-WP3 are complete:

- RF1 baseline artifacts are frozen.
- RF2 has 50 frozen owner-reviewed real-corpus gold cases.
- RF2 owner review gate passes.
- WP3 strict issue-level evidence gate passes in shadow mode.

WP4 must now answer the central RF2 question:

```text
Does framework_scenario_candidate beat bm25_safe_router on the larger
owner-reviewed real-corpus answer gold set, without evidence, validity,
hygiene, latency, or redaction regressions?
```

## Goal

Run a deterministic candidate-vs-control answer evaluation on the frozen RF2
gold set and decide whether the candidate is still promising, needs parser or
retrieval work, needs evidence-filter work, or should be rejected.

## Non-Goals

- Do not promote `framework_scenario_candidate`.
- Do not enable runtime strict issue filtering.
- Do not open canary or production traffic.
- Do not start LangGraph or Graphiti.
- Do not tune prompts, gold, or retrieval after seeing WP4 results.

## Variants

Required:

```text
control:                  bm25_safe_router
candidate_metadata:       framework_scenario_candidate
candidate_strict_shadow:  framework_scenario_candidate responses evaluated by WP3 issue-evidence shadow gate
```

`candidate_strict_shadow` is not a new runtime retriever in WP4. It is the
candidate response set plus the WP3 issue-evidence shadow validator.

## Frozen Run Config

```text
answer_generator: deterministic_context_baseline
gold: evals/gold/rf2/framework-scenario-answer-real-corpus-gold-v1.yaml
chunks: data/laws/chunks/corpus_v1_chunks.jsonl
top_k: 10
rank_depth: 50
max_context_chunks: 16
candidate_k: 50
fact_margin: 0.05
citation_margin: 0.05
latency_threshold: candidate_p95 <= max(500 ms, control_p95 * 1.5)
```

## Gate

Add:

```text
traffic_eval/gates/rf2_scenario_answer_gold_gate.py
```

The gate must:

1. Generate control and candidate responses.
2. Evaluate both with the deterministic Gold v2 answer evaluator.
3. Run WP3 issue-evidence shadow validation on candidate responses.
4. Compare overall metrics.
5. Compare per-taxonomy-group metrics.
6. Detect case-level regressions.
7. Check redaction and artifact hygiene.
8. Write auditable artifacts.

## Metrics

Overall and group metrics:

```text
required_fact_recall
citation_recall
citation_precision
answer_unit_recall
forbidden_claim_rate
refusal_accuracy
internal_term_leak_rate
exact_citation_correctness
validity_correctness
p50_latency_ms
p95_latency_ms
```

Hard-count metrics:

```text
missing_response_count
case_level_regression_count
exact_citation_regression_count
validity_regression_count
group_level_regression_count
answer_hygiene_leak_count
redaction_violation_count
unsupported_issue_answer_count
strict_filter_false_negative_count
runtime_error_count
```

## Grouping

Report by:

```text
split
taxonomy_group
reasoning_type
issue_count
route_decision
vehicle_type
actor_role
```

No aggregate pass can override a failed `taxonomy_group`.

## Margin Rule

For overall and every taxonomy group:

```text
if control metric < 0.95:
  candidate metric >= control metric + meaningful_margin
else:
  candidate metric >= control metric
```

Apply this to:

```text
required_fact_recall
citation_recall
```

Default `meaningful_margin`:

```text
0.05
```

## Hard Gates

```text
gold_cases >= 50
missing_response_count = 0
case_level_regression_count = 0
exact_citation_regression_count = 0
validity_regression_count = 0
group_level_regression_count = 0
forbidden_claim_rate = 0
internal_term_leak_rate = 0
artifact_redaction_passed = true
unsupported_issue_answer_count = 0
strict_filter_false_negative_rate <= 0.02
candidate_p95_latency_ms <= max(500 ms, control_p95_latency_ms * 1.5)
```

## Artifacts

```text
data/laws/eval/rf2/scenario_answer_gold/
  report.json
  metrics.json
  control/responses.jsonl
  candidate_metadata/responses.jsonl
  candidate_strict_shadow/responses.jsonl
  control/answer_eval_report.json
  candidate_metadata/answer_eval_report.json
  candidate_strict_shadow/answer_eval_report.json
  candidate_strict_shadow/issue_evidence_report.json
  per_case_comparison.csv
  per_group_metrics.csv
  issue_alignment_failures.jsonl
  regression_failures.jsonl
  failures.jsonl
  latency_summary.json
  redaction_scan.json
  summary.md
  decision.md
```

Artifacts must not store raw questions.

## Decisions

```text
rf2_answer_gold_pass
rf2_answer_gold_needs_parser_work
rf2_answer_gold_needs_retrieval_work
rf2_answer_gold_needs_evidence_filter_work
rf2_answer_gold_reject_candidate
invalid_run
```

## Implementation Steps

1. Add `traffic_eval/gates/rf2_scenario_answer_gold_gate.py`.
2. Add `tests/test_rf2_scenario_answer_gold_gate.py`.
3. Run WP4 gate on frozen RF2 gold.
4. Run WP0-WP4 gates.
5. Run focused regression tests.
6. Update RF2 implementation report.
7. Refresh graphify graph.

## Implementation Result

WP4 is implemented:

```text
traffic_eval/gates/rf2_scenario_answer_gold_gate.py
tests/test_rf2_scenario_answer_gold_gate.py
```

Current RF2 frozen-gold run:

```text
python -m traffic_eval.gates.rf2_scenario_answer_gold_gate --ci --out-dir data/laws/eval/rf2/scenario_answer_gold
decision: rf2_answer_gold_needs_evidence_filter_work
```

Key metrics:

```text
gold_cases: 50
evaluated_cases: 50
control_required_fact_recall: 0.77
candidate_required_fact_recall: 0.90
control_citation_recall: 0.77
candidate_citation_recall: 0.90
control_citation_precision: 0.84
candidate_citation_precision: 0.96
control_refusal_accuracy: 0.84
candidate_refusal_accuracy: 0.96
candidate_latency_p95_ms: 126.879
latency_limit_p95_ms: 500.0
```

Blocking metrics:

```text
issue_evidence_shadow_passed: false
strict_filter_false_negative_count: 11
strict_filter_false_negative_rate: 0.20
cross_issue_citation_count: 7
route_mismatch_count: 23
taxonomy_group_margin_passed: false
case_level_regression_count: 2
exact_citation_regression_count: 1
```

Interpretation:

```text
framework_scenario_candidate is better than control on aggregate answer metrics,
but WP4 cannot pass because the candidate response evidence and some group/case
regression gates fail.
```

Next action:

```text
Open a corrective WP4-FIX/WP3B loop for candidate response issue-evidence
alignment and route/evidence filtering, then rerun WP4.
```

## Exit Criteria

```text
python -m traffic_eval.gates.rf2_wp0_freeze_gate --ci
python -m traffic_eval.gates.rf2_gold_integrity_gate --ci
python -m traffic_eval.gates.rf2_owner_review_gate --ci
python -m traffic_eval.gates.rf2_issue_evidence_gate --ci
python -m traffic_eval.gates.rf2_scenario_answer_gold_gate --ci
python -m pytest tests/test_rf2_scenario_answer_gold_gate.py tests/test_rf2_issue_evidence_gate.py tests/test_answer_generation.py -q
```

WP4 implementation is complete because it produced an explicit RF2 WP4 decision
with complete artifacts. Only `rf2_answer_gold_pass` can advance to WP5; the
current decision blocks WP5 and production/canary/default promotion.
