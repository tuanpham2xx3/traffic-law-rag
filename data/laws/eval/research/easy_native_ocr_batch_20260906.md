# Easy native OCR batch 2026-09-06

Đã chạy Gemini text-only review qua 9Router cho ba PDF dễ nhất: Luật TTATGTĐB phần 1, phần 2 và Luật Đường bộ.

- Tổng: 151 trang, 1.633 chunk; toàn bộ chunk có provenance trang.
- QA: 0 Unicode control/private-use, 0 mẫu rác đã biết, 0 deterministic issue.
- Token: 738.500 input, 16.893 completion, 755.393 provider-reported total.
- Hai lượt đầu bị thiếu đúng một response và đã hoàn thành khi resume từ cache; coverage cuối 100%.
- Chưa promote production; cần chạy gold retrieval/answer eval trên candidate.

## Batch tiếp theo

- TT-13/2025/TT-BCA phần 2: 12/12 trang, 7 chunk, 0 rác, 0 deterministic issue.
- TT-13/2025/TT-BCA phần 1: 95/95 trang, 249 chunk, 0 rác đã biết; còn 12 cảnh báo marker bảo thủ.
- Gemini xem trực tiếp ảnh trang 82, 90 và 93 để sửa footer bị xoay, ký hiệu kích thước và nhiễu biểu mẫu.
- Tổng mở rộng: 258 trang, 1.889 chunk có provenance, 1.502.038 provider token.

## Nhóm scan ngắn

- TT-51/2025/TT-BCA: 4 trang, 17 chunk, 0 rác và 0 cảnh báo.
- TT-105/2026/TT-BCA: 8 trang, 34 chunk, 0 rác và 0 cảnh báo.
- TT-65/2024/TT-BCA: 9 trang, 59 chunk, 0 rác; còn 2 cảnh báo marker bảo thủ.
- Tổng toàn batch dễ: 279 trang, 2.000 chunk có provenance, 1.798.402 provider token.
