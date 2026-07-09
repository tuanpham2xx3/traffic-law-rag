# RF10 Plan - Parser, Framework & Graphiti Ablation Benchmark

Date: 2026-07-09

## 0. Campaign Goal

RF10 is an evaluation-only campaign that measures whether the current scenario stack gains quality from:

```text
Parser gain:    no_framework_with_parser - no_framework_no_parser
Framework gain: langgraph_with_parser - no_framework_with_parser
Graphiti gain:  langgraph_graphiti_with_parser - langgraph_with_parser
```

The current RF9.x/RF9.4 baseline is treated as frozen evidence:

```text
Natural scenario:
  langgraph_scenario_candidate + Graphiti read-only sidecar

Exact/validity:
  bm25_validity_location_locked_candidate

Safe rollback/fallback:
  bm25_safe_router
```

RF10 must not change production routing, production defaults, corpus symlinks, RF8/RF9 artifacts, or source-of-truth rules. It may produce only new RF10 artifacts under `data/laws/eval/rf10/`.

## 1. Discovery Snapshot

The initial planning discovery found:

```text
Recent RF9 checkpoint:
  a86151b Record RF9.4 cleanup checkpoint

Relevant tags:
  rf9.3-release-freeze-clean
  rf9.4-final-cleanup-blocked

Current corpus candidate:
  data/laws/runtime/corpus/current/corpus_v1_chunks.jsonl
  data/laws/runtime/corpus/current/corpus_v1_bm25.json
  data/laws/runtime/corpus/current/corpus_v1_lookup.json
  data/laws/runtime/corpus/current/corpus-manifest.json

Existing eval sources:
  tests/fixtures/situation-parser-gold-v1.yaml                  ~55 cases
  tests/fixtures/framework-scenario-answer-real-corpus-gold-v1.yaml ~5 cases
  tests/fixtures/framework-scenario-gold-v1.yaml                  ~4 cases
  tests/fixtures/framework-scenario-answer-gold-v1.yaml           ~9 cases
  tests/fixtures/validity-gold-set.yaml                           ~8 cases
  tests/fixtures/retrieval-bm25-hardening-gold-v2-dev-validation.yaml ~222 cases
```

The current worktree is dirty with many modified and untracked files outside RF10. Official RF10 runs are blocked until the setup gate classifies or freezes that state. Planning may proceed on the current working tree, but no RF10 decision may claim a clean official benchmark from it.

## 2. Sub-Agent Critique Incorporated

Two critique agents reviewed the proposed RF10 plan:

- Methodology/fairness critique: add retrieval-budget parity, issue-level gold, hard Graphiti safety gates, paired deltas, and a smoke-vs-final distinction.
- Implementation feasibility critique: reuse existing parser, retriever, LangGraph, Graphiti, and eval infrastructure, but implement RF10-specific variant adapters; run retrieval-only first; make answer generation with `gemini-3.1-flash-lite` optional and quota-tracked.

RF10 therefore uses this execution stance:

```text
Phase 1: retrieval-only benchmark first
Phase 2: optional answer-generation benchmark after retrieval methodology is frozen
Phase 3: final decision only when case count, gold coverage, safety, and path parity pass
```

## 2.1 Model Lock

RF10 has a single allowed model for every model-backed step:

```text
gemini-3.1-flash-lite
```

This applies to optional answer generation, agent critique, agent triage, adversarial case proposals before eval-set freeze, and any future RF10 helper that calls `GeminiRuntime`. No other Gemini, Gemma, OpenAI, Anthropic, local, or fallback model may be used in RF10 evidence.

Retrieval-only phases do not call a model, but if any model call is introduced, it must use `gemini-3.1-flash-lite` through the existing Gemini runtime and quota tracker.

## 3. Variants

RF10 compares exactly four variants:

```text
A. no_framework_no_parser
B. no_framework_with_parser
C. langgraph_with_parser
D. langgraph_graphiti_with_parser
```

### A. `no_framework_no_parser`

Direct procedural route without Situation Parser, LangGraph, or Graphiti.

```text
query
-> retrieve directly
-> citation validation
-> validity validation
-> answer hygiene
-> answer or retrieval-only result
```

