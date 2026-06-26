# Gold v2 Phase 6 answer evaluation decision

Ngay chay: 2026-06-26.

## Status

- Phase: `6_answer_generation_citation_refusal`
- Dataset: Gold v2 approved, `120` cases
- Generator variant: `deterministic_context_baseline`
- Retriever: `bm25_baseline`
- Top-k: `10`
- Production/default retrieval changed: `no`
- Full tests: `86 passed`

## Artifacts

- Responses: `data/laws/eval/research/gold_v2_answer_phase6/responses.jsonl`
- JSON report: `data/laws/eval/research/gold_v2_answer_phase6/answer_eval_report.json`
- Markdown summary: `data/laws/eval/research/gold_v2_answer_phase6/answer_eval_summary.md`
- CSV cases: `data/laws/eval/research/gold_v2_answer_phase6/answer_eval_cases.csv`
- Failure report: `data/laws/eval/research/gold_v2_answer_phase6/answer_eval_failures.md`

## Overall metrics

| Metric | Value |
|---|---:|
| Gold cases | 120 |
| Evaluated cases | 120 |
| Missing responses | 0 |
| Required fact recall | 0.715 |
| Forbidden claim rate | 0.036 |
| Citation recall | 0.832 |
| Citation precision | 0.875 |
| Refusal accuracy | 0.875 |
| Internal term leak rate | 0.000 |

## Failure buckets

| Bucket | Cases |
|---|---:|
| `missing_fact` | 39 |
| `missing_citation` | 26 |
| `over_refusal` | 15 |
| `forbidden_claim` | 7 |

## Suggested next actions

| Suggested action | Cases |
|---|---:|
| `none` | 72 |
| `phase5_graph_validity_candidate` | 24 |
| `fix_context_formatting_or_prompt` | 10 |
| `gold_case_or_evaluator_review` | 7 |
| `phase4_rerank_candidate` | 7 |

## Interpretation

The implemented baseline is deterministic and intentionally separates retrieval/context coverage from free-form generation. It emits required facts only when their `supported_by` chunks are present in the retrieved top-k context, then sanitizes citations against retrieved chunk ids.

This means failures mostly indicate context coverage or evaluator limitations rather than LLM prompt behavior.

Key observations:

- Refusal cases are handled correctly by the deterministic baseline: refusal accuracy for `reasoning_type=refusal` is `1.000`.
- Internal implementation terms are not leaked: internal term leak rate is `0.000`.
- `over_refusal` cases are answerable cases where no supported fact was available from top-k context; these are retrieval/context candidates.
- Multi-hop citation recall is lower (`0.733`) than single-hop/temporal, and automatic triage marks `24` cases as Phase 5 graph/validity candidates.
- Automatic triage marks `7` cases as Phase 4 rerank candidates.
- Some `forbidden_claim` triggers come from token-overlap evaluation on negated/near-duplicate statements, so they need manual review before treating them as true hallucinations.

## Decision

Phase 6 deterministic answer-evaluation harness is complete.

Do not promote production changes from this run. The next implementation choices should be based on failure triage:

1. Cases where expected chunks are absent from top-10 but appear in wider candidates are Phase 4 rerank candidates.
2. Cases that require additional supporting documents, validity, or cross-reference context are Phase 5 graph/validity candidates.
3. Cases with correct context but poor final wording/citation format should remain Phase 6 prompt/schema/sanitation work.
4. Forbidden-claim bucket should be reviewed because the current deterministic evaluator uses token-overlap matching.
