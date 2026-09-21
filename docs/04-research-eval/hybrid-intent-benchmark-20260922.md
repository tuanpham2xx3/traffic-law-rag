# Đánh giá thử nghiệm Hybrid Intent + Legal RAG — 2026-09-22

## Phạm vi

Chạy `scripts/benchmark_llm_intent_recovery.py` với 20 câu hỏi tự nhiên, model `ag/gemini-3.8-flash-high` qua 9Router. Bộ test gồm câu tiếng lóng, thiếu dữ kiện, nhiều cách diễn đạt hành vi giao thông và câu ngoài phạm vi.

Artifact gốc: `data/laws/workspace_v2/eval/hybrid_intent_benchmark_20260922.json`.

## Kết quả

| Chỉ số | Kết quả |
|---|---:|
| Số câu | 20 |
| Intent đúng | 19/20 (95%) |
| Lỗi | 1/20 |
| Tổng token | 61.737 |
| Latency trung bình | 5,90 giây |
| Latency p95 (20 mẫu) | 6,84 giây |
| Latency thấp nhất | 3,21 giây |
| Latency cao nhất | 31,95 giây |

## Phân tích lỗi

Câu lỗi:

```text
nấu phở như thế nào
```

Kỳ vọng: ngoài phạm vi.  
Kết quả: `malformed_response` — provider không trả JSON hợp lệ, thay vì trả scope `non_traffic`.

Đây là lỗi schema/fallback của tầng intent, không phải lỗi nhận diện intent pháp lý. Cần bổ sung retry có format repair hoặc deterministic fallback: nếu response không parse được thì phân loại an toàn là `uncertain`/`out_of_scope`, không để benchmark ghi nhận lỗi malformed.

## Nhận xét định lượng

- Intent recovery 95% là tín hiệu tốt cho lớp hiểu câu tự nhiên.
- 19 câu pháp luật đều nhận đúng intent kỳ vọng.
- Nhiều câu thiếu phương tiện hoặc thông số được Gemini phát hiện đúng `missing_slots`.
- Câu rõ có thể đi rule-first để tránh latency 3–7 giây.
- Outlier 31,95 giây cho thấy cần timeout riêng cho tầng intent và giới hạn retry/provider rotation.
- Benchmark hiện mới đo intent, chưa chứng minh citation/end-to-end answer correctness; cần chạy tiếp trên BE thật.

## Việc cần sửa trước khi promote

1. Thêm JSON repair/fallback cho response malformed.
2. Tách `scope=non_traffic`, `scope=uncertain` và `recognized_but_unmapped`.
3. Chỉ gọi Gemini tầng intent khi rule parser không đủ tự tin.
4. Đặt timeout/p95 budget cho tầng intent; cache theo query chuẩn hóa.
5. Chạy benchmark end-to-end với retrieval, citation và source verifier.
6. Bổ sung các câu “bốc đầu”, “kẹp ba”, “lạng lách”, “độ pô” vào holdout.

## Kết luận

Kiến trúc hybrid đạt kết quả thử nghiệm ban đầu tốt: 95% intent đúng trên bộ 20 câu. Chưa nên promote toàn bộ traffic vì còn lỗi malformed response ở nhánh ngoài phạm vi và latency outlier. Điều kiện tiếp theo là sửa fallback schema, mở rộng holdout và đo citation precision/end-to-end pass rate.