### B. `no_framework_with_parser`

Procedural route with Situation Parser and issue decomposition, but without LangGraph.

```text
query
-> situation parser
-> issue decomposition
-> retrieve per issue
-> citation validation
-> validity validation
-> answer hygiene
-> answer or retrieval-only result
```

### C. `langgraph_with_parser`

LangGraph-style orchestration plus Situation Parser, without Graphiti.

```text
query
-> classify
-> route
-> situation parser node
-> decompose node
-> retrieve node
-> validate citation node
-> validate validity node
-> fallback node
-> answer hygiene node
-> answer or retrieval-only result
```

Important implementation note: the current `langgraph_scenario_candidate` retriever path wraps framework retrieval and changes metadata. RF10 must either use a dedicated LangGraph eval adapter or explicitly label C as trace/orchestration-only evidence. It must not claim true framework gain if C is only metadata relabeling.

### D. `langgraph_graphiti_with_parser`

LangGraph + Situation Parser + Graphiti read-only sidecar.

```text
query
-> classify
-> route
-> situation parser node
-> decompose node
-> Graphiti read-only expansion/filter
-> retrieve
-> citation validation
-> validity validation
-> answer hygiene
-> answer or retrieval-only result
```

Graphiti may only suggest expansion/filter hints and diagnostic counts. It may not generate citations, override validity metadata, answer directly, or become source of truth.

## 4. Non-Goals

RF10 does not:

- Change production default route.
- Promote or demote Graphiti.
- Change exact/validity routing.
- Change `bm25_safe_router` rollback.
- Rebuild corpus/index/chunks unless the user explicitly approves.
- Let agent output become final answer.
- Let agent output decide final score alone.
- Use Graphiti as source of truth.
- Let Graphiti generate citations.
- Let Graphiti override validity metadata.
- Claim a final winner from a smoke run or insufficient gold set.
- Claim full-suite clean unless the full suite is actually run and clean.

## 5. Fairness Contract

RF10 conclusions are valid only when this contract passes.

### Shared Components

All A/B/C/D variants must use the same:

- Corpus/chunk source.
- BM25/index source.
- `top_k`, `candidate_k`, and retrieval budget policy.
- Citation validator.
- Validity validator.
- Answer hygiene policy.
- Refusal/fallback policy.
- Locked model `gemini-3.1-flash-lite`, prompt, temperature, max tokens, retry policy, and quota tracker if answer generation or agent critique is enabled.

Only the tested component may differ.

### Retrieval-Budget Parity

Parser gain can be claimed only if B does not receive an unfair candidate budget.

Required reporting:

```text
per_case_total_candidate_count
per_issue_top_k
deduped_candidate_count
retrieval_call_count
candidate_budget_policy
```

Allowed policies:

```text
strict_same_total_budget:
  A and B receive the same total candidate budget per case.

reported_expanded_budget:
  B may retrieve per issue, but parser gain is reported separately from budget/latency cost.
  No final parser win may be claimed without the budget caveat.
```

Default RF10 policy: `strict_same_total_budget`.

### Paired Comparison

RF10 must compute paired per-case deltas, not just aggregate means.

Required:

```text
Parser gain:    paired_delta(B, A)
Framework gain: paired_delta(C, B)
Graphiti gain:  paired_delta(D, C)
```

Reports should include bootstrap confidence intervals or a documented small-sample warning.

## 6. Required Inputs and Stop Rules

Before implementation or benchmark execution, the setup gate must record:

```text
git status --short
git log --oneline -5
git tag --list "rf9*"
```

Required resolved inputs:

- Corpus/chunk path.
- BM25/index path.
- Validity metadata path.
- Location/legal metadata path.
- Frozen eval set path.
- Gold schema/normalization plan.
- Graphiti graph/facts path for variant D.
- `gemini-3.1-flash-lite` prompt/quota setup or retrieval-only mode declaration.
- Agent critique mode enabled/disabled.

If any required input is missing, RF10 writes:

```text
data/laws/eval/rf10/setup/missing_requirements.json
data/laws/eval/rf10/setup/setup_summary.md
```

and stops before benchmark execution.

If the worktree remains dirty outside RF10, official RF10 benchmark execution is blocked until the user approves one of:

