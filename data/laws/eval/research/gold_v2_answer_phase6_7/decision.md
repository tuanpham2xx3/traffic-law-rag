# Phase 6.7 Decision

Decision: do not promote retrieval yet.

Rationale:

- Phase 6.7 improved answer-layer metrics and reduced `partial_top10_support` failures from 11 to 5.
- Full Gold v2 answer eval still has 33 failed cases, including 5 Phase 4 rerank candidates and 8 Phase 5 graph/validity candidates.
- The internal evaluator gates are cleaner now: forbidden-claim rate is 0.000, internal term leak rate is 0.000.

Recommended next step:

1. Keep `deterministic_context_expanded_v1` as the Phase 6.7 answer-generation candidate.
2. Review the 5 remaining `partial_top10_support` failures for more targeted context packing or prompt/citation selection changes.
3. Only after the answer-layer residuals are understood, revisit Phase 7 source verification/cache.

Primary artifacts:

- `responses.jsonl`
- `answer_eval_report.json`
- `answer_eval_summary.md`
- `triage_rerun/triage_report.json`
- `triage_rerun/triage_summary.md`
- `partial_support_resolution.md`
