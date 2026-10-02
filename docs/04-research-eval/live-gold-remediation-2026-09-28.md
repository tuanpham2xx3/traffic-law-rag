# Live Gold remediation — 2026-09-28

## Kết quả

- Target: `https://pl.tuanpq.com/chat` → `https://apipl.tuanpq.com`
- Run: `data/laws/eval/live_playwright_gold/20260928-remediation-baseline-r2`
- Browser suite: 15/15 case được gửi; Playwright pass.
- Terminal: 14/15.
- Fact recall: 61.11%.
- Citation recall: 52.78%.
- Citation precision: 36.39%.
- P50: 2.749 giây.
- P95: 14.257 giây.
- Hard failures: 5.

## Thay đổi đã kiểm chứng

1. Scorer so citation theo legal-unit ổn định thay vì suffix thứ tự chunk phụ
   thuộc từng lần build. Doc ID `LAW-TTATGTDB-2024-P1/P2` được quy về văn bản
   gốc, nhưng Điều/Khoản/Điểm vẫn phải khớp chính xác.
2. Runner Gold giãn request 5 giây và retry có giới hạn cho HTTP 429/503. Case
   cuối không còn mất do rate limit.
3. Ontology dùng boundary match. Cụm `mô tô` không còn đồng thời kích hoạt alias
   `ô tô`; câu kiểm định khí thải được parse thành đúng `xe mô tô`, `xe gắn máy`
   và không cần hỏi lại loại phương tiện trên code local.
4. Full backend regression: 1522/1522 pass.
5. Frontend lint và production build pass.

## Hard failure còn lại trên BE live hiện hành

- Kiểm định khí thải xe máy trên 5 năm: BE live vẫn trả clarification dù câu hỏi
  đã nêu rõ phương tiện.
- So sánh phục hồi điểm GPLX A1/D1: BE live từ chối dù local retrieval lấy đúng
  hai legal unit cần thiết.
- Bảo hiểm bắt buộc: BE live lấy nhầm evidence dừng/đỗ cao tốc.
- Đổi GPLX cho người nước ngoài: BE live trả một quy định thẩm quyền chung thay
  vì fail-closed vì corpus chưa đủ thủ tục cụ thể.

## Trạng thái phát hành

Chưa promote BE. SSH URL Daytona lưu ở phiên trước đã hết hiệu lực và máy chủ
đóng kết nối. Không thay trực tiếp release live khi chưa có SSH mới và chưa chạy
preflight/rollback gate. Khi có SSH mới: tạo immutable candidate từ release live,
áp patch tối thiểu, chạy smoke bốn case trên candidate, rồi mới switch symlink.
