# Gold-150 generation and citation evaluation — 2026-09-25

## Kết luận

Retrieval sau hardening giữ nguyên chất lượng tối đa trên Gold-150:

| Tầng | Kết quả |
| --- | ---: |
| Candidate@50 | 150/150 (100%) |
| Reranker input@20 | 150/150 (100%) |
| Reranked@10 | 150/150 (100%) |
| Selector | 143/150 (95,33%) |

Full generation chạy qua 9Router/Antigravity với `ag/gemini-3.8-flash-high` trên 132 case đủ contract đánh giá:

| Chỉ số | Kết quả |
| --- | ---: |
| Response/schema OK | 132/132 (100%) |
| Citation faithfulness | 132/132 (100%) |
| Gold citation-any theo lượt gốc | 116/132 (87,88%) |
| Mean required-fact coverage | 96,28% |
| Refusal | 5/132 (3,79%) |
| Latency trung bình | 8,39 giây |
| P95 latency | 21,12 giây |
| Tổng token | 773.991 |
| Input/output token | 575.401 / 198.590 |

`citation faithfulness = 100%` nghĩa là model không đưa citation nằm ngoài context đã cấp. `Gold citation-any = 87,88%` thấp hơn vì một số selector bundle chưa chứa đúng canonical Gold location hoặc model từ chối khi context thiếu; đây không phải hallucinated citation.

## Cải thiện sau full run

- Bundle exhaustive tăng có điều kiện từ 8 lên tối đa 16 chunk; câu thường vẫn giữ giới hạn nhỏ.
- Nhận diện thêm cách hỏi `bao gồm những`, `những thành phần nào`, `các cấu thành nào`.
- Câu `từ khoản X đến khoản Y Điều Z` lấy đủ các khoản trực tiếp từ corpus, không bị location lock nhầm vào khoản đầu tiên.
- Case khoản 23–28 tăng fact coverage từ `0,375` lên `1,0`, không còn refusal.
- Bốn case exhaustive được kiểm tra lại đạt fact coverage `1,0`; một response sai schema đã thành công khi retry.
- Runner generation retry tối đa 2 lần cho lỗi transport/JSON, có trường `attempts` để audit.
- Evaluator canonical hóa location, bỏ phụ thuộc sequence suffix cuối chunk ID.
- Full retrieval regression sau thay đổi vẫn `150/150 -> 150/150 -> 150/150 -> 143/150`, regression 0.

## Trạng thái public/VPS

- `https://apipl.tuanpq.com/health/ready` vẫn ready và warmed.
- Public `/v1/ask` trả `HTTP 429 rate limited`; 5 smoke case đều bị chặn trước RAG, nên không dùng làm số chất lượng.
- SSH URL Daytona hiện đóng kết nối ngay sau handshake, vì vậy chưa thể tạo/promote immutable release mới.
- Release public vẫn là release cũ; các kết quả mới trong báo cáo này là local production-path qua corpus, ONNX reranker và Antigravity.

## Artifact

- Retrieval final: `gold150_retrieval_funnel_generation_completeness_v3_full_2026-09-25.json`
- Generation full: `gold150_generation_full_3_8_flash_high_2026-09-25/`
- Exhaustive targeted: `gold150_exhaustive_generation_v6_2026-09-25/`
- Retry validation: `gold150_exhaustive_generation_retry_v6_2026-09-25/`
- Public 429 evidence: `public_gold150_predeploy_smoke_2026-09-25.json`

## Việc còn lại trước promotion

1. Khôi phục SSH workspace Daytona hoặc cấp SSH endpoint mới.
2. Tạo immutable release từ code hiện tại, giữ release H làm rollback.
3. Chờ/reset public daily limiter, chạy canary trước rồi Gold public có pace.
4. Chỉ promote khi public outcome, citation và latency đạt gate.
