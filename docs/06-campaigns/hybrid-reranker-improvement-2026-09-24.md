# Hybrid reranker improvement - 2026-09-24

## Outcome

The local experiment improved retrieval on the original 16-case unseen split by adding an E5 candidate source before the existing ONNX INT8 reranker.

| Variant | MRR@10 | Hit@1 | Hit@5 | All recall@10 |
| --- | ---: | ---: | ---: | ---: |
| Structural + ONNX INT8 | 0.7865 | 0.6875 | 0.9375 | 0.8750 |
| Structural + BM25 + E5 + ONNX INT8 | **0.8958** | **0.8125** | **1.0000** | **1.0000** |

The hybrid candidate pool removed both candidate misses on this split. Three cases still had the correct chunk in ranks 2-3 rather than rank 1:

- current vehicle inspection fee versus superseded fee tables;
- driving with a licence expired for less than one year;
- the effective date of Circular 65/2024/TT-BCA.

## Interpretation guard

The 16 cases were unseen during v1 model training, but they were used to choose the hybrid candidate configuration in this experiment. They are now a development set, not a sealed final test set. A new sealed holdout or grouped cross-validation is required before claiming the v2 gain as an unbiased production result.

The 104-case aggregate also includes 73 training cases and must not be presented as the main generalization score.

## Resource decision

Running multilingual E5-base and ONNX together reached about 2 GB process working set locally. That is unsafe for the 2 vCPU / 2 GB demo VPS after accounting for the API, corpus, OS, and PDF serving.

Therefore:

1. Use E5 locally/offline to mine stronger candidate negatives.
2. Train reranker v2 with those hard negatives.
3. Export and quantize v2 to ONNX INT8.
4. Deploy ONNX-only and retain BM25/structural fallback.

## Reranker v2 bundle

Generated bundle:

- `data/laws/workspace_v2/colab/traffic-rag-reranker-v2/`
- `data/laws/workspace_v2/colab/traffic-rag-reranker-v2.zip`

Training hard negatives increased from 584 (8 per training case) to 876 (12 per training case). The train/validation/test grouping remains based on relevant-chunk signatures to prevent query variants sharing the same positive chunk from crossing splits.

The old test split must be treated as development after this candidate selection. Final acceptance requires a fresh sealed evaluation set.

## v2 training result

Colab v2 training completed successfully. The trainer reported validation MRR `0.8333` and test MRR `0.9375`, with test all-recall `1.0`. After downloading the exported ONNX INT8 artifact and rerunning the hybrid candidate benchmark locally on the same 16 development cases, the runtime measured MRR `0.8385`, Hit@1 `0.7500`, Hit@5 `0.9375`, all-recall `1.0`, p50 `889 ms`, and p95 `1,551 ms`. The difference from the Colab score is expected because the local check evaluates the full runtime candidate list and ONNX export rather than the notebook's compact candidate examples.

## Evidence artifacts

- `data/laws/workspace_v2/eval/hybrid_onnx_reranker_20260924/benchmark.json`
- `data/laws/workspace_v2/eval/onnx_reranker_20260924/langgraph_int8_k20_b4.json`
- `data/laws/workspace_v2/colab/traffic-rag-reranker-v2/bundle/manifest.json`
