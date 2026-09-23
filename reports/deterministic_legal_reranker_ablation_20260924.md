# Deterministic legal reranker ablation (2026-09-24)

## Hypothesis

Reorder only the existing top-10 results using deterministic legal features:
lexical overlap, adjacent phrase overlap, explicit legal location, numeric
constraints and vehicle type. Because membership is unchanged, recall metrics
and the 24/24 fee gate are preserved by construction.

## Protocol

- Input retriever: `structural_framework_rrf_candidate`
- Common aligned Gold: 80 cases
- Inspection-fee smoke Gold: 24 cases
- No model/API calls
- Five increasingly rank-locked configurations plus three more aggressive
  configurations
- Sealed holdout not opened

## Result

| Variant | Common MRR@10 | Fee MRR@10 | Decision |
| --- | ---: | ---: | --- |
| No rerank | 0.72684 | 0.77396 | Control |
| Rank locked 10 | 0.72661 | 0.77546 | Reject |
| Rank locked 5 | 0.72647 | 0.77679 | Reject |
| Rank locked 3 | 0.72661 | 0.77968 | Reject |
| Conservative | 0.72215 | 0.77996 | Reject |
| Balanced | 0.71947 | 0.78690 | Reject |
| Semantic | 0.69551 | 0.77500 | Reject |

Reranking added roughly 10-16 ms p95. All membership-based recall values and
fee coverage remained unchanged, but no preset improved common MRR.

## Decision

Do not integrate this reranker into the LangGraph production path. The result
is useful negative evidence: shallow lexical/legal features duplicate signals
already present in BM25/RRF and occasionally move a correct first result down.
The accepted runtime remains the thin LangGraph plus the unmodified RRF
candidate.

The next justified MRR experiment is a multilingual cross-encoder on a frozen
development split, followed by the same zero-regression gates. It must be
benchmarked for memory and p95 on the 2-vCPU/2-GB VPS before any canary.

## Reproduction

```powershell
$env:PYTHONPATH = (Get-Location).Path
py scripts/benchmark_legal_reranker.py `
  --report data/laws/workspace_v2/eval/retrieval_improvement_20260924/runtime_variant_matrix.json `
  --chunks data/laws/workspace_v2/build/candidate/corpus_v1_chunks.jsonl `
  --out data/laws/workspace_v2/eval/legal_reranker_20260924/preset_matrix_v4.json
```