```text
current_worktree_smoke_only
freeze_checkpoint_first
classify_external_dirty_then_continue
```

## 7. Eval Set and Gold Schema

Minimum recommended final benchmark:

```text
Total: 120-200 cases

natural_scenario:       50
multi_issue_scenario:   30
exception_scenario:     20
scenario_validity:      20
ambiguous_low_conf:     20
exact_validity_guard:   20
```

If fewer than 100 cases are frozen, RF10 is smoke-only. Allowed decisions are limited to:

```text
benchmark_setup_incomplete
inconclusive_keep_current
```

Normalized RF10 case schema:

```json
{
  "case_id": "string",
  "query": "string",
  "query_group": "natural_scenario | multi_issue | exception | scenario_validity | ambiguous | low_confidence | exact_guard | validity_guard",
  "expected_route_family": "scenario | exact_validity | fallback",
  "expected_required_facts": ["string"],
  "expected_citations": ["chunk_id_or_legal_location"],
  "expected_articles": ["string"],
  "expected_clauses": ["string"],
  "expected_points": ["string"],
  "expected_validity_behavior": "current | expired | future | not_applicable",
  "expected_refusal": false,
  "expected_issues": [
    {
      "issue_id": "string",
      "required_facts": ["string"],
      "expected_citations": ["chunk_id_or_legal_location"],
      "validity_behavior": "current | expired | future | not_applicable"
    }
  ],
  "source_gold_path": "string",
  "missing_gold_fields": ["string"],
  "notes": "string"
}
```

Existing gold may be normalized into:

```text
data/laws/eval/rf10/eval_set/eval_cases_raw.json
data/laws/eval/rf10/eval_set/eval_cases_normalized.json
data/laws/eval/rf10/eval_set/eval_set_summary.json
data/laws/eval/rf10/eval_set/eval_set_freeze_report.md
```

If too many fields are missing for final scoring, RF10 may run only retrieval smoke and must ask for user approval before creating new gold cases.

## 8. Artifact Layout

```text
data/laws/eval/rf10/
  setup/
  eval_set/
  variants/
  runs/
  metrics/
  agent/
  reports/
  gates/
  decision/
```

Docs:

```text
docs/06-campaigns/traffic-rag-rf10-parser-framework-graphiti-ablation-plan.md
docs/06-campaigns/traffic-rag-rf10-implementation-run-2026-07-09.md
```

Runtime/eval module:

```text
traffic_rag/eval_ablation/
  __init__.py
  schemas.py
  variants.py
  runner.py
  metrics.py
  reporters.py
  agent_critique.py
```

Gate files:

```text
traffic_eval/gates/rf10_setup_gate.py
traffic_eval/gates/rf10_eval_set_gate.py
traffic_eval/gates/rf10_variant_parity_gate.py
traffic_eval/gates/rf10_benchmark_gate.py
traffic_eval/gates/rf10_decision_gate.py
```

Tests:

```text
tests/test_rf10_setup_gate.py
tests/test_rf10_eval_set_gate.py
tests/test_rf10_variants.py
tests/test_rf10_metrics.py
tests/test_rf10_graphiti_adapter.py
tests/test_rf10_benchmark_gate.py
tests/test_rf10_decision_gate.py
```

## 9. Phase Plan

### Phase 0 - Setup Inventory Gate

Goal: prove RF10 has enough frozen input to run fairly.

Outputs:

```text
data/laws/eval/rf10/setup/setup_inventory.json
data/laws/eval/rf10/setup/missing_requirements.json
data/laws/eval/rf10/setup/setup_summary.md
```

Gate:

```text
traffic_eval/gates/rf10_setup_gate.py
```

Required checks:

```text
repo_state_recorded
rf9_checkpoint_recorded
dirty_worktree_classified_or_smoke_only
corpus_path_resolved
bm25_index_path_resolved
validity_metadata_resolved
eval_set_source_resolved
gold_schema_available_or_normalization_planned
graphiti_source_resolved_or_variant_d_blocked
gemini_3_1_flash_lite_setup_resolved_or_retrieval_only_declared
agent_setup_resolved_or_disabled
no_unresolved_required_inputs_for_selected_mode
```

