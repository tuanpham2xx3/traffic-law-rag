# Gold v2 Phase 6.6 decision

Date: 2026-06-26

## Status

- Status: `phase6_6_cleanup_complete`
- Context/prompt candidates audited: `11`
- Evaluator/Gold candidates reviewed: `7`
- Gold files changed: `no`
- Production/default retrieval changed: `no`
- Phase 7 ready: `no`

## Implemented

- `research/gold_v2.py`
  - Added local forbidden-claim matching.
  - Added guards for negation/polarity, broad-scope claims, and numeric-unit binding.
- `research/answer_failure_triage.py`
  - `fix_context_formatting_or_prompt` now requires `all_expected_support_top10`.
  - Partial support cases are classified as `partial_top10_support`.
  - Added `partial_top10_support.md` report writer.
- Tests added:
  - `tests/test_gold_v2.py`
  - `tests/test_answer_failure_triage.py`
- Artifacts added:
  - `context_prompt_audit.md/json`
  - `evaluator_gold_review.md/yaml`

## Findings

The 7 forbidden-only failures are evaluator false positives or accepted evaluator artifacts. No real hallucination was found in that group.

The 11 context/prompt candidates were not true prompt-only cases. All 11 have only partial expected support in the packed top-10 context. Several have the missing support at rank 13-20 or in a nearby sibling clause. These should be tracked as context packing/support expansion work, not solved by citation injection or Gold edits.

## Rerun Evidence

Python is available in the normal workspace environment:

- `py -3 --version`: `Python 3.12.10`

Commands run:

```powershell
py -3 -m research.answer_generation --gold evals/gold/dev.yaml evals/gold/validation.yaml evals/gold/test.yaml --variant deterministic_context_baseline --out data/laws/eval/research/gold_v2_answer_phase6_6/responses.jsonl
py -3 -m research.answer_eval --gold evals/gold/dev.yaml evals/gold/validation.yaml evals/gold/test.yaml --responses data/laws/eval/research/gold_v2_answer_phase6_6/responses.jsonl --out data/laws/eval/research/gold_v2_answer_phase6_6/answer_eval_report.json
py -3 -m research.answer_failure_triage --gold evals/gold/dev.yaml evals/gold/validation.yaml evals/gold/test.yaml --report data/laws/eval/research/gold_v2_answer_phase6_6/answer_eval_report.json --chunks data/laws/chunks/corpus_v1_chunks.jsonl --out-dir data/laws/eval/research/gold_v2_answer_phase6_6/triage_rerun --top-k 10 --rank-depth 50
py -3 -m pytest tests/test_gold_v2.py tests/test_answer_failure_triage.py -q
py -3 -m pytest tests/test_answer_generation.py -q
py -3 -m pytest -q
```

Answer eval after Phase 6.6:

| Metric | Value |
|---|---:|
| Gold cases | 120 |
| Evaluated cases | 120 |
| Missing responses | 0 |
| Required fact recall | 0.715 |
| Forbidden claim rate | 0.000 |
| Citation recall | 0.832 |
| Citation precision | 0.875 |
| Refusal accuracy | 0.875 |
| Internal term leak rate | 0.000 |

Phase 6.5 rerun failed action counts:

| Final action | Failed cases |
|---|---:|
| `none` | 15 |
| `partial_top10_support` | 11 |
| `phase4_rerank_candidate` | 6 |
| `phase5_graph_validity_candidate` | 9 |

Tests:

- Focused tests: `28 passed`, `4 passed`
- Full tests: `105 passed`

## Next Decision

Phase 6.6 is complete.

Do not move to Phase 7 yet. The evaluator cleanup is done, but the answer failures now clearly show context packing/support expansion work: 11 `partial_top10_support` cases remain, plus Phase 4 and Phase 5 backlogs. The next implementation decision should be context packing/support expansion vs Phase 5 graph/validity, with Phase 7 after answer-eval internals are no longer blocking.
