# RF10.4 Scale Answer Benchmark Run - 2026-07-09

Status: COMPLETED / BLOCKED FOR OFFICIAL 100-CASE CLAIM

Decision: `rf10_4_scale_answer_benchmark_blocked`

Retrieval control: `B_parser_only_router_guard`

Model: `gemini-3.1-flash-lite`

Prompt: `gemini_answer_fact_slot_planner_v4`

## Objective

RF10.4 was intended to validate whether the RF10.3 answer-planning gain holds when scaling to 100 answer-generation cases, while tracking coverage, citation faithfulness, latency, token cost, and the RF10.3 regressed case.

## Blocker

The current normalized RF10 eval set does not contain 100 eligible answer-generation cases under the official runner criteria.

- Total normalized eval cases: `338`
- Retrieval rows for control: `334`
- Eligible answer-generation cases: `56`
- Main exclusions: `239` without required facts, `15` expected refusals, `15` without expected citations, `9` retrieval misses, `4` without retrieval rows

Because only `56` cases are eligible, RF10.4 cannot honestly claim a 100-case result yet. The gate writes `missing_requirements.json` and blocks on `min_cases`.

## Partial Scale Result

RF10.4 still ran with `--max-cases 100`; the runner selected all `56` eligible cases.

- Cases: `56`
- OK rate: `1.000`
- Citation faithfulness: `1.000`
- Expected citation hit: `0.911`
- Required fact coverage: `0.927`
- Refusal rate: `0.000`
- Avg latency: `1777.0 ms`
- P95 latency: `2591.8 ms`
- Input tokens: `327385`
- Output tokens: `13225`
- Total tokens: `340610`

The quality targets are met on the 56-case partial scale:

- Citation faithfulness target `>= 0.97`: met with `1.000`
- Required fact coverage target `>= 0.90`: met with `0.927`

## RF10.3 Regression Case

Tracked case: `rag_answer_gold_set::rag_tt79_online_registration_no_vehicle_check`

- RF10.3 coverage: `0.5`
- RF10.4 coverage: `0.5`
- Citation hit: `true` in both
- Citation faithfulness: `true` in both

The case did not regress further in RF10.4. The residual issue is answer completeness: the answer states that online first registration does not require bringing the vehicle for inspection, but omits the full applicability scope and level-2 electronic identity-account requirement.

## Additional RF10.3-to-RF10.4 Regressions

Two intersecting RF10.3 cases regressed in this rerun:

- `rag_answer_gold_set::rag_tt65_motorbike_restore_points`: coverage `1.0 -> 0.75`
- `retrieval_bm25_hardening_gold_v2_dev_validation::gqv2_dev_gqv2_new_dev_002_mortgaged_vehicle_registration_copy`: coverage `1.0 -> 0.0`

This suggests some Gemini answer-generation nondeterminism or prompt sensitivity remains, even with the same prompt and retrieval inputs.

## Artifacts

- Candidate report: `data/laws/eval/rf10_4/answer_scale_100/rf10_1_answer_benchmark_report.json`
- Candidate rows: `data/laws/eval/rf10_4/answer_scale_100/rf10_1_answer_benchmark_results.jsonl`
- RF10.4 gate report: `data/laws/eval/rf10_4/answer_scale_100/rf10_4_scale_answer_benchmark_report.json`
- Missing requirements: `data/laws/eval/rf10_4/answer_scale_100/missing_requirements.json`
- Low-coverage candidate triage: `data/laws/eval/rf10_4/answer_scale_100/low_coverage_cases_candidate.jsonl`
- RF10.3-to-RF10.4 delta: `data/laws/eval/rf10_4/answer_scale_100/rf10_3_to_rf10_4_delta_cases.jsonl`

## Recommendation

Do not label RF10.4 as a completed 100-case benchmark yet. The planner v4 quality signal remains positive on all currently eligible cases, but the benchmark needs at least 44 additional eligible gold cases with required facts and expected citations before the 100-case objective can be satisfied. The next step is RF10.4a eval-set expansion, followed by rerunning the same planner v4 benchmark without changing the prompt.