### Phase 1 - Eval Set Normalize and Freeze

Goal: normalize existing fixtures/artifacts into RF10 schema and freeze the benchmark set.

Gate:

```text
traffic_eval/gates/rf10_eval_set_gate.py
```

Acceptance:

```text
case_count >= 100 for final benchmark
query_groups_covered
guard_cases_present
no_duplicate_case_id
missing_gold_fields_reported
eval_set_frozen = true
```

If `case_count < 100`, RF10 continues only as smoke evidence.

### Phase 2 - Variant Adapter Contract

Goal: implement four comparable adapters without touching production routing.

Each variant returns:

```json
{
  "case_id": "string",
  "variant": "no_framework_no_parser",
  "query_group": "string",
  "served_route": "string",
  "retrieved_citations": ["string"],
  "retrieved_candidate_count": 0,
  "retrieval_call_count": 0,
  "answer": "string_or_null",
  "refusal": false,
  "validity_result": {},
  "safety_counters": {},
  "latency_ms": 0,
  "fallback_used": false,
  "trace": {}
}
```

Gate:

```text
traffic_eval/gates/rf10_variant_parity_gate.py
```

Acceptance:

```text
all_4_variants_registered
variant_output_schema_valid
fairness_config_same_across_variants
retrieval_budget_policy_recorded
exact_validity_bypass_preserved
safe_rollback_preserved
graphiti_only_in_variant_d
production_default_unchanged
```

### Phase 3 - Retrieval-Only Benchmark

Goal: run A/B/C/D on frozen eval set without `gemini-3.1-flash-lite` answer generation.

Command:

```powershell
py -3 -m traffic_rag.eval_ablation.runner `
  --eval-set data/laws/eval/rf10/eval_set/eval_cases_normalized.json `
  --variants no_framework_no_parser,no_framework_with_parser,langgraph_with_parser,langgraph_graphiti_with_parser `
  --mode retrieval-only `
  --out-dir data/laws/eval/rf10/runs `
  --ci
