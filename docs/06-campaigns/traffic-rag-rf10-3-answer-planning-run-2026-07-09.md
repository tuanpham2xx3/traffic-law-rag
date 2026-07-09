# RF10.3 Answer Planning Run - 2026-07-09

Status: COMPLETED

Decision: `rf10_3_answer_planning_improved`

Retrieval control: `B_parser_only_router_guard`

Model: `gemini-3.1-flash-lite`

Candidate prompt: `gemini_answer_fact_slot_planner_v4`

## Scope

RF10.3 tested a deterministic context fact-slot planner before Gemini answer generation. The planner extracts candidate facts from retrieved context, including amounts, deadlines, effective dates, exceptions, transition rules, conditions, procedures, actor scope, and vehicle scope. These slots are included as an answer coverage checklist, while gold facts remain excluded from the prompt and are used only for evaluation.

## Results

Baseline RF10.1, recomputed with normalized coverage:

- Cases: `50`
- OK rate: `1.000`
- Citation faithfulness: `1.000`
- Expected citation hit: `0.780`
- Mean required fact coverage: `0.793`
- Original reported coverage before normalization: `0.616`

RF10.3 candidate:

- Cases: `50`
- OK rate: `1.000`
- Citation faithfulness: `0.980`
- Expected citation hit: `0.900`
- Mean required fact coverage: `0.950`
- Coverage delta: `+0.157`
- Improved cases: `10`
- Regressed cases: `1`
- Total tokens: `305000`
- Avg latency: `1944.9 ms`
- P95 latency: `3402.8 ms`

## Interpretation

RF10.3 passes the answer-planning gate. The fact-slot planner materially improves required fact coverage while preserving perfect OK rate and keeping citation faithfulness above the gate threshold. The remaining low-coverage set is down to two cases: one answer-omitted-required-fact scenario-validity case and one stale or mismatched expected-citation case.

There is one residual regression: `rag_answer_gold_set::rag_tt79_online_registration_no_vehicle_check` drops from `0.75` to `0.5` required fact coverage, while expected citation hit improves from false to true. This should be tracked before broad scaling, but it does not block RF10.3 because the overall coverage delta is strong and only one case regresses.

## Artifacts

- Candidate report: `data/laws/eval/rf10_3/answer_planning/rf10_1_answer_benchmark_report.json`
- Candidate rows: `data/laws/eval/rf10_3/answer_planning/rf10_1_answer_benchmark_results.jsonl`
- RF10.3 gate report: `data/laws/eval/rf10_3/answer_planning/rf10_3_answer_planning_report.json`
- Low-coverage candidate triage: `data/laws/eval/rf10_3/answer_planning/low_coverage_cases_candidate.jsonl`
- Per-case coverage delta: `data/laws/eval/rf10_3/answer_planning/coverage_delta_cases.jsonl`

## Recommendation

RF10.3 is strong enough to proceed to a larger answer-generation benchmark. Use `B_parser_only_router_guard` plus `gemini_answer_fact_slot_planner_v4` as the RF10.4 candidate/control path, and scale first to 100 cases before going to 200.
