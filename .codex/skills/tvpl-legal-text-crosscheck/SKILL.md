---
name: tvpl-legal-text-crosscheck
description: Đối chiếu bản OCR văn bản pháp luật Việt Nam với text trên thuvienphapluat.vn, phát hiện marker HTML về sửa đổi/hướng dẫn và truy vết văn bản quan hệ. Dùng khi cần sửa OCR, kiểm tra điều khoản hoặc dựng chuỗi sửa đổi; không dùng TVPL như bằng chứng duy nhất về hiệu lực pháp lý.
---

# TVPL legal text cross-check

## Mục tiêu

Tạo gói đối chiếu có thể kiểm toán giữa bản OCR cục bộ, text web TVPL và nguồn
pháp lý chính thức. Giữ nguyên edition OCR đã pin; sửa chữa phải tạo revision
mới kèm provenance.

## Luồng bắt buộc

1. Đọc `AGENTS.md`, plan/checkpoint và metadata/hash của edition OCR. Không sửa
   corpus, Gold hoặc TRAIN trong bước tra cứu.
2. Xác định văn bản bằng số/ký hiệu, cơ quan, ngày ban hành và tiêu đề. Tìm đúng
   trang `thuvienphapluat.vn/van-ban/...`; tránh bản dịch, bản hợp nhất hoặc văn
   bản có tiêu đề gần giống.
3. Lưu URL, thời điểm truy cập, tiêu đề và HTML/DOM cần thiết. Trích text theo
   Điều/khoản/điểm, không dùng riêng snippet kết quả tìm kiếm. Pin selector,
   `outerHTML` của fragment, HTML hash, ngôn ngữ và loại edition. Ưu tiên anchor
   `a[name="dieu_N"]`, rồi lấy các sibling thuộc Điều đó tới anchor Điều kế;
   loại navigation, tooltip, popup và chrome trang. Nếu DOM không cho ranh giới
   chắc chắn thì lưu fragment thô và để `blocked`, không đoán.
4. Dò anchor có `data-type`, đặc biệt `a[data-type="amend-guidance"]`. Lưu
   `name`, `class`, `data-action`, `data-type`, text và `outerHTML`. Marker chỉ
   là tín hiệu discovery; không tự chứng minh văn bản sửa, nội dung hay hiệu lực.
5. Tìm văn bản sửa đổi/hướng dẫn bằng truy vấn domain kết hợp số văn bản,
   Điều/khoản bị đánh dấu và “sửa đổi, bổ sung”, “thay thế”, “bãi bỏ”, “hướng
   dẫn”. Mở toàn văn văn bản quan hệ và đọc chính điều khoản tạo quan hệ.
6. Xác minh chéo bằng nguồn chính thức như Công báo Chính phủ, cơ sở dữ liệu của
   cơ quan ban hành hoặc PDF ký số. Ghi đúng loại: `amends`, `replaces`, `adds`,
   `repeals`, `guides`, `corrects`, `references` hoặc `unknown`.
7. Đi theo cả hai chiều: từ văn bản gốc tới văn bản quan hệ; từ văn bản sửa đổi
   đọc toàn bộ các điều nó tác động; tiếp tục chuỗi tới khi không còn cạnh mới.
   Cạnh chưa xác minh phải để `blocked`. Dùng queue + visited key
   `(symbol, provision, relation_direction)`, giới hạn độ sâu theo plan và ghi
   mọi query/result/disposition. Dừng chỉ khi queue rỗng; đạt max depth khi queue
   còn phần tử là `blocked`, không phải coverage hoàn chỉnh.
8. So OCR với đúng **edition nguyên gốc**. TVPL có thể là bản đã cập nhật, có
   khoảng trắng lỗi hoặc thiếu bảng/phụ lục; không biến OCR gốc thành bản hiện
   hành một cách âm thầm.
9. Phân loại chênh lệch: `ocr_error_verified`, `web_text_suspect`,
   `edition_difference`, `layout_or_table_unverified` hoặc `blocked`.
10. Xuất report theo [schema artifact](references/artifact-schema.md). Chỉ tạo
    revision OCR mới khi quote, vị trí nguồn và hash đầu vào đều xác minh. Trước
    khi TRAIN, kiểm relation component và Gold-blocked registry.

Đọc [ví dụ ND151 Điều 7](references/nd151-article7-example.md) khi cần phân biệt
quan hệ đã chứng minh với văn bản chỉ sửa cùng một văn bản đích.

## Công cụ

- Dùng web search `site:thuvienphapluat.vn/van-ban` để discovery; mở trang thật
  và kiểm DOM.
- Dùng Playwright/Chrome DevTools khi nội dung hoặc marker render động.
- Với HTML đã lưu, chạy `python scripts/extract_tvpl_markers.py page.html
  --output markers.json`.
- Không vượt paywall. Tooltip trả phí không bắt buộc: marker giúp discovery,
  nội dung sửa đổi lấy từ toàn văn văn bản sửa đổi công khai.

## Gate kết thúc

Chỉ đạt `crosscheck_complete` khi mọi gate trong `completion_gates` đều true:
định danh OCR/trang/hash; DOM fragment/hash; marker inventory; search ledger;
queue quan hệ rỗng; mọi cạnh verified hoặc blocked có lý do; snapshot nguồn
chính thức; diff OCR; Gold/component check; và edition cũ bất biến. Có cạnh hay
queue blocked thì trạng thái chung là `blocked`, không gọi sạch hoặc đầy đủ.