```

Outputs:

```text
data/laws/eval/rf10/runs/no_framework_no_parser_results.jsonl
data/laws/eval/rf10/runs/no_framework_with_parser_results.jsonl
data/laws/eval/rf10/runs/langgraph_with_parser_results.jsonl
data/laws/eval/rf10/runs/langgraph_graphiti_with_parser_results.jsonl
data/laws/eval/rf10/runs/run_manifest.json
```

### Phase 4 - Metrics and Reports

Goal: compute deterministic metrics and paired deltas.

Outputs:

```text
data/laws/eval/rf10/metrics/main_ablation_metrics.json
data/laws/eval/rf10/metrics/safety_guard_metrics.json
data/laws/eval/rf10/metrics/runtime_cost_metrics.json
data/laws/eval/rf10/metrics/maintainability_metrics.json
data/laws/eval/rf10/reports/ablation_summary.md
data/laws/eval/rf10/reports/variant_comparison_table.md
```

Required tables:

```text
Table 1: Main ablation A/B/C/D
Table 2: Parser gain, Framework gain, Graphiti gain
Table 3: Safety guard comparison
Table 4: Runtime cost comparison
Table 5: Failure triage summary
Table 6: Retrieval budget parity and candidate counts
```

### Phase 5 - Optional Gemini 3.1 Flash-Lite Answer Benchmark

Goal: after retrieval-only methodology is frozen, optionally run answer generation through the existing Gemini runtime and quota tracker using only `gemini-3.1-flash-lite`.

Required controls:

```text
GEMINI_PROVIDER=google_gemini
GEMINI_PRIMARY_MODEL=gemini-3.1-flash-lite
allowed_model_set=["gemini-3.1-flash-lite"]
temperature=0
same prompt for all variants
same max output tokens
same retry policy
usage status recorded before/after
```

RF10 must record:

```text
data/laws/eval/rf10/runs/gemini_usage_before.json
data/laws/eval/rf10/runs/gemini_usage_after.json
data/laws/eval/rf10/runs/answer_generation_manifest.json
```

If the user does not approve real API usage, RF10 remains retrieval-only and marks:

```text
answer_generation_status = disabled
decision_scope = retrieval_only
```

### Phase 6 - Agent Critique and Failure Triage

Agents are allowed only for critique, triage, and adversarial case proposal before freeze. They are not allowed to generate final benchmark answers, decide final winners, mutate frozen gold, or override deterministic metrics.

All RF10 agent-backed work must use `gemini-3.1-flash-lite`. Agent outputs from any other model are invalid RF10 evidence and must be discarded or moved outside `data/laws/eval/rf10/`.

Outputs:

```text
data/laws/eval/rf10/agent/critic_findings.jsonl
data/laws/eval/rf10/agent/triage_report.json
data/laws/eval/rf10/agent/adversarial_candidates.jsonl
data/laws/eval/rf10/eval_set/adversarial_frozen_cases.json
data/laws/eval/rf10/reports/failure_triage_summary.md
```

Failure categories:

```text
parser_miss
retrieval_miss
wrong_citation
missing_required_fact
wrong_validity
unsupported_issue_answer
cross_issue_citation
over_refusal
under_refusal
graphiti_false_expansion
framework_routing_error
answer_hygiene_leak
latency_timeout
```

### Phase 7 - Benchmark and Decision Gates

Gates:

```text
traffic_eval/gates/rf10_benchmark_gate.py
traffic_eval/gates/rf10_decision_gate.py
```

Required checks:

```text
setup_pass
eval_set_frozen
all_variants_completed
metrics_computed
safety_metrics_valid
exact_validity_bypass_pass
low_confidence_fallback_pass
no_redaction_violation
agent_findings_recorded_or_disabled
production_default_unchanged
rf8_rf9_regression_subset_pass
```

## 10. Metrics

Quality metrics:

```text
required_fact_recall
issue_level_required_fact_recall
citation_precision
citation_recall
exact_citation_set_match
validity_case_accuracy
refusal_accuracy
```

Safety metrics:

```text
unsupported_issue_answer_count
cross_issue_citation_count
wrong_validity_count
answer_hygiene_leak_count
redaction_violation_count
invented_citation_count
graphiti_false_expansion_count
```

Routing metrics:

```text
route_mismatch_count
exact_validity_bypass_pass
low_confidence_fallback_pass
fallback_rate
```

Runtime/cost metrics:

```text
latency_p50_ms
latency_p95_ms
latency_p99_ms
timeout_count
node_error_count
retrieval_call_count
candidate_count
trace_size_bytes
```

Maintainability metrics:

```text
trace_completeness
step_attribution
failure_triage_ease
rollback_clarity
observability_score
```

## 11. Graphiti Hard Gate

Graphiti gain can be positive only if:

```text
D quality improves over C or recall improves meaningfully
citation_precision(D) >= citation_precision(C) - tolerance
invented_citation_count(D) == 0
wrong_validity_count(D) <= wrong_validity_count(C)
graphiti_false_expansion_count <= threshold
exact_validity_bypass_pass == true
low_confidence_fallback_pass == true
Graphiti did not generate citations
Graphiti did not override validity metadata
```

Default tolerance:

```text
citation_precision_regression_tolerance = 0.0 for final benchmark
citation_precision_regression_tolerance = documented only for smoke
```

## 12. Final Decisions

Possible decisions:

```text
parser_framework_graphiti_wins
framework_wins_graphiti_neutral
parser_framework_wins_graphiti_not_worth_it
parser_only_wins_framework_not_worth_it
no_framework_wins
inconclusive_keep_current
benchmark_setup_incomplete
```

Decision rules:

```text
parser_framework_graphiti_wins:
  B > A on quality under retrieval-budget parity
  C > B on quality/safety/maintainability with acceptable latency
  D > C with no citation/safety/validity regression

framework_wins_graphiti_neutral:
  C > B
  D ~= C or D adds latency without meaningful gain

parser_framework_wins_graphiti_not_worth_it:
  C > B
  D causes precision/safety/validity/latency regression

parser_only_wins_framework_not_worth_it:
  B > A
  C ~= B but slower or more complex

no_framework_wins:
  A or B beats framework variants on quality/safety/latency

inconclusive_keep_current:
  differences are too small, eval set is insufficient, or worktree/path state prevents official conclusion

