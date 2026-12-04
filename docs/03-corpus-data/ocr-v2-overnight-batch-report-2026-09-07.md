# Báo cáo OCR v2 — batch đêm 2026-09-07

Batch đã xử lý bốn tài liệu ưu tiên bằng OCR local (không Docker), sau đó rà bằng Gemini 3.1 Pro qua 9Router. Raw OCR được giữ nguyên; candidate sạch là artefact riêng để có thể đối chiếu từng trang.

| Tài liệu | Trang raw | Gemini đã rà | QA candidate | Chunk | Provider token đã ghi nhận | Trạng thái |
|---|---:|---:|---|---:|---:|---|
| TT-79-2024-BCA | 73 | 73/73 | 0 deterministic, 0 control | 386 | 871.701 | Sẵn để test RAG; bảng p57–64 đã chuẩn hóa |
| ND-165-2024 | 76 | 76/76 | 0 deterministic, 0 control | 676 | 839.780 | Sẵn để test RAG; còn biểu mẫu có vài symbol/layout queue |
| ND-168-2024 | 111 | 111/111 | 0 deterministic, 0 control | 1.098 | 1.241.784 | Dùng baseline clean3 đã QA |
| ND-241-2026 | 77 | 76/77 | 4 marker nghi vấn, 0 control | 325 | 890.936* | Candidate đủ 77 trang; p67 giữ nguyên, chờ rà lại |

Tổng batch: 337 trang, 2.485 chunk. Tổng provider-reported tối thiểu 3.844.201 token; ND-241 là lượt tolerant review 76 trang (*không tính lượt standard bị coverage gate chặn). Trích bảng TT-79 p57–64 dùng thêm 49.568 token, kết quả 270 dòng.

## Candidate dùng để test

- [TT-79 cleanup + tables](../../data/laws/preprocessed/_runs/ocr_v2/tt79-gemini-resume-20260907/candidate_gemini_cleanup_v3/TT-79-2024-BCA/TT-79-2024-BCA.md)
- [ND-165 cleanup](../../data/laws/preprocessed/_runs/ocr_v2/nd1652024-ocr-gemini-20260907/candidate_gemini_cleanup_v3/ND-165-2024/ND-165-2024.md)
- [ND-168 baseline clean3](../../data/laws/preprocessed/_runs/ocr_v2/nd168-full-v2-20260906-clean3/candidate_official_consensus/ND-168-2024/ND-168-2024.md)
- [ND-241 cleanup](../../data/laws/preprocessed/_runs/ocr_v2/nd2412026-ocr-gemini-20260907/candidate_gemini_cleanup_v3/ND-241-2026/ND-241-2026.md)

QA JSON tương ứng nằm trong `data/laws/preprocessed/_runs/`: `tt79-qa-cleanup-v3.json`, `nd165-qa-cleanup-v3.json`, `nd168-clean3-qa.json`, `nd241-qa-cleanup-v3.json`.

## Ngoại lệ và quyết định promote

- TT-79 p57 Gemini trả `finish_reason=recitation`; bảng được dựng thành 64 dòng từ bản văn tham chiếu cùng Thông tư và đối chiếu cấu trúc ảnh. Các trang p58–64 nhận đủ 206 dòng từ Gemini vision. Raw page JSON vẫn giữ để audit.
- ND-241 p67 trả patch không khớp substring (`caO Ë† tá»‘c`), nên không tự sửa. Chi tiết nằm ở `rejected_responses.jsonl`; không bỏ trang và không bịa nội dung.
- Các symbol còn lại ở ND-165/ND-241 thuộc biểu mẫu, sơ đồ hoặc bảng; giữ trong review queue, không thay bằng suy đoán.
- Chưa promote vào corpus production. Bước kế tiếp là chạy gold retrieval/answer eval trên bốn candidate; chỉ promote bản đạt ngưỡng và sau khi duyệt ND-241 p67.
