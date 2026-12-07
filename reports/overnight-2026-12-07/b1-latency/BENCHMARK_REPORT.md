# Phase 4 Final Acceptance & Load Benchmark Report

- **Generated (UTC):** `2026-12-06T19:42:32+00:00`
- **Corpus:** `data/laws/runtime/corpus/current/corpus_v1_chunks.jsonl`
- **Canonical ONNX Model:** `model-int8.onnx` (`sha256=6e40bc00744e654b3b2fb9aa83200f35c82d548bfc8ffc510d69d453482e0052`)
- **Execution Mode:** Offline deterministic extractive generator (0 paid LLM API calls) + real `RuntimeRetriever`, real CPU `OnnxCrossEncoderReranker`, real P4 `claim_evidence_union`, and real Phase 2 refusal/guard/planner gates.

## 1. Expanded90 Comparison (`v83-Base` vs `v1.0-P4`, n=87 answerable)

| Metric | v83-Base (Reranker ON, P4 OFF) | v1.0-P4 (Reranker ON, P4 + Clause Exp ON) | Delta (P4 - v83) |
|---|---:|---:|---:|
| Unit Recall@5 | 0.8659 | 0.8831 | +0.0172 |
| Unit Recall@10 | 0.8889 | 0.9061 | +0.0172 |
| Unit Recall@20 | 0.8908 | 0.9138 | +0.0230 |
| All-Required-Unit Hit@5 | 0.8046 | 0.8161 | +0.0115 |
| All-Required-Unit Hit@10 | 0.8391 | 0.8506 | +0.0115 |
| All-Required-Unit Hit@20 | 0.8391 | 0.8621 | +0.0230 |
| Unit MRR@10 | 0.8567 | 0.8797 | +0.0230 |
| Unit nDCG@10 | 0.8397 | 0.8555 | +0.0159 |
| Exact Chunk Recall@10 | 0.7950 | 0.8065 | +0.0115 |
| Retrieval+Rerank P50 (ms) | 1422.3931 | 1645.1268 | +222.7337 |
| Retrieval+Rerank P95 (ms) | 2233.7939 | 2751.3444 | +517.5505 |
| Reranker Applied | 87 | 87 | +0 |
| Reranker Fallbacks | 0 | 0 | +0 |

- **P4 multi-claim queries detected on Expanded90:** `9/87`
- **Queries exceeding default 5000ms reranker budget on CPU:** `v83-Base=0`, `v1.0-P4=0` (benchmark used `max_latency_ms=15000.0` to avoid artificial CPU timeout fallbacks).

## 2. Phase 2 Refusal / Clarification / Transition Gates (n=90 Expanded90)

- **Expected Out-of-Scope Refusals Preserved:** `3/3`
- **Answerable Completed:** `87/87` (`100.00%`)
- **Answerable False Refusals:** `0/87` (`0.00%`) — IDs: `[]`
- **Answerable Over-Clarifications:** `0/87` (`0.00%`) — IDs: `[]`
- **Transition `forbidden_claim` False Triggers (TT-79 / GPLX A1):** `0/2`

## 3. Unseen Multi-Claim & Vietnamese Slang Generalization Suite

- **Total Fresh Queries (disjoint from `validation70` & `Expanded90`):** `16`
- **Overall Pass Rate:** `16/16` (`100.00%`)
- **Answerable Completed:** `12/12`
- **Out-of-Scope Refusals Preserved:** `4/4`
- **P4 Multi-Claim Triggered:** `2/16`

## 4. Concurrent Load & Resource Benchmark (`RuntimeRetriever` + ONNX + P4)

| Workers | Requests | Completed | Errors | P50 (ms) | P95 (ms) | Throughput (req/s) | Peak RSS (MB) |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 10 | 10 | 0 | 1672.35 | 2253.21 | 0.614 | 744.87 |
| 5 | 15 | 15 | 0 | 3502.50 | 4868.95 | 1.351 | 1166.94 |
| 10 | 20 | 20 | 0 | 4847.96 | 8543.54 | 1.488 | 1718.84 |
