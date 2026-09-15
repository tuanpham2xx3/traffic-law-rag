# Audit logic số pháp lý trong corpus OCR — 2026-09-09

## Phạm vi

- Rà lại toàn bộ 14 file `.clean.md` trong `data/laws/preprocessed/clean-gemini-9router-20260908`.
- Tổng cộng 719 trang, đối chiếu các thay đổi số với review Gemini qua 9Router và ảnh trang PDF gốc.
- Kiểm tra số hiệu văn bản, Điều/khoản/điểm, số thứ tự, ngày tháng, mã biểu mẫu và số trang bị dính vào văn bản.

## Lỗi logic số đã sửa

- `TT-79-2024-BCA`, p.3: `71. Dữ liệu điện tử` → `7. Dữ liệu điện tử` (số trang 71 dính vào khoản 7).
- `TT-79-2024-BCA`, p.28: bổ sung số khoản bị mất: `khoản 1 Điều 16`.
- `LAW-DUONGBO-2024`, p.67: `QHI5` → `QH15` trong số hiệu Luật 15/2023.
- `ND-241-2026`, p.11–12 và p.35, p.76: chuẩn hóa `Phụ lục III`, `NĐ-CP` và `Phụ lục VII`.
- `TT-47-2024-BGTVT`, p.44, p.59–62: khôi phục chú thích `(4)`, ngày `11`, `lần 1`, tiêu đề Phụ lục XII/XIII và số `15`.
- `TT-13-2025-BCA-P1`, p.49 và p.92: `1 cm x 1 cm` và kích thước thẻ sau `53.08 mm` → `53.98 mm`. Kích thước mặt trước `58.89 mm` được giữ nguyên vì đúng ảnh gốc.
- Các lỗi số đã được xác minh và áp dụng ở các lượt trước trong TT-79: khoản 4 → khoản 1 (p.5), mã `ĐKX01/ĐKX11` (p.30), mục danh sách chữ cái (p.33), năm 2023 (p.35), cùng các số bị OCR thành `I/l/§` trong ND-165, ND-168, ND-238, ND-241, TT-51, TT-65.
- `ND-165-2024`: đã loại các số trang đứng riêng ở đầu trang; p.76 được giữ là trang rỗng có ghi chú, không tự chèn nội dung.

## Kết quả kiểm tra

- Không phát hiện thêm chuỗi `Điều`/khoản có thứ tự bất thường cần sửa trong `ND-165-2024`.
- Các thay đổi số mới chỉ được tự động nhận khi review có độ tin cậy rất cao (`>= 0.99`) và được hỗ trợ bởi ảnh trang; thay đổi số trang, footer và lỗi phụ lục độ tin cậy thấp bị giữ lại để review thủ công.
- `TT-79-2024-BCA`, p.34 có câu `ngày 29 ngày 6 tháng 2024`; ảnh/PDF gốc cũng ghi như vậy nên không tự sửa (cần chủ sở hữu quyết định đây là lỗi gốc hay không).

## Còn cần review thủ công

- Các phụ lục biểu mẫu có số ô trống, mã trường, ký hiệu footer hoặc số bị dính layout; không coi đó là số Điều/khoản cho đến khi đối chiếu ảnh.
- `TT-13-2025-BCA-P1/P2`: còn chuỗi số/mã bị dính trong form (ví dụ `Đề xuất4`, `t6)`, `Engine N0`, `Chassis N0`); đây là trường nhập biểu mẫu, cần review layout riêng.
- `TT-47-2024-BGTVT`: còn một số dòng phụ lục có `?`/layout OCR và ví dụ mã `29060-012345`; PDF gốc cũng thể hiện dạng này nên chưa đủ căn cứ đổi.
- `ND-168-2024`: các tham chiếu điểm bị OCR nghi nhầm ở phần xử phạt cần rà ảnh theo từng trang trước khi đưa vào corpus pháp lý.
- `LAW-TTATGTDB-2024-P1`: còn rủi ro thiếu khoản 4 tại p.4, cần đối chiếu PDF gốc thủ công.
- `ND-241-2026` có một số ký hiệu/footer mờ (ví dụ mã chân trang), giữ nguyên để tránh sửa nhầm nội dung pháp lý.

## QA sau audit

Chạy lại:

```powershell
py -3 scripts/clean_selected_ocr_9router.py
py -3 scripts/qa_clean_9router.py
py -3 -m pytest tests/test_ocr_apply_gemini_cleanup.py -q
```

Kết quả hiện tại: 14/14 tài liệu đủ trang, không còn pipe/table marker rác, ký tự điều khiển hoặc các mẫu rác đã biết; bộ test OCR cleanup đạt 8 passed.
