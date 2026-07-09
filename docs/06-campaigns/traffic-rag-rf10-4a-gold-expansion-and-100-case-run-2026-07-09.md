# RF10.4a Gold Expansion and 100-Case Answer Run - 2026-07-09

Status: COMPLETED

Decision: `rf10_4a_100_case_planner_v4_pass`

Retrieval control: `B_parser_only_router_guard`

Model: `gemini-3.1-flash-lite`

Prompt: `gemini_answer_fact_slot_planner_v4`

## Scope

RF10.4a expanded the answer-generation gold set first, then reran the 100-case benchmark with planner v4 unchanged.

The gold expansion is deterministic. It does not use final benchmark answers as gold. It derives missing `expected_required_facts` from existing expected citation chunks, using the corpus chunk text and filtering metadata or heading noise.

## Gold Expansion

Input eval set: `data/laws/eval/rf10/eval_set/eval_cases_normalized.json`

Expanded eval set: `data/laws/eval/rf10_4a/eval_set/eval_cases_expanded.json`

Results:

- Eligible before: `56`
- Eligible after: `100`
- Added required-fact cases: `44`
- Missing requirements: none

## 100-Case Benchmark

The first 100-case run hit provider capacity (`all_keys_exhausted`). The benchmark runner was updated with resume support, then rerun in quota windows until all selected cases completed successfully.

Final result:

- Cases: `100`
- OK rate: `1.000`
- Citation faithfulness: `0.990`
- Expected citation hit: `0.900`
- Required fact coverage: `0.964`
- Refusal rate: `0.000`
- Avg latency: `1928.7 ms`
- P95 latency: `2931.4 ms`
- Input tokens: `561082`
- Output tokens: `24944`
- Total tokens: `586026`

Targets:

- Citation faithfulness target `>= 0.97`: met with `0.990`
- Required fact coverage target `>= 0.90`: met with `0.964`

## Regression Case

Tracked RF10.3 regression case:

`rag_answer_gold_set::rag_tt79_online_registration_no_vehicle_check`

RF10.4a improves it:

- RF10.3 coverage: `0.5`
- RF10.4a coverage: `1.0`
- Citation hit: `true`
- Citation faithfulness: `true`

## Remaining Low-Coverage Cases

RF10.4a leaves three low-coverage cases:

- `retrieval_bm25_hardening_gold_v2_dev_validation::gqv2_dev_gqv2_new_dev_002_mortgaged_vehicle_registration_copy`
- `retrieval_bm25_hardening_gold_v2_dev_validation::gqv2_dev_gqv2_val_vehicle_registration_expired_exchange`
- `retrieval_bm25_hardening_gold_v2_dev_validation::gqv2_dev_gqv2_new_dev_004_tt79_repeals_tt28_article2`

Two intersecting RF10.3 cases regressed in this run:

- `rag_answer_gold_set::rag_tt65_motorbike_restore_points`: coverage `1.0 -> 0.75`
- `retrieval_bm25_hardening_gold_v2_dev_validation::gqv2_dev_gqv2_new_dev_002_mortgaged_vehicle_registration_copy`: coverage `1.0 -> 0.0`

## Artifacts

- Gold expansion report: `data/laws/eval/rf10_4a/eval_set/rf10_4a_gold_expansion_report.json`
- Expanded eval set: `data/laws/eval/rf10_4a/eval_set/eval_cases_expanded.json`
- Gold additions: `data/laws/eval/rf10_4a/eval_set/gold_expansion_additions.json`
- Candidate report: `data/laws/eval/rf10_4a/answer_scale_100/rf10_1_answer_benchmark_report.json`
- Candidate rows: `data/laws/eval/rf10_4a/answer_scale_100/rf10_1_answer_benchmark_results.jsonl`
- Scale gate report: `data/laws/eval/rf10_4a/answer_scale_100/rf10_4_scale_answer_benchmark_report.json`
- Low-coverage triage: `data/laws/eval/rf10_4a/answer_scale_100/low_coverage_cases_candidate.jsonl`

## Recommendation

RF10.4a validates that RF10.3 planner-v4 gains hold at 100 cases after gold expansion. The next step is RF10.5, focused on the three remaining low-coverage cases and the two RF10.3-to-RF10.4a regressions, without changing the main planner v4 path until a targeted fix is justified.
