# RF10.4a Owner-Reviewed Gold Run - 2026-07-09

Status: COMPLETED

Decision: `rf10_4_scale_answer_benchmark_pass`

## Scope

The owner-reviewed RF10.4a CSV was applied to the expanded 100-case answer-generation gold set. Rejected derived facts were removed or replaced with fuller source-supported facts, then the 100-case benchmark was rescored with planner v4 unchanged.

No new Gemini calls were required for rescoring. The benchmark runner resume path now refreshes expected facts and evaluation fields when the eval set changes but the prompt hash is unchanged.

## Owner Review Applied

Review input: `data/laws/eval/rf10_4a/gold_review/rf10_4a_derived_gold_review.csv`

- Review rows: `82`
- Changed cases: `3`
- Eligible after review: `100`

Changed cases:

- `framework_scenario_gold_v1::rf1_scenario_red_light_right_turn_signal`
- `retrieval_bm25_hardening_gold_v2_dev_validation::gqv2_dev_gqv2_ret_law_ttatgtdb_tunnel_stop`
- `retrieval_bm25_hardening_gold_v2_dev_validation::gqv2_dev_gqv2_ret_law_ttatgtdb_tunnel_stop__exact__LAW-TTATGTDB-2024::dieu_26::khoan_2::0015`

## Reviewed 100-Case Result

- Cases: `100`
- OK rate: `1.000`
- Citation faithfulness: `1.000`
- Expected citation hit: `0.900`
- Required fact coverage: `0.964`
- Avg latency: `1928.7 ms`
- P95 latency: `2931.4 ms`
- Total tokens: `586026`

Targets:

- Citation faithfulness target `>= 0.97`: met with `1.000`
- Required fact coverage target `>= 0.90`: met with `0.964`

## Artifacts

- Reviewed eval set: `data/laws/eval/rf10_4a/eval_set_reviewed/eval_cases_reviewed.json`
- Owner review apply report: `data/laws/eval/rf10_4a/eval_set_reviewed/owner_review_apply_report.json`
- Reviewed benchmark report: `data/laws/eval/rf10_4a/answer_scale_100_reviewed/rf10_4_scale_answer_benchmark_report.json`
- Reviewed benchmark rows: `data/laws/eval/rf10_4a/answer_scale_100_reviewed/rf10_1_answer_benchmark_results.jsonl`

## Recommendation

Use `eval_cases_reviewed.json` as the RF10.4a reviewed 100-case answer-generation set. Keep planner v4 unchanged for the next benchmark unless targeting the remaining low-coverage cases explicitly.
