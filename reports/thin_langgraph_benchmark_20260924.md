# Thin LangGraph benchmark (2026-09-24)

## Scope

This experiment uses the real `langgraph.StateGraph` implementation, not the
older state/trace simulation. The graph is deliberately bounded:

`START -> classify -> retrieve -> finalize -> END`

- no agent loop;
- no checkpoint database;
- no Graphiti;
- zero model calls in orchestration;
- out-of-scope requests use `bm25_safe_router`;
- requests already admitted by the upper scope layer use the fixed
  `structural_framework_rrf_candidate` retriever.

LangGraph is pinned to `>=1.2.12,<1.3` in the production dependency group.
The selected version supports Python 3.10+ and is marked production/stable by
the upstream project.

## Evaluation protocol

- Corpus: `data/laws/workspace_v2/build/candidate/corpus_v1_chunks.jsonl`
- Common aligned Gold: 80 cases
- Inspection-fee smoke Gold: 24 cases
- Top-k: 10
- Baseline: `bm25_location_locked_structural_completion`
- No Gemini/Antigravity calls
- The sealed holdout was not reopened for tuning

## Final result (v4)

| Metric | B3 baseline | Thin LangGraph | Change |
| --- | ---: | ---: | ---: |
| Common any relevant @10 | 0.9125 | 0.9500 | +0.0375 |
| Common all relevant @10 | 0.8625 | 0.8625 | 0 |
| Common mean chunk recall @10 | 0.8896 | 0.9104 | +0.0208 |
| Common MRR @10 | 0.7152 | 0.7268 | +0.0116 |
| Common supporting-doc recall @10 | 0.6438 | 0.6438 | 0 |
| Fee all relevant @10 | 1.0000 | 1.0000 | 0 |
| Fee MRR @10 | 0.7313 | 0.7740 | +0.0427 |

Measured Thin LangGraph retrieval latency:

- Common: 184.9 ms average, 404.2 ms p95
- Fee: 123.4 ms average, 244.2 ms p95

These numbers cover graph invocation and top-10 retrieval, not Gemini answer
generation. Model calls at the orchestration layer were exactly zero.

## Rejected iterations

1. Routing low-confidence cases directly to `bm25_safe_router` lost one fee
   case (`23/24`).
2. Mixing safe, validity, B3 and RRF routes based on the current rule parser
   kept fee `24/24` but reduced common all-recall and MRR.
3. The accepted configuration keeps retrieval invariant after the upper layer
   admits a traffic-law query. LangGraph coordinates the flow but does not
   overrule the retriever using a weaker classifier.

## Decision

The implementation is suitable for local/end-to-end canary testing. It should
not replace production at 100% yet. Start with at most 5% traffic on the
2-vCPU/2-GB VPS, retain `bm25_safe_router` as emergency rollback, and observe
answer quality, p95 latency, memory, provider errors and fallback rate.

## Reproduction

```powershell
$env:PYTHONPATH = (Get-Location).Path
py scripts/benchmark_thin_langgraph.py `
  --report data/laws/workspace_v2/eval/retrieval_improvement_20260924/runtime_variant_matrix.json `
  --chunks data/laws/workspace_v2/build/candidate/corpus_v1_chunks.jsonl `
  --out data/laws/workspace_v2/eval/langgraph_thin_20260924/benchmark_v4.json
```

## Upstream references

- LangGraph source and package metadata: https://github.com/langchain-ai/langgraph/tree/main/libs/langgraph
- LangGraph documentation: https://docs.langchain.com/oss/python/langgraph/overview
