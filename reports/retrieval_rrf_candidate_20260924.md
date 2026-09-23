# Structural + framework RRF candidate (2026-09-24)

## Objective

Improve retrieval over the accepted `bm25_location_locked_structural_completion`
(B3) baseline without regressing the 24-case inspection-fee smoke set. The
sealed holdout was not reopened for tuning.

## Method

- Corpus: `data/laws/workspace_v2/build/candidate/corpus_v1_chunks.jsonl`
- Text mode: `text_only`
- Evaluation: 80 aligned common Gold cases + 24 inspection-fee cases
- Candidate: equal-weight reciprocal-rank fusion (RRF, `k=60`) of B3 and
  `framework_scenario_candidate`
- Rejected alternatives: B3/framework RRF weights 3:1, 2:1, 3:2; one to three
  reserved framework slots; scenario-only adaptive routing; B3/safe-router RRF

## Results

| Metric | B3 baseline | RRF candidate | Change |
| --- | ---: | ---: | ---: |
| Common any relevant @10 | 0.9125 | 0.9500 | +0.0375 |
| Common all relevant @10 | 0.8625 | 0.8625 | 0 |
| Common mean chunk recall @10 | 0.8896 | 0.9104 | +0.0208 |
| Common MRR @10 | 0.7152 | 0.7268 | +0.0116 |
| Fee all relevant @10 | 1.0000 (24/24) | 1.0000 (24/24) | 0 |
| Fee MRR @10 | 0.7313 | 0.7740 | +0.0427 |

The live runtime replay reproduced the offline ranking metrics exactly.

## Runtime cost

Measured through `RuntimeRetriever.retrieve()` on the same machine, including
candidate-pool construction:

| Dataset | B3 avg / p95 | RRF avg / p95 |
| --- | ---: | ---: |
| Common | 217.8 / 555.1 ms | 305.4 / 755.1 ms |
| Fee | 232.1 / 313.8 ms | 250.5 / 493.2 ms |

The optimized implementation runs the framework branch only for fused top-10;
the wider candidate pool is built once from B3 and prefixed with fused rows.

## Decision

Keep `structural_framework_rrf_candidate` available as an experimental
candidate. Do not replace the production default on the 2-vCPU/2-GB VPS yet:
quality improved and the fee gate stayed perfect, but common p95 increased by
about 200 ms. A future promotion requires a paced canary, end-to-end answer
quality verification, and VPS p95/resource observation. The rollback route
remains `bm25_safe_router`.

## Reproduction

```powershell
$env:PYTHONPATH = (Get-Location).Path
py scripts/evaluate_retriever_fusion.py `
  --report data/laws/workspace_v2/eval/retrieval_improvement_20260924/runtime_variant_matrix.json `
  --chunks data/laws/workspace_v2/build/candidate/corpus_v1_chunks.jsonl `
  --out data/laws/workspace_v2/eval/retrieval_improvement_20260924/fusion_matrix_live.json
```
