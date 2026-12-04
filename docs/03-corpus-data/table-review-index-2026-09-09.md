# Tổng hợp bảng để review logic — 2026-09-09

File này là mục lục duy nhất để kiểm tra các vùng bảng trước khi đưa vào corpus. Không cộng các candidate bị reject hoặc các vùng đã xác định là prose/form text giả.

## Tổng quan

- 38 vùng bảng vật lý đã `accepted`.
- Sau khi ghép các bảng nối trang còn 35 bảng logic.
- Sidecar semantic hiện có 210 facts; 1 bảng đã `verified_visual`, 34 bảng vẫn `needs_semantic_review`.
- Theo audit accepted, chỉ có 2 PDF chứa bảng grid hợp lệ: TT-47 (36 vùng/33 bảng logic) và Luật Đường bộ (2 vùng/2 bảng logic).
- Ba vùng giả của TT-13 phần 1 (p.19, p.24, p.86) không nằm trong inventory này.

## File cần mở để review

| Tài liệu | Bảng accepted | Trang bảng | Trạng thái chính |
|---|---:|---|---|
| `TT-47-2024-BGTVT` | 36 vùng / 33 logic | 30, 33, 36–39, 43–44, 49–50, 52–53, 55, 59, 63–65, 68, 70, 75–78, 80 | 32 pending; p.52–53 verified |
| `LAW-DUONGBO-2024` | 2 vùng / 2 logic | 67 | pending semantic |
| `TT-13-2025-BCA-P1` | 0 grid accepted; có semantic form thủ công | 80, 82, 90 | cần kiểm header/hàng form |
| `TT-13-2025-BCA-P2` | 0 grid accepted | — | không có bảng accepted |
| `TT-51-2025-BCA` | 0 grid accepted; có bảng mã biển số thủ công | 4 | kiểm lỗi nguồn STT 16 lặp |
| `TT-65-2024-BCA` | 0 grid accepted; có bảng kết quả form thủ công | 9 | kiểm form/footnote |
| `TT-79-2024-BCA` | 0 grid accepted; có form thủ công | 43, 46 | không coi là bảng luật |
| `TT-105-2026-BCA` | 0 grid accepted; có form thủ công | 7–8 | không coi là bảng luật |
| `ND-241-2026` | 0 grid accepted; có bảng mã tỉnh thủ công | 41 | kiểm từng mã tỉnh |
| `LAW-TTATGTDB-2024-P1`, `LAW-TTATGTDB-2024-P2` | 0 | — | không có bảng accepted |
| `ND-165-2024`, `ND-168-2024`, `ND-238-2026` | 0 | — | không có bảng accepted; vẫn review OCR riêng theo README |

## Inventory 35 bảng logic đã accepted

Sidecar tương ứng nằm tại `data/laws/curation/tables_v1/all_20260907/` với ba file cho mỗi bảng: `.manifest.json`, `.facts.jsonl`, `.semantic.md`.

### TT-47-2024-BGTVT — 33 bảng logic / 36 vùng vật lý

| Table ID | Trang PDF | Facts | Logic cần kiểm |
|---|---:|---:|---|
| `p52-53::t1` | 52–53 | 18 | Form checklist; đã verified visual |
| `p43-44::t1` | 43–44 | 24 | Bảng nối trang; p.43–45 đã dựng lại trong clean output, vẫn đối chiếu ảnh |
| `p63-64::t1` | 63–64 | 23 | Bảng nối trang kỹ thuật; kiểm nested cell |
| `p75-76::t1` | 75–76 | 12 | Bảng nối trang trước/sau cải tạo |
| `p30::t1` | 30 | 1 | Form kỹ thuật; kiểm cột và dòng trống |
| `p30::t2` | 30 | 1 | Form kỹ thuật; kiểm cột và dòng trống |
| `p33::t1` | 33 | 1 | Bảng nhỏ/form |
| `p36::t1` | 36 | 7 | Form/schema; kiểm header và ô trống |
| `p36::t2` | 36 | 11 | Form/schema; kiểm header và ô trống |
| `p37::t1` | 37 | 9 | Form/schema |
| `p38::t1` | 38 | 6 | Form/schema |
| `p38::t2` | 38 | 7 | Form/schema |
| `p38::t3` | 38 | 1 | Bảng nhỏ |
| `p39::t1` | 39 | 11 | Form/bảng; kiểm semantic rewrite |
| `p49::t1` | 49 | 9 | Form/schema |
| `p49::t2` | 49 | 16 | Form/schema |
| `p50::t1` | 50 | 5 | Form/schema |
| `p50::t3` | 50 | 2 | Có nhiều vùng trong crop; kiểm tách bảng |
| `p55::t1` | 55 | 6 | Bảng kỹ thuật; kiểm semantic rewrite |
| `p59::t1` | 59 | 1 | Bảng nhỏ/form |
| `p59::t2` | 59 | 1 | Bảng nhỏ/form |
| `p59::t3` | 59 | 1 | Bảng nhỏ/form |
| `p59::t4` | 59 | 1 | Bảng nhỏ/form |
| `p65::t1` | 65 | 5 | Bảng kỹ thuật |
| `p68::t1` | 68 | 1 | Bảng thông tin xe |
| `p68::t2` | 68 | 1 | Bảng kiểm tra cải tạo |
| `p70::t1` | 70 | 1 | Bảng thông tin xe |
| `p70::t2` | 70 | 1 | Bảng kiểm tra cải tạo |
| `p77::t1` | 77 | 5 | Bảng kỹ thuật |
| `p77::t2` | 77 | 1 | Bảng nhỏ |
| `p78::t1` | 78 | 8 | Bảng kỹ thuật |
| `p80::t1` | 80 | 1 | Form trước/sau cải tạo |
| `p80::t2` | 80 | 9 | Form trước/sau cải tạo |

