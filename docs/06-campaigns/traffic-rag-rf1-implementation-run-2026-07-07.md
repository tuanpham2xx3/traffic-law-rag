# RF1 Implementation Run - 2026-07-07

Status: `wp0_wp5_real_corpus_smoke_completed_wp3_support_metadata_hardened`

## Completed

- WP0 baseline captured under `data/laws/eval/framework_scenario_candidate/wp0_baseline/`.
- WP1 parser fixture expanded to 55 cases across 11 groups.
- WP1 parser gate now writes grouped metrics, per-row JSONL, failure JSONL, and redacted query hashes.
- WP2 framework scenario comparison gate added.
- WP2 runtime smoke fixture added for `framework_scenario_candidate`.
- WP3 per-issue metadata presence is covered by route tests.
- WP3 ranked chunks now include redacted `scenario_supported_issue_ids` when the source chunk text supports a parsed scenario issue.
- WP3 framework gate rows now include redacted `scenario_issue_evidence` and `ranked_chunk_issue_support` snapshots for artifact triage.
- WP4 raw-query redaction is an actual gate check, not a manual convention.
- WP5 answer preflight gate added for `ProductionRuntime.answer()` with a forced `framework_scenario_candidate` route, mock provider, source-verification checks, fail-closed dirty cases, and redacted artifacts.
- WP5 deterministic answer generation now supports `framework_scenario_candidate` through `RuntimeRetriever.retrieve()`, preserving redacted `scenario_supported_issue_ids` and sanitized issue summaries in answer metadata.
- WP5 offline answer rehearsal gate added for generator + Gold v2 evaluator plumbing, comparing `bm25_safe_router` control against `framework_scenario_candidate` on fixture-backed answer cases without changing A2.
- WP5 offline answer fixture now covers 9 cases across `scenario_decomposed`, `fallback_safe_router`, and `bypass_legal_location`, including exception scope, validity doc-only bypass, mixed exact-citation-plus-scenario bypass, multi-issue different-action decomposition, and ambiguous/partial fallback.
- WP5 offline artifacts are written under `data/laws/eval/framework_scenario_answer_offline/` with sanitized evaluator reports that do not store raw questions.
- WP5 real-corpus answer smoke gate added for `data/laws/chunks/corpus_v1_chunks.jsonl`, using a stabilized 5-case gold set and frozen deterministic context policy.
- WP5 real-corpus smoke gold was tightened to stable corpus-backed cases for red-light motorcycle, no-helmet driver/passenger, exact citation `ND-168-2024::dieu_32::khoan_2::diem_b::0583`, 2026 effective-date exceptions, and missing-vehicle fallback; noisy multi-action retrieval and OCR-weak validity chunks are intentionally kept out of this smoke gate.
- WP5 real-corpus artifacts are written under `data/laws/eval/framework_scenario_answer_real_corpus/` with redacted reports and a separate `framework_scenario_answer_real_corpus_pass` decision.

## Verification

```text
python -m pytest tests/test_situation_parser_gate.py tests/test_framework_scenario_candidate_gate.py tests/test_traffic_ontology.py tests/test_situation_parser.py tests/test_query_decomposer.py tests/test_framework_scenario_candidate.py
20 passed

python -m pytest tests/test_retriever_runtime.py tests/test_phase8_tracing.py tests/test_phase8_router.py tests/test_bm25_location_locked_canary_gate.py tests/test_bm25_validity_answer_hygiene_gate.py
41 passed

python -m traffic_eval.gates.situation_parser_gate --ci --min-cases 50
Situation Parser: 55/55 passed across 11 groups

python -m traffic_eval.gates.framework_scenario_candidate_gate --ci --max-latency-p95-ms 1000
decision: framework_scenario_candidate_pass
p95 latency: ~82 ms on 2026-07-07 rerun
scenario_issue_supported_row_count: 1

python -m pytest tests/test_framework_scenario_answer_preflight_gate.py
4 passed

python -m traffic_eval.gates.framework_scenario_answer_preflight_gate --ci
decision: framework_scenario_answer_preflight_pass
source_pass_rate: 1.0
surface_leak_count: 0

python -m pytest tests/test_answer_generation.py tests/test_framework_scenario_answer_offline_gate.py
10 passed

python -m pytest tests/test_framework_scenario_answer_real_corpus_gate.py tests/test_framework_scenario_answer_offline_gate.py tests/test_answer_generation.py
12 passed

python -m traffic_eval.gates.framework_scenario_answer_offline_gate --ci
decision: framework_scenario_answer_offline_pass
candidate_required_fact_recall: 1.0
candidate_citation_recall: 1.0
candidate_internal_term_leak_rate: 0.0
evaluated_cases: 9
scenario_decomposed_present: true
fallback_safe_router_present: true
bypass_legal_location_present: true
scenario_supported_issue_ids_present: true

python -m traffic_eval.gates.framework_scenario_answer_real_corpus_gate --ci
decision: framework_scenario_answer_real_corpus_pass
evaluated_cases: 5
candidate_required_fact_recall: 1.0
candidate_citation_recall: 1.0
control_required_fact_recall: 0.6
control_citation_recall: 0.6
candidate_latency_p95_ms: ~45 ms

python -m pytest tests/test_framework_scenario_answer_preflight_gate.py tests/test_framework_scenario_candidate_gate.py tests/test_framework_scenario_candidate.py tests/test_retriever_runtime.py tests/test_traffic_rag_runtime_api.py
46 passed

artifact redaction scan over framework_scenario_answer_offline, framework_scenario_answer_preflight, framework_scenario_candidate
violations: []

artifact redaction scan over framework_scenario_answer_real_corpus, framework_scenario_answer_offline, framework_scenario_answer_preflight, framework_scenario_candidate
violations: []

python -m pytest tests/test_answer_generation.py tests/test_framework_scenario_answer_offline_gate.py tests/test_framework_scenario_answer_real_corpus_gate.py tests/test_framework_scenario_answer_preflight_gate.py tests/test_framework_scenario_candidate_gate.py tests/test_framework_scenario_candidate.py tests/test_retriever_runtime.py tests/test_traffic_rag_runtime_api.py
58 passed

python -m traffic_eval.gates.framework_scenario_candidate_gate --ci --max-latency-p95-ms 1000
decision: framework_scenario_candidate_pass
p95 latency: ~76 ms on 2026-07-07 final rerun

graphify update .
No code-graph topology changes detected; outputs left untouched.
```

## Current decision

`framework_scenario_candidate` remains experimental. No production default,
rollback, or canary candidate is changed by this run.

## Known follow-up

Issue-level provenance and support metadata are present and redacted, but
strict issue-level evidence filtering is not enabled yet. The current BM25
index exposed to `run_variant` does not include full source text at merge time,
so any rank/filter-changing per-action evidence alignment should be handled in a
later slice with an explicit source-text merge contract.

WP5 now has three narrow gates: a production-runtime preflight gate, a
fixture-backed offline generator/evaluator gate, and a real-corpus smoke gate.
They prove plumbing, redaction, source-verification fail-closed behavior,
route-decision coverage for decomposed/fallback/bypass cases, exception-count
metadata, validity doc-only bypass, mixed exact-citation-plus-scenario bypass,
multi-issue metadata handoff, and ambiguous fallback redaction. They still do
not claim full semantic answer correctness; a full answer gate still needs a
larger owner-reviewed real-corpus answer gold set, frozen context policy review,
and release approval before any canary or A2-style official decision.
