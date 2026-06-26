# Traffic-RAG - Báo cáo triển khai và benchmark Gold Question v2

Ngày tổng kết kỹ thuật: 2026-06-24.

## 1. Trạng thái Gold v2

| Hạng mục | Kết quả |
|---|---:|
| Tổng intent | 120 |
| Dev / Validation / Test | 70 / 20 / 30 |
| Answerable / Unanswerable | 105 / 15 |
| Single-hop / Multi-hop / Temporal / Refusal / Adversarial | 50 / 25 / 20 / 15 / 10 |
| Qua schema/chunk integrity | 120/120 |
| Qua A3 Devil's Advocate | 120/120 |
| Qua A4 Source Verification | 120/120 |
| Human Approval | Chưa thực hiện |

Tất cả case hiện ở trạng thái `source_verified`. Dataset mang phiên bản `2.0-rc1`, chưa được gọi là Gold v2.0 final cho tới khi có Human Approval.

## 2. Quy trình chất lượng đã chạy

- Migration 43 legacy case sang schema v2.
- Pilot 20 case, review chéo A3/A4, sửa 12 case và rereview.
- Sinh 77 case mới theo quota, provenance `synthetic-gap-fill`.
- Review chéo độc lập giữa author/reviewer.
- Nhiều vòng sửa cho ambiguity, missing scope, split leakage, OCR/chunk boundary và citation sai.
- Cập nhật validity metadata của ND-168-2024 theo PDF gốc local.
- Toàn bộ review được lưu trong `evals/gold/review-log.yaml`.

## 3. Benchmark retrieval

Benchmark retrieval sử dụng 105 case có `relevant_chunk_ids`; 15 refusal case được dành cho answer/refusal evaluator.

### Baseline tốt nhất

| Variant | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 | Avg ms |
|---|---:|---:|---:|---:|---:|
| `bm25_baseline` | 0.743 | 0.795 | 0.971 | 0.655 | 37.315 |
| `bm25_safe_router` | 0.695 | 0.738 | 0.848 | 0.617 | 13.973 |

`bm25_baseline` là baseline tốt nhất trên Gold v2. Safe router giảm recall đáng kể dù latency thấp hơn.

### Phase 4 có E5

| Variant | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 | Avg ms |
|---|---:|---:|---:|---:|---:|
| `graph_bm25_e5_safe_full_top20` | 0.733 | 0.786 | 0.919 | 0.579 | 195.931 |
| `rerank_bm25_e5_safe_full_top50` | 0.733 | 0.786 | 0.919 | 0.577 | 222.802 |

Phase 4 vẫn vượt `bm25_safe_router`, nhưng không vượt baseline tốt nhất thật sự là `bm25_baseline`.

## 4. Quyết định retrieval

Quyết định kỹ thuật hiện tại:

- Không promote `graph_bm25_e5_safe_full_top20`.
- Đã sửa gate Phase 4 để luôn đưa `bm25_baseline` vào benchmark và chọn baseline tốt nhất thật sự; report mới trả `phase4_passed=false`.
- Chọn/giữ `bm25_baseline` làm mốc retrieval tốt nhất cho Gold v2.
- Nếu production path hiện vẫn dùng `bm25_safe_router`, cần một thay đổi riêng có regression test để chuyển sang plain BM25; không thay ngầm trong research report.

## 5. Artifact

- Dataset: `evals/gold/dev.yaml`, `validation.yaml`, `test.yaml`.
- Schema/taxonomy: `evals/gold/schema-v2.yaml`, `taxonomy.yaml`.
- Review evidence: `evals/gold/review-log.yaml`, `evals/gold/reviews/`.
- Baseline report: `data/laws/eval/research/gold_v2_120_baseline/`.
- Phase 4 report: `data/laws/eval/research/gold_v2_120_phase4_e5/`.
- Cross-report decision: `data/laws/eval/research/gold_v2_decision/`.
- Human-review workbook: `evals/gold/human-approval-workbook.csv`.

## 6. Cổng còn lại

1. Domain Expert điền `decision`, `reviewer`, `notes` trong human approval workbook.
2. Import quyết định bằng `research.gold_v2_human_review`.
3. Chạy validator với `--require-approval`.
4. Answer/citation/refusal benchmark cần response thật từ RAG runtime. Repo hiện chỉ có ingestion/retrieval research, chưa có answer-generation runtime để sinh response này.

Không được tự đánh dấu hai mục trên là pass bằng sub-agent hoặc LLM judge.