Trang 43–45 là **một bảng logic**: p.43 có các dòng TT 1–2.2; p.44 có TT 2.3–8.3 và hướng dẫn (1)–(3); p.45 có chú thích (4). Không tách thành ba bảng độc lập khi chunk/index.

### LAW-DUONGBO-2024 — 2 bảng logic / 2 vùng

| Table ID | Trang PDF | Facts | Logic cần kiểm |
|---|---:|---:|---|
| `p67::t1` | 67 | 2 | Bảng phí/lệ phí sửa đổi; kiểm mapping mục–cơ quan |
| `p67::t3` | 67 | 1 | Bảng phí/lệ phí sửa đổi; kiểm dòng tiếp nối |

## Bảng/form semantic thủ công ngoài 38 vùng accepted

Các mục dưới đây có trong file `.clean.md` nhưng không được cộng vào inventory grid 38 vùng; phải gắn là `appendix_kind: non-normative_form` hoặc `manual_semantic_table`, không coi là bảng điều khoản luật.

| Tài liệu | Trang | Nội dung | Cần kiểm |
|---|---:|---|---|
| `TT-13-2025-BCA-P1` | 80, 82, 90 | Bảng biểu mẫu tiếp nhận/phân công dữ liệu | Header, số cột, dòng mẫu trống |
| `TT-51-2025-BCA` | 4 | Bảng ký hiệu biển số tỉnh | PDF gốc in trùng STT 16 cho Khánh Hòa/Lai Châu; không tự sửa |
| `TT-65-2024-BCA` | 9 | Hai bảng kết quả kiểm tra trong biên bản | Marker (2)–(4), chữ ký/con dấu |
| `ND-241-2026` | 41 | Bảng mã số hiệu đường tỉnh | Đối chiếu từng tỉnh và khoảng mã |
| `TT-79-2024-BCA` | 43, 46 | Biểu mẫu ĐKX07/ĐKX09 | Form, checkbox và placeholder; không phải bảng normative |
| `TT-105-2026-BCA` | 7–8 | Biểu mẫu kiểm tra/đơn đề nghị | Trường điền và checkbox |
| `TT-47-2024-BGTVT` | 84 | Giấy chứng nhận/notice song ngữ | Đối chiếu ảnh, không xem là bảng luật |

## Cách review

1. Mở file clean tương ứng và nhảy tới marker `tc_page` trong cột Trang PDF.
2. Mở PDF gốc cùng trang trong `data/laws/preprocessed/clean-gemini-9router-20260908/source_pdfs/`.
3. Kiểm bốn điểm: tên cột, thứ tự TT, giá trị thuộc đúng cột/hàng, và chú thích/nối trang.
4. Với bảng nối trang, review toàn bộ span rồi mới đánh dấu đạt; không đánh giá từng trang riêng.
5. Các bảng `needs_semantic_review` chưa được đưa vào BM25/dense index production. Chỉ promotion sau khi ghi kết quả review vào ledger.

## Artifact liên quan

- Clean corpus: `data/laws/preprocessed/clean-gemini-9router-20260908/`
- Bundle rà rõ từng cột/hàng (tất cả 35 bảng logic): `docs/03-corpus-data/table-review-bundle-2026-09-09.md`. Trong mỗi mục, phần **A2. Dòng semantic** ghi theo dạng `tên cột=giá trị`; ô trống không bị bỏ silently.
- Accepted inventory: `data/laws/curation/tables_v1/all_20260907/table_manifest.jsonl`
- Queue 34 bảng pending: `data/laws/curation/tables_v1/all_20260907/semantic_review_queue.md`
- Báo cáo semantic: `docs/03-corpus-data/table-semantic-all-run-report-2026-09-07.md`
- PDF/table audit chi tiết: `docs/03-corpus-data/table-review-bundle-2026-09-07.md`
