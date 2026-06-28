# Traffic-RAG - Báo cáo hoàn tất Campaign C1 và C2

Ngày hoàn tất: 2026-06-27.

## 1. Phạm vi

- C1 phục hồi research control `bm25_safe_router`.
- C2 thử conservative rerank, giữ rank 1-9 và promote tối đa một chunk.
- Chỉ dùng Dev và Validation. Legacy Test không được dùng.
- Production integration không thuộc hai campaign này.

## 2. C1

Candidate cuối: `calibrated_doc_guard`.

| Metric | Safe router | BM25 reference | C1 candidate |
|---|---:|---:|---:|
| All Recall@10 | 0.655 | 0.736 | 0.759 |
| Mean Chunk Recall@10 | 0.711 | 0.803 | 0.826 |
| Supporting Doc Recall@10 | 0.828 | 0.977 | 0.977 |
| MRR@10 | 0.616 | 0.666 | 0.689 |

Kết quả:

- Zero regression so với safe-router và BM25 reference.
- Deterministic qua ba repetitions.
- P95 tuyệt đối và tỷ lệ so với control đạt sau khi sửa phép đo median.
- Đã freeze top-50 snapshot cho 87 case Dev/Validation.
- Dùng 5/6 variant evaluations.

Quyết định:

`candidate_frozen_pending_fresh_holdout`.

Candidate đạt retrieval gate nghiên cứu nhưng chưa final-promote vì chưa có fresh
holdout thay thế test split đã bị tiêu thụ. Answer/fresh-holdout gate không chạy.

## 3. C2

Post-C1 triage tìm thấy 5 case actionable có expected support trong rank 11-50.
Gate yêu cầu sửa ít nhất 3/5.

| Round | Variants | Best fixed | Regression | Kết quả |
|---|---:|---:|---:|---|
| C2-R1 | 3 | 1/5 | 0 | Fail backlog gate |
| C2-R2 | 2 | 1/5 | 0 | Không cải thiện thêm |

R2 confidence 0.8 còn fail SLA; confidence 0.6 đạt SLA nhưng vẫn chỉ sửa 1 case.
Kill condition hai round liên tiếp không sửa thêm case được kích hoạt.

Quyết định:

`keep_c1_control`. Không chạy C2-R3, không promote reranker.

## 4. Test và log

- Focused C1/C2 tests đã chạy trong từng bước.
- Focused campaign tests: `22 passed`.
- Full test suite: `150 passed`.
- Artifact nằm tại:
  - `data/laws/eval/research/c1_research_control_recovery/`
  - `data/laws/eval/research/c2_conservative_rerank/`
  - `data/laws/eval/research/c1_c2_campaign.log`

## 5. Việc còn thiếu để final promotion

1. Gold owner tạo fresh locked holdout thay cho test split đã tiêu thụ.
2. Chạy C1 candidate trên holdout đúng một lần.
3. Nếu retrieval pass, nối candidate vào answer generator và chạy answer gate.
4. Chỉ sau đó mới mở campaign production integration.