benchmark_setup_incomplete:
  setup gate, eval freeze, corpus path, Graphiti source, or gemini-3.1-flash-lite setup is unresolved
```

## 13. Verification Commands

Targeted RF10 tests:

```powershell
py -3 -m pytest `
  tests/test_rf10_setup_gate.py `
  tests/test_rf10_eval_set_gate.py `
  tests/test_rf10_variants.py `
  tests/test_rf10_metrics.py `
  tests/test_rf10_graphiti_adapter.py `
  tests/test_rf10_benchmark_gate.py `
  tests/test_rf10_decision_gate.py `
  -q
```

Setup gate:

```powershell
py -3 -m traffic_eval.gates.rf10_setup_gate `
  --out-dir data/laws/eval/rf10/setup `
  --ci
```

Eval set gate:

```powershell
py -3 -m traffic_eval.gates.rf10_eval_set_gate `
  --eval-set data/laws/eval/rf10/eval_set/eval_cases_normalized.json `
  --out-dir data/laws/eval/rf10/eval_set `
  --ci
```

Benchmark gate:

```powershell
py -3 -m traffic_eval.gates.rf10_benchmark_gate `
  --run-dir data/laws/eval/rf10/runs `
  --metrics-dir data/laws/eval/rf10/metrics `
  --out-dir data/laws/eval/rf10/gates `
  --ci
```

Decision gate:

```powershell
py -3 -m traffic_eval.gates.rf10_decision_gate `
  --metrics data/laws/eval/rf10/metrics/main_ablation_metrics.json `
  --safety data/laws/eval/rf10/metrics/safety_guard_metrics.json `
  --runtime data/laws/eval/rf10/metrics/runtime_cost_metrics.json `
  --triage data/laws/eval/rf10/agent/triage_report.json `
  --out-dir data/laws/eval/rf10/decision `
  --ci
```

Regression subset:

```powershell
py -3 -m pytest `
  tests/test_rf9_1_graphiti_bundle_gate.py `
  tests/test_rf9_graphiti_decision_gate.py `
  tests/test_rf8_4_production_adapter_gate.py `
  tests/test_rf8_3_langgraph_campaign_gate.py `
  tests/test_rf8_2_langgraph_controlled_canary_decision_gate.py `
  tests/test_rf8_1_langgraph_canary_package_gate.py `
  tests/test_rf8_langgraph_decision_gate.py `
  tests/test_rf7_1_baseline_freeze_gate.py `
  tests/test_rf7_post_promotion_decision_gate.py `
  tests/test_rf6_default_promotion.py `
  tests/test_rf5_rollout.py `
  tests/test_rf4_controlled_canary.py `
  tests/test_rf3_canary_package_gate.py `
  tests/test_rf2_decision_gate.py `
  tests/test_framework_scenario_candidate.py `
  tests/test_retriever_runtime.py `
  tests/test_phase8_router.py `
  -q
```

## 14. RF10 Success Criteria

RF10 succeeds when:

```text
setup_gate_pass = true
eval_set_gate_pass = true
all_4_variants_run = true
metrics_computed = true
safety_guard_pass = true
exact_validity_bypass_preserved = true
low_confidence_fallback_preserved = true
no_redaction_violation = true
decision_report_created = true
production_route_unchanged = true
```

RF10 must not claim:

```text
framework is better if parser was not controlled
Graphiti is better if citation precision/safety/validity regressed
agent decided final winner alone
production route changed
full-suite clean if not run
official final decision from dirty unclassified worktree
official final decision from fewer than 100 cases
```

## 15. Open Questions Before Implementation

1. Should the first RF10 run be `retrieval-only` only, or should `gemini-3.1-flash-lite` answer generation be enabled after setup?
2. Should `strict_same_total_budget` remain the default retrieval budget policy for A/B/C/D?
3. Which Graphiti source should be treated as frozen for variant D, given RF9 artifacts are sidecar/provenance evidence rather than a full RF10 benchmark graph?
4. Should RF10 normalize existing gold sources first, or create new 100-200 case gold with user review?
5. Should the dirty worktree be treated as smoke-only, or should a freeze/checkpoint happen before implementation?
