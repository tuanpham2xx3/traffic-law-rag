# Báo cáo OCR nhóm PDF dễ 2026-09-06

Ưu tiên PDF có text layer tốt và dùng Gemini `text-only` qua 9Router để giảm tải máy local.

| Candidate | Trang | Điều | Chunk có trang | Rác đã biết | Cảnh báo deterministic |
|---|---:|---:|---:|---:|---:|
| Luật TTATGTĐB phần 2 | 61 | 66 | 651/651 | 0 | 0 |
| Luật TTATGTĐB phần 1 | 21 | 23 | 228/228 | 0 | 0 |
| Luật Đường bộ | 69 | 86 | 755/755 | 0 | 0 |
| TT-13/2025/TT-BCA phần 2 | 12 | 6 | 7/7 | 0 | 0 |
| TT-13/2025/TT-BCA phần 1 | 95 | 16 | 249/249 | 0 | 12 |
| TT-51/2025/TT-BCA | 4 | 2 | 17/17 | 0 | 0 |
| TT-105/2026/TT-BCA | 8 | 6 | 34/34 | 0 | 0 |
| TT-65/2024/TT-BCA | 9 | 11 | 59/59 | 0 | 2 |

Tổng cộng 279 trang và 2.000 chunk. Tổng provider-reported usage là 1.798.402 token, gồm các lượt targeted image review. Các lượt thiếu response đều bị coverage gate chặn và resume chỉ gọi lại trang thiếu.

Các file nằm trong:

- `data/laws/preprocessed/_runs/ocr_v2/easy-native-p2-20260906/`
- `data/laws/preprocessed/_runs/ocr_v2/easy-native-p1-20260906/`
- `data/laws/preprocessed/_runs/ocr_v2/easy-native-law-duongbo-20260906/`
- `data/laws/preprocessed/_runs/ocr_v2/easy-native-tt13-p2-20260906/`
- `data/laws/preprocessed/_runs/ocr_v2/easy-native-tt13-p1-20260906/`
- `data/laws/preprocessed/_runs/ocr_v2/easy-scan-tt51-20260906/`
- `data/laws/preprocessed/_runs/ocr_v2/easy-scan-tt105-20260906/`
- `data/laws/preprocessed/_runs/ocr_v2/easy-scan-tt65-20260906/`

Quyết định: candidate đạt QA kỹ thuật để test RAG, nhưng chưa promote production trước gold retrieval/answer eval.
