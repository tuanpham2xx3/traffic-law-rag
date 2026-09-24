# ONNX legal reranker benchmark - 2026-09-24

## Decision

Use the fine-tuned ONNX INT8 cross-encoder for the 2 vCPU / 2 GB RAM demo VPS. Keep reranking behind an environment flag and fall back to the existing BM25 safe router on load, inference, or latency-budget failure.

Production profile:

- candidate retriever: `bm25_safe_router`
- rerank depth: 20
- returned chunks: 10
- batch size: 4
- ONNX Runtime CPU threads: 2
- latency budget: 5,000 ms
- model artifact: `model-int8.onnx` (118 MB)

## Evaluation protocol

- 104 unique reviewed retrieval cases from `runtime_variant_matrix.json`.
- Relevant-chunk signature grouping was used during train/validation/test creation to prevent query variants with the same positive chunk from leaking across splits.
- The runtime benchmark reranked the actual BM25 safe-router candidate pool, not the smaller training-only candidate list.
- Metrics: MRR@10, Hit@1, Hit@5, complete relevant-set recall@10, cold/warm latency, process RSS, and fallback count.

## Results

| Variant | MRR@10 | Hit@1 | Hit@5 | Complete recall@10 | Warm p50 | Peak/ending RSS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| BM25 safe router | 0.7291 | 0.6442 | 0.8365 | 0.8269 | 292 ms | ~143 MB inferred from measured delta |
| ONNX INT8, k=20, batch=4 | 0.8256 | 0.7404 | 0.9519 | 0.8942 | 1,210 ms | ~657 MB inferred from isolated start plus measured delta |
| ONNX INT8, k=20, batch=2 | 0.8137 | 0.7115 | 0.9423 | 0.8942 | 1,019 ms | 628 MB measured |
| ONNX FP32, k=20, batch=2 | 0.8501 | 0.7692 | 0.9519 | 0.8942 | 1,725 ms | 954 MB measured |
| ONNX INT8, k=15, batch=2 | 0.7909 | 0.6827 | 0.9231 | 0.8750 | 781 ms | 628 MB measured |
| LangGraph control, k=20 | 0.7377 | 0.6154 | 0.8750 | 0.8942 | 139 ms | 170 MB measured |
| LangGraph + ONNX INT8, k=20, batch=4 | **0.8566** | **0.7692** | **0.9712** | **0.9423** | 990 ms | 766 MB measured in sequential control/candidate process |

INT8 k=20 batch=4 improves MRR@10 by 0.0965 and complete recall@10 by 0.0673 over the current safe-router baseline, with zero fallback in 104 cases. FP32 gains another 0.0245 MRR over INT8 but costs about 326 MB more memory and around 43% more median latency than INT8 batch=4. That trade-off is unsuitable for the 2 GB VPS.

Batch-dependent INT8 ranking differences are recorded rather than hidden: dynamic quantization produced slightly different rankings between batch sizes 2 and 4. Batch 4 is therefore the sealed demo profile because it performed better on the reviewed set.

The explicit LangGraph flow is `classify -> retrieve -> rerank -> finalize`. Compared with the same LangGraph control without reranking, the ONNX node improves MRR@10 by 0.1189, Hit@1 by 0.1538, Hit@5 by 0.0962, and complete recall@10 by 0.0481. No fallback was observed in 104 cases. This is the preferred local candidate for the next end-to-end answer benchmark.

## Runtime safety

- Reranking is opt-in through `TRAFFIC_RAG_RERANKER_ENABLED`.
- Model load and inference exceptions never replace the original retrieval result.
- Results exceeding the latency budget are discarded and original BM25 order is returned.
- Exception messages are not exposed in response metadata; only the exception class is recorded.
- FP32 and training checkpoints are excluded from the deployment artifact.

## Deployment environment

```env
TRAFFIC_RAG_RERANKER_ENABLED=true
TRAFFIC_RAG_RERANKER_MODEL_PATH=/home/daytona/traffic-rag/models/legal-reranker-int8/model-int8.onnx
TRAFFIC_RAG_RERANKER_CANDIDATE_K=20
TRAFFIC_RAG_RERANKER_BATCH_SIZE=4
TRAFFIC_RAG_RERANKER_MAX_LATENCY_MS=5000
TRAFFIC_RAG_RERANKER_THREADS=2
```

The VPS acceptance run must repeat latency and RSS measurements on the actual Tencent host before making the flag permanent.
