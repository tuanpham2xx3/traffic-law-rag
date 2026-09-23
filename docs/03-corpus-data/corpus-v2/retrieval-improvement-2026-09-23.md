# Retrieval improvement — 2026-09-23

## Quyết định

Đưa `bm25_text_normalized` thành biến thể runtime đã qua benchmark để chạy canary bằng `RETRIEVER_VARIANT=bm25_text_normalized`. Chưa thay hằng mặc định vì các gate rollout hiện yêu cầu `bm25_safe_router` là production default/rollback. Biến thể mới:

- lập chỉ mục trên trường `text` thuần để giảm nhiễu metadata;
- chuẩn hoá truy vấn tiếng Việt trước khi xếp hạng;
- giữ `bm25_safe_router` làm mặc định và rollback;
- không thay đổi corpus đã đóng băng hoặc fingerprint của release.

## Kết quả benchmark

| Bộ kiểm thử | Cấu hình | All Recall@10 | Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---|---:|---:|---:|---:|
| Common Gold 76 | BM25 cũ (`enriched_text_lite::base`) | 0.78947 | 0.82895 | 0.65789 | 0.66714 |
| Common Gold 76 | **Mới (`text_only::normalized_rerank`)** | **0.78947** | **0.85307** | **0.67105** | **0.68300** |
| Phí/đăng kiểm 24 | safe-router đang dùng | 0.91667 | 0.91667 | 1.00000 | 0.73482 |
| Phí/đăng kiểm 24 | BM25 full cũ (`enriched_text_lite::base`) | 0.87500 | 0.87500 | 0.95833 | 0.69315 |
| Phí/đăng kiểm 24 | **Mới (`text_only::normalized_rerank`)** | **1.00000** | **1.00000** | **1.00000** | 0.73130 |

So với BM25 full cũ trên Common Gold, cấu hình mới không làm giảm All Recall@10, tăng chunk recall 2,41 điểm phần trăm, doc recall 1,32 điểm phần trăm và MRR 1,59 điểm phần trăm. Trên bộ phí/đăng kiểm, nó tìm đủ 24/24 câu.

## Các hướng đã thử nhưng loại

- Rerank lexical/phrase Phase 4: All Recall@10 giảm từ 0.789 xuống 0.697.
- Graph/validity expansion Phase 5: All Recall@10 tốt nhất chỉ 0.684, không sửa được case fail nào theo gate.
- RRF giữa các trường text: không vượt cấu hình đơn và làm giảm recall ở bộ phí.
- `enriched_text_lite::normalized_rerank`: MRR Common Gold cao hơn, nhưng bộ phí chỉ đạt 21/24; không chọn vì kém ổn định theo miền mới bổ sung.

## Bằng chứng và tái lập

- Script: `scripts/benchmark_bm25_strategy_matrix.py`
- Common Gold: `data/laws/workspace_v2/eval/retrieval_improvement_20260923/bm25_strategy_matrix.json`
- Phí/đăng kiểm: `data/laws/workspace_v2/eval/retrieval_improvement_20260923/bm25_strategy_matrix_fee.json`
- Corpus: 5.612 chunks, 19 văn bản quy phạm, fingerprint release giữ nguyên.

## Giới hạn

All Recall@10 của Common Gold chưa tăng vì phần còn thiếu chủ yếu là câu đa chứng cứ cần lấy đủ nhiều chunk cùng điều/văn bản. Những thử nghiệm tự mở rộng láng giềng hiện làm giảm precision/recall tổng thể nên chưa promote thành mặc định. Bước cải thiện tiếp theo phải dùng tập dev/holdout tách biệt và đánh giá answer-grounding, không thêm luật đặc thù theo từng câu Gold.
