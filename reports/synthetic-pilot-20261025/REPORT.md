# Pilot sinh câu hỏi và tự kiểm định

Trạng thái: hoàn thành thử nghiệm; chưa đưa mẫu nào vào train hoặc Gold.

- Snapshot: 5612 chunks; 20 mã tài liệu. Đây là mã tài liệu, không phải số PDF vật lý.
- Kế hoạch: 38 ô, mỗi mã có luật đủ điều kiện 2 ô (direct/natural_language).
- TT-13-2025-BCA-P2 chỉ có biểu mẫu/phụ lục, không có ô luật đủ điều kiện.
- Sinh: 38; qua deterministic: 36; qua judge: 34; cách ly: 4.
- Gọi provider: 20; lỗi request: 0.
- Token provider báo: {"prompt_tokens": 184551, "completion_tokens": 21126, "total_tokens": 205677}.
- BM25 lexical tìm lại đúng source trong Top50: 35/38. Đây là diagnostic, không phải recall benchmark production.
- Câu boilerplate cần loại/giảm ở lượt sau: ['sp_001', 'sp_009', 'sp_031', 'sp_034', 'sp_035'].

## Độ phủ sau lọc

| Mã tài liệu | Đặt trước | Qua tự kiểm định |
|---|---:|---:|
| 08-VBHN-BTC-2023 | 2 | 2 |
| LAW-DUONGBO-2024 | 2 | 2 |
| LAW-TTATGTDB-2024-P1 | 2 | 2 |
| LAW-TTATGTDB-2024-P2 | 2 | 1 |
| ND-165-2024 | 2 | 2 |
| ND-166-2024 | 2 | 2 |
| ND-168-2024 | 2 | 1 |
| ND-238-2026 | 2 | 1 |
| ND-241-2026 | 2 | 2 |
| TT-105-2026-BCA | 2 | 2 |
| TT-11-2024-BGTVT | 2 | 2 |
| TT-13-2025-BCA-P1 | 2 | 2 |
| TT-13-2025-BCA-P2 | 0 | 0 |
| TT-238-2016-TT-BTC | 2 | 1 |
| TT-40-2025-BXD | 2 | 2 |
| TT-47-2024-BGTVT | 2 | 2 |
| TT-51-2025-BCA | 2 | 2 |
| TT-55-2022-TT-BTC | 2 | 2 |
| TT-65-2024-BCA | 2 | 2 |
| TT-79-2024-BCA | 2 | 2 |

## Kết luận và bước tiếp theo

Phân bổ trước bảo đảm số slot theo văn bản, không bảo đảm chất lượng hoặc toàn bộ nội dung. Cần ma trận chủ đề × điều khoản × phương tiện/chủ thể × loại câu × độ khó trước khi mở rộng. Sau lọc phải sinh bù đúng ô còn thiếu; không hạ tiêu chí để làm đẹp số.

Judge dùng cùng Gemini qua cuộc gọi riêng nên có tương quan lỗi; không được xem là chuyên gia pháp lý độc lập. Quote khớp và số có trong nguồn chưa chứng minh đúng quan hệ/ngữ nghĩa. BM25 tìm lại đúng chunk cũng chưa chứng minh đáp án đúng.

Gate trước train: review ngữ nghĩa các mẫu rủi ro, kiểm tra trùng gần nghĩa và leakage với Gold, retrieval bằng cấu hình production, xác minh negative không phải positive, rồi mới cấp trạng thái train-admitted. Không có tuyên bố sạch/đúng 100%.

Artifacts: allocation.json, author-*.json, judge-*.json, deterministic.json, results.json, summary.json, lexical-backcheck.json, coverage-audit.json, review.html.

Lệnh: `py tools/data/pilot_synthetic_questions.py`; `py -m tools.data.report_synthetic_pilot`; `py -m unittest tests.test_synthetic_pilot_validation`.
