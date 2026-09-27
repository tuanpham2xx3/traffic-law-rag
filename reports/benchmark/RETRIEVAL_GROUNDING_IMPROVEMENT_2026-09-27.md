# Retrieval and grounding improvement — 2026-09-27

## Problem

The previous public Gold150 report counted a completed response with any citation as an outcome pass. Re-scoring by reviewed legal location produced 140/150 grounded answers, with 41 additional partial-citation cases. Retrieval-funnel inspection showed that 9 of the 10 citation misses already contained the reviewed provision in the candidate pool; one TT13 railway-accident case was hidden from top-10 by an incorrect `procedures` topic filter.

## Changes

- Separate transport success from grounded outcome, citation coverage, and required-fact coverage.
- Treat the safe-router topic as a soft preference: interleave routed BM25 with full-corpus BM25 instead of allowing a heuristic topic to remove a strong lexical match.
- Run claim-aware evidence selection for ordinary legal questions, not only RF15 legal-candidate requests.
- For amendment questions, match the referenced old `khoan X / Dieu Y` inside the amending instrument's replacement text before applying a physical article lock to the amending document.
- Keep generation citations restricted to the selector-admitted evidence set.

## Offline results

### Gold140 soft-filter ablation

| Metric | Previous safe router | Soft filter | Delta |
|---|---:|---:|---:|
| Any Hit@10 | 82.14% | 85.71% | +3.57 pp |
| MRR@10 | 0.7256 | 0.7335 | +0.0079 |
| All relevant@10 | 67.14% | 67.14% | 0 |
| Hit regressions | — | 0 | — |

Artifact: `reports/benchmark/retrieval_soft_filter_gold140_2026-09-27.json`.

### Gold150 production funnel

With the local INT8 ONNX reranker and claim-aware selector:

| Stage | Recall |
|---|---:|
| Candidate@50 | 100% |
| Reranker input@20 | 100% |
| Reranked@10 | 100% |
| Selector before final amendment fix | 99.33% (149/150) |
| Re-tested remaining amendment case | 100% (1/1) |

The last failure was not a retrieval miss. The selector treated `Điều 3` as the physical article of Thông tư 51, while the reviewed replacement text is physically under Điều 1 and says it amends khoản 8 and khoản 9 Điều 3. The new rule resolves this using the replacement text, without hardcoding a document or case ID.

Artifacts:

- `reports/benchmark/gold150_retrieval_funnel_soft_filter_reranker_selector_2026-09-27.json`
- `reports/benchmark/gold150_selector_last_case_soft_filter_2026-09-27.json`

## Verification status

- TT13 railway-accident regression: pass.
- Legal selector suite: 35 passed.
- Public benchmark scoring suite: 10 passed.
- Combined relevant suite: 129 passed, one pre-existing RF15 configuration mismatch remains: `test_rf15_red_light_default_branches_keep_car_and_motorcycle_evidence_separate` enables RF15 while the current default keeps legal-candidate mode off, so it is blocked before retrieval.

## Promotion decision

The retrieval and selector changes meet the offline retrieval target. Production promotion still requires a fresh end-to-end Gold150 generation run because the old public responses were generated before these changes. Do not present the offline selector result as final answer accuracy.
