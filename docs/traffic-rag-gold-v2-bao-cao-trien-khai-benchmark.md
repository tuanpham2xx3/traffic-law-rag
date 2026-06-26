# Traffic-RAG - Báo cáo Gold Question v2 approved và benchmark

Ngày chốt: 2026-06-26.

## 1. Trạng thái Gold v2

| Hạng mục | Kết quả |
|---|---:|
| Tổng intent | 120 |
| Dev / Validation / Test | 70 / 20 / 30 |
| Answerable / Unanswerable | 105 / 15 |
| Single-hop / Multi-hop / Temporal / Refusal / Adversarial | 50 / 25 / 20 / 15 / 10 |
| Human Approval | 120/120 |
| Validator `--require-approval` | Pass |
| Full tests | 82 passed |

Gold v2 hiện là bản `2.0` đã được human-approved, trạng thái `gold_v2_approved`.

## 2. Benchmark retrieval approved

Benchmark dùng 105 case có `relevant_chunk_ids`; 15 refusal case dành cho answer/refusal evaluator.

| Variant | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 | Avg ms |
|---|---:|---:|---:|---:|---:|
| `bm25_baseline` | 0.752 | 0.808 | 0.971 | 0.673 | 48.741 |
| `graph_bm25_e5_safe_full_top20` | 0.724 | 0.787 | 0.919 | 0.595 | 261.541 |

## 3. Quyết định retrieval

- Decision: `keep_bm25_baseline`.
- Không promote Phase 4/E5 vì không vượt `bm25_baseline` trên All Recall, Chunk Recall, Doc Recall và MRR.
- Nếu production đang dùng `bm25_safe_router`, cần một thay đổi riêng để chuyển sang `bm25_baseline` kèm regression test.

## 4. Artifact

- Dataset: `evals/gold/dev.yaml`, `validation.yaml`, `test.yaml`.
- Manifest: `evals/gold/manifest.json`.
- Release report: `evals/gold/gold-v2-release-approved.md`.
- Benchmark report: `evals/gold/gold-v2-approved-benchmark.md`.
- Baseline benchmark: `data/laws/eval/research/gold_v2_approved_baseline/`.
- Phase 4 E5 benchmark: `data/laws/eval/research/gold_v2_approved_phase4_e5/`.
- Decision report: `data/laws/eval/research/gold_v2_approved_decision/`.

## 5. Lưu ý

Test split đã được dùng cho quyết định approved này. Trước các vòng tuning/release sau, cần thay hoặc refresh sealed test split để tránh leakage.
