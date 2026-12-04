# Sửa false-refusal cho truy vấn “bốc đầu xe máy”

Ngày nghiệm thu: 2026-10-03  
Release BE: `rag-v67-wheelie-contract`

## Nguyên nhân

Hồ sơ bằng chứng `one_wheel_motorcycle` trước đây chỉ đưa khoản tịch thu phương
tiện vào context. Khi người dùng hỏi bằng tiếng lóng “bốc đầu xe máy phạt mấy”,
provider đánh giá context chưa đủ để kết luận toàn bộ hậu quả pháp lý, trả về
`provider_empty_citations`; RF15 sau đó fail-closed bằng
`rf15_single_leaf_provenance_failed`.

## Cách sửa

- Nhận diện hẹp các cách nói tự nhiên về xe mô tô/xe gắn máy chạy bằng một bánh.
- Dùng reviewed contract đã đối chiếu nguồn cho trường hợp này.
- Trả đủ hai hậu quả: tịch thu phương tiện và tước GPLX 22–24 tháng.
- Gắn đúng hai nguồn:
  - `ND-168-2024::dieu_7::khoan_11::diem_b::0214`
  - `ND-168-2024::dieu_7::khoan_12::diem_c::0218`
- Nâng Playwright reload test từ “chấp nhận mọi terminal state” thành bắt buộc
  `completed`, đúng reviewed contract và đúng hai citation.

Nguồn Chính phủ dùng để kiểm tra độc lập:
<https://xaydungchinhsach.chinhphu.vn/toan-van-nghi-dinh-168-2024-nd-cp-quy-dinh-xu-phat-vi-pham-hanh-chinh-ve-trat-tu-atgt-duong-bo-119241231164556785.htm>

Lưu ý: corpus local cũ `data/laws/runtime/corpus/current` còn bản OCR trước đây
đánh số/chia khoản sai. Production đang dùng corpus
`corpus-v2-20260926-validity-v10-new`; hai citation trên đều resolve thành công,
cùng trỏ PDF nguồn trang 21. Không dùng chunk ordinal của corpus local cũ để
phản biện nội dung pháp lý của release production.

## Kết quả nghiệm thu

- Live query: `completed`, `source_verdict=passed`, đủ 2 citation.
- Citation resolver: 2/2 nguồn resolve, PDF trang 21.
- Playwright functional live: 2/2 pass.
- Backend regression: 1622/1622 pass.
- Gold pinned live: 15/15 terminal; fact recall 1,00; citation recall 1,00;
  citation precision 1,00; refusal đúng 3/3; hard failure 0.
- Latency Gold: P50 5,361 giây; P95 12,756 giây.

Artifact Gold:
`data/laws/eval/live_playwright_gold/20261003-v67-wheelie/gold-summary.json`.

