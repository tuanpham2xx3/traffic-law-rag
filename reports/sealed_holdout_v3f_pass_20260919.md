# Sealed holdout v3f — official demo certification

Official run đã thực thi đủ 60/60 case qua 9Router, đúng frozen protocol, corpus/vector manifest và model `ag/gemini-3-flash`. Không retry từng case, không API error.

Decision: **PASS_DEMO_CANDIDATE**.

| Metric | Kết quả | Ngưỡng |
|---|---:|---:|
| Any recall@10 | 0.9833 | 0.95 |
| Mean relevant chunk recall@10 | 0.8693 | 0.85 |
| Supporting document recall@10 | 1.0000 | 0.95 |
| Per-group any recall@10 | 0.8333 | 0.80 |
| Citation faithfulness | 1.0000 | 0.98 |
| Expected citation hit | 0.9667 | 0.95 |
| Required-fact coverage | 0.9650 | 0.90 |
| Insufficient-context acknowledgement | 1.0000 | 0.90 |
| Unsupported decisive claims | 0 | 0 |
| Retrieval p95 | 399.67 ms | 500 ms |
| Answer p95 | 4522.97 ms | 20000 ms |
| API error rate | 0.0000 | 0.05 |

Artifacts:

- Frozen bundle: `data/laws/workspace_v2/eval/sealed_holdout_v3f/frozen/`
- Decision: `data/laws/workspace_v2/eval/sealed_holdout_v3f/official-run/decision.json`
- Receipt: `data/laws/workspace_v2/eval/sealed_holdout_v3f/official-run/receipt.json`

## Chốt demo

Có thể dùng cấu hình này để tích hợp demo: hybrid BM25 full + E5-base + structural anchor/children RRF, top-k 10, context 18 chunks × 1200 ký tự, Gemini 3 Flash, temperature 0. Adapter fail-closed khi không có citation hoặc thiếu dữ kiện quyết định.
