# Kế hoạch làm sạch bảng, format và xác nhận training-readiness

Ngày: 2026-09-07  
Phạm vi: 14 văn bản nguồn trong `final_candidates_20260907.json`.

## 1. Hiện trạng

- 22 bảng đã được parse thành Markdown trong candidate cuối.
- 14 bảng trong số đó bị đánh dấu medium/high do lệch cột, nội dung trùng hoặc dòng `Diễn giải` tự sinh.
- Pilot ghi nhận 113 cảnh báo `rejected_table` trên 66 trang của 5 file.
- Có 35 warning format/OCR khác: ký tự rác, marker nghi ngờ, heading lặp/thiếu, frontmatter trùng và chunk warning.
- Ví dụ nghiêm trọng: `TT-13-2025-BCA-P1`, PDF trang 19, Markdown dòng 265–267: cùng một câu xuất hiện ở nhiều cột.

Ledger đầy đủ: `docs/03-corpus-data/table-manual-review-all-2026-09-07.md`.

## 2. Nguyên tắc không được phá

1. PDF gốc là nguồn sự thật; Markdown/OCR chỉ là bản dẫn xuất.
2. Không xoá hoặc suy diễn câu luật khi chưa xác nhận được từ PDF.
3. Mọi sửa bảng phải lưu bản trước/sau, trang PDF, người/công cụ sửa và lý do.
4. Gemini chỉ được đề xuất/chỉnh theo text hoặc ảnh trang đã cung cấp; không được tự thêm dữ kiện.
5. Không đưa candidate còn warning high vào index RAG hoặc tập train.

## 3. Luồng xử lý đề xuất

### P0 — Đóng băng và phân loại

- Giữ nguyên PDF, raw extraction và candidate hiện tại.
- Tạo thư mục phiên bản mới: `data/laws/preprocessed/_runs/table_cleanup_20260907/`.
- Không sửa đè `_pilot`/candidate gốc; chỉ tạo `candidate_clean_v1`.
- Dùng ledger để chia mức:
  - **High:** duplicated cells, fragmented/boundary cells, wide sparse, bad character.
  - **Medium:** too few rows/columns, OCR marker nghi ngờ, auto-explanation.
  - **Low:** warning cấu trúc có thể hợp lệ (preamble, heading lặp do chia phần).

### P1 — Sửa tất định (không gọi LLM)

- Xóa header/footer Công báo lặp, số trang và frontmatter trùng.
- Chuẩn hóa UTF-8, newline và metadata.
- Bỏ dòng `Diễn giải` do parser sinh nếu nó chỉ lặp lại phép ánh xạ ô; giữ chú thích pháp lý thật.
- Không sửa nội dung ô chỉ bằng regex nếu có nguy cơ mất số, đơn vị, khoản/điểm.

### P2 — Đối chiếu và dựng lại bảng

Với từng record trong ledger:

1. Mở đúng PDF gốc theo trang.
2. Xác định ranh giới bảng, số cột, header nhiều tầng và ô gộp.
3. Dựng lại Markdown chuẩn:
   - một hàng header rõ ràng;
   - cột giữ đúng thứ tự PDF;
   - ô xuống dòng dùng `<br>` hoặc câu liên tục;
   - bảng quá rộng được tách theo nhóm cột nhưng phải giữ khóa dòng.
4. Tạo thêm bản text tuyến tính cho truy hồi, giữ nguyên số thứ tự và đơn vị.
5. Nếu không đọc chắc ô nào: đánh dấu `[REVIEW_REQUIRED: page N, row R, col C]`, không đoán.

### P3 — Gemini qua 9Router (chỉ review có kiểm soát)

- Gửi từng trang/bảng high hoặc medium kèm ảnh PDF và text OCR hiện tại.
- Yêu cầu đầu ra JSON gồm: `corrected_markdown`, `uncertain_cells`, `deleted_artifacts`, `evidence_notes`.
- Gemini không được thay đổi số hiệu văn bản, số tiền, tốc độ, ngày tháng, khoản/điểm nếu không có bằng chứng trực tiếp.
- Chỉ chấp nhận bản sửa khi diff kiểm tra được và không phát sinh token mới ngoài PDF.
- Lưu request/response/hash trong cache 9Router để tái lập, không gửi cả tài liệu nếu chỉ cần một bảng.

### P4 — Gate chất lượng sau làm sạch

Chạy tự động trên từng candidate_clean:

- 100% page marker đúng thứ tự, không thiếu/trùng.
- UTF-8 hợp lệ; không `?` metadata, U+FFFD, control character, mojibake.
- Không còn `CÔNG BÁO/Số` dạng header/footer trong thân text.
- Không còn dòng `Diễn giải` trùng do parser.
- Mỗi bảng có shape ổn định; không duplicated cell content; không fragmented/boundary warning.
- Số điều/khoản/điểm và số liệu quan trọng không giảm so với candidate gốc.
- Chạy lại chunking/BM25 và kiểm tra citation page.

### P5 — Gold review và phát hành

- Người review thủ công ký xác nhận các record high; medium chỉ được miễn khi có bằng chứng PDF rõ.
- Xuất `table_cleanup_review_20260907.jsonl` và báo cáo Markdown.
- Cập nhật `final_candidates_*.json` chỉ sau khi gate pass.
- Re-chunk/re-embed sau cùng; tăng version corpus (không trộn chunk cũ và mới).
- Chạy lại gold questions, table questions và citation checks trước demo/product.

## 4. Tiêu chí đạt để đưa vào RAG/train

### Bắt buộc

- Không còn warning high chưa xử lý.
- Không còn lỗi encoding hoặc page furniture.
- Bảng được xác nhận bằng PDF hoặc gắn `REVIEW_REQUIRED` rõ ràng và bị loại khỏi index.
- Citation trỏ đúng văn bản và trang.

### Nên đạt

- Warning medium còn lại = 0 hoặc có lý do chấp nhận ghi trong ledger.
- Recall trên bộ câu hỏi bảng không giảm so với candidate hiện tại.
- Không có answer dùng nhầm bảng chưa xác nhận.

## 5. Thứ tự ưu tiên thực thi

1. `TT-13-2025-BCA-P1`: trang 19, 24, 86 và các trang pilot high 24–26, 31, 49–50, 80–94.
2. `TT-13-2025-BCA-P2`: trang 5 và các trang pilot 2, 5–7, 9–10.
3. `TT-47-2024-BGTVT`: candidate high/medium trang 42, 43, 55, 65, 68, 70, 75, 76; pilot high 32, 33, 35, 38, 50–51, 60–63, 66, 72–73, 80.
4. `LAW-TTATGTDB-2024` phần 1/2: các trang pilot rejected trong ledger.
5. Các file còn lại: xử lý warning format/OCR và chạy gate.

## 6. Trạng thái hiện tại

- Đã có inventory tự động và ledger đầy đủ.
- Đã sửa page furniture Công báo và metadata UTF-8.
- Chưa coi các bảng high là sạch để train; cần đối chiếu PDF theo thứ tự ưu tiên trên.
- Test pipeline hiện tại: `58 passed`.
