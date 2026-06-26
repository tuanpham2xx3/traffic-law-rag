# Gold Question v2 implementation status

- Status: `gold_v2_approved`
- Dataset version: `2.0`
- Approved at: `2026-06-26`
- Approved by: `Tuan`
- Cases: `120`
- Final validator: pass
- Require-approval validator: pass
- Full tests: `82 passed`

Approved benchmark has been rerun. Decision: keep `bm25_baseline` as the best measured retrieval baseline.

Production retrieval switch note:

- Do not change production/default retrieval in this Gold v2 release task.
- Backlog for later production work: if the app/runtime still uses `bm25_safe_router`, create a separate implementation task to switch to `bm25_baseline` with regression tests and rollback notes.

Phase 6 status:

- Status: `phase6_deterministic_answer_eval_complete`
- Implemented at: `2026-06-26`
- Harness: `research/answer_generation.py`
- Evaluator/report: `research/answer_eval.py`
- Variant: `deterministic_context_baseline`
- Retriever: `bm25_baseline`
- Gold cases evaluated: `120`
- Missing responses: `0`
- Full tests: `86 passed`
- Report directory: `data/laws/eval/research/gold_v2_answer_phase6/`

Next recommended step in the overall plan: triage Phase 6 failures. Use Phase 4 rerank only for cases where the right chunks exist in wider candidates but miss top-10; use Phase 5 graph/validity for missing supporting documents, validity, or cross-reference context; continue Phase 6 prompt/schema work when an LLM adapter is configured.

Phase 6.5 status:

- Status: `phase6_5_failure_triage_complete`
- Implemented at: `2026-06-26`
- Harness: `research/answer_failure_triage.py`
- Gold cases triaged: `120`
- Failed cases triaged: `48`
- Rank depth: `50`
- Final actions:
  - `none`: `87`
  - `fix_context_formatting_or_prompt`: `11`
  - `phase5_graph_validity_candidate`: `9`
  - `gold_case_or_evaluator_review`: `7`
  - `phase4_rerank_candidate`: `6`
- Full tests: `93 passed`
- Report directory: `data/laws/eval/research/gold_v2_answer_phase6_triage/`

Next recommended step in the overall plan after Phase 6.5: prioritize Phase 5 graph/validity. Do not move directly to Phase 7 until Phase 5, Phase 4 rerank, context/prompt, and evaluator/Gold review backlogs are accepted or scheduled.

Phase 5 status:

- Status: `phase5_graph_validity_not_promoted`
- Implemented at: `2026-06-26`
- Harness: `research/phase5_graph_validity.py`
- Helper: `research/graph_validity.py`
- Gold retrieval cases: `105`
- Phase 5 candidate cases: `9`
- Best candidate variant: `bm25_graph_validity_combo`
- Candidate subset improved: `true`
- Full-set gate passed: `false`
- Decision: keep `bm25_baseline`; do not change production/default retrieval.
- Report directory: `data/laws/eval/research/gold_v2_phase5_graph_validity/`

Phase 4 targeted status:

- Status: `phase4_targeted_rerank_not_promoted`
- Implemented at: `2026-06-26`
- Harness: `research/phase4_targeted_rerank.py`
- Gold retrieval cases: `105`
- Phase 4 candidate cases: `6`
- Best candidate variant: `phrase_overlap_rerank`
- Candidate subset improved: `true`
- Full-set gate passed: `false`
- Decision: keep `bm25_baseline`; do not change production/default retrieval.
- Report directory: `data/laws/eval/research/gold_v2_phase4_targeted_rerank/`
- Full tests after Phase 4/5: `103 passed`

Next recommended step in the overall plan after Phase 4/5 research: do not promote retrieval variants. Work remaining backlogs are context/prompt formatting (`11` cases) and evaluator/Gold review (`7` cases), or design a route-gated graph/rerank experiment with a no-regression full Gold v2 gate before Phase 7.
