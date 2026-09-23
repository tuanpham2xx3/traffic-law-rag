# Kết quả cải thiện retrieval trước LangGraph — 2026-09-23

## Phạm vi cố định

- Corpus: `corpus-v2-20260923-final`, 19 văn bản quy phạm, 5.612 chunks.
- Release fingerprint: `53194527db6207d552d7c30186be4f08700ed3921418ae4a087c440b56e14f0d`.
- Common Gold: 80 câu; fee/inspection smoke: 24 câu.
- Top-k: 10. Production rollback vẫn là `bm25_safe_router`.

## Phát hiện về tính hợp lệ của phép đo

Gold 80 câu có 4 ID chunk cũ (xuất hiện trong 5 citation) không còn tồn tại sau lần
đánh lại chunk của corpus cuối. Nội dung đích vẫn tồn tại và được đối chiếu theo đúng
văn bản/Điều/khoản/điểm:

- `...dieu_18::khoan_1::0180` → `...::0179`;
- `...dieu_14::khoan_3::0153` → `...::0152`;
- `...dieu_14::khoan_4::0154` → `...::0153`;
- `ND-168...diem_a::1057` → `...::1055`.

Bản Gold gốc không bị sửa. `scripts/remap_gold_to_corpus.py` tạo view đã căn phiên
bản và ghi provenance; mapping nằm trong thư mục kết quả benchmark. Nếu không remap,
4 câu bị chấm fail bất khả thi và làm sai trần metric.

## Ma trận kết quả đã căn phiên bản corpus

| Candidate | Common All R@10 | Chunk R@10 | MRR@10 | Fee All R@10 | Common p95 |
|---|---:|---:|---:|---:|---:|
| B0 text-normalized | 0,8000 | 0,8542 | 0,6855 | 1,0000 | 468 ms |
| B1 + document/location lock | 0,8500 | 0,8854 | 0,7152 | 1,0000 | 238 ms |
| B3 + bounded structural completion | **0,8625** | **0,8896** | **0,7152** | **1,0000** | 293 ms |

B3 sửa 5 ca so với B0 và không làm regress ca pass nào. So với B1, B3 sửa thêm
`gqv2_new_dev_009_registration_submission_channels` nhờ bổ sung đúng sibling trực
tiếp trong cùng khoản; không mở rộng sang văn bản khác.

Ngưỡng gate đều đạt: Common All R@10 ≥ 0,85; chunk recall ≥ 0,88; MRR ≥ 0,70;
fee 24/24; empty-result rate bằng 0.

## Ablation bị loại

### Gemini guarded rewrite (B2)

- 104/104 truy vấn được tạo cache qua `ag/gemini-3.8-flash-high`.
- 89.729 token (39.488 prompt, 50.241 completion).
- Common recall không tăng so với B1; MRR chỉ 0,68760 → 0,68809 trên Gold chưa
  remap, trong khi latency trung bình tăng khoảng 2,5 lần.
- Kết luận: không chạy rewrite Gemini online. Giữ validator/cache làm bằng chứng
  ablation; mọi rewrite tự thêm số pháp lý đều bị loại và fallback nguyên vẹn về B1.

### Multilingual E5-base hybrid

- Cache khớp đúng 5.612 chunks, corpus hash nội bộ `c0355adab35788e0`, thứ tự ID và
  content hash được validator kiểm tra; vector 768 chiều, cache khoảng 16,7 MB.
- Trên Common Gold, B1+E5 RRF không tăng recall, MRR giảm nhẹ 0,6876 → 0,6863;
  latency trung bình tăng 132,7 → 194,0 ms.
- Trên fee suite, MRR tăng 0,7313 → 0,7507 nhưng recall vốn đã 1,0.
- Kết luận: không nạp E5 vào VPS 2-vCPU/2-GB; lợi ích cục bộ không bù RAM và latency.

## Candidate triển khai

- Flag: `RETRIEVER_VARIANT=bm25_location_locked_structural_completion`.
- Luồng: normalized BM25 → khóa văn bản/Điều khi có tham chiếu chắc chắn → fallback
  document/full corpus → chỉ với câu hỏi liệt kê/tổng hợp mới dành tối đa 2 slot cho
  direct sibling cùng văn bản và cùng parent.
- Default vẫn là `bm25_safe_router` cho đến khi chạy shadow/canary backend.
- Không cần model resident, phù hợp VPS 2-2-40 hơn E5 hoặc rewrite online.

## Giới hạn và bước trước LangGraph

- Supporting-document recall của Common Gold còn 0,64375; các câu cần bằng chứng từ
  nhiều văn bản là điểm yếu tiếp theo phù hợp cho graph/orchestration.
- Không mở lại sealed holdout chỉ để tuning vì phải giữ giao thức đánh giá kín. Candidate
  cần chạy shadow/canary trước, sau đó mới dùng lượt holdout chính thức theo protocol.
- PDF/page resolver có unit/production smoke riêng; benchmark này đo retrieval chunk,
  không tuyên bố đã kiểm trực quan lại toàn bộ 104 link PDF.

## Lệnh tái lập chính

```powershell
py -3 -m scripts.remap_gold_to_corpus --gold data/laws/workspace_v2/eval/dev_validation_generalization_v1/gold.yaml --chunks data/laws/workspace_v2/build/candidate/corpus_v1_chunks.jsonl --mapping data/laws/workspace_v2/eval/pre_langgraph_retrieval_20260923/gold_corpus_id_remap.json --out data/laws/workspace_v2/eval/pre_langgraph_retrieval_20260923/gold_aligned.yaml
py -3 -m scripts.benchmark_pre_langgraph_retrieval --chunks data/laws/workspace_v2/build/candidate/corpus_v1_chunks.jsonl --common-gold data/laws/workspace_v2/eval/pre_langgraph_retrieval_20260923/gold_aligned.yaml --fee-gold data/laws/workspace_v2/eval/fee_six_table_smoke_20260923/gold.yaml --out data/laws/workspace_v2/eval/pre_langgraph_retrieval_20260923/phase_b3_structural
```
