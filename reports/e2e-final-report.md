# Báo cáo nghiệm thu E2E demo

Ngày chạy: 2026-10-02

FE: `https://pl.tuanpq.com`

BE: `https://apipl.tuanpq.com`

PDF: `https://pdf.tuanpq.com`

## Kết luận

**PASS** cho phạm vi demo hiện tại.

- Gold live sau hotfix PDF: 15/15 terminal, fact recall 100%, citation recall 100%, citation precision 100%, refusal 3/3, hard failure 0.
- Latency Gold: P50 4,689 giây; P95 10,896 giây.
- Functional Playwright: 2/2 pass.
- Security: không có verification failure; CORS, CSRF, request size, session isolation, XSS và session recovery đều pass.
- Light load: baseline, 2 guest, 5 guest và recovery pass; health sau burst HTTP 200.
- API load 10 guest: 10/10 accepted, 10/10 terminal, không 429; P50 3,066 giây và P95 6,235 giây ở lượt cache ấm. Lượt lạnh đầu tiên đạt 9 completed + 1 clarification pending trong khoảng 93 giây.
- FE local: 126/126 test, lint pass, production build pass.
- BE local: 1.556/1.556 test pass.

Artifact Gold chính: `data/laws/eval/live_playwright_gold/20261002-gold-v61-pdf-final`.

## Thay đổi đã nghiệm thu

- Sửa nhận diện câu so sánh nồng độ cồn để không bị hiểu nhầm thành tốc độ.
- Bổ sung contract đã review cho ngày hiệu lực TT65, phục hồi điểm A1 và đăng ký xe trực tuyến toàn trình.
- Sửa trả lời các case tốc độ 20–35 km/h, xe ưu tiên, khí thải xe máy trên 5 năm, tín hiệu cho vượt và so sánh nồng độ cồn.
- Chuẩn hóa refusal ngoài phạm vi thành trạng thái `refused`.
- Sửa evaluator nhận biết phủ định về hiệu lực và tín hiệu vượt xe.
- Sửa load harness chờ session bootstrap trước lần gửi đầu.
- Thu hẹp citation của câu đăng ký trực tuyến theo đúng điều khoản hỗ trợ; câu single-hop không còn kéo citation ND-165 ngoài ý định.
- Gold harness retry có giới hạn khi trình duyệt không quan sát được phản hồi `/v1/ask` trong 30 giây, đồng thời ghi `askTimeoutRetries` để không che giấu jitter.
- Citation resolver trả URL PDF R2 cùng `#page=N`; PDF phục vụ inline với `application/pdf` và hỗ trợ Range 206.

## Rủi ro còn lại

- Đã kiểm tra 10 guest ở tầng API; vẫn cần soak test dài để đánh giá rò rỉ tài nguyên.
- Live đang chạy runtime v5 có hotfix đã kiểm chứng; code local mới hơn đã được đồng bộ các contract cốt lõi nhưng chưa được promote nguyên khối để tránh khác biệt release.
- Tô vàng chính xác đoạn luật trong PDF chưa được triển khai; hiện đã mở đúng file và đúng trang.
