# Gói review semantic bảng — 2026-09-09

> Một file để rà trước khi đưa facts vào embedding/index. Đây là candidate review-only; không thay thế production corpus.

## Tổng quan

- Bảng logic: **59**; facts: **587**; form/schema: **16**.
- Bảng còn pending từ sidecar cũ: **34**; fact pending: **192**.
- Sidecar tổng hợp: `data/laws/curation/tables_v1/all_20260909`.
- Fact mới ngoài TT-47 được gắn `verified_manual_source`; form rỗng chỉ có một schema fact, không bịa giá trị.
- Dấu hiệu cần chú ý: TT-51 có STT 16 lặp trong nguồn gốc; hãy đối chiếu PDF trước khi promote.

## Mục lục

| # | Table ID | Văn bản | Trang | Facts | Trạng thái |
|---:|---|---|---:|---:|---|
| 1 | [LAW-DUONGBO-2024::p67::t1](#law-duongbo-2024-p67-t1) | LAW-DUONGBO-2024 | 67 | 2 | `needs_semantic_review` |
| 2 | [LAW-DUONGBO-2024::p67::t3](#law-duongbo-2024-p67-t3) | LAW-DUONGBO-2024 | 67 | 1 | `needs_semantic_review` |
| 3 | [ND-241-2026::p32::t1](#nd-241-2026-p32-t1) | ND-241-2026 | 32 | 4 | `verified_manual_source` |
| 4 | [ND-241-2026::p41::t1](#nd-241-2026-p41-t1) | ND-241-2026 | 41 | 34 | `verified_manual_source` |
| 5 | [ND-241-2026::p42::t1](#nd-241-2026-p42-t1) | ND-241-2026 | 42 | 5 | `verified_manual_source` |
| 6 | [ND-241-2026::p54::t1](#nd-241-2026-p54-t1) | ND-241-2026 | 54 | 2 | `verified_manual_source` |
| 7 | [ND-241-2026::p59::t1](#nd-241-2026-p59-t1) | ND-241-2026 | 59 | 2 | `verified_manual_source` |
| 8 | [ND-241-2026::p65::t1](#nd-241-2026-p65-t1) | ND-241-2026 | 65 | 4 | `verified_manual_source` |
| 9 | [TT-105-2026-BCA::p8::t1](#tt-105-2026-bca-p8-t1) | TT-105-2026-BCA | 8 | 1 | `verified_manual_source` |
| 10 | [TT-13-2025-BCA-P1::p31::t1](#tt-13-2025-bca-p1-p31-t1) | TT-13-2025-BCA-P1 | 31 | 1 | `verified_manual_source` |
| 11 | [TT-13-2025-BCA-P1::p80::t1](#tt-13-2025-bca-p1-p80-t1) | TT-13-2025-BCA-P1 | 80 | 1 | `verified_manual_source` |
| 12 | [TT-13-2025-BCA-P1::p82::t1](#tt-13-2025-bca-p1-p82-t1) | TT-13-2025-BCA-P1 | 82 | 1 | `verified_manual_source` |
| 13 | [TT-13-2025-BCA-P1::p90::t1](#tt-13-2025-bca-p1-p90-t1) | TT-13-2025-BCA-P1 | 90 | 1 | `verified_manual_source` |
| 14 | [TT-13-2025-BCA-P2::p2::t1](#tt-13-2025-bca-p2-p2-t1) | TT-13-2025-BCA-P2 | 2 | 6 | `verified_manual_source` |
| 15 | [TT-47-2024-BGTVT::p30::t1](#tt-47-2024-bgtvt-p30-t1) | TT-47-2024-BGTVT | 30 | 1 | `needs_semantic_review` |
| 16 | [TT-47-2024-BGTVT::p30::t2](#tt-47-2024-bgtvt-p30-t2) | TT-47-2024-BGTVT | 30 | 1 | `needs_semantic_review` |
| 17 | [TT-47-2024-BGTVT::p33::t1](#tt-47-2024-bgtvt-p33-t1) | TT-47-2024-BGTVT | 33 | 1 | `needs_semantic_review` |
| 18 | [TT-47-2024-BGTVT::p36::t1](#tt-47-2024-bgtvt-p36-t1) | TT-47-2024-BGTVT | 36 | 7 | `needs_semantic_review` |
| 19 | [TT-47-2024-BGTVT::p36::t2](#tt-47-2024-bgtvt-p36-t2) | TT-47-2024-BGTVT | 36 | 11 | `needs_semantic_review` |
| 20 | [TT-47-2024-BGTVT::p37::t1](#tt-47-2024-bgtvt-p37-t1) | TT-47-2024-BGTVT | 37 | 9 | `needs_semantic_review` |
| 21 | [TT-47-2024-BGTVT::p38::t1](#tt-47-2024-bgtvt-p38-t1) | TT-47-2024-BGTVT | 38 | 6 | `needs_semantic_review` |
| 22 | [TT-47-2024-BGTVT::p38::t2](#tt-47-2024-bgtvt-p38-t2) | TT-47-2024-BGTVT | 38 | 7 | `needs_semantic_review` |
| 23 | [TT-47-2024-BGTVT::p38::t3](#tt-47-2024-bgtvt-p38-t3) | TT-47-2024-BGTVT | 38 | 1 | `needs_semantic_review` |
| 24 | [TT-47-2024-BGTVT::p39::t1](#tt-47-2024-bgtvt-p39-t1) | TT-47-2024-BGTVT | 39 | 11 | `needs_semantic_review` |
| 25 | [TT-47-2024-BGTVT::p43-44::t1](#tt-47-2024-bgtvt-p43-44-t1) | TT-47-2024-BGTVT | 43–44 | 24 | `needs_semantic_review` |
| 26 | [TT-47-2024-BGTVT::p49::t1](#tt-47-2024-bgtvt-p49-t1) | TT-47-2024-BGTVT | 49 | 9 | `needs_semantic_review` |
| 27 | [TT-47-2024-BGTVT::p49::t2](#tt-47-2024-bgtvt-p49-t2) | TT-47-2024-BGTVT | 49 | 16 | `needs_semantic_review` |
| 28 | [TT-47-2024-BGTVT::p50::t1](#tt-47-2024-bgtvt-p50-t1) | TT-47-2024-BGTVT | 50 | 5 | `needs_semantic_review` |
| 29 | [TT-47-2024-BGTVT::p50::t3](#tt-47-2024-bgtvt-p50-t3) | TT-47-2024-BGTVT | 50 | 2 | `needs_semantic_review` |
| 30 | [TT-47-2024-BGTVT::p52-53::t1](#tt-47-2024-bgtvt-p52-53-t1) | TT-47-2024-BGTVT | 52–53 | 18 | `verified_visual` |
| 31 | [TT-47-2024-BGTVT::p55::t1](#tt-47-2024-bgtvt-p55-t1) | TT-47-2024-BGTVT | 55 | 6 | `needs_semantic_review` |
| 32 | [TT-47-2024-BGTVT::p59::t1](#tt-47-2024-bgtvt-p59-t1) | TT-47-2024-BGTVT | 59 | 1 | `needs_semantic_review` |
| 33 | [TT-47-2024-BGTVT::p59::t2](#tt-47-2024-bgtvt-p59-t2) | TT-47-2024-BGTVT | 59 | 1 | `needs_semantic_review` |
| 34 | [TT-47-2024-BGTVT::p59::t3](#tt-47-2024-bgtvt-p59-t3) | TT-47-2024-BGTVT | 59 | 1 | `needs_semantic_review` |
| 35 | [TT-47-2024-BGTVT::p59::t4](#tt-47-2024-bgtvt-p59-t4) | TT-47-2024-BGTVT | 59 | 1 | `needs_semantic_review` |
| 36 | [TT-47-2024-BGTVT::p63-64::t1](#tt-47-2024-bgtvt-p63-64-t1) | TT-47-2024-BGTVT | 63–64 | 23 | `needs_semantic_review` |
| 37 | [TT-47-2024-BGTVT::p65::t1](#tt-47-2024-bgtvt-p65-t1) | TT-47-2024-BGTVT | 65 | 5 | `needs_semantic_review` |
| 38 | [TT-47-2024-BGTVT::p68::t1](#tt-47-2024-bgtvt-p68-t1) | TT-47-2024-BGTVT | 68 | 1 | `needs_semantic_review` |
| 39 | [TT-47-2024-BGTVT::p68::t2](#tt-47-2024-bgtvt-p68-t2) | TT-47-2024-BGTVT | 68 | 1 | `needs_semantic_review` |
| 40 | [TT-47-2024-BGTVT::p70::t1](#tt-47-2024-bgtvt-p70-t1) | TT-47-2024-BGTVT | 70 | 1 | `needs_semantic_review` |
| 41 | [TT-47-2024-BGTVT::p70::t2](#tt-47-2024-bgtvt-p70-t2) | TT-47-2024-BGTVT | 70 | 1 | `needs_semantic_review` |
| 42 | [TT-47-2024-BGTVT::p75-76::t1](#tt-47-2024-bgtvt-p75-76-t1) | TT-47-2024-BGTVT | 75–76 | 12 | `needs_semantic_review` |
| 43 | [TT-47-2024-BGTVT::p77::t1](#tt-47-2024-bgtvt-p77-t1) | TT-47-2024-BGTVT | 77 | 5 | `needs_semantic_review` |
| 44 | [TT-47-2024-BGTVT::p77::t2](#tt-47-2024-bgtvt-p77-t2) | TT-47-2024-BGTVT | 77 | 1 | `needs_semantic_review` |
| 45 | [TT-47-2024-BGTVT::p78::t1](#tt-47-2024-bgtvt-p78-t1) | TT-47-2024-BGTVT | 78 | 8 | `needs_semantic_review` |
| 46 | [TT-47-2024-BGTVT::p80::t1](#tt-47-2024-bgtvt-p80-t1) | TT-47-2024-BGTVT | 80 | 1 | `needs_semantic_review` |
| 47 | [TT-47-2024-BGTVT::p80::t2](#tt-47-2024-bgtvt-p80-t2) | TT-47-2024-BGTVT | 80 | 9 | `needs_semantic_review` |
| 48 | [TT-51-2025-BCA::p4::t1](#tt-51-2025-bca-p4-t1) | TT-51-2025-BCA | 4 | 35 | `verified_manual_source` |
| 49 | [TT-65-2024-BCA::p9::t1](#tt-65-2024-bca-p9-t1) | TT-65-2024-BCA | 9 | 1 | `verified_manual_source` |
| 50 | [TT-65-2024-BCA::p9::t2](#tt-65-2024-bca-p9-t2) | TT-65-2024-BCA | 9 | 1 | `verified_manual_source` |
| 51 | [TT-79-2024-BCA::p56::t1](#tt-79-2024-bca-p56-t1) | TT-79-2024-BCA | 56 | 8 | `verified_manual_source` |
| 52 | [TT-79-2024-BCA::p57::t1](#tt-79-2024-bca-p57-t1) | TT-79-2024-BCA | 57 | 64 | `verified_manual_source` |
| 53 | [TT-79-2024-BCA::p58::t1](#tt-79-2024-bca-p58-t1) | TT-79-2024-BCA | 58 | 29 | `verified_manual_source` |
| 54 | [TT-79-2024-BCA::p59::t1](#tt-79-2024-bca-p59-t1) | TT-79-2024-BCA | 59 | 34 | `verified_manual_source` |
| 55 | [TT-79-2024-BCA::p60::t1](#tt-79-2024-bca-p60-t1) | TT-79-2024-BCA | 60 | 34 | `verified_manual_source` |
| 56 | [TT-79-2024-BCA::p61::t1](#tt-79-2024-bca-p61-t1) | TT-79-2024-BCA | 61 | 34 | `verified_manual_source` |
| 57 | [TT-79-2024-BCA::p62::t1](#tt-79-2024-bca-p62-t1) | TT-79-2024-BCA | 62 | 34 | `verified_manual_source` |
| 58 | [TT-79-2024-BCA::p63::t1](#tt-79-2024-bca-p63-t1) | TT-79-2024-BCA | 63 | 34 | `verified_manual_source` |
| 59 | [TT-79-2024-BCA::p64::t1](#tt-79-2024-bca-p64-t1) | TT-79-2024-BCA | 64 | 7 | `verified_manual_source` |

---

## 1. LAW-DUONGBO-2024::p67::t1

- Văn bản: `LAW-DUONGBO-2024`; PDF trang: `67`; loại: `generic_table`; trạng thái: `needs_semantic_review`.
- Source hash: `sha256:7a7f9fcf83a01d59061c6f5de5b35e99fa0ff5a617d8e07d362927e2d31926a0`.

### Bảng chuẩn hóa đối chiếu PDF

| Mã mục | Nội dung/quy định | Cơ quan/văn bản |
| --- | --- | --- |
| 1.1 | Phí sử dụng đường bộ thu qua đầu phương tiện đối với xe ô tô | Chính phủ |
| 1.1a | Phí sử dụng đường bộ cao tốc đối với phương tiện lưu thông trên đường bộ cao tốc thuộc sở hữu toàn dân do Nhà nước đại diện chủ sở hữu và trực tiếp quản lý, khai thác | Chính phủ đối với đường bộ cao tốc do Bộ Giao thông vận tải quản lý; Hội đồng nhân dân cấp tỉnh đối với đường bộ cao tốc do địa phương quản lý |

### Facts / schema dùng cho embedding

- **LAW-DUONGBO-2024::p67::t1::1.1** [needs_semantic_review] — Trong LAW-DUONGBO-2024, bảng tại PDF trang 67–67: Hàng 1.1 xác định Phí sử dụng đường bộ thu qua đầu phương tiện đối với xe ô tô; Cơ quan/văn bản: Chính phủ.  
  - Nguồn: trang 67; ô nguồn: Cơ quan/văn bản: Chính phủ; Mã mục: 1.1; Nội dung/quy định: Phí sử dụng đường bộ thu qua đầu phương tiện đối với xe ô tô
- **LAW-DUONGBO-2024::p67::t1::1.1a** [needs_semantic_review] — Trong LAW-DUONGBO-2024, bảng tại PDF trang 67–67: Hàng 1.1a xác định 1.1a; Nội dung/quy định: Phí sử dụng đường bộ cao tốc đối với phương tiện lưu thông trên đường bộ cao tốc thuộc sở hữu toàn dân do Nhà nước đại diện chủ sở hữu và trực tiếp quản lý, khai thác; Cơ quan/văn bản: Chính phủ đối với đường bộ cao tốc do Bộ Giao thông vận tải quản lý; Hội đồng nhân dân cấp tỉnh đối với đường bộ cao tốc do địa phương quản lý.  
  - Nguồn: trang 67; ô nguồn: Cơ quan/văn bản: Chính phủ đối với đường bộ cao tốc do Bộ Giao thông vận tải quản lý; Hội đồng nhân dân cấp tỉnh đối với đường bộ cao tốc do địa phương quản lý; Mã mục: 1.1a; Nội dung/quy định: Phí sử dụng đường bộ cao tốc đối với phương tiện lưu thông trên đường bộ cao tốc thuộc sở hữu toàn dân do Nhà nước đại diện chủ sở hữu và trực tiếp quản lý, khai thác

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 2. LAW-DUONGBO-2024::p67::t3

- Văn bản: `LAW-DUONGBO-2024`; PDF trang: `67`; loại: `generic_table`; trạng thái: `needs_semantic_review`.
- Source hash: `sha256:b24aa892b8ced71c49568295958c7a19ae2cef02b0ad7a901cfaf21623dd1da4`.

### Bảng chuẩn hóa đối chiếu PDF

| STT | TÊN QUY HOẠCH | VĂN BẢN QUY ĐỊNH |
| --- | --- | --- |
| STT | TÊN QUY HOẠCH | VĂN BẢN QUY ĐỊNH |
| 23 | Quy hoạch kết cấu hạ tầng đường bộ | Luật Đường bộ số 35/2024/QH15 |

### Facts / schema dùng cho embedding

- **LAW-DUONGBO-2024::p67::t3::23** [needs_semantic_review] — Trong LAW-DUONGBO-2024, bảng tại PDF trang 67–67: Hàng 23 xác định Quy hoạch kết cấu hạ tầng đường bộ; VĂN BẢN QUY ĐỊNH: Luật Đường bộ số 35/2024/QH15.  
  - Nguồn: trang 67; ô nguồn: STT: 23; TÊN QUY HOẠCH: Quy hoạch kết cấu hạ tầng đường bộ; VĂN BẢN QUY ĐỊNH: Luật Đường bộ số 35/2024/QH15

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 3. ND-241-2026::p32::t1

- Văn bản: `ND-241-2026`; PDF trang: `32`; loại: `form_catalog`; trạng thái: `verified_manual_source`.
- Source hash: `sha256:87a131de9851781633b2d61ab71b6092a01fe19e84acf07eb6cc99894123a7c0`.

### Bảng chuẩn hóa đối chiếu PDF

| Mẫu số | Mô tả |
| --- | --- |
| 01 | Tờ trình về việc đề nghị giao Ủy ban nhân dân cấp tỉnh quản lý tuyến, đoạn tuyến quốc lộ. |
| 02 | Quyết định về việc giao Ủy ban nhân dân cấp tỉnh quản lý tuyến, đoạn tuyến quốc lộ. |
| 03 | Tờ trình về việc đề nghị điều chỉnh loại đường theo cấp quản lý. |
| 04 | Quyết định về việc điều chỉnh loại đường theo cấp quản lý. |

### Facts / schema dùng cho embedding

- **ND-241-2026::p32::t1::01** [verified_manual_source] — Danh mục biểu mẫu Phụ lục I: Mẫu số: 01; Mô tả: Tờ trình về việc đề nghị giao Ủy ban nhân dân cấp tỉnh quản lý tuyến, đoạn tuyến quốc lộ..  
  - Nguồn: trang 32; ô nguồn: Mô tả: Tờ trình về việc đề nghị giao Ủy ban nhân dân cấp tỉnh quản lý tuyến, đoạn tuyến quốc lộ.; Mẫu số: 01
- **ND-241-2026::p32::t1::02** [verified_manual_source] — Danh mục biểu mẫu Phụ lục I: Mẫu số: 02; Mô tả: Quyết định về việc giao Ủy ban nhân dân cấp tỉnh quản lý tuyến, đoạn tuyến quốc lộ..  
  - Nguồn: trang 32; ô nguồn: Mô tả: Quyết định về việc giao Ủy ban nhân dân cấp tỉnh quản lý tuyến, đoạn tuyến quốc lộ.; Mẫu số: 02
- **ND-241-2026::p32::t1::03** [verified_manual_source] — Danh mục biểu mẫu Phụ lục I: Mẫu số: 03; Mô tả: Tờ trình về việc đề nghị điều chỉnh loại đường theo cấp quản lý..  
  - Nguồn: trang 32; ô nguồn: Mô tả: Tờ trình về việc đề nghị điều chỉnh loại đường theo cấp quản lý.; Mẫu số: 03
- **ND-241-2026::p32::t1::04** [verified_manual_source] — Danh mục biểu mẫu Phụ lục I: Mẫu số: 04; Mô tả: Quyết định về việc điều chỉnh loại đường theo cấp quản lý..  
  - Nguồn: trang 32; ô nguồn: Mô tả: Quyết định về việc điều chỉnh loại đường theo cấp quản lý.; Mẫu số: 04

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 4. ND-241-2026::p41::t1

- Văn bản: `ND-241-2026`; PDF trang: `41`; loại: `code_directory`; trạng thái: `verified_manual_source`.
- Source hash: `sha256:6265df7bbcc5181afa3ea22b27cc9799ab1dc34151edf021a44df0b29dd4cf99`.

### Bảng chuẩn hóa đối chiếu PDF

| TT | Địa phương | Số hiệu |
| --- | --- | --- |
| 1 | Tỉnh Sơn La | 101–125 |
| 2 | Tỉnh Lai Châu | 126–138 |
| 3 | Tỉnh Điện Biên | 139–150 |
| 4 | Tỉnh Lào Cai | 151–175 |
| 5 | Tỉnh Tuyên Quang | 176–199 |
| 6 | Tỉnh Cao Bằng | 201–225 |
| 7 | Tỉnh Lạng Sơn | 226–250 |
| 8 | Tỉnh Thái Nguyên | 251–275 |
| 9 | Tỉnh Bắc Ninh | 276–299 |
| 10 | Tỉnh Phú Thọ | 301–325, 431–450 |
| 11 | Tỉnh Quảng Ninh | 326–350 |
| 12 | Thành phố Hải Phòng | 351–375, 388–399 |
| 13 | Tỉnh Hưng Yên | 376–387, 451–475 |
| 14 | Thành phố Hà Nội | 401–430 |
| 15 | Tỉnh Ninh Bình | 476–499 |
| 16 | Tỉnh Thanh Hóa | 501–530 |
| 17 | Tỉnh Nghệ An | 531–545 |
| 18 | Tỉnh Hà Tĩnh | 546–557 |
| 19 | Tỉnh Quảng Trị | 558–588 |
| 20 | Thành phố Huế | 589–599 |
| 21 | Thành phố Đà Nẵng | 601–620 |
| 22 | Tỉnh Quảng Ngãi | 621–628, 671–680 |
| 23 | Tỉnh Khánh Hòa | 651–660, 701–710 |
| 24 | Tỉnh Gia Lai | 629–640, 661–670 |
| 25 | Tỉnh Đắk Lắk | 641–650, 687–699 |
| 26 | Tỉnh Lâm Đồng | 681–686, 711–740 |
| 27 | Tỉnh Đồng Nai | 751–780 |
| 28 | Tỉnh Tây Ninh | 781–799, 816–840 |
| 29 | Thành phố Hồ Chí Minh | 741–750, 801–815, 991–999 |
| 30 | Tỉnh Đồng Tháp | 841–880 |
| 31 | Tỉnh Vĩnh Long | 881–915 |
| 32 | Thành phố Cần Thơ | 916–940 |
| 33 | Tỉnh An Giang | 941–975 |
| 34 | Tỉnh Cà Mau | 976–990 |

### Facts / schema dùng cho embedding

- **ND-241-2026::p41::t1::1** [verified_manual_source] — Bảng mã số hiệu đường tỉnh: TT: 1; Địa phương: Tỉnh Sơn La; Số hiệu: 101–125.  
  - Nguồn: trang 41; ô nguồn: Số hiệu: 101–125; TT: 1; Địa phương: Tỉnh Sơn La
- **ND-241-2026::p41::t1::2** [verified_manual_source] — Bảng mã số hiệu đường tỉnh: TT: 2; Địa phương: Tỉnh Lai Châu; Số hiệu: 126–138.  
  - Nguồn: trang 41; ô nguồn: Số hiệu: 126–138; TT: 2; Địa phương: Tỉnh Lai Châu
- **ND-241-2026::p41::t1::3** [verified_manual_source] — Bảng mã số hiệu đường tỉnh: TT: 3; Địa phương: Tỉnh Điện Biên; Số hiệu: 139–150.  
  - Nguồn: trang 41; ô nguồn: Số hiệu: 139–150; TT: 3; Địa phương: Tỉnh Điện Biên
- **ND-241-2026::p41::t1::4** [verified_manual_source] — Bảng mã số hiệu đường tỉnh: TT: 4; Địa phương: Tỉnh Lào Cai; Số hiệu: 151–175.  
  - Nguồn: trang 41; ô nguồn: Số hiệu: 151–175; TT: 4; Địa phương: Tỉnh Lào Cai
- **ND-241-2026::p41::t1::5** [verified_manual_source] — Bảng mã số hiệu đường tỉnh: TT: 5; Địa phương: Tỉnh Tuyên Quang; Số hiệu: 176–199.  
  - Nguồn: trang 41; ô nguồn: Số hiệu: 176–199; TT: 5; Địa phương: Tỉnh Tuyên Quang
- **ND-241-2026::p41::t1::6** [verified_manual_source] — Bảng mã số hiệu đường tỉnh: TT: 6; Địa phương: Tỉnh Cao Bằng; Số hiệu: 201–225.  
  - Nguồn: trang 41; ô nguồn: Số hiệu: 201–225; TT: 6; Địa phương: Tỉnh Cao Bằng
- **ND-241-2026::p41::t1::7** [verified_manual_source] — Bảng mã số hiệu đường tỉnh: TT: 7; Địa phương: Tỉnh Lạng Sơn; Số hiệu: 226–250.  
  - Nguồn: trang 41; ô nguồn: Số hiệu: 226–250; TT: 7; Địa phương: Tỉnh Lạng Sơn
- **ND-241-2026::p41::t1::8** [verified_manual_source] — Bảng mã số hiệu đường tỉnh: TT: 8; Địa phương: Tỉnh Thái Nguyên; Số hiệu: 251–275.  
  - Nguồn: trang 41; ô nguồn: Số hiệu: 251–275; TT: 8; Địa phương: Tỉnh Thái Nguyên
- **ND-241-2026::p41::t1::9** [verified_manual_source] — Bảng mã số hiệu đường tỉnh: TT: 9; Địa phương: Tỉnh Bắc Ninh; Số hiệu: 276–299.  
  - Nguồn: trang 41; ô nguồn: Số hiệu: 276–299; TT: 9; Địa phương: Tỉnh Bắc Ninh
- **ND-241-2026::p41::t1::10** [verified_manual_source] — Bảng mã số hiệu đường tỉnh: TT: 10; Địa phương: Tỉnh Phú Thọ; Số hiệu: 301–325, 431–450.  
  - Nguồn: trang 41; ô nguồn: Số hiệu: 301–325, 431–450; TT: 10; Địa phương: Tỉnh Phú Thọ
- **ND-241-2026::p41::t1::11** [verified_manual_source] — Bảng mã số hiệu đường tỉnh: TT: 11; Địa phương: Tỉnh Quảng Ninh; Số hiệu: 326–350.  
  - Nguồn: trang 41; ô nguồn: Số hiệu: 326–350; TT: 11; Địa phương: Tỉnh Quảng Ninh
- **ND-241-2026::p41::t1::12** [verified_manual_source] — Bảng mã số hiệu đường tỉnh: TT: 12; Địa phương: Thành phố Hải Phòng; Số hiệu: 351–375, 388–399.  
  - Nguồn: trang 41; ô nguồn: Số hiệu: 351–375, 388–399; TT: 12; Địa phương: Thành phố Hải Phòng
- **ND-241-2026::p41::t1::13** [verified_manual_source] — Bảng mã số hiệu đường tỉnh: TT: 13; Địa phương: Tỉnh Hưng Yên; Số hiệu: 376–387, 451–475.  
  - Nguồn: trang 41; ô nguồn: Số hiệu: 376–387, 451–475; TT: 13; Địa phương: Tỉnh Hưng Yên
- **ND-241-2026::p41::t1::14** [verified_manual_source] — Bảng mã số hiệu đường tỉnh: TT: 14; Địa phương: Thành phố Hà Nội; Số hiệu: 401–430.  
  - Nguồn: trang 41; ô nguồn: Số hiệu: 401–430; TT: 14; Địa phương: Thành phố Hà Nội
- **ND-241-2026::p41::t1::15** [verified_manual_source] — Bảng mã số hiệu đường tỉnh: TT: 15; Địa phương: Tỉnh Ninh Bình; Số hiệu: 476–499.  
  - Nguồn: trang 41; ô nguồn: Số hiệu: 476–499; TT: 15; Địa phương: Tỉnh Ninh Bình
- **ND-241-2026::p41::t1::16** [verified_manual_source] — Bảng mã số hiệu đường tỉnh: TT: 16; Địa phương: Tỉnh Thanh Hóa; Số hiệu: 501–530.  
  - Nguồn: trang 41; ô nguồn: Số hiệu: 501–530; TT: 16; Địa phương: Tỉnh Thanh Hóa
- **ND-241-2026::p41::t1::17** [verified_manual_source] — Bảng mã số hiệu đường tỉnh: TT: 17; Địa phương: Tỉnh Nghệ An; Số hiệu: 531–545.  
  - Nguồn: trang 41; ô nguồn: Số hiệu: 531–545; TT: 17; Địa phương: Tỉnh Nghệ An
- **ND-241-2026::p41::t1::18** [verified_manual_source] — Bảng mã số hiệu đường tỉnh: TT: 18; Địa phương: Tỉnh Hà Tĩnh; Số hiệu: 546–557.  
  - Nguồn: trang 41; ô nguồn: Số hiệu: 546–557; TT: 18; Địa phương: Tỉnh Hà Tĩnh
- **ND-241-2026::p41::t1::19** [verified_manual_source] — Bảng mã số hiệu đường tỉnh: TT: 19; Địa phương: Tỉnh Quảng Trị; Số hiệu: 558–588.  
  - Nguồn: trang 41; ô nguồn: Số hiệu: 558–588; TT: 19; Địa phương: Tỉnh Quảng Trị
- **ND-241-2026::p41::t1::20** [verified_manual_source] — Bảng mã số hiệu đường tỉnh: TT: 20; Địa phương: Thành phố Huế; Số hiệu: 589–599.  
  - Nguồn: trang 41; ô nguồn: Số hiệu: 589–599; TT: 20; Địa phương: Thành phố Huế
- **ND-241-2026::p41::t1::21** [verified_manual_source] — Bảng mã số hiệu đường tỉnh: TT: 21; Địa phương: Thành phố Đà Nẵng; Số hiệu: 601–620.  
  - Nguồn: trang 41; ô nguồn: Số hiệu: 601–620; TT: 21; Địa phương: Thành phố Đà Nẵng
- **ND-241-2026::p41::t1::22** [verified_manual_source] — Bảng mã số hiệu đường tỉnh: TT: 22; Địa phương: Tỉnh Quảng Ngãi; Số hiệu: 621–628, 671–680.  
  - Nguồn: trang 41; ô nguồn: Số hiệu: 621–628, 671–680; TT: 22; Địa phương: Tỉnh Quảng Ngãi
- **ND-241-2026::p41::t1::23** [verified_manual_source] — Bảng mã số hiệu đường tỉnh: TT: 23; Địa phương: Tỉnh Khánh Hòa; Số hiệu: 651–660, 701–710.  
  - Nguồn: trang 41; ô nguồn: Số hiệu: 651–660, 701–710; TT: 23; Địa phương: Tỉnh Khánh Hòa
- **ND-241-2026::p41::t1::24** [verified_manual_source] — Bảng mã số hiệu đường tỉnh: TT: 24; Địa phương: Tỉnh Gia Lai; Số hiệu: 629–640, 661–670.  
  - Nguồn: trang 41; ô nguồn: Số hiệu: 629–640, 661–670; TT: 24; Địa phương: Tỉnh Gia Lai
- **ND-241-2026::p41::t1::25** [verified_manual_source] — Bảng mã số hiệu đường tỉnh: TT: 25; Địa phương: Tỉnh Đắk Lắk; Số hiệu: 641–650, 687–699.  
  - Nguồn: trang 41; ô nguồn: Số hiệu: 641–650, 687–699; TT: 25; Địa phương: Tỉnh Đắk Lắk
- **ND-241-2026::p41::t1::26** [verified_manual_source] — Bảng mã số hiệu đường tỉnh: TT: 26; Địa phương: Tỉnh Lâm Đồng; Số hiệu: 681–686, 711–740.  
  - Nguồn: trang 41; ô nguồn: Số hiệu: 681–686, 711–740; TT: 26; Địa phương: Tỉnh Lâm Đồng
- **ND-241-2026::p41::t1::27** [verified_manual_source] — Bảng mã số hiệu đường tỉnh: TT: 27; Địa phương: Tỉnh Đồng Nai; Số hiệu: 751–780.  
  - Nguồn: trang 41; ô nguồn: Số hiệu: 751–780; TT: 27; Địa phương: Tỉnh Đồng Nai
- **ND-241-2026::p41::t1::28** [verified_manual_source] — Bảng mã số hiệu đường tỉnh: TT: 28; Địa phương: Tỉnh Tây Ninh; Số hiệu: 781–799, 816–840.  
  - Nguồn: trang 41; ô nguồn: Số hiệu: 781–799, 816–840; TT: 28; Địa phương: Tỉnh Tây Ninh
- **ND-241-2026::p41::t1::29** [verified_manual_source] — Bảng mã số hiệu đường tỉnh: TT: 29; Địa phương: Thành phố Hồ Chí Minh; Số hiệu: 741–750, 801–815, 991–999.  
  - Nguồn: trang 41; ô nguồn: Số hiệu: 741–750, 801–815, 991–999; TT: 29; Địa phương: Thành phố Hồ Chí Minh
- **ND-241-2026::p41::t1::30** [verified_manual_source] — Bảng mã số hiệu đường tỉnh: TT: 30; Địa phương: Tỉnh Đồng Tháp; Số hiệu: 841–880.  
  - Nguồn: trang 41; ô nguồn: Số hiệu: 841–880; TT: 30; Địa phương: Tỉnh Đồng Tháp
- **ND-241-2026::p41::t1::31** [verified_manual_source] — Bảng mã số hiệu đường tỉnh: TT: 31; Địa phương: Tỉnh Vĩnh Long; Số hiệu: 881–915.  
  - Nguồn: trang 41; ô nguồn: Số hiệu: 881–915; TT: 31; Địa phương: Tỉnh Vĩnh Long
- **ND-241-2026::p41::t1::32** [verified_manual_source] — Bảng mã số hiệu đường tỉnh: TT: 32; Địa phương: Thành phố Cần Thơ; Số hiệu: 916–940.  
  - Nguồn: trang 41; ô nguồn: Số hiệu: 916–940; TT: 32; Địa phương: Thành phố Cần Thơ
- **ND-241-2026::p41::t1::33** [verified_manual_source] — Bảng mã số hiệu đường tỉnh: TT: 33; Địa phương: Tỉnh An Giang; Số hiệu: 941–975.  
  - Nguồn: trang 41; ô nguồn: Số hiệu: 941–975; TT: 33; Địa phương: Tỉnh An Giang
- **ND-241-2026::p41::t1::34** [verified_manual_source] — Bảng mã số hiệu đường tỉnh: TT: 34; Địa phương: Tỉnh Cà Mau; Số hiệu: 976–990.  
  - Nguồn: trang 41; ô nguồn: Số hiệu: 976–990; TT: 34; Địa phương: Tỉnh Cà Mau

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 5. ND-241-2026::p42::t1

- Văn bản: `ND-241-2026`; PDF trang: `42`; loại: `form_catalog`; trạng thái: `verified_manual_source`.
- Source hash: `sha256:4482ac2f4b1a70cdb41f8e0bdef094204cb05bce42b2c33da4b00024f18e7884`.

### Bảng chuẩn hóa đối chiếu PDF

| Mẫu số | Mô tả |
| --- | --- |
| 01 | Đơn đề nghị chấp thuận vị trí, quy mô, kích thước biển quảng cáo, biển thông tin cổ động, tuyên truyền chính trị; xây dựng, lắp đặt công trình hạ tầng; xây dựng, lắp đặt công trình hạ tầng kỹ thuật sử dụng chung trong phạm vi bảo vệ kết cấu hạ tầng đường bộ. |
| 02 | Đơn đề nghị chấp thuận xây dựng công trình hạ tầng trong phạm vi bảo vệ kết cấu hạ tầng đường bộ, gia cường công trình đường bộ đồng thời với cấp giấy phép thi công công trình trên đường bộ đang khai thác. |
| 03 | Văn bản chấp thuận vị trí, quy mô, kích thước biển quảng cáo, biển thông tin cổ động, tuyên truyền chính trị. |
| 04 | Văn bản chấp thuận xây dựng, lắp đặt công trình hạ tầng, công trình hạ tầng kỹ thuật sử dụng chung trong phạm vi bảo vệ kết cấu hạ tầng đường bộ. |
| 05 | Văn bản chấp thuận xây dựng công trình hạ tầng trong phạm vi bảo vệ kết cấu hạ tầng đường bộ, gia cường công trình đường bộ đồng thời với cấp giấy phép thi công công trình trên đường bộ đang khai thác. |

### Facts / schema dùng cho embedding

- **ND-241-2026::p42::t1::01** [verified_manual_source] — Danh mục biểu mẫu Phụ lục III: Mẫu số: 01; Mô tả: Đơn đề nghị chấp thuận vị trí, quy mô, kích thước biển quảng cáo, biển thông tin cổ động, tuyên truyền chính trị; xây dựng, lắp đặt công trình hạ tầng; xây dựng, lắp đặt công trình hạ tầng kỹ thuật sử dụng chung trong phạm vi bảo vệ kết cấu hạ tầng đường bộ..  
  - Nguồn: trang 42; ô nguồn: Mô tả: Đơn đề nghị chấp thuận vị trí, quy mô, kích thước biển quảng cáo, biển thông tin cổ động, tuyên truyền chính trị; xây dựng, lắp đặt công trình hạ tầng; xây dựng, lắp đặt công trình hạ tầng kỹ thuật sử dụng chung trong phạm vi bảo vệ kết cấu hạ tầng đường bộ.; Mẫu số: 01
- **ND-241-2026::p42::t1::02** [verified_manual_source] — Danh mục biểu mẫu Phụ lục III: Mẫu số: 02; Mô tả: Đơn đề nghị chấp thuận xây dựng công trình hạ tầng trong phạm vi bảo vệ kết cấu hạ tầng đường bộ, gia cường công trình đường bộ đồng thời với cấp giấy phép thi công công trình trên đường bộ đang khai thác..  
  - Nguồn: trang 42; ô nguồn: Mô tả: Đơn đề nghị chấp thuận xây dựng công trình hạ tầng trong phạm vi bảo vệ kết cấu hạ tầng đường bộ, gia cường công trình đường bộ đồng thời với cấp giấy phép thi công công trình trên đường bộ đang khai thác.; Mẫu số: 02
- **ND-241-2026::p42::t1::03** [verified_manual_source] — Danh mục biểu mẫu Phụ lục III: Mẫu số: 03; Mô tả: Văn bản chấp thuận vị trí, quy mô, kích thước biển quảng cáo, biển thông tin cổ động, tuyên truyền chính trị..  
  - Nguồn: trang 42; ô nguồn: Mô tả: Văn bản chấp thuận vị trí, quy mô, kích thước biển quảng cáo, biển thông tin cổ động, tuyên truyền chính trị.; Mẫu số: 03
- **ND-241-2026::p42::t1::04** [verified_manual_source] — Danh mục biểu mẫu Phụ lục III: Mẫu số: 04; Mô tả: Văn bản chấp thuận xây dựng, lắp đặt công trình hạ tầng, công trình hạ tầng kỹ thuật sử dụng chung trong phạm vi bảo vệ kết cấu hạ tầng đường bộ..  
  - Nguồn: trang 42; ô nguồn: Mô tả: Văn bản chấp thuận xây dựng, lắp đặt công trình hạ tầng, công trình hạ tầng kỹ thuật sử dụng chung trong phạm vi bảo vệ kết cấu hạ tầng đường bộ.; Mẫu số: 04
- **ND-241-2026::p42::t1::05** [verified_manual_source] — Danh mục biểu mẫu Phụ lục III: Mẫu số: 05; Mô tả: Văn bản chấp thuận xây dựng công trình hạ tầng trong phạm vi bảo vệ kết cấu hạ tầng đường bộ, gia cường công trình đường bộ đồng thời với cấp giấy phép thi công công trình trên đường bộ đang khai thác..  
  - Nguồn: trang 42; ô nguồn: Mô tả: Văn bản chấp thuận xây dựng công trình hạ tầng trong phạm vi bảo vệ kết cấu hạ tầng đường bộ, gia cường công trình đường bộ đồng thời với cấp giấy phép thi công công trình trên đường bộ đang khai thác.; Mẫu số: 05

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 6. ND-241-2026::p54::t1

- Văn bản: `ND-241-2026`; PDF trang: `54`; loại: `form_catalog`; trạng thái: `verified_manual_source`.
- Source hash: `sha256:c92a8d07d5cda7ace5ed1162765a41191f70922b6d63e2487a7d044e06e58602`.

### Bảng chuẩn hóa đối chiếu PDF

| Mẫu số | Mô tả |
| --- | --- |
| 01 | Mẫu văn bản đề nghị cấp phép sử dụng tạm thời lòng đường, vỉa hè vào mục đích khác. |
| 02 | Mẫu giấy phép sử dụng tạm thời lòng đường, vỉa hè vào mục đích khác. |

### Facts / schema dùng cho embedding

- **ND-241-2026::p54::t1::01** [verified_manual_source] — Danh mục biểu mẫu Phụ lục IV: Mẫu số: 01; Mô tả: Mẫu văn bản đề nghị cấp phép sử dụng tạm thời lòng đường, vỉa hè vào mục đích khác..  
  - Nguồn: trang 54; ô nguồn: Mô tả: Mẫu văn bản đề nghị cấp phép sử dụng tạm thời lòng đường, vỉa hè vào mục đích khác.; Mẫu số: 01
- **ND-241-2026::p54::t1::02** [verified_manual_source] — Danh mục biểu mẫu Phụ lục IV: Mẫu số: 02; Mô tả: Mẫu giấy phép sử dụng tạm thời lòng đường, vỉa hè vào mục đích khác..  
  - Nguồn: trang 54; ô nguồn: Mô tả: Mẫu giấy phép sử dụng tạm thời lòng đường, vỉa hè vào mục đích khác.; Mẫu số: 02

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 7. ND-241-2026::p59::t1

- Văn bản: `ND-241-2026`; PDF trang: `59`; loại: `form_catalog`; trạng thái: `verified_manual_source`.
- Source hash: `sha256:9e299f0c80d58df8d22c61a36912a6d2d9d03bb521f9b8af588d087c6bab5055`.

### Bảng chuẩn hóa đối chiếu PDF

| Mẫu số | Mô tả |
| --- | --- |
| 01 | Tờ trình phê duyệt phương án tổ chức giao thông đường cao tốc, phê duyệt điều chỉnh phương án tổ chức giao thông đường cao tốc. |
| 02 | Quyết định phê duyệt phương án tổ chức giao thông đường cao tốc, phê duyệt điều chỉnh phương án tổ chức giao thông đường cao tốc. |

### Facts / schema dùng cho embedding

- **ND-241-2026::p59::t1::01** [verified_manual_source] — Danh mục biểu mẫu Phụ lục V: Mẫu số: 01; Mô tả: Tờ trình phê duyệt phương án tổ chức giao thông đường cao tốc, phê duyệt điều chỉnh phương án tổ chức giao thông đường cao tốc..  
  - Nguồn: trang 59; ô nguồn: Mô tả: Tờ trình phê duyệt phương án tổ chức giao thông đường cao tốc, phê duyệt điều chỉnh phương án tổ chức giao thông đường cao tốc.; Mẫu số: 01
- **ND-241-2026::p59::t1::02** [verified_manual_source] — Danh mục biểu mẫu Phụ lục V: Mẫu số: 02; Mô tả: Quyết định phê duyệt phương án tổ chức giao thông đường cao tốc, phê duyệt điều chỉnh phương án tổ chức giao thông đường cao tốc..  
  - Nguồn: trang 59; ô nguồn: Mô tả: Quyết định phê duyệt phương án tổ chức giao thông đường cao tốc, phê duyệt điều chỉnh phương án tổ chức giao thông đường cao tốc.; Mẫu số: 02

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 8. ND-241-2026::p65::t1

- Văn bản: `ND-241-2026`; PDF trang: `65`; loại: `form_catalog`; trạng thái: `verified_manual_source`.
- Source hash: `sha256:fdbdb2c58b3a698e726e78101be1c11ae6892922caa9c26faf72f3cb6370c425`.

### Bảng chuẩn hóa đối chiếu PDF

| Mẫu số | Mô tả |
| --- | --- |
| 01 | Mẫu văn bản đề nghị chấp thuận vị trí đấu nối. |
| 02 | Mẫu văn bản chấp thuận vị trí nút giao đấu nối. |
| 03 | Mẫu đơn đề nghị chấp thuận vị trí nút giao đấu nối tạm vào đường bộ đang khai thác. |
| 04 | Mẫu văn bản chấp thuận vị trí nút giao đấu nối tạm vào đường bộ đang khai thác. |

### Facts / schema dùng cho embedding

- **ND-241-2026::p65::t1::01** [verified_manual_source] — Danh mục biểu mẫu Phụ lục VI: Mẫu số: 01; Mô tả: Mẫu văn bản đề nghị chấp thuận vị trí đấu nối..  
  - Nguồn: trang 65; ô nguồn: Mô tả: Mẫu văn bản đề nghị chấp thuận vị trí đấu nối.; Mẫu số: 01
- **ND-241-2026::p65::t1::02** [verified_manual_source] — Danh mục biểu mẫu Phụ lục VI: Mẫu số: 02; Mô tả: Mẫu văn bản chấp thuận vị trí nút giao đấu nối..  
  - Nguồn: trang 65; ô nguồn: Mô tả: Mẫu văn bản chấp thuận vị trí nút giao đấu nối.; Mẫu số: 02
- **ND-241-2026::p65::t1::03** [verified_manual_source] — Danh mục biểu mẫu Phụ lục VI: Mẫu số: 03; Mô tả: Mẫu đơn đề nghị chấp thuận vị trí nút giao đấu nối tạm vào đường bộ đang khai thác..  
  - Nguồn: trang 65; ô nguồn: Mô tả: Mẫu đơn đề nghị chấp thuận vị trí nút giao đấu nối tạm vào đường bộ đang khai thác.; Mẫu số: 03
- **ND-241-2026::p65::t1::04** [verified_manual_source] — Danh mục biểu mẫu Phụ lục VI: Mẫu số: 04; Mô tả: Mẫu văn bản chấp thuận vị trí nút giao đấu nối tạm vào đường bộ đang khai thác..  
  - Nguồn: trang 65; ô nguồn: Mô tả: Mẫu văn bản chấp thuận vị trí nút giao đấu nối tạm vào đường bộ đang khai thác.; Mẫu số: 04

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 9. TT-105-2026-BCA::p8::t1

- Văn bản: `TT-105-2026-BCA`; PDF trang: `8`; loại: `form_schema`; trạng thái: `verified_manual_source`.
- Source hash: `sha256:c0ec2e64930e91adf4dbc6b6d519c297d644958b52a3f483a75f50e6638a3862`.

### Bảng chuẩn hóa đối chiếu PDF

| Số điểm tối đa | Số điểm đạt được | Kết luận | Cán bộ kiểm tra ký và ghi rõ họ tên | Người dự kiểm tra, người phiên dịch (nếu có) ký tên (điểm chỉ) | Kết quả |
| --- | --- | --- | --- | --- | --- |

### Facts / schema dùng cho embedding

- **TT-105-2026-BCA::p8::t1::schema** [verified_manual_source] — I. Kết quả kiểm tra là mẫu trống; lược đồ trường gồm: Số điểm tối đa; Số điểm đạt được; Kết luận; Cán bộ kiểm tra ký và ghi rõ họ tên; Người dự kiểm tra, người phiên dịch (nếu có) ký tên (điểm chỉ); Kết quả.  
  - Nguồn: trang 8; ô nguồn: (form trống/schema, không có giá trị)

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 10. TT-13-2025-BCA-P1::p31::t1

- Văn bản: `TT-13-2025-BCA-P1`; PDF trang: `31`; loại: `form_schema`; trạng thái: `verified_manual_source`.
- Source hash: `sha256:643add04787b3f9bf178741bc94f8aa9360f7c3c4979b98b2d7089dd26e9e00a`.

### Cấu trúc cột gộp

```json
{
  "Hậu quả thiệt hại": {
    "Phương tiện": [
      "Đầu máy",
      "Toa xe",
      "Ô tô",
      "Xe máy",
      "Mô tô",
      "Phương tiện khác"
    ],
    "Số người": [
      "Chết",
      "Bị thương"
    ],
    "Ước tính": [
      "Thành tiền"
    ]
  }
}
```

### Bảng chuẩn hóa đối chiếu PDF

| Số thứ tự | Ngày, giờ nhận tin báo | Họ tên, địa chỉ, số điện thoại của người báo tin | Nội dung tin báo, diễn biến vụ tai nạn giao thông | Hậu quả thiệt hại / Số người / Chết | Hậu quả thiệt hại / Số người / Bị thương | Hậu quả thiệt hại / Phương tiện / Đầu máy | Hậu quả thiệt hại / Phương tiện / Toa xe | Hậu quả thiệt hại / Phương tiện / Ô tô | Hậu quả thiệt hại / Phương tiện / Xe máy | Hậu quả thiệt hại / Phương tiện / Mô tô | Hậu quả thiệt hại / Phương tiện / Phương tiện khác | Hậu quả thiệt hại / Ước tính thành tiền | Thuộc tuyến, địa bàn | Ý kiến của lãnh đạo xử lý tin báo | Nguyên nhân, kết quả điều tra | Hình thức giải quyết |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |

### Facts / schema dùng cho embedding

- **TT-13-2025-BCA-P1::p31::t1::schema** [verified_manual_source] — Sổ theo dõi vụ tai nạn giao thông đường sắt là mẫu trống; lược đồ trường gồm: Số thứ tự; Ngày, giờ nhận tin báo; Họ tên, địa chỉ, số điện thoại của người báo tin; Nội dung tin báo, diễn biến vụ tai nạn giao thông; Hậu quả thiệt hại / Số người / Chết; Hậu quả thiệt hại / Số người / Bị thương; Hậu quả thiệt hại / Phương tiện / Đầu máy; Hậu quả thiệt hại / Phương tiện / Toa xe; Hậu quả thiệt hại / Phương tiện / Ô tô; Hậu quả thiệt hại / Phương tiện / Xe máy; Hậu quả thiệt hại / Phương tiện / Mô tô; Hậu quả thiệt hại / Phương tiện / Phương tiện khác; Hậu quả thiệt hại / Ước tính thành tiền; Thuộc tuyến, địa bàn; Ý kiến của lãnh đạo xử lý tin báo; Nguyên nhân, kết quả điều tra; Hình thức giải quyết.  
  - Nguồn: trang 31; ô nguồn: (form trống/schema, không có giá trị)

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 11. TT-13-2025-BCA-P1::p80::t1

- Văn bản: `TT-13-2025-BCA-P1`; PDF trang: `80`; loại: `form_schema`; trạng thái: `verified_manual_source`.
- Source hash: `sha256:e4fcc304860550478667c46247a9543de2350fd1e67ea7e62372dbf2e306c2c8`.

### Bảng chuẩn hóa đối chiếu PDF

| STT | (2) Thời gian tiếp nhận | (3) Tên hoặc họ và tên | (4) Địa chỉ | (5) Loại thông tin, hình ảnh | (6) Đại diện tổ chức, cá nhân ký tên (trường hợp cung cấp trực tiếp) | (7) Cán bộ tiếp nhận (ký tên) | (8) Số biên bản, quyết định xử phạt | (9) Họ tên, địa chỉ người vi phạm | (10) Loại phương tiện thủy, biển số đăng ký hành chính hoặc mã VR | (11) Thời gian, hành vi vi phạm | (12) Biện pháp ngăn chặn, biện pháp khác | (13) Phạt tiền | (14) Hình thức xử phạt bổ sung | (15) Thực hiện quyết định xử phạt | (16) Không vi phạm hoặc không đủ căn cứ xác định vi phạm | (17) Ghi chú |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |

### Facts / schema dùng cho embedding

- **TT-13-2025-BCA-P1::p80::t1::schema** [verified_manual_source] — Sổ tiếp nhận thông tin, hình ảnh phản ánh vi phạm đường thủy là mẫu trống; lược đồ trường gồm: STT; (2) Thời gian tiếp nhận; (3) Tên hoặc họ và tên; (4) Địa chỉ; (5) Loại thông tin, hình ảnh; (6) Đại diện tổ chức, cá nhân ký tên (trường hợp cung cấp trực tiếp); (7) Cán bộ tiếp nhận (ký tên); (8) Số biên bản, quyết định xử phạt; (9) Họ tên, địa chỉ người vi phạm; (10) Loại phương tiện thủy, biển số đăng ký hành chính hoặc mã VR; (11) Thời gian, hành vi vi phạm; (12) Biện pháp ngăn chặn, biện pháp khác; (13) Phạt tiền; (14) Hình thức xử phạt bổ sung; (15) Thực hiện quyết định xử phạt; (16) Không vi phạm hoặc không đủ căn cứ xác định vi phạm; (17) Ghi chú.  
  - Nguồn: trang 80; ô nguồn: (form trống/schema, không có giá trị)

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 12. TT-13-2025-BCA-P1::p82::t1

- Văn bản: `TT-13-2025-BCA-P1`; PDF trang: `82`; loại: `form_schema`; trạng thái: `verified_manual_source`.
- Source hash: `sha256:506b0296ef434a3414892390a3661d67443fd13324efc23665f89df975dfc8ac`.

### Bảng chuẩn hóa đối chiếu PDF

| STT | (3) Vị trí (nút) | (4) Thời gian | (5) Họ tên CBCS | (6) Cấp bậc, chức vụ | (7) Phương tiện, vũ khí, công cụ hỗ trợ, thiết bị kỹ thuật nghiệp vụ, biểu mẫu sử dụng | (8) Ký hiệu thông tin | Ghi chú |
| --- | --- | --- | --- | --- | --- | --- | --- |

### Facts / schema dùng cho embedding

- **TT-13-2025-BCA-P1::p82::t1::schema** [verified_manual_source] — Kế hoạch bố trí lực lượng chỉ huy, điều khiển giao thông là mẫu trống; lược đồ trường gồm: STT; (3) Vị trí (nút); (4) Thời gian; (5) Họ tên CBCS; (6) Cấp bậc, chức vụ; (7) Phương tiện, vũ khí, công cụ hỗ trợ, thiết bị kỹ thuật nghiệp vụ, biểu mẫu sử dụng; (8) Ký hiệu thông tin; Ghi chú.  
  - Nguồn: trang 82; ô nguồn: (form trống/schema, không có giá trị)

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 13. TT-13-2025-BCA-P1::p90::t1

- Văn bản: `TT-13-2025-BCA-P1`; PDF trang: `90`; loại: `form_schema`; trạng thái: `verified_manual_source`.
- Source hash: `sha256:a13095335c5361df2be2f02ac91160d0d11837a80e9eaed5f1fca078f3cea555`.

### Bảng chuẩn hóa đối chiếu PDF

| Số thứ tự | (2) Thời gian tiếp nhận | (3) Tên hoặc họ và tên, số định danh cá nhân, số căn cước công dân | (4) Địa chỉ | (5) Loại thông tin, hình ảnh | (6) Đại diện tổ chức, cá nhân ký ghi rõ họ tên, số định danh cá nhân, số căn cước công dân (trường hợp cung cấp trực tiếp) | (7) Cán bộ tiếp nhận (ký ghi rõ họ tên) | (8) Số biên bản, quyết định xử phạt | (9) Họ tên, địa chỉ người vi phạm | (10) Loại phương tiện giao thông, biển số | (11) Thời gian, hành vi vi phạm | (12) Biện pháp ngăn chặn, biện pháp khác | (13) Phạt tiền | (14) Hình thức xử phạt bổ sung, trừ điểm giấy phép lái xe | (15) Thực hiện quyết định xử phạt | (16) Không vi phạm hoặc không đủ căn cứ xác định vi phạm | (17) Ghi chú |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |

### Facts / schema dùng cho embedding

- **TT-13-2025-BCA-P1::p90::t1::schema** [verified_manual_source] — Bảng tiếp nhận dữ liệu phản ánh vi phạm đường bộ là mẫu trống; lược đồ trường gồm: Số thứ tự; (2) Thời gian tiếp nhận; (3) Tên hoặc họ và tên, số định danh cá nhân, số căn cước công dân; (4) Địa chỉ; (5) Loại thông tin, hình ảnh; (6) Đại diện tổ chức, cá nhân ký ghi rõ họ tên, số định danh cá nhân, số căn cước công dân (trường hợp cung cấp trực tiếp); (7) Cán bộ tiếp nhận (ký ghi rõ họ tên); (8) Số biên bản, quyết định xử phạt; (9) Họ tên, địa chỉ người vi phạm; (10) Loại phương tiện giao thông, biển số; (11) Thời gian, hành vi vi phạm; (12) Biện pháp ngăn chặn, biện pháp khác; (13) Phạt tiền; (14) Hình thức xử phạt bổ sung, trừ điểm giấy phép lái xe; (15) Thực hiện quyết định xử phạt; (16) Không vi phạm hoặc không đủ căn cứ xác định vi phạm; (17) Ghi chú.  
  - Nguồn: trang 90; ô nguồn: (form trống/schema, không có giá trị)

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 14. TT-13-2025-BCA-P2::p2::t1

- Văn bản: `TT-13-2025-BCA-P2`; PDF trang: `2`; loại: `form_legend`; trạng thái: `verified_manual_source`.
- Source hash: `sha256:f52260293b5e873f4f1047bf5194c263cbda4b1fc66c23de5c17a6cce33fe9a0`.

### Bảng chuẩn hóa đối chiếu PDF

| Ký hiệu | Ở Trung ương | Ở địa phương |
| --- | --- | --- |
| (1) | BỘ CÔNG AN | BỘ CÔNG AN |
| (2) | Ministry of Public Security | Ministry of Public Security |
| (3) | CỤC CẢNH SÁT GIAO THÔNG | CÔNG AN TỈNH, THÀNH PHỐ + TÊN ĐỊA PHƯƠNG |
| (4) | Traffic Police Department | Police of + tên địa phương +Province/City |
| (6) | HÀ NỘI | TÊN ĐỊA PHƯƠNG |
| (7) | CỤC TRƯỞNG | TRƯỞNG PHÒNG; TRƯỞNG CÔNG AN XÃ, PHƯỜNG, THỊ TRẤN; TRƯỞNG ĐỒN CÔNG AN |

### Facts / schema dùng cho embedding

- **TT-13-2025-BCA-P2::p2::t1::(1)** [verified_manual_source] — Ký hiệu trong mẫu đăng ký xe: Ký hiệu: (1); Ở Trung ương: BỘ CÔNG AN; Ở địa phương: BỘ CÔNG AN.  
  - Nguồn: trang 2; ô nguồn: Ký hiệu: (1); Ở Trung ương: BỘ CÔNG AN; Ở địa phương: BỘ CÔNG AN
- **TT-13-2025-BCA-P2::p2::t1::(2)** [verified_manual_source] — Ký hiệu trong mẫu đăng ký xe: Ký hiệu: (2); Ở Trung ương: Ministry of Public Security; Ở địa phương: Ministry of Public Security.  
  - Nguồn: trang 2; ô nguồn: Ký hiệu: (2); Ở Trung ương: Ministry of Public Security; Ở địa phương: Ministry of Public Security
- **TT-13-2025-BCA-P2::p2::t1::(3)** [verified_manual_source] — Ký hiệu trong mẫu đăng ký xe: Ký hiệu: (3); Ở Trung ương: CỤC CẢNH SÁT GIAO THÔNG; Ở địa phương: CÔNG AN TỈNH, THÀNH PHỐ + TÊN ĐỊA PHƯƠNG.  
  - Nguồn: trang 2; ô nguồn: Ký hiệu: (3); Ở Trung ương: CỤC CẢNH SÁT GIAO THÔNG; Ở địa phương: CÔNG AN TỈNH, THÀNH PHỐ + TÊN ĐỊA PHƯƠNG
- **TT-13-2025-BCA-P2::p2::t1::(4)** [verified_manual_source] — Ký hiệu trong mẫu đăng ký xe: Ký hiệu: (4); Ở Trung ương: Traffic Police Department; Ở địa phương: Police of + tên địa phương +Province/City.  
  - Nguồn: trang 2; ô nguồn: Ký hiệu: (4); Ở Trung ương: Traffic Police Department; Ở địa phương: Police of + tên địa phương +Province/City
- **TT-13-2025-BCA-P2::p2::t1::(6)** [verified_manual_source] — Ký hiệu trong mẫu đăng ký xe: Ký hiệu: (6); Ở Trung ương: HÀ NỘI; Ở địa phương: TÊN ĐỊA PHƯƠNG.  
  - Nguồn: trang 2; ô nguồn: Ký hiệu: (6); Ở Trung ương: HÀ NỘI; Ở địa phương: TÊN ĐỊA PHƯƠNG
- **TT-13-2025-BCA-P2::p2::t1::(7)** [verified_manual_source] — Ký hiệu trong mẫu đăng ký xe: Ký hiệu: (7); Ở Trung ương: CỤC TRƯỞNG; Ở địa phương: TRƯỞNG PHÒNG; TRƯỞNG CÔNG AN XÃ, PHƯỜNG, THỊ TRẤN; TRƯỞNG ĐỒN CÔNG AN.  
  - Nguồn: trang 2; ô nguồn: Ký hiệu: (7); Ở Trung ương: CỤC TRƯỞNG; Ở địa phương: TRƯỞNG PHÒNG; TRƯỞNG CÔNG AN XÃ, PHƯỜNG, THỊ TRẤN; TRƯỞNG ĐỒN CÔNG AN

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 15. TT-47-2024-BGTVT::p30::t1

- Văn bản: `TT-47-2024-BGTVT`; PDF trang: `30`; loại: `generic_table`; trạng thái: `needs_semantic_review`.
- Source hash: `sha256:5066f95d7f6e05dfe4b2212fc07c00e23b8ea75a9b87f88ccf0324a2290c12bb`.

### Bảng chuẩn hóa đối chiếu PDF

| TT | Ký hiệu ĐC | Loại ĐC | Công suất lớn nhất |
| --- | --- | --- | --- |
| Loại ắc quy/điện áp-dung lượng (V-kWh): |  |  |  |
| TT | Ký hiệu ĐC | Loại ĐC | Công suất lớn nhất |
| 1 |  |  |  |
| 2 |  |  |  |
| 3 |  |  |  |

### Facts / schema dùng cho embedding

- **TT-47-2024-BGTVT::p30::t1::r1** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 30–30: Biểu mẫu có các trường/cột: TT; Ký hiệu ĐC; Loại ĐC; Công suất lớn nhất; chưa có giá trị được điền.  
  - Nguồn: trang 30; ô nguồn: Công suất lớn nhất: [trống]; Ký hiệu ĐC: [trống]; Loại ĐC: [trống]; TT: [trống]

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 16. TT-47-2024-BGTVT::p30::t2

- Văn bản: `TT-47-2024-BGTVT`; PDF trang: `30`; loại: `generic_table`; trạng thái: `needs_semantic_review`.
- Source hash: `sha256:9cb7bd028de082f21a80dfd5baee48c6e1b9064711f721aa1c6fd43a7223ecb3`.

### Bảng chuẩn hóa đối chiếu PDF

| Kiểu treo | Kiểu giảm chấn | Số lốp | Cỡ lốp |
| --- | --- | --- | --- |
| Thông tin các trục |  |  |  |
| Kiểu treo | Kiểu giảm chấn | Số lốp | Cỡ lốp |

### Facts / schema dùng cho embedding

- **TT-47-2024-BGTVT::p30::t2::r1** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 30–30: Biểu mẫu có các trường/cột: Kiểu treo; Kiểu giảm chấn; Số lốp; Cỡ lốp; chưa có giá trị được điền.  
  - Nguồn: trang 30; ô nguồn: Cỡ lốp: [trống]; Kiểu giảm chấn: [trống]; Kiểu treo: [trống]; Số lốp: [trống]

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 17. TT-47-2024-BGTVT::p33::t1

- Văn bản: `TT-47-2024-BGTVT`; PDF trang: `33`; loại: `generic_table`; trạng thái: `needs_semantic_review`.
- Source hash: `sha256:003690c39cd4a165e5d27dbf706c06595fd748983c07f61f0cd324a77c46e574`.

### Bảng chuẩn hóa đối chiếu PDF

| Thông số kỹ thuật(5) | Giá trị | Đơn vị |
| --- | --- | --- |
| Thông số kỹ thuật(5) | Giá trị | Đơn vị |

### Facts / schema dùng cho embedding

- **TT-47-2024-BGTVT::p33::t1::r1** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 33–33: Biểu mẫu có các trường/cột: Thông số kỹ thuật(5); Giá trị; Đơn vị; chưa có giá trị được điền.  
  - Nguồn: trang 33; ô nguồn: Giá trị: [trống]; Thông số kỹ thuật(5): [trống]; Đơn vị: [trống]

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 18. TT-47-2024-BGTVT::p36::t1

- Văn bản: `TT-47-2024-BGTVT`; PDF trang: `36`; loại: `form_schema`; trạng thái: `needs_semantic_review`.
- Source hash: `sha256:e2e525defa8b54b152f6da658c3e66230ce6cb391c37a902ec9c293116a24630`.

### Bảng chuẩn hóa đối chiếu PDF

| Trường/hạng mục | Giá trị |
| --- | --- |
| Biển số: | Tình trạng phương tiện: |
| Loại phương tiện: | Mã số VIN: |
| Sử dụng năng lượng sạch, năng lượng xanh, thân thiện môi trường: [ ] |  |
| Cho phép tự động hóa: | [ ] Một phần / [ ] Toàn phần |
| Nhãn hiệu/Tên thương mại: | Mã kiểu loại: |
| Số khung: | Vị trí: |
| Số động cơ: | Vị trí: |
| Năm sản xuất: | Nước sản xuất: |

### Facts / schema dùng cho embedding

- **TT-47-2024-BGTVT::p36::t1::Biển số:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 36–36: Biểu mẫu có các trường: Biển số; Tình trạng phương tiện; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 36; ô nguồn: Giá trị: Tình trạng phương tiện:; Trường/hạng mục: Biển số:
- **TT-47-2024-BGTVT::p36::t1::Loại phương tiện:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 36–36: Biểu mẫu có các trường: Loại phương tiện; Mã số VIN; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 36; ô nguồn: Giá trị: Mã số VIN:; Trường/hạng mục: Loại phương tiện:
- **TT-47-2024-BGTVT::p36::t1::Cho phép tự động hóa:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 36–36: Biểu mẫu có các trường: Cho phép tự động hóa; [ ] Một phần / [ ] Toàn phần; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 36; ô nguồn: Giá trị: [ ] Một phần / [ ] Toàn phần; Trường/hạng mục: Cho phép tự động hóa:
- **TT-47-2024-BGTVT::p36::t1::Nhãn hiệu/Tên thương mại:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 36–36: Biểu mẫu có các trường: Nhãn hiệu/Tên thương mại; Mã kiểu loại; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 36; ô nguồn: Giá trị: Mã kiểu loại:; Trường/hạng mục: Nhãn hiệu/Tên thương mại:
- **TT-47-2024-BGTVT::p36::t1::Số khung:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 36–36: Biểu mẫu có các trường: Số khung; Vị trí; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 36; ô nguồn: Giá trị: Vị trí:; Trường/hạng mục: Số khung:
- **TT-47-2024-BGTVT::p36::t1::Số động cơ:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 36–36: Biểu mẫu có các trường: Số động cơ; Vị trí; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 36; ô nguồn: Giá trị: Vị trí:; Trường/hạng mục: Số động cơ:
- **TT-47-2024-BGTVT::p36::t1::Năm sản xuất:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 36–36: Biểu mẫu có các trường: Năm sản xuất; Nước sản xuất; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 36; ô nguồn: Giá trị: Nước sản xuất:; Trường/hạng mục: Năm sản xuất:

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 19. TT-47-2024-BGTVT::p36::t2

- Văn bản: `TT-47-2024-BGTVT`; PDF trang: `36`; loại: `form_schema`; trạng thái: `needs_semantic_review`.
- Source hash: `sha256:fd91a0f2a41b4169a742f3fd7b19b6cf7f3d7580c3b5c1f9a066d97f1f5de09d`.

### Bảng chuẩn hóa đối chiếu PDF

| Trường/hạng mục | Giá trị |
| --- | --- |
| Thông số kích thước, khối lượng cơ bản |  |
| Kích thước bao (DxRxC) (mm): | Kích thước lòng/ bao thùng xe/ bao xi téc (mm): |
| Công thức bánh xe: | Vết bánh xe (mm): |
| Khoảng cách trục (mm): | Số người cho phép chở (ngồi/đứng/nằm): (không bao gồm người lái) |
| Khối lượng bản thân (kg): | Khối lượng kéo theo thiết kế/ cho phép lớn nhất (kg): / |
| Khối lượng hàng chuyên chở theo thiết kế/ cho phép lớn nhất (kg): |  |
| Khối lượng toàn bộ theo thiết kế/ cho phép lớn nhất (kg) : |  |
| Động cơ đốt trong |  |
| Ký hiệu: | Loại động cơ: |
| Loại nhiên liệu: | Thể tích làm việc (cm³): |
| Xe Hybrid: [ ] Có sạc ngoài / [ ] Không có sạc ngoài | Mô men xoắn lớn nhất/ Tốc độ quay (N.m/rpm): / |
| Công suất lớn nhất/Tốc độ quay (kW/rpm): |  |
| Động cơ điện |  |
| Ký hiệu: | Loại động cơ: |

### Facts / schema dùng cho embedding

- **TT-47-2024-BGTVT::p36::t2::Kích thước bao (DxRxC) (mm):** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 36–36: Biểu mẫu có các trường: Kích thước bao (DxRxC) (mm); Kích thước lòng/ bao thùng xe/ bao xi téc (mm); giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 36; ô nguồn: Giá trị: Kích thước lòng/ bao thùng xe/ bao xi téc (mm):; Trường/hạng mục: Kích thước bao (DxRxC) (mm):
- **TT-47-2024-BGTVT::p36::t2::Công thức bánh xe:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 36–36: Biểu mẫu có các trường: Công thức bánh xe; Vết bánh xe (mm); giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 36; ô nguồn: Giá trị: Vết bánh xe (mm):; Trường/hạng mục: Công thức bánh xe:
- **TT-47-2024-BGTVT::p36::t2::Khoảng cách trục (mm):** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 36–36: Biểu mẫu có các trường: Khoảng cách trục (mm); Số người cho phép chở (ngồi/đứng/nằm): (không bao gồm người lái); giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 36; ô nguồn: Giá trị: Số người cho phép chở (ngồi/đứng/nằm): (không bao gồm người lái); Trường/hạng mục: Khoảng cách trục (mm):
- **TT-47-2024-BGTVT::p36::t2::Khối lượng bản thân (kg):** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 36–36: Biểu mẫu có các trường: Khối lượng bản thân (kg); Khối lượng kéo theo thiết kế/ cho phép lớn nhất (kg): /; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 36; ô nguồn: Giá trị: Khối lượng kéo theo thiết kế/ cho phép lớn nhất (kg): /; Trường/hạng mục: Khối lượng bản thân (kg):
- **TT-47-2024-BGTVT::p36::t2::Khối lượng hàng chuyên chở theo thiết kế/ cho phép lớn nhất (kg):** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 36–36: Biểu mẫu có các trường: Khối lượng hàng chuyên chở theo thiết kế/ cho phép lớn nhất (kg); giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 36; ô nguồn: Giá trị: [trống]; Trường/hạng mục: Khối lượng hàng chuyên chở theo thiết kế/ cho phép lớn nhất (kg):
- **TT-47-2024-BGTVT::p36::t2::Khối lượng toàn bộ theo thiết kế/ cho phép lớn nhất (kg) :** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 36–36: Biểu mẫu có các trường: Khối lượng toàn bộ theo thiết kế/ cho phép lớn nhất (kg); giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 36; ô nguồn: Giá trị: [trống]; Trường/hạng mục: Khối lượng toàn bộ theo thiết kế/ cho phép lớn nhất (kg) :
- **TT-47-2024-BGTVT::p36::t2::Ký hiệu:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 36–36: Biểu mẫu có các trường: Ký hiệu; Loại động cơ; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 36; ô nguồn: Giá trị: Loại động cơ:; Trường/hạng mục: Ký hiệu:
- **TT-47-2024-BGTVT::p36::t2::Loại nhiên liệu:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 36–36: Biểu mẫu có các trường: Loại nhiên liệu; Thể tích làm việc (cm³); giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 36; ô nguồn: Giá trị: Thể tích làm việc (cm³):; Trường/hạng mục: Loại nhiên liệu:
- **TT-47-2024-BGTVT::p36::t2::Xe Hybrid: [ ] Có sạc ngoài / [ ] Không có sạc ngoài** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 36–36: Biểu mẫu có các trường: Xe Hybrid: [ ] Có sạc ngoài / [ ] Không có sạc ngoài; Mô men xoắn lớn nhất/ Tốc độ quay (N.m/rpm): /; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 36; ô nguồn: Giá trị: Mô men xoắn lớn nhất/ Tốc độ quay (N.m/rpm): /; Trường/hạng mục: Xe Hybrid: [ ] Có sạc ngoài / [ ] Không có sạc ngoài
- **TT-47-2024-BGTVT::p36::t2::Công suất lớn nhất/Tốc độ quay (kW/rpm):** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 36–36: Biểu mẫu có các trường: Công suất lớn nhất/Tốc độ quay (kW/rpm); giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 36; ô nguồn: Giá trị: [trống]; Trường/hạng mục: Công suất lớn nhất/Tốc độ quay (kW/rpm):
- **TT-47-2024-BGTVT::p36::t2::Ký hiệu:::n2** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 36–36: Biểu mẫu có các trường: Ký hiệu; Loại động cơ; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 36; ô nguồn: Giá trị: Loại động cơ:; Trường/hạng mục: Ký hiệu:

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 20. TT-47-2024-BGTVT::p37::t1

- Văn bản: `TT-47-2024-BGTVT`; PDF trang: `37`; loại: `form_schema`; trạng thái: `needs_semantic_review`.
- Source hash: `sha256:65496fec113a5bb29a5bc853859501f897722acad481144402758adf83abd5fe`.

### Bảng chuẩn hóa đối chiếu PDF

| Mục | Hạng mục | Nội dung | Kết luận |
| --- | --- | --- | --- |
| Công suất lớn nhất của động cơ điện (kW): |  | Loại ắc quy/điện áp-dung lượng (V-kWh): |  |
| Hệ thống truyền lực |  |  |  |
| Kiểu ly hợp: |  | Dẫn động ly hợp: |  |
| Kiểu hộp số chính: Số cấp tiến: |  | Có hộp số phụ: Số cấp tiến: |  |
| Trục dẫn hướng: |  | Trục chủ động: |  |
| Hệ thống lái |  |  |  |
| Kiểu cơ cấu lái: |  | Kiểu dẫn động: |  |
| Hệ thống phanh |  |  |  |
| Cơ cấu phanh: (trục 1, trục 2, …) |  | Kiểu dẫn động phanh chính: |  |
| Loại phanh đỗ: |  | Loại phanh bổ trợ: |  |
| Thông tin các trục |  |  |  |
| Kiểu treo | Kiểu giảm chấn | Số lốp | Cỡ lốp |
| Thiết bị đặc trưng: |  |  |  |
| (Mô tả thiết bị đặc trưng nếu có) |  |  |  |

### Facts / schema dùng cho embedding

- **TT-47-2024-BGTVT::p37::t1::Công suất lớn nhất của động cơ điện (kW):** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 37–37: Biểu mẫu có các trường: Công suất lớn nhất của động cơ điện (kW); Loại ắc quy/điện áp-dung lượng (V-kWh); giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 37; ô nguồn: Hạng mục: [trống]; Kết luận: [trống]; Mục: Công suất lớn nhất của động cơ điện (kW):; Nội dung: Loại ắc quy/điện áp-dung lượng (V-kWh):
- **TT-47-2024-BGTVT::p37::t1::Kiểu ly hợp:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 37–37: Biểu mẫu có các trường: Kiểu ly hợp; Dẫn động ly hợp; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 37; ô nguồn: Hạng mục: [trống]; Kết luận: [trống]; Mục: Kiểu ly hợp:; Nội dung: Dẫn động ly hợp:
- **TT-47-2024-BGTVT::p37::t1::Kiểu hộp số chính: Số cấp tiến:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 37–37: Biểu mẫu có các trường: Kiểu hộp số chính: Số cấp tiến; Có hộp số phụ: Số cấp tiến; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 37; ô nguồn: Hạng mục: [trống]; Kết luận: [trống]; Mục: Kiểu hộp số chính: Số cấp tiến:; Nội dung: Có hộp số phụ: Số cấp tiến:
- **TT-47-2024-BGTVT::p37::t1::Trục dẫn hướng:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 37–37: Biểu mẫu có các trường: Trục dẫn hướng; Trục chủ động; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 37; ô nguồn: Hạng mục: [trống]; Kết luận: [trống]; Mục: Trục dẫn hướng:; Nội dung: Trục chủ động:
- **TT-47-2024-BGTVT::p37::t1::Kiểu cơ cấu lái:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 37–37: Biểu mẫu có các trường: Kiểu cơ cấu lái; Kiểu dẫn động; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 37; ô nguồn: Hạng mục: [trống]; Kết luận: [trống]; Mục: Kiểu cơ cấu lái:; Nội dung: Kiểu dẫn động:
- **TT-47-2024-BGTVT::p37::t1::Cơ cấu phanh: (trục 1, trục 2, …)** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 37–37: Biểu mẫu có các trường: Cơ cấu phanh: (trục 1, trục 2, …); Kiểu dẫn động phanh chính; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 37; ô nguồn: Hạng mục: [trống]; Kết luận: [trống]; Mục: Cơ cấu phanh: (trục 1, trục 2, …); Nội dung: Kiểu dẫn động phanh chính:
- **TT-47-2024-BGTVT::p37::t1::Loại phanh đỗ:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 37–37: Biểu mẫu có các trường: Loại phanh đỗ; Loại phanh bổ trợ; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 37; ô nguồn: Hạng mục: [trống]; Kết luận: [trống]; Mục: Loại phanh đỗ:; Nội dung: Loại phanh bổ trợ:
- **TT-47-2024-BGTVT::p37::t1::Kiểu treo** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 37–37: Biểu mẫu có các trường: Kiểu treo; Kiểu giảm chấn; Số lốp; Cỡ lốp; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 37; ô nguồn: Hạng mục: Kiểu giảm chấn; Kết luận: Cỡ lốp; Mục: Kiểu treo; Nội dung: Số lốp
- **TT-47-2024-BGTVT::p37::t1::Thiết bị đặc trưng:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 37–37: Biểu mẫu có các trường: Thiết bị đặc trưng; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 37; ô nguồn: Hạng mục: [trống]; Kết luận: [trống]; Mục: Thiết bị đặc trưng:; Nội dung: [trống]

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 21. TT-47-2024-BGTVT::p38::t1

- Văn bản: `TT-47-2024-BGTVT`; PDF trang: `38`; loại: `form_schema`; trạng thái: `needs_semantic_review`.
- Source hash: `sha256:4792366b9fc70ef73be77890e16b34fb84b541219f198967f4bec0d47228d2f7`.

### Bảng chuẩn hóa đối chiếu PDF

| Trường/hạng mục | Giá trị |
| --- | --- |
| Biển số: | Tình trạng phương tiện: |
| Loại phương tiện: | Mã số VIN: |
| Nhãn hiệu/Tên thương mại: | Mã kiểu loại: |
| Số khung: | Vị trí: |
| Số động cơ: | Vị trí: |
| Năm sản xuất: | Nước sản xuất: |

### Facts / schema dùng cho embedding

- **TT-47-2024-BGTVT::p38::t1::Biển số:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 38–38: Biểu mẫu có các trường: Biển số; Tình trạng phương tiện; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 38; ô nguồn: Giá trị: Tình trạng phương tiện:; Trường/hạng mục: Biển số:
- **TT-47-2024-BGTVT::p38::t1::Loại phương tiện:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 38–38: Biểu mẫu có các trường: Loại phương tiện; Mã số VIN; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 38; ô nguồn: Giá trị: Mã số VIN:; Trường/hạng mục: Loại phương tiện:
- **TT-47-2024-BGTVT::p38::t1::Nhãn hiệu/Tên thương mại:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 38–38: Biểu mẫu có các trường: Nhãn hiệu/Tên thương mại; Mã kiểu loại; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 38; ô nguồn: Giá trị: Mã kiểu loại:; Trường/hạng mục: Nhãn hiệu/Tên thương mại:
- **TT-47-2024-BGTVT::p38::t1::Số khung:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 38–38: Biểu mẫu có các trường: Số khung; Vị trí; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 38; ô nguồn: Giá trị: Vị trí:; Trường/hạng mục: Số khung:
- **TT-47-2024-BGTVT::p38::t1::Số động cơ:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 38–38: Biểu mẫu có các trường: Số động cơ; Vị trí; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 38; ô nguồn: Giá trị: Vị trí:; Trường/hạng mục: Số động cơ:
- **TT-47-2024-BGTVT::p38::t1::Năm sản xuất:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 38–38: Biểu mẫu có các trường: Năm sản xuất; Nước sản xuất; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 38; ô nguồn: Giá trị: Nước sản xuất:; Trường/hạng mục: Năm sản xuất:

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 22. TT-47-2024-BGTVT::p38::t2

- Văn bản: `TT-47-2024-BGTVT`; PDF trang: `38`; loại: `form_schema`; trạng thái: `needs_semantic_review`.
- Source hash: `sha256:fedf415228c2c0326f54be3dc50ec1b8eccfcfab5b030d57699ed87c5ed42b05`.

### Bảng chuẩn hóa đối chiếu PDF

| Trường/hạng mục | Giá trị |
| --- | --- |
| Khối lượng bản thân (kg): |  |
| Kích thước bao (DxRxC) (mm): |  |
| Động cơ đốt trong | Động cơ điện |
| - Ký hiệu, loại động cơ: | - Ký hiệu, loại động cơ: |
| - Loại nhiên liệu: | - Công suất lớn nhất (kW): |
| - Công suất lớn nhất/Tốc độ quay (kW/rpm): |  |
| - Loại ắc quy/điện áp-dung lượng (V-kWh): |  |
| Vận tốc di chuyển lớn nhất (km/h): |  |

### Facts / schema dùng cho embedding

- **TT-47-2024-BGTVT::p38::t2::Kích thước bao (DxRxC) (mm):** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 38–38: Biểu mẫu có các trường: Kích thước bao (DxRxC) (mm); giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 38; ô nguồn: Giá trị: [trống]; Trường/hạng mục: Kích thước bao (DxRxC) (mm):
- **TT-47-2024-BGTVT::p38::t2::Động cơ đốt trong** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 38–38: Biểu mẫu có các trường: Động cơ đốt trong; Động cơ điện; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 38; ô nguồn: Giá trị: Động cơ điện; Trường/hạng mục: Động cơ đốt trong
- **TT-47-2024-BGTVT::p38::t2::- Ký hiệu, loại động cơ:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 38–38: Biểu mẫu có các trường: - Ký hiệu, loại động cơ; - Ký hiệu, loại động cơ; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 38; ô nguồn: Giá trị: - Ký hiệu, loại động cơ:; Trường/hạng mục: - Ký hiệu, loại động cơ:
- **TT-47-2024-BGTVT::p38::t2::- Loại nhiên liệu:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 38–38: Biểu mẫu có các trường: - Loại nhiên liệu; - Công suất lớn nhất (kW); giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 38; ô nguồn: Giá trị: - Công suất lớn nhất (kW):; Trường/hạng mục: - Loại nhiên liệu:
- **TT-47-2024-BGTVT::p38::t2::- Công suất lớn nhất/Tốc độ quay (kW/rpm):** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 38–38: Biểu mẫu có các trường: - Công suất lớn nhất/Tốc độ quay (kW/rpm); giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 38; ô nguồn: Giá trị: [trống]; Trường/hạng mục: - Công suất lớn nhất/Tốc độ quay (kW/rpm):
- **TT-47-2024-BGTVT::p38::t2::- Loại ắc quy/điện áp-dung lượng (V-kWh):** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 38–38: Biểu mẫu có các trường: - Loại ắc quy/điện áp-dung lượng (V-kWh); giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 38; ô nguồn: Giá trị: [trống]; Trường/hạng mục: - Loại ắc quy/điện áp-dung lượng (V-kWh):
- **TT-47-2024-BGTVT::p38::t2::Vận tốc di chuyển lớn nhất (km/h):** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 38–38: Biểu mẫu có các trường: Vận tốc di chuyển lớn nhất (km/h); giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 38; ô nguồn: Giá trị: [trống]; Trường/hạng mục: Vận tốc di chuyển lớn nhất (km/h):

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 23. TT-47-2024-BGTVT::p38::t3

- Văn bản: `TT-47-2024-BGTVT`; PDF trang: `38`; loại: `generic_table`; trạng thái: `needs_semantic_review`.
- Source hash: `sha256:dcbc96b9b39b738d02d1aef23248d92354f1209f6b22e11b75926eb8def54568`.

### Bảng chuẩn hóa đối chiếu PDF

| Thông số kỹ thuật | Giá trị | Đơn vị |
| --- | --- | --- |
| Thông số kỹ thuật | Giá trị | Đơn vị |

### Facts / schema dùng cho embedding

- **TT-47-2024-BGTVT::p38::t3::r1** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 38–38: Biểu mẫu có các trường/cột: Thông số kỹ thuật; Giá trị; Đơn vị; chưa có giá trị được điền.  
  - Nguồn: trang 38; ô nguồn: Giá trị: [trống]; Thông số kỹ thuật: [trống]; Đơn vị: [trống]

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 24. TT-47-2024-BGTVT::p39::t1

- Văn bản: `TT-47-2024-BGTVT`; PDF trang: `39`; loại: `generic_table`; trạng thái: `needs_semantic_review`.
- Source hash: `sha256:13f5b5a137ab6b4797aebf2212dd597afe34154cd29e7ccd1f8470753e7a31ae`.

### Bảng chuẩn hóa đối chiếu PDF

| Danh mục | Lần kiểm định trong ngày — Lần 1 | Lần kiểm định trong ngày — Lần 2 | Lần kiểm định trong ngày — Lần 3 | Ghi chú |
| --- | --- | --- | --- | --- |
| Danh mục | Lần kiểm định trong ngày |  |  | Ghi chú |
|  | Lần 1 | Lần 2 | Lần 3 |  |
| 1. Danh mục tiếp nhận hồ sơ |  |  |  |  |
| Giấy tờ về đăng ký xe | [ ] | [ ] | [ ] |  |
| Bản chính Chứng nhận đăng ký xe tạm thời | [ ] | [ ] | [ ] |  |
| Bản chà số khung, số động cơ | [ ] | [ ] | [ ] |  |
| Bản sao Phiếu kiểm tra chất lượng xuất xưởng | [ ] | [ ] | [ ] |  |
| Văn bản đề nghị kiểm định ATKT và BVMT xe cơ giới chạy rà trước khi thử nghiệm khí thải | [ ] | [ ] | [ ] |  |
| Đơn đề nghị cấp lại GCN kiểm định, tem kiểm định | [ ] | [ ] | [ ] |  |
| Bản chính Giấy chứng nhận cải tạo | [ ] | [ ] | [ ] |  |
| GCN kết quả kiểm định còn hiệu lực đối với thiết bị nâng, xi téc | [ ] | [ ] | [ ] |  |
| Văn bản đề nghị kiểm định ngoài cơ sở đăng kiểm | [ ] | [ ] | [ ] |  |
| 2. Hồ sơ kiểm định |  |  |  |  |
| Số phiếu kiểm định |  |  |  |  |
| Số quản lý hồ sơ phương tiện |  |  |  |  |

### Facts / schema dùng cho embedding

- **TT-47-2024-BGTVT::p39::t1::Giấy tờ về đăng ký xe** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 39–39: Hàng Giấy tờ về đăng ký xe xác định Giấy tờ về đăng ký xe; Lần kiểm định trong ngày — Lần 1: [ ]; Lần kiểm định trong ngày — Lần 2: [ ]; Lần kiểm định trong ngày — Lần 3: [ ] .  
  - Nguồn: trang 39; ô nguồn: Danh mục: Giấy tờ về đăng ký xe; Ghi chú: [trống]; Lần kiểm định trong ngày — Lần 1: [ ]; Lần kiểm định trong ngày — Lần 2: [ ]; Lần kiểm định trong ngày — Lần 3: [ ]
- **TT-47-2024-BGTVT::p39::t1::Bản chính Chứng nhận đăng ký xe tạm thời** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 39–39: Hàng Bản chính Chứng nhận đăng ký xe tạm thời xác định Bản chính Chứng nhận đăng ký xe tạm thời; Lần kiểm định trong ngày — Lần 1: [ ]; Lần kiểm định trong ngày — Lần 2: [ ]; Lần kiểm định trong ngày — Lần 3: [ ] .  
  - Nguồn: trang 39; ô nguồn: Danh mục: Bản chính Chứng nhận đăng ký xe tạm thời; Ghi chú: [trống]; Lần kiểm định trong ngày — Lần 1: [ ]; Lần kiểm định trong ngày — Lần 2: [ ]; Lần kiểm định trong ngày — Lần 3: [ ]
- **TT-47-2024-BGTVT::p39::t1::Bản chà số khung, số động cơ** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 39–39: Hàng Bản chà số khung, số động cơ xác định Bản chà số khung, số động cơ; Lần kiểm định trong ngày — Lần 1: [ ]; Lần kiểm định trong ngày — Lần 2: [ ]; Lần kiểm định trong ngày — Lần 3: [ ] .  
  - Nguồn: trang 39; ô nguồn: Danh mục: Bản chà số khung, số động cơ; Ghi chú: [trống]; Lần kiểm định trong ngày — Lần 1: [ ]; Lần kiểm định trong ngày — Lần 2: [ ]; Lần kiểm định trong ngày — Lần 3: [ ]
- **TT-47-2024-BGTVT::p39::t1::Bản sao Phiếu kiểm tra chất lượng xuất xưởng** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 39–39: Hàng Bản sao Phiếu kiểm tra chất lượng xuất xưởng xác định Bản sao Phiếu kiểm tra chất lượng xuất xưởng; Lần kiểm định trong ngày — Lần 1: [ ]; Lần kiểm định trong ngày — Lần 2: [ ]; Lần kiểm định trong ngày — Lần 3: [ ] .  
  - Nguồn: trang 39; ô nguồn: Danh mục: Bản sao Phiếu kiểm tra chất lượng xuất xưởng; Ghi chú: [trống]; Lần kiểm định trong ngày — Lần 1: [ ]; Lần kiểm định trong ngày — Lần 2: [ ]; Lần kiểm định trong ngày — Lần 3: [ ]
- **TT-47-2024-BGTVT::p39::t1::Văn bản đề nghị kiểm định ATKT và BVMT xe cơ giới chạy rà trước khi thử nghiệm khí thải** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 39–39: Hàng Văn bản đề nghị kiểm định ATKT và BVMT xe cơ giới chạy rà trước khi thử nghiệm khí thải xác định Văn bản đề nghị kiểm định ATKT và BVMT xe cơ giới chạy rà trước khi thử nghiệm khí thải; Lần kiểm định trong ngày — Lần 1: [ ]; Lần kiểm định trong ngày — Lần 2: [ ]; Lần kiểm định trong ngày — Lần 3: [ ] .  
  - Nguồn: trang 39; ô nguồn: Danh mục: Văn bản đề nghị kiểm định ATKT và BVMT xe cơ giới chạy rà trước khi thử nghiệm khí thải; Ghi chú: [trống]; Lần kiểm định trong ngày — Lần 1: [ ]; Lần kiểm định trong ngày — Lần 2: [ ]; Lần kiểm định trong ngày — Lần 3: [ ]
- **TT-47-2024-BGTVT::p39::t1::Đơn đề nghị cấp lại GCN kiểm định, tem kiểm định** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 39–39: Hàng Đơn đề nghị cấp lại GCN kiểm định, tem kiểm định xác định Đơn đề nghị cấp lại GCN kiểm định, tem kiểm định; Lần kiểm định trong ngày — Lần 1: [ ]; Lần kiểm định trong ngày — Lần 2: [ ]; Lần kiểm định trong ngày — Lần 3: [ ] .  
  - Nguồn: trang 39; ô nguồn: Danh mục: Đơn đề nghị cấp lại GCN kiểm định, tem kiểm định; Ghi chú: [trống]; Lần kiểm định trong ngày — Lần 1: [ ]; Lần kiểm định trong ngày — Lần 2: [ ]; Lần kiểm định trong ngày — Lần 3: [ ]
- **TT-47-2024-BGTVT::p39::t1::Bản chính Giấy chứng nhận cải tạo** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 39–39: Hàng Bản chính Giấy chứng nhận cải tạo xác định Bản chính Giấy chứng nhận cải tạo; Lần kiểm định trong ngày — Lần 1: [ ]; Lần kiểm định trong ngày — Lần 2: [ ]; Lần kiểm định trong ngày — Lần 3: [ ] .  
  - Nguồn: trang 39; ô nguồn: Danh mục: Bản chính Giấy chứng nhận cải tạo; Ghi chú: [trống]; Lần kiểm định trong ngày — Lần 1: [ ]; Lần kiểm định trong ngày — Lần 2: [ ]; Lần kiểm định trong ngày — Lần 3: [ ]
- **TT-47-2024-BGTVT::p39::t1::GCN kết quả kiểm định còn hiệu lực đối với thiết bị nâng, xi téc** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 39–39: Hàng GCN kết quả kiểm định còn hiệu lực đối với thiết bị nâng, xi téc xác định GCN kết quả kiểm định còn hiệu lực đối với thiết bị nâng, xi téc; Lần kiểm định trong ngày — Lần 1: [ ]; Lần kiểm định trong ngày — Lần 2: [ ]; Lần kiểm định trong ngày — Lần 3: [ ] .  
  - Nguồn: trang 39; ô nguồn: Danh mục: GCN kết quả kiểm định còn hiệu lực đối với thiết bị nâng, xi téc; Ghi chú: [trống]; Lần kiểm định trong ngày — Lần 1: [ ]; Lần kiểm định trong ngày — Lần 2: [ ]; Lần kiểm định trong ngày — Lần 3: [ ]
- **TT-47-2024-BGTVT::p39::t1::Văn bản đề nghị kiểm định ngoài cơ sở đăng kiểm** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 39–39: Hàng Văn bản đề nghị kiểm định ngoài cơ sở đăng kiểm xác định Văn bản đề nghị kiểm định ngoài cơ sở đăng kiểm; Lần kiểm định trong ngày — Lần 1: [ ]; Lần kiểm định trong ngày — Lần 2: [ ]; Lần kiểm định trong ngày — Lần 3: [ ] .  
  - Nguồn: trang 39; ô nguồn: Danh mục: Văn bản đề nghị kiểm định ngoài cơ sở đăng kiểm; Ghi chú: [trống]; Lần kiểm định trong ngày — Lần 1: [ ]; Lần kiểm định trong ngày — Lần 2: [ ]; Lần kiểm định trong ngày — Lần 3: [ ]
- **TT-47-2024-BGTVT::p39::t1::Số phiếu kiểm định** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 39–39: Hàng Số phiếu kiểm định của biểu mẫu có trường Số phiếu kiểm định; các giá trị chi tiết chưa được điền.  
  - Nguồn: trang 39; ô nguồn: Danh mục: Số phiếu kiểm định; Ghi chú: [trống]; Lần kiểm định trong ngày — Lần 1: [trống]; Lần kiểm định trong ngày — Lần 2: [trống]; Lần kiểm định trong ngày — Lần 3: [trống]
- **TT-47-2024-BGTVT::p39::t1::Số quản lý hồ sơ phương tiện** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 39–39: Hàng Số quản lý hồ sơ phương tiện của biểu mẫu có trường Số quản lý hồ sơ phương tiện; các giá trị chi tiết chưa được điền.  
  - Nguồn: trang 39; ô nguồn: Danh mục: Số quản lý hồ sơ phương tiện; Ghi chú: [trống]; Lần kiểm định trong ngày — Lần 1: [trống]; Lần kiểm định trong ngày — Lần 2: [trống]; Lần kiểm định trong ngày — Lần 3: [trống]

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 25. TT-47-2024-BGTVT::p43-44::t1

- Văn bản: `TT-47-2024-BGTVT`; PDF trang: `43–44`; loại: `generic_table`; trạng thái: `needs_semantic_review`.
- Source hash: `sha256:e9d4b704e0714523c6ca16a3b4da9b022ab8dcad8f0a306f896330c20e9b8a31`.

### Bảng chuẩn hóa đối chiếu PDF

| TT | Loại phương tiện | Chu kỳ (tháng) — Chu kỳ đầu (1) | Chu kỳ (tháng) — Chu kỳ định kỳ (2) |
| --- | --- | --- | --- |
| TT | Loại phương tiện | Chu kỳ (tháng) |  |
|  |  | Chu kỳ đầu (1) | Chu kỳ định kỳ (2) |
| 1. Ô tô chở người đến 08 chỗ (không kể chỗ của người của lái xe) không kinh doanh vận tải |  | 36 |  |
| 1.1 | Thời gian sản xuất đến 07 năm |  | 24 |
| 1.2 | Thời gian sản xuất trên 07 năm đến 20 năm |  | 12 |
| 1.3 | Thời gian sản xuất trên 20 năm |  | 06 |
| 2. Ô tô chở người các loại đến 08 chỗ (không kể chỗ của người của lái xe) có kinh doanh vận tải |  | 24 |  |
| 2.1 | Thời gian sản xuất đến 05 năm |  | 12 |
| 2.2 | Thời gian sản xuất trên 05 năm |  | 06 |
| 2.3 | Có cải tạo (3) | 12 | 06 |
| 3. Ô tô chở người các loại trên 08 chỗ (không kể chỗ của người của lái xe) và ô tô chở người chuyên dùng |  | 24 |  |
| 3.1 | Thời gian sản xuất đến 05 năm |  | 12 |
| 3.2 | Thời gian sản xuất trên 05 năm |  | 06 |
| 3.3 | Có cải tạo (3) | 12 | 06 |
| 3.4 | Ô tô chở người các loại trên 08 chỗ (không kể chỗ của người của lái xe), đã sản xuất từ 15 năm trở lên (kể cả ô tô chở người trên 08 chỗ (không kể chỗ của người của lái xe) đã cải tạo thành ô tô chở người đến 08 chỗ (không kể chỗ của người của lái xe)) |  | 03 |
| 4. Ô tô tải các loại, ô tô chuyên dùng, ô tô đầu kéo, rơ moóc, sơmi rơ moóc |  | 24 |  |
| 4.1 | Ô tô tải các loại, ô tô chuyên dùng, ô tô đầu kéo có thời gian sản xuất đến 07 năm; rơ moóc, sơmi rơ moóc có thời gian sản xuất đến 12 năm |  | 12 |
| 4.2 | Ô tô tải các loại, ô tô chuyên dùng, ô tô đầu kéo có thời gian sản xuất trên 07 năm; rơ moóc, sơmi rơ moóc có thời gian sản xuất trên 12 năm |  | 06 |
| 4.3 | Có cải tạo (3) | 12 | 06 |
| 5. Xe chở người bốn bánh có gắn động cơ |  | 18 | 12 |
| 6. Xe chở hàng bốn bánh có gắn động cơ |  | 12 | 06 |
| 7. Xe máy chuyên dùng |  | 18 | 12 |
| 8. Xe mô tô, xe gắn máy |  | Chu kỳ kiểm định (tháng) |  |
| 8.1 | Thời gian sản xuất đến 05 năm | 60 (4) |  |
| 8.2 | Thời gian sản xuất trên 05 năm đến 12 năm | 24 |  |
| 8.3 | Thời gian sản xuất trên 12 năm | 12 |  |

### Facts / schema dùng cho embedding

- **TT-47-2024-BGTVT::p43-44::t1::1. Ô tô chở người đến 08 chỗ (không kể chỗ của người của lái xe) không kinh doanh vận tải** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 1. Ô tô chở người đến 08 chỗ (không kể chỗ của người của lái xe) không kinh doanh vận tải xác định 1. Ô tô chở người đến 08 chỗ (không kể chỗ của người của lái xe) không kinh doanh vận tải; Chu kỳ (tháng) — Chu kỳ đầu (1): 36.  
  - Nguồn: trang 43–44; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1): 36; Chu kỳ (tháng) — Chu kỳ định kỳ (2): [trống]; Loại phương tiện: [trống]; TT: 1. Ô tô chở người đến 08 chỗ (không kể chỗ của người của lái xe) không kinh doanh vận tải
- **TT-47-2024-BGTVT::p43-44::t1::1.1** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 1.1 xác định Thời gian sản xuất đến 07 năm; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 24.  
  - Nguồn: trang 43–44; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1): [trống]; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 24; Loại phương tiện: Thời gian sản xuất đến 07 năm; TT: 1.1
- **TT-47-2024-BGTVT::p43-44::t1::1.2** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 1.2 xác định Thời gian sản xuất trên 07 năm đến 20 năm; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 12.  
  - Nguồn: trang 43–44; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1): [trống]; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 12; Loại phương tiện: Thời gian sản xuất trên 07 năm đến 20 năm; TT: 1.2
- **TT-47-2024-BGTVT::p43-44::t1::1.3** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 1.3 xác định Thời gian sản xuất trên 20 năm; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 06.  
  - Nguồn: trang 43–44; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1): [trống]; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 06; Loại phương tiện: Thời gian sản xuất trên 20 năm; TT: 1.3
- **TT-47-2024-BGTVT::p43-44::t1::2. Ô tô chở người các loại đến 08 chỗ (không kể chỗ của người của lái xe) có kinh doanh vận tải** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 2. Ô tô chở người các loại đến 08 chỗ (không kể chỗ của người của lái xe) có kinh doanh vận tải xác định 2. Ô tô chở người các loại đến 08 chỗ (không kể chỗ của người của lái xe) có kinh doanh vận tải; Chu kỳ (tháng) — Chu kỳ đầu (1): 24.  
  - Nguồn: trang 43–44; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1): 24; Chu kỳ (tháng) — Chu kỳ định kỳ (2): [trống]; Loại phương tiện: [trống]; TT: 2. Ô tô chở người các loại đến 08 chỗ (không kể chỗ của người của lái xe) có kinh doanh vận tải
- **TT-47-2024-BGTVT::p43-44::t1::2.1** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 2.1 xác định Thời gian sản xuất đến 05 năm; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 12.  
  - Nguồn: trang 43–44; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1): [trống]; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 12; Loại phương tiện: Thời gian sản xuất đến 05 năm; TT: 2.1
- **TT-47-2024-BGTVT::p43-44::t1::2.2** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 2.2 xác định Thời gian sản xuất trên 05 năm; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 06.  
  - Nguồn: trang 43–44; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1): [trống]; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 06; Loại phương tiện: Thời gian sản xuất trên 05 năm; TT: 2.2
- **TT-47-2024-BGTVT::p43-44::t1::2.3** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 2.3 xác định Có cải tạo (3); Chu kỳ (tháng) — Chu kỳ đầu (1): 12; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 06.  
  - Nguồn: trang 43–44; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1): 12; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 06; Loại phương tiện: Có cải tạo (3); TT: 2.3
- **TT-47-2024-BGTVT::p43-44::t1::3. Ô tô chở người các loại trên 08 chỗ (không kể chỗ của người của lái xe) và ô tô chở người chuyên dùng** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 3. Ô tô chở người các loại trên 08 chỗ (không kể chỗ của người của lái xe) và ô tô chở người chuyên dùng xác định 3. Ô tô chở người các loại trên 08 chỗ (không kể chỗ của người của lái xe) và ô tô chở người chuyên dùng; Chu kỳ (tháng) — Chu kỳ đầu (1): 24.  
  - Nguồn: trang 43–44; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1): 24; Chu kỳ (tháng) — Chu kỳ định kỳ (2): [trống]; Loại phương tiện: [trống]; TT: 3. Ô tô chở người các loại trên 08 chỗ (không kể chỗ của người của lái xe) và ô tô chở người chuyên dùng
- **TT-47-2024-BGTVT::p43-44::t1::3.1** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 3.1 xác định Thời gian sản xuất đến 05 năm; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 12.  
  - Nguồn: trang 43–44; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1): [trống]; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 12; Loại phương tiện: Thời gian sản xuất đến 05 năm; TT: 3.1
- **TT-47-2024-BGTVT::p43-44::t1::3.2** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 3.2 xác định Thời gian sản xuất trên 05 năm; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 06.  
  - Nguồn: trang 43–44; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1): [trống]; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 06; Loại phương tiện: Thời gian sản xuất trên 05 năm; TT: 3.2
- **TT-47-2024-BGTVT::p43-44::t1::3.3** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 3.3 xác định Có cải tạo (3); Chu kỳ (tháng) — Chu kỳ đầu (1): 12; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 06.  
  - Nguồn: trang 43–44; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1): 12; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 06; Loại phương tiện: Có cải tạo (3); TT: 3.3
- **TT-47-2024-BGTVT::p43-44::t1::3.4** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 3.4 xác định Ô tô chở người các loại trên 08 chỗ (không kể chỗ của người của lái xe), đã sản xuất từ 15 năm trở lên (kể cả ô tô chở người trên 08 chỗ (không kể chỗ của người của lái xe) đã cải tạo thành ô tô chở người đến 08 chỗ (không kể chỗ của người của lái xe)); Chu kỳ (tháng) — Chu kỳ định kỳ (2): 03.  
  - Nguồn: trang 43–44; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1): [trống]; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 03; Loại phương tiện: Ô tô chở người các loại trên 08 chỗ (không kể chỗ của người của lái xe), đã sản xuất từ 15 năm trở lên (kể cả ô tô chở người trên 08 chỗ (không kể chỗ của người của lái xe) đã cải tạo thành ô tô chở người đến 08 chỗ (không kể chỗ của người của lái xe)); TT: 3.4
- **TT-47-2024-BGTVT::p43-44::t1::4. Ô tô tải các loại, ô tô chuyên dùng, ô tô đầu kéo, rơ moóc, sơmi rơ moóc** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 4. Ô tô tải các loại, ô tô chuyên dùng, ô tô đầu kéo, rơ moóc, sơmi rơ moóc xác định 4. Ô tô tải các loại, ô tô chuyên dùng, ô tô đầu kéo, rơ moóc, sơmi rơ moóc; Chu kỳ (tháng) — Chu kỳ đầu (1): 24.  
  - Nguồn: trang 43–44; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1): 24; Chu kỳ (tháng) — Chu kỳ định kỳ (2): [trống]; Loại phương tiện: [trống]; TT: 4. Ô tô tải các loại, ô tô chuyên dùng, ô tô đầu kéo, rơ moóc, sơmi rơ moóc
- **TT-47-2024-BGTVT::p43-44::t1::4.1** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 4.1 xác định Ô tô tải các loại, ô tô chuyên dùng, ô tô đầu kéo có thời gian sản xuất đến 07 năm; rơ moóc, sơmi rơ moóc có thời gian sản xuất đến 12 năm; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 12.  
  - Nguồn: trang 43–44; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1): [trống]; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 12; Loại phương tiện: Ô tô tải các loại, ô tô chuyên dùng, ô tô đầu kéo có thời gian sản xuất đến 07 năm; rơ moóc, sơmi rơ moóc có thời gian sản xuất đến 12 năm; TT: 4.1
- **TT-47-2024-BGTVT::p43-44::t1::4.2** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 4.2 xác định Ô tô tải các loại, ô tô chuyên dùng, ô tô đầu kéo có thời gian sản xuất trên 07 năm; rơ moóc, sơmi rơ moóc có thời gian sản xuất trên 12 năm; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 06.  
  - Nguồn: trang 43–44; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1): [trống]; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 06; Loại phương tiện: Ô tô tải các loại, ô tô chuyên dùng, ô tô đầu kéo có thời gian sản xuất trên 07 năm; rơ moóc, sơmi rơ moóc có thời gian sản xuất trên 12 năm; TT: 4.2
- **TT-47-2024-BGTVT::p43-44::t1::4.3** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 4.3 xác định Có cải tạo (3); Chu kỳ (tháng) — Chu kỳ đầu (1): 12; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 06.  
  - Nguồn: trang 43–44; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1): 12; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 06; Loại phương tiện: Có cải tạo (3); TT: 4.3
- **TT-47-2024-BGTVT::p43-44::t1::5. Xe chở người bốn bánh có gắn động cơ** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 5. Xe chở người bốn bánh có gắn động cơ xác định 5. Xe chở người bốn bánh có gắn động cơ; Chu kỳ (tháng) — Chu kỳ đầu (1): 18; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 12.  
  - Nguồn: trang 43–44; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1): 18; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 12; Loại phương tiện: [trống]; TT: 5. Xe chở người bốn bánh có gắn động cơ
- **TT-47-2024-BGTVT::p43-44::t1::6. Xe chở hàng bốn bánh có gắn động cơ** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 6. Xe chở hàng bốn bánh có gắn động cơ xác định 6. Xe chở hàng bốn bánh có gắn động cơ; Chu kỳ (tháng) — Chu kỳ đầu (1): 12; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 06.  
  - Nguồn: trang 43–44; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1): 12; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 06; Loại phương tiện: [trống]; TT: 6. Xe chở hàng bốn bánh có gắn động cơ
- **TT-47-2024-BGTVT::p43-44::t1::7. Xe máy chuyên dùng** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 7. Xe máy chuyên dùng xác định 7. Xe máy chuyên dùng; Chu kỳ (tháng) — Chu kỳ đầu (1): 18; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 12.  
  - Nguồn: trang 43–44; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1): 18; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 12; Loại phương tiện: [trống]; TT: 7. Xe máy chuyên dùng
- **TT-47-2024-BGTVT::p43-44::t1::8. Xe mô tô, xe gắn máy** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 8. Xe mô tô, xe gắn máy xác định 8. Xe mô tô, xe gắn máy; Chu kỳ (tháng) — Chu kỳ đầu (1): Chu kỳ kiểm định (tháng).  
  - Nguồn: trang 43–44; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1): Chu kỳ kiểm định (tháng); Chu kỳ (tháng) — Chu kỳ định kỳ (2): [trống]; Loại phương tiện: [trống]; TT: 8. Xe mô tô, xe gắn máy
- **TT-47-2024-BGTVT::p43-44::t1::8.1** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 8.1 xác định Thời gian sản xuất đến 05 năm; Chu kỳ (tháng) — Chu kỳ đầu (1): 60 (4).  
  - Nguồn: trang 43–44; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1): 60 (4); Chu kỳ (tháng) — Chu kỳ định kỳ (2): [trống]; Loại phương tiện: Thời gian sản xuất đến 05 năm; TT: 8.1
- **TT-47-2024-BGTVT::p43-44::t1::8.2** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 8.2 xác định Thời gian sản xuất trên 05 năm đến 12 năm; Chu kỳ (tháng) — Chu kỳ đầu (1): 24.  
  - Nguồn: trang 43–44; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1): 24; Chu kỳ (tháng) — Chu kỳ định kỳ (2): [trống]; Loại phương tiện: Thời gian sản xuất trên 05 năm đến 12 năm; TT: 8.2
- **TT-47-2024-BGTVT::p43-44::t1::8.3** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 8.3 xác định Thời gian sản xuất trên 12 năm; Chu kỳ (tháng) — Chu kỳ đầu (1): 12.  
  - Nguồn: trang 43–44; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1): 12; Chu kỳ (tháng) — Chu kỳ định kỳ (2): [trống]; Loại phương tiện: Thời gian sản xuất trên 12 năm; TT: 8.3

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 26. TT-47-2024-BGTVT::p49::t1

- Văn bản: `TT-47-2024-BGTVT`; PDF trang: `49`; loại: `form_schema`; trạng thái: `needs_semantic_review`.
- Source hash: `sha256:0c6cb10b43833d2dd24e379ed82a42fb4bcc1133a799330d34f4e24760ecff24`.

### Bảng chuẩn hóa đối chiếu PDF

| Trường/hạng mục | Giá trị |
| --- | --- |
| Cơ sở nhập khẩu: | Điện thoại: |
| Địa chỉ: |  |
| Loại phương tiện: | Mã số VIN: |
| Sử dụng năng lượng sạch, năng lượng xanh, thân thiện môi trường: | [ ] |
| Cho phép tự động hóa: | [ ] Một phần / [ ] Toàn phần |
| Nhãn hiệu/Tên thương mại: | Mã kiểu loại: |
| Số khung: | Vị trí: |
| Số động cơ: | Vị trí: |
| Năm sản xuất: | Nước sản xuất: |

### Facts / schema dùng cho embedding

- **TT-47-2024-BGTVT::p49::t1::Cơ sở nhập khẩu:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Cơ sở nhập khẩu; Điện thoại; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 49; ô nguồn: Giá trị: Điện thoại:; Trường/hạng mục: Cơ sở nhập khẩu:
- **TT-47-2024-BGTVT::p49::t1::Địa chỉ:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Địa chỉ; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 49; ô nguồn: Giá trị: [trống]; Trường/hạng mục: Địa chỉ:
- **TT-47-2024-BGTVT::p49::t1::Loại phương tiện:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Loại phương tiện; Mã số VIN; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 49; ô nguồn: Giá trị: Mã số VIN:; Trường/hạng mục: Loại phương tiện:
- **TT-47-2024-BGTVT::p49::t1::Sử dụng năng lượng sạch, năng lượng xanh, thân thiện môi trường:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Sử dụng năng lượng sạch, năng lượng xanh, thân thiện môi trường; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 49; ô nguồn: Giá trị: [ ]; Trường/hạng mục: Sử dụng năng lượng sạch, năng lượng xanh, thân thiện môi trường:
- **TT-47-2024-BGTVT::p49::t1::Cho phép tự động hóa:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Cho phép tự động hóa; [ ] Một phần / [ ] Toàn phần; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 49; ô nguồn: Giá trị: [ ] Một phần / [ ] Toàn phần; Trường/hạng mục: Cho phép tự động hóa:
- **TT-47-2024-BGTVT::p49::t1::Nhãn hiệu/Tên thương mại:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Nhãn hiệu/Tên thương mại; Mã kiểu loại; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 49; ô nguồn: Giá trị: Mã kiểu loại:; Trường/hạng mục: Nhãn hiệu/Tên thương mại:
- **TT-47-2024-BGTVT::p49::t1::Số khung:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Số khung; Vị trí; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 49; ô nguồn: Giá trị: Vị trí:; Trường/hạng mục: Số khung:
- **TT-47-2024-BGTVT::p49::t1::Số động cơ:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Số động cơ; Vị trí; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 49; ô nguồn: Giá trị: Vị trí:; Trường/hạng mục: Số động cơ:
- **TT-47-2024-BGTVT::p49::t1::Năm sản xuất:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Năm sản xuất; Nước sản xuất; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 49; ô nguồn: Giá trị: Nước sản xuất:; Trường/hạng mục: Năm sản xuất:

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 27. TT-47-2024-BGTVT::p49::t2

- Văn bản: `TT-47-2024-BGTVT`; PDF trang: `49`; loại: `form_schema`; trạng thái: `needs_semantic_review`.
- Source hash: `sha256:ce615ccbd4b47c57ed9e6191ce6ac3d3b3d839d16956ac96167514821b93e14a`.

### Bảng chuẩn hóa đối chiếu PDF

| Trường/hạng mục | Giá trị |
| --- | --- |
| Thông số kích thước, khối lượng cơ bản |  |
| Kích thước bao (DxRxC) (mm): |  |
| Kích thước lòng/bao thùng xe/ bao ngoài xi téc (mm): |  |
| Công thức bánh xe: | Vết bánh xe (mm): |
| Khoảng cách trục (mm): | Số người cho phép chở (ngồi/đứng/nằm): (không bao gồm người lái) |
| Khối lượng bản thân (kg): | Khối lượng kéo theo thiết kế/cho phép lớn nhất (kg): / |
| Khối lượng hàng chuyên chở theo thiết kế (kg): | Khối lượng hàng chuyên chở cho phép lớn nhất (kg): |
| Khối lượng toàn bộ theo thiết kế (kg): | Khối lượng toàn bộ cho phép lớn nhất (kg): |
| Động cơ đốt trong |  |
| Ký hiệu: | Loại động cơ: |
| Loại nhiên liệu: | Thể tích làm việc (cm³): |
| Xe hybrid: [ ] Có sạc ngoài / [ ] Không có sạc ngoài | Mô men xoắn lớn nhất/Tốc độ quay (N.m/rpm): |
| Công suất lớn nhất/Tốc độ quay (kW/rpm): |  |
| Động cơ điện |  |
| Ký hiệu: | Loại động cơ: |
| Công suất lớn nhất của động cơ điện (kW): | Loại ắc quy/điện áp-dung lượng (V-kWh): |
| Hệ thống truyền lực |  |
| Kiểu ly hợp: | Dẫn động ly hợp: |
| Kiểu hộp số chính: Số cấp tiến: | Có hộp số phụ: Số cấp tiến: |
| Trục dẫn hướng: | Trục chủ động: |

### Facts / schema dùng cho embedding

- **TT-47-2024-BGTVT::p49::t2::Kích thước bao (DxRxC) (mm):** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Kích thước bao (DxRxC) (mm); giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 49; ô nguồn: Giá trị: [trống]; Trường/hạng mục: Kích thước bao (DxRxC) (mm):
- **TT-47-2024-BGTVT::p49::t2::Kích thước lòng/bao thùng xe/ bao ngoài xi téc (mm):** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Kích thước lòng/bao thùng xe/ bao ngoài xi téc (mm); giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 49; ô nguồn: Giá trị: [trống]; Trường/hạng mục: Kích thước lòng/bao thùng xe/ bao ngoài xi téc (mm):
- **TT-47-2024-BGTVT::p49::t2::Công thức bánh xe:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Công thức bánh xe; Vết bánh xe (mm); giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 49; ô nguồn: Giá trị: Vết bánh xe (mm):; Trường/hạng mục: Công thức bánh xe:
- **TT-47-2024-BGTVT::p49::t2::Khoảng cách trục (mm):** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Khoảng cách trục (mm); Số người cho phép chở (ngồi/đứng/nằm): (không bao gồm người lái); giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 49; ô nguồn: Giá trị: Số người cho phép chở (ngồi/đứng/nằm): (không bao gồm người lái); Trường/hạng mục: Khoảng cách trục (mm):
- **TT-47-2024-BGTVT::p49::t2::Khối lượng bản thân (kg):** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Khối lượng bản thân (kg); Khối lượng kéo theo thiết kế/cho phép lớn nhất (kg): /; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 49; ô nguồn: Giá trị: Khối lượng kéo theo thiết kế/cho phép lớn nhất (kg): /; Trường/hạng mục: Khối lượng bản thân (kg):
- **TT-47-2024-BGTVT::p49::t2::Khối lượng hàng chuyên chở theo thiết kế (kg):** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Khối lượng hàng chuyên chở theo thiết kế (kg); Khối lượng hàng chuyên chở cho phép lớn nhất (kg); giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 49; ô nguồn: Giá trị: Khối lượng hàng chuyên chở cho phép lớn nhất (kg):; Trường/hạng mục: Khối lượng hàng chuyên chở theo thiết kế (kg):
- **TT-47-2024-BGTVT::p49::t2::Khối lượng toàn bộ theo thiết kế (kg):** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Khối lượng toàn bộ theo thiết kế (kg); Khối lượng toàn bộ cho phép lớn nhất (kg); giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 49; ô nguồn: Giá trị: Khối lượng toàn bộ cho phép lớn nhất (kg):; Trường/hạng mục: Khối lượng toàn bộ theo thiết kế (kg):
- **TT-47-2024-BGTVT::p49::t2::Ký hiệu:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Ký hiệu; Loại động cơ; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 49; ô nguồn: Giá trị: Loại động cơ:; Trường/hạng mục: Ký hiệu:
- **TT-47-2024-BGTVT::p49::t2::Loại nhiên liệu:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Loại nhiên liệu; Thể tích làm việc (cm³); giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 49; ô nguồn: Giá trị: Thể tích làm việc (cm³):; Trường/hạng mục: Loại nhiên liệu:
- **TT-47-2024-BGTVT::p49::t2::Xe hybrid: [ ] Có sạc ngoài / [ ] Không có sạc ngoài** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Xe hybrid: [ ] Có sạc ngoài / [ ] Không có sạc ngoài; Mô men xoắn lớn nhất/Tốc độ quay (N.m/rpm); giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 49; ô nguồn: Giá trị: Mô men xoắn lớn nhất/Tốc độ quay (N.m/rpm):; Trường/hạng mục: Xe hybrid: [ ] Có sạc ngoài / [ ] Không có sạc ngoài
- **TT-47-2024-BGTVT::p49::t2::Công suất lớn nhất/Tốc độ quay (kW/rpm):** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Công suất lớn nhất/Tốc độ quay (kW/rpm); giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 49; ô nguồn: Giá trị: [trống]; Trường/hạng mục: Công suất lớn nhất/Tốc độ quay (kW/rpm):
- **TT-47-2024-BGTVT::p49::t2::Ký hiệu:::n2** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Ký hiệu; Loại động cơ; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 49; ô nguồn: Giá trị: Loại động cơ:; Trường/hạng mục: Ký hiệu:
- **TT-47-2024-BGTVT::p49::t2::Công suất lớn nhất của động cơ điện (kW):** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Công suất lớn nhất của động cơ điện (kW); Loại ắc quy/điện áp-dung lượng (V-kWh); giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 49; ô nguồn: Giá trị: Loại ắc quy/điện áp-dung lượng (V-kWh):; Trường/hạng mục: Công suất lớn nhất của động cơ điện (kW):
- **TT-47-2024-BGTVT::p49::t2::Kiểu ly hợp:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Kiểu ly hợp; Dẫn động ly hợp; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 49; ô nguồn: Giá trị: Dẫn động ly hợp:; Trường/hạng mục: Kiểu ly hợp:
- **TT-47-2024-BGTVT::p49::t2::Kiểu hộp số chính: Số cấp tiến:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Kiểu hộp số chính: Số cấp tiến; Có hộp số phụ: Số cấp tiến; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 49; ô nguồn: Giá trị: Có hộp số phụ: Số cấp tiến:; Trường/hạng mục: Kiểu hộp số chính: Số cấp tiến:
- **TT-47-2024-BGTVT::p49::t2::Trục dẫn hướng:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Trục dẫn hướng; Trục chủ động; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 49; ô nguồn: Giá trị: Trục chủ động:; Trường/hạng mục: Trục dẫn hướng:

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 28. TT-47-2024-BGTVT::p50::t1

- Văn bản: `TT-47-2024-BGTVT`; PDF trang: `50`; loại: `form_schema`; trạng thái: `needs_semantic_review`.
- Source hash: `sha256:4b1aea3ec5762c9003be779cf21c10699e74814f9916b7089f80f77bef344a88`.

### Bảng chuẩn hóa đối chiếu PDF

| Mục | Hạng mục | Nội dung | Kết luận |
| --- | --- | --- | --- |
| Hệ thống lái |  |  |  |
| Kiểu cơ cấu lái: |  | Kiểu dẫn động: |  |
| Hệ thống phanh |  |  |  |
| Cơ cấu phanh: (trục 1, trục 2, …) |  | Kiểu dẫn động phanh chính: |  |
| Loại phanh đỗ: |  | Loại phanh bổ trợ: |  |
| Thông tin các trục |  |  |  |
| Kiểu treo | Kiểu giảm chấn | Số lốp | Cỡ lốp |
| Thiết bị đặc trưng: |  |  |  |
| (Mô tả thiết bị đặc trưng nếu có) |  |  |  |

### Facts / schema dùng cho embedding

- **TT-47-2024-BGTVT::p50::t1::Kiểu cơ cấu lái:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 50–50: Biểu mẫu có các trường: Kiểu cơ cấu lái; Kiểu dẫn động; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 50; ô nguồn: Hạng mục: [trống]; Kết luận: [trống]; Mục: Kiểu cơ cấu lái:; Nội dung: Kiểu dẫn động:
- **TT-47-2024-BGTVT::p50::t1::Cơ cấu phanh: (trục 1, trục 2, …)** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 50–50: Biểu mẫu có các trường: Cơ cấu phanh: (trục 1, trục 2, …); Kiểu dẫn động phanh chính; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 50; ô nguồn: Hạng mục: [trống]; Kết luận: [trống]; Mục: Cơ cấu phanh: (trục 1, trục 2, …); Nội dung: Kiểu dẫn động phanh chính:
- **TT-47-2024-BGTVT::p50::t1::Loại phanh đỗ:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 50–50: Biểu mẫu có các trường: Loại phanh đỗ; Loại phanh bổ trợ; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 50; ô nguồn: Hạng mục: [trống]; Kết luận: [trống]; Mục: Loại phanh đỗ:; Nội dung: Loại phanh bổ trợ:
- **TT-47-2024-BGTVT::p50::t1::Kiểu treo** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 50–50: Biểu mẫu có các trường: Kiểu treo; Kiểu giảm chấn; Số lốp; Cỡ lốp; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 50; ô nguồn: Hạng mục: Kiểu giảm chấn; Kết luận: Cỡ lốp; Mục: Kiểu treo; Nội dung: Số lốp
- **TT-47-2024-BGTVT::p50::t1::Thiết bị đặc trưng:** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 50–50: Biểu mẫu có các trường: Thiết bị đặc trưng; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 50; ô nguồn: Hạng mục: [trống]; Kết luận: [trống]; Mục: Thiết bị đặc trưng:; Nội dung: [trống]

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 29. TT-47-2024-BGTVT::p50::t3

- Văn bản: `TT-47-2024-BGTVT`; PDF trang: `50`; loại: `form_schema`; trạng thái: `needs_semantic_review`.
- Source hash: `sha256:24a0357c811723ddebbea9bf653392b099ef8726fe323a87327a7a74a7bd0c3c`.

### Bảng chuẩn hóa đối chiếu PDF

| Mục | Hạng mục | Nội dung | Kết luận |
| --- | --- | --- | --- |
| Đường kiểm tra phanh(1): ……………………………………………….….................. |  |  |  |
| Thời gian kiểm định: …………………………………………………………………. |  |  |  |
| Địa điểm kiểm định: …………………………………………………………………. |  |  |  |
|  |  |  | ……., ngày… tháng… năm .... Người đề nghị (ký và ghi rõ họ tên) |

### Facts / schema dùng cho embedding

- **TT-47-2024-BGTVT::p50::t3::Thời gian kiểm định: ………………………………………………………………….** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 50–50: Biểu mẫu có các trường: Thời gian kiểm định; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 50; ô nguồn: Hạng mục: [trống]; Kết luận: [trống]; Mục: Thời gian kiểm định: ………………………………………………………………….; Nội dung: [trống]
- **TT-47-2024-BGTVT::p50::t3::Địa điểm kiểm định: ………………………………………………………………….** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 50–50: Biểu mẫu có các trường: Địa điểm kiểm định; giá trị cần điền hiện đang để trống.  
  - Nguồn: trang 50; ô nguồn: Hạng mục: [trống]; Kết luận: [trống]; Mục: Địa điểm kiểm định: ………………………………………………………………….; Nội dung: [trống]

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 30. TT-47-2024-BGTVT::p52-53::t1

- Văn bản: `TT-47-2024-BGTVT`; PDF trang: `52–53`; loại: `inspection_checklist_form`; trạng thái: `verified_visual`.
- Source hash: `sha256:73223e60c8dfedde06873d32fcec08c74bed34db081ec6fd98626ed250aa58a2`.

### Bảng chuẩn hóa đối chiếu PDF

| TT | Hạng mục kiểm tra | Nội dung kiểm tra | Kết luận (1) |
| --- | --- | --- | --- |
| TT | Hạng mục kiểm tra |  | Kết luận(1) |
| I. THÔNG SỐ KỸ THUẬT CỦA XE |  |  |  |
| 1 | Thông số kỹ thuật cơ bản | - Khối lượng bản thân - Kích thước bao (Dài x Rộng x Cao): Động cơ: - Ký hiệu/loại động cơ - Loại nhiên liệu |  |
| 2 | Thông số kỹ thuật đặc trưng (2) |  |  |
| II. KẾT QUẢ KIỂM TRA AN TOÀN KỸ THUẬT VÀ BẢO VỆ MÔI TRƯỜNG |  |  |  |
| 3 | Yêu cầu chung | - Số khung, số động cơ; - Hình dáng, kích thước trọng lượng và kết cấu chung; - Thân vỏ, buồng lái; khung và sàn bệ chính. |  |
| 4 | Động cơ và hệ thống truyền động | - Tình trạng chung, sự hoạt động; - Đối với hệ thống truyền động cơ khí (tình trạng hoạt động; ly hợp); - Đối với hệ thống truyền động thuỷ lực (tình trạng hoạt động; các bơm thuỷ lực, động cơ thuỷ lực; các bộ phận thuỷ lực; dầu thủy lực). |  |
| 5 | Hệ thống di chuyển | - Tình trạng chung, sự hoạt động; - Hệ truyền lực di chuyển (các cụm, tổng thành của hệ truyền lực di chuyển; hệ truyền lực cơ khí/hệ truyền lực thuỷ lực); - Bánh xe (bánh lốp / bánh thép/bánh xích). |  |
| 6 | Hệ thống lái và điều khiển | - Lái bằng vô lăng (vô lăng lái; trục lái; thanh và đòn dẫn động lái; hệ thống trợ lực lái thuỷ lực); - Lái bằng cần lái (cần lái thuỷ lực, hành trình tự do của tay nắm điều khiển cần lái); - Tình trạng hoạt động; lực điều khiển; các chi tiết của hệ thống điều khiển; các thiết bị chỉ thị; cơ cấu hạn chế hành trình. |  |
| 7 | Hệ thống phanh(3) | - Yêu cầu chung: dầu phanh hoặc khí nén; đường ống dẫn dầu phanh hoặc khí nén; cơ cấu điều khiển; hành trình bàn đạp phanh; bình chứa khí nén; lực điều khiển cơ cấu phanh; - Yêu cầu đối với đường thử phanh; - Yêu cầu đối với hiệu quả phanh. |  |
| 8 | Hệ thống treo | - Sự lắp đặt và hoạt động. |  |
| 9 | Hệ thống nhiên liệu | - Yêu cầu đối với hệ thống nhiên liệu xăng hoặc điêzen; - Yêu cầu đối với hệ thống nhiên liệu khí hóa lỏng (LPG), khí thiên nhiên nén (CNG). |  |
| 10 | Hệ thống điện | - Tình trạng chung, sự lắp đặt. |  |
| 11 | Khung và thân vỏ | - Tình trạng chung, sự lắp đặt. |  |
| 12 | Ghế ngồi trong khoang người lái | - Sự lắp đặt, hoạt động. |  |
| 13 | Hệ thống chiếu sáng và tín hiệu | - Đèn chiếu sáng phía trước(5); - Đèn tín hiệu; - Còi điện(5). |  |
| 14 | Gương chiếu hậu, thiết bị quan sát | - Sự lắp đặt, hoạt động. |  |
| 15 | Hệ thống gạt nước | - Tình trạng chung, sự hoạt động. |  |
| 16 | Đồng hồ tốc độ; các đồng hồ đo khác (nếu có) | - Sự hoạt động và hiển thị. |  |
| 17 | Hệ thống công tác | - Tình trạng hoạt động, sự lắp đặt; kết cấu của hệ thống; định vị khi di chuyển. |  |
| 18 | Quy định về bảo vệ môi trường(4)(5) | - Đối với xe sử dụng động cơ cháy do nén; - Đối với xe sử dụng động cơ cháy cưỡng bức; - Tiếng ồn(5). |  |

### Facts / schema dùng cho embedding

- **TT-47-2024-BGTVT::p52-53::t1::1** [verified] — Trong Mẫu số 02, Phiếu kiểm định xe máy chuyên dùng: Mục kiểm tra số 1 là Thông số kỹ thuật cơ bản; nội dung kiểm tra gồm: - Khối lượng bản thân - Kích thước bao (Dài x Rộng x Cao): Động cơ: - Ký hiệu/loại động cơ - Loại nhiên liệu.  
  - Nguồn: trang 52; ô nguồn: Hạng mục kiểm tra: Thông số kỹ thuật cơ bản; Kết luận (1): [trống]; Nội dung kiểm tra: - Khối lượng bản thân - Kích thước bao (Dài x Rộng x Cao): Động cơ: - Ký hiệu/loại động cơ - Loại nhiên liệu; TT: 1
- **TT-47-2024-BGTVT::p52-53::t1::2** [verified] — Trong Mẫu số 02, Phiếu kiểm định xe máy chuyên dùng: Mục kiểm tra số 2 là Thông số kỹ thuật đặc trưng (2); đây là vùng biểu mẫu để ghi thông số kỹ thuật đặc trưng.  
  - Nguồn: trang 52; ô nguồn: Hạng mục kiểm tra: Thông số kỹ thuật đặc trưng (2); Kết luận (1): [trống]; Nội dung kiểm tra: [trống]; TT: 2
- **TT-47-2024-BGTVT::p52-53::t1::3** [verified] — Trong Mẫu số 02, Phiếu kiểm định xe máy chuyên dùng: Mục kiểm tra số 3 là Yêu cầu chung; nội dung kiểm tra gồm: - Số khung, số động cơ; - Hình dáng, kích thước trọng lượng và kết cấu chung; - Thân vỏ, buồng lái; khung và sàn bệ chính.  
  - Nguồn: trang 52; ô nguồn: Hạng mục kiểm tra: Yêu cầu chung; Kết luận (1): [trống]; Nội dung kiểm tra: - Số khung, số động cơ; - Hình dáng, kích thước trọng lượng và kết cấu chung; - Thân vỏ, buồng lái; khung và sàn bệ chính.; TT: 3
- **TT-47-2024-BGTVT::p52-53::t1::4** [verified] — Trong Mẫu số 02, Phiếu kiểm định xe máy chuyên dùng: Mục kiểm tra số 4 là Động cơ và hệ thống truyền động; nội dung kiểm tra gồm: - Tình trạng chung, sự hoạt động; - Đối với hệ thống truyền động cơ khí (tình trạng hoạt động; ly hợp); - Đối với hệ thống truyền động thuỷ lực (tình trạng hoạt động; các bơm thuỷ lực, động cơ thuỷ lực; các bộ phận thuỷ lực; dầu thủy lực).  
  - Nguồn: trang 52; ô nguồn: Hạng mục kiểm tra: Động cơ và hệ thống truyền động; Kết luận (1): [trống]; Nội dung kiểm tra: - Tình trạng chung, sự hoạt động; - Đối với hệ thống truyền động cơ khí (tình trạng hoạt động; ly hợp); - Đối với hệ thống truyền động thuỷ lực (tình trạng hoạt động; các bơm thuỷ lực, động cơ thuỷ lực; các bộ phận thuỷ lực; dầu thủy lực).; TT: 4
- **TT-47-2024-BGTVT::p52-53::t1::5** [verified] — Trong Mẫu số 02, Phiếu kiểm định xe máy chuyên dùng: Mục kiểm tra số 5 là Hệ thống di chuyển; nội dung kiểm tra gồm: - Tình trạng chung, sự hoạt động; - Hệ truyền lực di chuyển (các cụm, tổng thành của hệ truyền lực di chuyển; hệ truyền lực cơ khí/hệ truyền lực thuỷ lực); - Bánh xe (bánh lốp / bánh thép/bánh xích).  
  - Nguồn: trang 52; ô nguồn: Hạng mục kiểm tra: Hệ thống di chuyển; Kết luận (1): [trống]; Nội dung kiểm tra: - Tình trạng chung, sự hoạt động; - Hệ truyền lực di chuyển (các cụm, tổng thành của hệ truyền lực di chuyển; hệ truyền lực cơ khí/hệ truyền lực thuỷ lực); - Bánh xe (bánh lốp / bánh thép/bánh xích).; TT: 5
- **TT-47-2024-BGTVT::p52-53::t1::6** [verified] — Trong Mẫu số 02, Phiếu kiểm định xe máy chuyên dùng: Mục kiểm tra số 6 là Hệ thống lái và điều khiển; nội dung kiểm tra gồm: - Lái bằng vô lăng (vô lăng lái; trục lái; thanh và đòn dẫn động lái; hệ thống trợ lực lái thuỷ lực); - Lái bằng cần lái (cần lái thuỷ lực, hành trình tự do của tay nắm điều khiển cần lái); - Tình trạng hoạt động; lực điều khiển; các chi tiết của hệ thống điều khiển; các thiết bị chỉ thị; cơ cấu hạn chế hành trình.  
  - Nguồn: trang 52; ô nguồn: Hạng mục kiểm tra: Hệ thống lái và điều khiển; Kết luận (1): [trống]; Nội dung kiểm tra: - Lái bằng vô lăng (vô lăng lái; trục lái; thanh và đòn dẫn động lái; hệ thống trợ lực lái thuỷ lực); - Lái bằng cần lái (cần lái thuỷ lực, hành trình tự do của tay nắm điều khiển cần lái); - Tình trạng hoạt động; lực điều khiển; các chi tiết của hệ thống điều khiển; các thiết bị chỉ thị; cơ cấu hạn chế hành trình.; TT: 6
- **TT-47-2024-BGTVT::p52-53::t1::7** [verified] — Trong Mẫu số 02, Phiếu kiểm định xe máy chuyên dùng: Mục kiểm tra số 7 là Hệ thống phanh(3); nội dung kiểm tra gồm: - Yêu cầu chung: dầu phanh hoặc khí nén; đường ống dẫn dầu phanh hoặc khí nén; cơ cấu điều khiển; hành trình bàn đạp phanh; bình chứa khí nén; lực điều khiển cơ cấu phanh; - Yêu cầu đối với đường thử phanh; - Yêu cầu đối với hiệu quả phanh.  
  - Nguồn: trang 53; ô nguồn: Hạng mục kiểm tra: Hệ thống phanh(3); Kết luận (1): [trống]; Nội dung kiểm tra: - Yêu cầu chung: dầu phanh hoặc khí nén; đường ống dẫn dầu phanh hoặc khí nén; cơ cấu điều khiển; hành trình bàn đạp phanh; bình chứa khí nén; lực điều khiển cơ cấu phanh; - Yêu cầu đối với đường thử phanh; - Yêu cầu đối với hiệu quả phanh.; TT: 7
- **TT-47-2024-BGTVT::p52-53::t1::8** [verified] — Trong Mẫu số 02, Phiếu kiểm định xe máy chuyên dùng: Mục kiểm tra số 8 là Hệ thống treo; nội dung kiểm tra gồm: - Sự lắp đặt và hoạt động.  
  - Nguồn: trang 53; ô nguồn: Hạng mục kiểm tra: Hệ thống treo; Kết luận (1): [trống]; Nội dung kiểm tra: - Sự lắp đặt và hoạt động.; TT: 8
- **TT-47-2024-BGTVT::p52-53::t1::9** [verified] — Trong Mẫu số 02, Phiếu kiểm định xe máy chuyên dùng: Mục kiểm tra số 9 là Hệ thống nhiên liệu; nội dung kiểm tra gồm: - Yêu cầu đối với hệ thống nhiên liệu xăng hoặc điêzen; - Yêu cầu đối với hệ thống nhiên liệu khí hóa lỏng (LPG), khí thiên nhiên nén (CNG).  
  - Nguồn: trang 53; ô nguồn: Hạng mục kiểm tra: Hệ thống nhiên liệu; Kết luận (1): [trống]; Nội dung kiểm tra: - Yêu cầu đối với hệ thống nhiên liệu xăng hoặc điêzen; - Yêu cầu đối với hệ thống nhiên liệu khí hóa lỏng (LPG), khí thiên nhiên nén (CNG).; TT: 9
- **TT-47-2024-BGTVT::p52-53::t1::10** [verified] — Trong Mẫu số 02, Phiếu kiểm định xe máy chuyên dùng: Mục kiểm tra số 10 là Hệ thống điện; nội dung kiểm tra gồm: - Tình trạng chung, sự lắp đặt.  
  - Nguồn: trang 53; ô nguồn: Hạng mục kiểm tra: Hệ thống điện; Kết luận (1): [trống]; Nội dung kiểm tra: - Tình trạng chung, sự lắp đặt.; TT: 10
- **TT-47-2024-BGTVT::p52-53::t1::11** [verified] — Trong Mẫu số 02, Phiếu kiểm định xe máy chuyên dùng: Mục kiểm tra số 11 là Khung và thân vỏ; nội dung kiểm tra gồm: - Tình trạng chung, sự lắp đặt.  
  - Nguồn: trang 53; ô nguồn: Hạng mục kiểm tra: Khung và thân vỏ; Kết luận (1): [trống]; Nội dung kiểm tra: - Tình trạng chung, sự lắp đặt.; TT: 11
- **TT-47-2024-BGTVT::p52-53::t1::12** [verified] — Trong Mẫu số 02, Phiếu kiểm định xe máy chuyên dùng: Mục kiểm tra số 12 là Ghế ngồi trong khoang người lái; nội dung kiểm tra gồm: - Sự lắp đặt, hoạt động.  
  - Nguồn: trang 53; ô nguồn: Hạng mục kiểm tra: Ghế ngồi trong khoang người lái; Kết luận (1): [trống]; Nội dung kiểm tra: - Sự lắp đặt, hoạt động.; TT: 12
- **TT-47-2024-BGTVT::p52-53::t1::13** [verified] — Trong Mẫu số 02, Phiếu kiểm định xe máy chuyên dùng: Mục kiểm tra số 13 là Hệ thống chiếu sáng và tín hiệu; nội dung kiểm tra gồm: - Đèn chiếu sáng phía trước(5); - Đèn tín hiệu; - Còi điện(5).  
  - Nguồn: trang 53; ô nguồn: Hạng mục kiểm tra: Hệ thống chiếu sáng và tín hiệu; Kết luận (1): [trống]; Nội dung kiểm tra: - Đèn chiếu sáng phía trước(5); - Đèn tín hiệu; - Còi điện(5).; TT: 13
- **TT-47-2024-BGTVT::p52-53::t1::14** [verified] — Trong Mẫu số 02, Phiếu kiểm định xe máy chuyên dùng: Mục kiểm tra số 14 là Gương chiếu hậu, thiết bị quan sát; nội dung kiểm tra gồm: - Sự lắp đặt, hoạt động.  
  - Nguồn: trang 53; ô nguồn: Hạng mục kiểm tra: Gương chiếu hậu, thiết bị quan sát; Kết luận (1): [trống]; Nội dung kiểm tra: - Sự lắp đặt, hoạt động.; TT: 14
- **TT-47-2024-BGTVT::p52-53::t1::15** [verified] — Trong Mẫu số 02, Phiếu kiểm định xe máy chuyên dùng: Mục kiểm tra số 15 là Hệ thống gạt nước; nội dung kiểm tra gồm: - Tình trạng chung, sự hoạt động.  
  - Nguồn: trang 53; ô nguồn: Hạng mục kiểm tra: Hệ thống gạt nước; Kết luận (1): [trống]; Nội dung kiểm tra: - Tình trạng chung, sự hoạt động.; TT: 15
- **TT-47-2024-BGTVT::p52-53::t1::16** [verified] — Trong Mẫu số 02, Phiếu kiểm định xe máy chuyên dùng: Mục kiểm tra số 16 là Đồng hồ tốc độ; các đồng hồ đo khác (nếu có); nội dung kiểm tra gồm: - Sự hoạt động và hiển thị.  
  - Nguồn: trang 53; ô nguồn: Hạng mục kiểm tra: Đồng hồ tốc độ; các đồng hồ đo khác (nếu có); Kết luận (1): [trống]; Nội dung kiểm tra: - Sự hoạt động và hiển thị.; TT: 16
- **TT-47-2024-BGTVT::p52-53::t1::17** [verified] — Trong Mẫu số 02, Phiếu kiểm định xe máy chuyên dùng: Mục kiểm tra số 17 là Hệ thống công tác; nội dung kiểm tra gồm: - Tình trạng hoạt động, sự lắp đặt; kết cấu của hệ thống; định vị khi di chuyển.  
  - Nguồn: trang 53; ô nguồn: Hạng mục kiểm tra: Hệ thống công tác; Kết luận (1): [trống]; Nội dung kiểm tra: - Tình trạng hoạt động, sự lắp đặt; kết cấu của hệ thống; định vị khi di chuyển.; TT: 17
- **TT-47-2024-BGTVT::p52-53::t1::18** [verified] — Trong Mẫu số 02, Phiếu kiểm định xe máy chuyên dùng: Mục kiểm tra số 18 là Quy định về bảo vệ môi trường(4)(5); nội dung kiểm tra gồm: - Đối với xe sử dụng động cơ cháy do nén; - Đối với xe sử dụng động cơ cháy cưỡng bức; - Tiếng ồn(5).  
  - Nguồn: trang 53; ô nguồn: Hạng mục kiểm tra: Quy định về bảo vệ môi trường(4)(5); Kết luận (1): [trống]; Nội dung kiểm tra: - Đối với xe sử dụng động cơ cháy do nén; - Đối với xe sử dụng động cơ cháy cưỡng bức; - Tiếng ồn(5).; TT: 18

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 31. TT-47-2024-BGTVT::p55::t1

- Văn bản: `TT-47-2024-BGTVT`; PDF trang: `55`; loại: `generic_table`; trạng thái: `needs_semantic_review`.
- Source hash: `sha256:a60e3c37741d41afca0ca7b8f995d3fdd407d51c57f8aee1ee8bda8ab8e48644`.

### Bảng chuẩn hóa đối chiếu PDF

| Thông số | Giá trị | Kết luận |
| --- | --- | --- |
| Thông số | Giá trị | Kết luận |
| Nồng độ CO (%) |  |  |
| Nồng độ HC (ppm) |  |  |
| Tốc độ động cơ (rpm) (min/max) |  |  |
| Độ khói trung bình (%) |  |  |
| Sai lệch lớn nhất các lần đo |  |  |
| Thời gian gia tốc lớn nhất (s) | Ký xác nhận: |  |

### Facts / schema dùng cho embedding

- **TT-47-2024-BGTVT::p55::t1::Nồng độ CO (%)** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 55–55: Hàng Nồng độ CO (%) của biểu mẫu có trường Nồng độ CO (%); các giá trị chi tiết chưa được điền.  
  - Nguồn: trang 55; ô nguồn: Giá trị: [trống]; Kết luận: [trống]; Thông số: Nồng độ CO (%)
- **TT-47-2024-BGTVT::p55::t1::Nồng độ HC (ppm)** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 55–55: Hàng Nồng độ HC (ppm) của biểu mẫu có trường Nồng độ HC (ppm); các giá trị chi tiết chưa được điền.  
  - Nguồn: trang 55; ô nguồn: Giá trị: [trống]; Kết luận: [trống]; Thông số: Nồng độ HC (ppm)
- **TT-47-2024-BGTVT::p55::t1::Tốc độ động cơ (rpm) (min/max)** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 55–55: Hàng Tốc độ động cơ (rpm) (min/max) của biểu mẫu có trường Tốc độ động cơ (rpm) (min/max); các giá trị chi tiết chưa được điền.  
  - Nguồn: trang 55; ô nguồn: Giá trị: [trống]; Kết luận: [trống]; Thông số: Tốc độ động cơ (rpm) (min/max)
- **TT-47-2024-BGTVT::p55::t1::Độ khói trung bình (%)** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 55–55: Hàng Độ khói trung bình (%) của biểu mẫu có trường Độ khói trung bình (%); các giá trị chi tiết chưa được điền.  
  - Nguồn: trang 55; ô nguồn: Giá trị: [trống]; Kết luận: [trống]; Thông số: Độ khói trung bình (%)
- **TT-47-2024-BGTVT::p55::t1::Sai lệch lớn nhất các lần đo** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 55–55: Hàng Sai lệch lớn nhất các lần đo của biểu mẫu có trường Sai lệch lớn nhất các lần đo; các giá trị chi tiết chưa được điền.  
  - Nguồn: trang 55; ô nguồn: Giá trị: [trống]; Kết luận: [trống]; Thông số: Sai lệch lớn nhất các lần đo
- **TT-47-2024-BGTVT::p55::t1::Thời gian gia tốc lớn nhất (s)** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 55–55: Hàng Thời gian gia tốc lớn nhất (s) xác định Thời gian gia tốc lớn nhất (s); Giá trị: Ký xác nhận:.  
  - Nguồn: trang 55; ô nguồn: Giá trị: Ký xác nhận:; Kết luận: [trống]; Thông số: Thời gian gia tốc lớn nhất (s)

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 32. TT-47-2024-BGTVT::p59::t1

- Văn bản: `TT-47-2024-BGTVT`; PDF trang: `59`; loại: `generic_table`; trạng thái: `needs_semantic_review`.
- Source hash: `sha256:ef3fe86cf63cffc084cf72c25dc0b0edbe5be28bcf4036f9b7d5e37ad8e9d46e`.

### Bảng chuẩn hóa đối chiếu PDF

| STT | Số quản lý hồ sơ phương tiện | Biển số đăng ký | Số sêri Giấy chứng nhận, Tem kiểm định | Ghi chú |
| --- | --- | --- | --- | --- |
| STT | Số quản lý hồ sơ phương tiện | Biển số đăng ký | Số sêri Giấy chứng nhận, Tem kiểm định | Ghi chú |

### Facts / schema dùng cho embedding

- **TT-47-2024-BGTVT::p59::t1::r1** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 59–59: Biểu mẫu có các trường/cột: STT; Số quản lý hồ sơ phương tiện; Biển số đăng ký; Số sêri Giấy chứng nhận, Tem kiểm định; Ghi chú; chưa có giá trị được điền.  
  - Nguồn: trang 59; ô nguồn: Biển số đăng ký: [trống]; Ghi chú: [trống]; STT: [trống]; Số quản lý hồ sơ phương tiện: [trống]; Số sêri Giấy chứng nhận, Tem kiểm định: [trống]

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 33. TT-47-2024-BGTVT::p59::t2

- Văn bản: `TT-47-2024-BGTVT`; PDF trang: `59`; loại: `generic_table`; trạng thái: `needs_semantic_review`.
- Source hash: `sha256:71675192cf3d8dad88f15fdb9ef99ac04752a6f60a4f34d630cdc0b6a14bfa2e`.

### Bảng chuẩn hóa đối chiếu PDF

| STT | Số phiếu kiểm định | Biển số đăng ký | Số sêri Giấy chứng nhận, Tem kiểm định | Ghi chú | Chủ xe ký nhận |
| --- | --- | --- | --- | --- | --- |
| STT | Số phiếu kiểm định | Biển số đăng ký | Số sêri Giấy chứng nhận, Tem kiểm định | Ghi chú | Chủ xe ký nhận |

### Facts / schema dùng cho embedding

- **TT-47-2024-BGTVT::p59::t2::r1** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 59–59: Biểu mẫu có các trường/cột: STT; Số phiếu kiểm định; Biển số đăng ký; Số sêri Giấy chứng nhận, Tem kiểm định; Ghi chú; Chủ xe ký nhận; chưa có giá trị được điền.  
  - Nguồn: trang 59; ô nguồn: Biển số đăng ký: [trống]; Chủ xe ký nhận: [trống]; Ghi chú: [trống]; STT: [trống]; Số phiếu kiểm định: [trống]; Số sêri Giấy chứng nhận, Tem kiểm định: [trống]

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 34. TT-47-2024-BGTVT::p59::t3

- Văn bản: `TT-47-2024-BGTVT`; PDF trang: `59`; loại: `generic_table`; trạng thái: `needs_semantic_review`.
- Source hash: `sha256:91d47c49b9e2cdb5280badee59a814e250dc1b2d57fcce90bc7118df94bab2e4`.

### Bảng chuẩn hóa đối chiếu PDF

| STT | Biển số đăng ký | Lý do cấp lại | Số sêri Giấy chứng nhận, Tem kiểm định | Ghi chú | Chủ xe ký nhận |
| --- | --- | --- | --- | --- | --- |
| STT | Biển số đăng ký | Lý do cấp lại | Số sêri Giấy chứng nhận, Tem kiểm định | Ghi chú | Chủ xe ký nhận |

### Facts / schema dùng cho embedding

- **TT-47-2024-BGTVT::p59::t3::r1** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 59–59: Biểu mẫu có các trường/cột: STT; Biển số đăng ký; Lý do cấp lại; Số sêri Giấy chứng nhận, Tem kiểm định; Ghi chú; Chủ xe ký nhận; chưa có giá trị được điền.  
  - Nguồn: trang 59; ô nguồn: Biển số đăng ký: [trống]; Chủ xe ký nhận: [trống]; Ghi chú: [trống]; Lý do cấp lại: [trống]; STT: [trống]; Số sêri Giấy chứng nhận, Tem kiểm định: [trống]

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 35. TT-47-2024-BGTVT::p59::t4

- Văn bản: `TT-47-2024-BGTVT`; PDF trang: `59`; loại: `generic_table`; trạng thái: `needs_semantic_review`.
- Source hash: `sha256:4b1944336c0b0316754e075476ec5a43ef46d2dd2fe0352b0776926821ce4963`.

### Bảng chuẩn hóa đối chiếu PDF

| Số lượng xe — Miễn kiểm định | Số lượng xe — Kiểm định | Giấy chứng nhận, Tem kiểm định — Số lượng cấp | Giấy chứng nhận, Tem kiểm định — Số lượng hỏng | Giấy chứng nhận, Tem kiểm định — Seri hỏng |
| --- | --- | --- | --- | --- |
| Số lượng xe |  | Giấy chứng nhận, Tem kiểm định |  |  |
| Miễn kiểm định | Kiểm định | Số lượng cấp | Số lượng hỏng | Seri hỏng |

### Facts / schema dùng cho embedding

- **TT-47-2024-BGTVT::p59::t4::r1** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 59–59: Biểu mẫu có các trường/cột: Số lượng xe — Miễn kiểm định; Số lượng xe — Kiểm định; Giấy chứng nhận, Tem kiểm định — Số lượng cấp; Giấy chứng nhận, Tem kiểm định — Số lượng hỏng; Giấy chứng nhận, Tem kiểm định — Seri hỏng; chưa có giá trị được điền.  
  - Nguồn: trang 59; ô nguồn: Giấy chứng nhận, Tem kiểm định — Seri hỏng: [trống]; Giấy chứng nhận, Tem kiểm định — Số lượng cấp: [trống]; Giấy chứng nhận, Tem kiểm định — Số lượng hỏng: [trống]; Số lượng xe — Kiểm định: [trống]; Số lượng xe — Miễn kiểm định: [trống]

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 36. TT-47-2024-BGTVT::p63-64::t1

- Văn bản: `TT-47-2024-BGTVT`; PDF trang: `63–64`; loại: `generic_table`; trạng thái: `needs_semantic_review`.
- Source hash: `sha256:d456f7eb3e227be301437fb91fd46802211292b516183f37f3aac8d20c16690d`.

### Bảng chuẩn hóa đối chiếu PDF

| STT | Nội dung tính toán | Nội dung cải tạo — Xe ô tô | Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc |
| --- | --- | --- | --- |
| STT | Nội dung tính toán | Nội dung cải tạo |  |
|  |  | Xe ô tô | Rơ moóc, sơ mi rơ moóc |
| a) | Tính toán các đặc tính động học và động lực học |  |  |
| 1 | Động lực học kéo và khả năng tăng tốc của xe | x(1) | --- |
| 2 | Tính ổn định ngang, ổn định dọc của xe khi không tải và khi đầy tải | x | x |
| 3 | Tính ổn định của xe khi quay vòng | x | --- |
| 4 | Tính ổn định của xe có lắp cơ cấu chuyên dùng khi cơ cấu chuyên dùng hoạt động (2) | x | x |
| 5 | Động học lái | x(3) | x(4) |
| 6 | Động học quay vòng của đoàn xe | --- | x |
| 7 | Động lực học khi phanh | --- | x |
| 8 | Động học cơ cấu nâng hạ thùng xe (5) | x | x |
| b) | Tính toán kiểm nghiệm bền các chi tiết, tổng thành, hệ thống |  |  |
| 1 | Khung xe | x (6) | x |
| 2 | Khung xương của thân xe; dầm ngang sàn xe hoặc dầm ngang của thùng xe; liên kết của thân xe hoặc thùng xe với khung xe; thành thùng xe; mui phủ. | x | x |
| 3 | Khung xương ghế và liên kết của ghế với sàn xe | x | x (7) |
| 4 | Trục các đăng | x (8) | --- |
| 5 | Cầu xe | --- | x |
| 6 | Lốp xe | --- | x |
| 7 | Cơ cấu lái; dẫn động lái | --- | x (4) |
| 8 | Cơ cấu phanh, dẫn động phanh | --- | x |
| 9 | Hệ thống treo | --- | x |
| 10 | Xi téc Vỏ xi téc ở trạng thái vận hành và trạng thái chịu áp suất (nếu có) Mối hàn giữa xi téc và chân đỡ | x | x |
| 11 | Chốt kéo sơ mi rơ moóc; Liên kết chốt kéo với khung sơ mi rơ moóc | --- | x |
| 12 | Chốt hãm công-ten-nơ | --- | x |
| 13 | Liên kết giữa các bộ phận của trang thiết bị chuyên dùng; liên kết các trang thiết bị chuyên dùng với khung xe | x | x |
| 14 | Tính toán kiểm tra phụ tải điện (9) | x |  |
| 15 | Các tính toán khác (nếu có) (10) | x | x |

### Facts / schema dùng cho embedding

- **TT-47-2024-BGTVT::p63-64::t1::1** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 1 xác định Động lực học kéo và khả năng tăng tốc của xe; Nội dung cải tạo — Xe ô tô: có áp dụng (1); Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: không áp dụng.  
  - Nguồn: trang 63–64; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: ---; Nội dung cải tạo — Xe ô tô: x(1); Nội dung tính toán: Động lực học kéo và khả năng tăng tốc của xe; STT: 1
- **TT-47-2024-BGTVT::p63-64::t1::2** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 2 xác định Tính ổn định ngang, ổn định dọc của xe khi không tải và khi đầy tải; Nội dung cải tạo — Xe ô tô: có áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng.  
  - Nguồn: trang 63–64; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: x; Nội dung cải tạo — Xe ô tô: x; Nội dung tính toán: Tính ổn định ngang, ổn định dọc của xe khi không tải và khi đầy tải; STT: 2
- **TT-47-2024-BGTVT::p63-64::t1::3** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 3 xác định Tính ổn định của xe khi quay vòng; Nội dung cải tạo — Xe ô tô: có áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: không áp dụng.  
  - Nguồn: trang 63–64; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: ---; Nội dung cải tạo — Xe ô tô: x; Nội dung tính toán: Tính ổn định của xe khi quay vòng; STT: 3
- **TT-47-2024-BGTVT::p63-64::t1::4** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 4 xác định Tính ổn định của xe có lắp cơ cấu chuyên dùng khi cơ cấu chuyên dùng hoạt động (2); Nội dung cải tạo — Xe ô tô: có áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng.  
  - Nguồn: trang 63–64; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: x; Nội dung cải tạo — Xe ô tô: x; Nội dung tính toán: Tính ổn định của xe có lắp cơ cấu chuyên dùng khi cơ cấu chuyên dùng hoạt động (2); STT: 4
- **TT-47-2024-BGTVT::p63-64::t1::5** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 5 xác định Động học lái; Nội dung cải tạo — Xe ô tô: có áp dụng (3); Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng (4).  
  - Nguồn: trang 63–64; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: x(4); Nội dung cải tạo — Xe ô tô: x(3); Nội dung tính toán: Động học lái; STT: 5
- **TT-47-2024-BGTVT::p63-64::t1::6** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 6 xác định Động học quay vòng của đoàn xe; Nội dung cải tạo — Xe ô tô: không áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng.  
  - Nguồn: trang 63–64; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: x; Nội dung cải tạo — Xe ô tô: ---; Nội dung tính toán: Động học quay vòng của đoàn xe; STT: 6
- **TT-47-2024-BGTVT::p63-64::t1::7** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 7 xác định Động lực học khi phanh; Nội dung cải tạo — Xe ô tô: không áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng.  
  - Nguồn: trang 63–64; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: x; Nội dung cải tạo — Xe ô tô: ---; Nội dung tính toán: Động lực học khi phanh; STT: 7
- **TT-47-2024-BGTVT::p63-64::t1::8** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 8 xác định Động học cơ cấu nâng hạ thùng xe (5); Nội dung cải tạo — Xe ô tô: có áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng.  
  - Nguồn: trang 63–64; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: x; Nội dung cải tạo — Xe ô tô: x; Nội dung tính toán: Động học cơ cấu nâng hạ thùng xe (5); STT: 8
- **TT-47-2024-BGTVT::p63-64::t1::1::n2** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 1 xác định Khung xe; Nội dung cải tạo — Xe ô tô: có áp dụng (6); Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng.  
  - Nguồn: trang 63–64; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: x; Nội dung cải tạo — Xe ô tô: x (6); Nội dung tính toán: Khung xe; STT: 1
- **TT-47-2024-BGTVT::p63-64::t1::2::n2** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 2 xác định Khung xương của thân xe; dầm ngang sàn xe hoặc dầm ngang của thùng xe; liên kết của thân xe hoặc thùng xe với khung xe; thành thùng xe; mui phủ.; Nội dung cải tạo — Xe ô tô: có áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng.  
  - Nguồn: trang 63–64; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: x; Nội dung cải tạo — Xe ô tô: x; Nội dung tính toán: Khung xương của thân xe; dầm ngang sàn xe hoặc dầm ngang của thùng xe; liên kết của thân xe hoặc thùng xe với khung xe; thành thùng xe; mui phủ.; STT: 2
- **TT-47-2024-BGTVT::p63-64::t1::3::n2** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 3 xác định Khung xương ghế và liên kết của ghế với sàn xe; Nội dung cải tạo — Xe ô tô: có áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng (7).  
  - Nguồn: trang 63–64; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: x (7); Nội dung cải tạo — Xe ô tô: x; Nội dung tính toán: Khung xương ghế và liên kết của ghế với sàn xe; STT: 3
- **TT-47-2024-BGTVT::p63-64::t1::4::n2** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 4 xác định Trục các đăng; Nội dung cải tạo — Xe ô tô: có áp dụng (8); Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: không áp dụng.  
  - Nguồn: trang 63–64; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: ---; Nội dung cải tạo — Xe ô tô: x (8); Nội dung tính toán: Trục các đăng; STT: 4
- **TT-47-2024-BGTVT::p63-64::t1::5::n2** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 5 xác định Cầu xe; Nội dung cải tạo — Xe ô tô: không áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng.  
  - Nguồn: trang 63–64; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: x; Nội dung cải tạo — Xe ô tô: ---; Nội dung tính toán: Cầu xe; STT: 5
- **TT-47-2024-BGTVT::p63-64::t1::6::n2** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 6 xác định Lốp xe; Nội dung cải tạo — Xe ô tô: không áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng.  
  - Nguồn: trang 63–64; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: x; Nội dung cải tạo — Xe ô tô: ---; Nội dung tính toán: Lốp xe; STT: 6
- **TT-47-2024-BGTVT::p63-64::t1::7::n2** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 7 xác định Cơ cấu lái; dẫn động lái; Nội dung cải tạo — Xe ô tô: không áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng (4).  
  - Nguồn: trang 63–64; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: x (4); Nội dung cải tạo — Xe ô tô: ---; Nội dung tính toán: Cơ cấu lái; dẫn động lái; STT: 7
- **TT-47-2024-BGTVT::p63-64::t1::8::n2** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 8 xác định Cơ cấu phanh, dẫn động phanh; Nội dung cải tạo — Xe ô tô: không áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng.  
  - Nguồn: trang 63–64; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: x; Nội dung cải tạo — Xe ô tô: ---; Nội dung tính toán: Cơ cấu phanh, dẫn động phanh; STT: 8
- **TT-47-2024-BGTVT::p63-64::t1::9** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 9 xác định Hệ thống treo; Nội dung cải tạo — Xe ô tô: không áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng.  
  - Nguồn: trang 63–64; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: x; Nội dung cải tạo — Xe ô tô: ---; Nội dung tính toán: Hệ thống treo; STT: 9
- **TT-47-2024-BGTVT::p63-64::t1::10** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 10 xác định Xi téc Vỏ xi téc ở trạng thái vận hành và trạng thái chịu áp suất (nếu có) Mối hàn giữa xi téc và chân đỡ; Nội dung cải tạo — Xe ô tô: có áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng.  
  - Nguồn: trang 63–64; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: x; Nội dung cải tạo — Xe ô tô: x; Nội dung tính toán: Xi téc Vỏ xi téc ở trạng thái vận hành và trạng thái chịu áp suất (nếu có) Mối hàn giữa xi téc và chân đỡ; STT: 10
- **TT-47-2024-BGTVT::p63-64::t1::11** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 11 xác định Chốt kéo sơ mi rơ moóc; Liên kết chốt kéo với khung sơ mi rơ moóc; Nội dung cải tạo — Xe ô tô: không áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng.  
  - Nguồn: trang 63–64; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: x; Nội dung cải tạo — Xe ô tô: ---; Nội dung tính toán: Chốt kéo sơ mi rơ moóc; Liên kết chốt kéo với khung sơ mi rơ moóc; STT: 11
- **TT-47-2024-BGTVT::p63-64::t1::12** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 12 xác định Chốt hãm công-ten-nơ; Nội dung cải tạo — Xe ô tô: không áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng.  
  - Nguồn: trang 63–64; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: x; Nội dung cải tạo — Xe ô tô: ---; Nội dung tính toán: Chốt hãm công-ten-nơ; STT: 12
- **TT-47-2024-BGTVT::p63-64::t1::13** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 13 xác định Liên kết giữa các bộ phận của trang thiết bị chuyên dùng; liên kết các trang thiết bị chuyên dùng với khung xe; Nội dung cải tạo — Xe ô tô: có áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng.  
  - Nguồn: trang 63–64; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: x; Nội dung cải tạo — Xe ô tô: x; Nội dung tính toán: Liên kết giữa các bộ phận của trang thiết bị chuyên dùng; liên kết các trang thiết bị chuyên dùng với khung xe; STT: 13
- **TT-47-2024-BGTVT::p63-64::t1::14** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 14 xác định Tính toán kiểm tra phụ tải điện (9); Nội dung cải tạo — Xe ô tô: có áp dụng.  
  - Nguồn: trang 63–64; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: [trống]; Nội dung cải tạo — Xe ô tô: x; Nội dung tính toán: Tính toán kiểm tra phụ tải điện (9); STT: 14
- **TT-47-2024-BGTVT::p63-64::t1::15** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 15 xác định Các tính toán khác (nếu có) (10); Nội dung cải tạo — Xe ô tô: có áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng.  
  - Nguồn: trang 63–64; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: x; Nội dung cải tạo — Xe ô tô: x; Nội dung tính toán: Các tính toán khác (nếu có) (10); STT: 15

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 37. TT-47-2024-BGTVT::p65::t1

- Văn bản: `TT-47-2024-BGTVT`; PDF trang: `65`; loại: `generic_table`; trạng thái: `needs_semantic_review`.
- Source hash: `sha256:2b42f6ef3e8c96ce10c47ad477e5e356417c04c49a376a050b4a98ce14e6a177`.

### Bảng chuẩn hóa đối chiếu PDF

| STT | Nội dung tính toán | Nội dung cải tạo |
| --- | --- | --- |
| STT | Nội dung tính toán | Nội dung cải tạo |
| 1 | Tính toán cơ cấu di chuyển | --- |
| 2 | Tính toán cơ cấu quay | --- |
| 3 | Tính toán hệ thống công tác | x |
| 4 | Tính toán hệ thống thủy lực | x |
| 5 | Tính toán cơ cấu phanh, dẫn động phanh di chuyển | --- |

### Facts / schema dùng cho embedding

- **TT-47-2024-BGTVT::p65::t1::1** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 65–65: Hàng 1 xác định Tính toán cơ cấu di chuyển; Nội dung cải tạo: không áp dụng.  
  - Nguồn: trang 65; ô nguồn: Nội dung cải tạo: ---; Nội dung tính toán: Tính toán cơ cấu di chuyển; STT: 1
- **TT-47-2024-BGTVT::p65::t1::2** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 65–65: Hàng 2 xác định Tính toán cơ cấu quay; Nội dung cải tạo: không áp dụng.  
  - Nguồn: trang 65; ô nguồn: Nội dung cải tạo: ---; Nội dung tính toán: Tính toán cơ cấu quay; STT: 2
- **TT-47-2024-BGTVT::p65::t1::3** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 65–65: Hàng 3 xác định Tính toán hệ thống công tác; Nội dung cải tạo: có áp dụng.  
  - Nguồn: trang 65; ô nguồn: Nội dung cải tạo: x; Nội dung tính toán: Tính toán hệ thống công tác; STT: 3
- **TT-47-2024-BGTVT::p65::t1::4** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 65–65: Hàng 4 xác định Tính toán hệ thống thủy lực; Nội dung cải tạo: có áp dụng.  
  - Nguồn: trang 65; ô nguồn: Nội dung cải tạo: x; Nội dung tính toán: Tính toán hệ thống thủy lực; STT: 4
- **TT-47-2024-BGTVT::p65::t1::5** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 65–65: Hàng 5 xác định Tính toán cơ cấu phanh, dẫn động phanh di chuyển; Nội dung cải tạo: không áp dụng.  
  - Nguồn: trang 65; ô nguồn: Nội dung cải tạo: ---; Nội dung tính toán: Tính toán cơ cấu phanh, dẫn động phanh di chuyển; STT: 5

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 38. TT-47-2024-BGTVT::p68::t1

- Văn bản: `TT-47-2024-BGTVT`; PDF trang: `68`; loại: `generic_table`; trạng thái: `needs_semantic_review`.
- Source hash: `sha256:cd6c955023707a1ecbda4ec20d5cc258aba5cd2314a507d07fa4018d8a10c51c`.

### Bảng chuẩn hóa đối chiếu PDF

| Biển số đăng ký | Số động cơ | Số khung | Loại phương tiện |
| --- | --- | --- | --- |
| Biển số đăng ký | Số động cơ | Số khung | Loại phương tiện |
| ... | … | … | … |

### Facts / schema dùng cho embedding

- **TT-47-2024-BGTVT::p68::t1::r1** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 68–68: Biểu mẫu có các trường/cột: Biển số đăng ký; Số động cơ; Số khung; Loại phương tiện; chưa có giá trị được điền.  
  - Nguồn: trang 68; ô nguồn: Biển số đăng ký: [trống]; Loại phương tiện: [trống]; Số khung: [trống]; Số động cơ: [trống]

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 39. TT-47-2024-BGTVT::p68::t2

- Văn bản: `TT-47-2024-BGTVT`; PDF trang: `68`; loại: `generic_table`; trạng thái: `needs_semantic_review`.
- Source hash: `sha256:df30e3e07f544698f55a7dddf1e95b449d35f14d388ac1d660f15d53ea8d98c0`.

### Bảng chuẩn hóa đối chiếu PDF

| TT | Tổng thành, hệ thống, nội dung cải tạo(*) | Theo thiết kế (**) | Kết quả kiểm tra thực tế(***) |
| --- | --- | --- | --- |
| TT | Tổng thành, hệ thống, nội dung cải tạo(*) | Theo thiết kế (**) | Kết quả kiểm tra thực tế(***) |
| 1 |  |  |  |
| ... |  |  |  |

### Facts / schema dùng cho embedding

- **TT-47-2024-BGTVT::p68::t2::r1** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 68–68: Biểu mẫu có các trường/cột: TT; Tổng thành, hệ thống, nội dung cải tạo(*); Theo thiết kế (**); Kết quả kiểm tra thực tế(***); chưa có giá trị được điền.  
  - Nguồn: trang 68; ô nguồn: Kết quả kiểm tra thực tế(***): [trống]; TT: [trống]; Theo thiết kế (**): [trống]; Tổng thành, hệ thống, nội dung cải tạo(*): [trống]

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 40. TT-47-2024-BGTVT::p70::t1

- Văn bản: `TT-47-2024-BGTVT`; PDF trang: `70`; loại: `generic_table`; trạng thái: `needs_semantic_review`.
- Source hash: `sha256:cd6c955023707a1ecbda4ec20d5cc258aba5cd2314a507d07fa4018d8a10c51c`.

### Bảng chuẩn hóa đối chiếu PDF

| Biển số đăng ký | Số động cơ | Số khung | Loại phương tiện |
| --- | --- | --- | --- |
| Biển số đăng ký | Số động cơ | Số khung | Loại phương tiện |
| ... | … | … | … |

### Facts / schema dùng cho embedding

- **TT-47-2024-BGTVT::p70::t1::r1** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 70–70: Biểu mẫu có các trường/cột: Biển số đăng ký; Số động cơ; Số khung; Loại phương tiện; chưa có giá trị được điền.  
  - Nguồn: trang 70; ô nguồn: Biển số đăng ký: [trống]; Loại phương tiện: [trống]; Số khung: [trống]; Số động cơ: [trống]

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 41. TT-47-2024-BGTVT::p70::t2

- Văn bản: `TT-47-2024-BGTVT`; PDF trang: `70`; loại: `generic_table`; trạng thái: `needs_semantic_review`.
- Source hash: `sha256:e4608e81b233fe07f4f480e5c32bd39c68517bc080e1bbc0ac33ff5fea860829`.

### Bảng chuẩn hóa đối chiếu PDF

| TT | Tổng thành, hệ thống, nội dung cải tạo(*) | Theo thiết kế(**) | Kết quả kiểm tra thực tế(***) |
| --- | --- | --- | --- |
| TT | Tổng thành, hệ thống, nội dung cải tạo(*) | Theo thiết kế(**) | Kết quả kiểm tra thực tế(***) |
| 1 |  |  |  |
| ...... |  |  |  |

### Facts / schema dùng cho embedding

- **TT-47-2024-BGTVT::p70::t2::r1** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 70–70: Biểu mẫu có các trường/cột: TT; Tổng thành, hệ thống, nội dung cải tạo(*); Theo thiết kế(**); Kết quả kiểm tra thực tế(***); chưa có giá trị được điền.  
  - Nguồn: trang 70; ô nguồn: Kết quả kiểm tra thực tế(***): [trống]; TT: [trống]; Theo thiết kế(**): [trống]; Tổng thành, hệ thống, nội dung cải tạo(*): [trống]

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 42. TT-47-2024-BGTVT::p75-76::t1

- Văn bản: `TT-47-2024-BGTVT`; PDF trang: `75–76`; loại: `generic_table`; trạng thái: `needs_semantic_review`.
- Source hash: `sha256:3c847a749f0adb3ae87f348a221c12df0095abeeb56d5098a5f1a95f23568715`.

### Bảng chuẩn hóa đối chiếu PDF

| ST T | Thông số kỹ thuật | Đơn vị | Xe cơ giới trước cải tạo | Xe cơ giới sau cải tạo |
| --- | --- | --- | --- | --- |
| ST T | Thông số kỹ thuật | Đơn vị | Xe cơ giới trước cải tạo | Xe cơ giới sau cải tạo |
| 1 | Loại phương tiện | --- |  |  |
| 2 | Xe sử dụng năng lượng sạch, năng lượng xanh, thân thiện môi trường | --- | □ Có | □ Có |
| 3 | Cho phép tự động hóa điều khiển | --- | □ Một phần □ Toàn phần | □ Một phần □ Toàn phần |
| 4 | Kích thước bao ngoài (dài x rộng x cao) | mm |  |  |
| 5 | Khoảng cách trục | mm |  |  |
| 6 | Vết bánh xe (trước/sau) | mm |  |  |
| 7 | Khối lượng bản thân | kg |  |  |
| 8 | Số người cho phép chở (ngồi/đứng/nằm): (không bao gồm người lái) | người |  |  |
| 9 | Khối lượng hàng chuyên chở cho phép tham gia giao thông | kg |  |  |
| 10 | Khối lượng toàn bộ cho phép tham gia giao thông | kg |  |  |
| 11 | Động cơ |  |  |  |
| … | Các thông số kỹ thuật khác của xe cơ giới nếu có thay đổi do cải tạo |  |  |  |

### Facts / schema dùng cho embedding

- **TT-47-2024-BGTVT::p75-76::t1::1** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 75–76: Hàng 1 xác định Loại phương tiện; Đơn vị: không áp dụng.  
  - Nguồn: trang 75–76; ô nguồn: ST T: 1; Thông số kỹ thuật: Loại phương tiện; Xe cơ giới sau cải tạo: [trống]; Xe cơ giới trước cải tạo: [trống]; Đơn vị: ---
- **TT-47-2024-BGTVT::p75-76::t1::2** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 75–76: Hàng 2 xác định Xe sử dụng năng lượng sạch, năng lượng xanh, thân thiện môi trường; Đơn vị: không áp dụng; Xe cơ giới trước cải tạo: □ Có; Xe cơ giới sau cải tạo: □ Có.  
  - Nguồn: trang 75–76; ô nguồn: ST T: 2; Thông số kỹ thuật: Xe sử dụng năng lượng sạch, năng lượng xanh, thân thiện môi trường; Xe cơ giới sau cải tạo: □ Có; Xe cơ giới trước cải tạo: □ Có; Đơn vị: ---
- **TT-47-2024-BGTVT::p75-76::t1::3** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 75–76: Hàng 3 xác định Cho phép tự động hóa điều khiển; Đơn vị: không áp dụng; Xe cơ giới trước cải tạo: □ Một phần □ Toàn phần; Xe cơ giới sau cải tạo: □ Một phần □ Toàn phần.  
  - Nguồn: trang 75–76; ô nguồn: ST T: 3; Thông số kỹ thuật: Cho phép tự động hóa điều khiển; Xe cơ giới sau cải tạo: □ Một phần □ Toàn phần; Xe cơ giới trước cải tạo: □ Một phần □ Toàn phần; Đơn vị: ---
- **TT-47-2024-BGTVT::p75-76::t1::4** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 75–76: Hàng 4 xác định Kích thước bao ngoài (dài x rộng x cao); Đơn vị: mm.  
  - Nguồn: trang 75–76; ô nguồn: ST T: 4; Thông số kỹ thuật: Kích thước bao ngoài (dài x rộng x cao); Xe cơ giới sau cải tạo: [trống]; Xe cơ giới trước cải tạo: [trống]; Đơn vị: mm
- **TT-47-2024-BGTVT::p75-76::t1::5** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 75–76: Hàng 5 xác định Khoảng cách trục; Đơn vị: mm.  
  - Nguồn: trang 75–76; ô nguồn: ST T: 5; Thông số kỹ thuật: Khoảng cách trục; Xe cơ giới sau cải tạo: [trống]; Xe cơ giới trước cải tạo: [trống]; Đơn vị: mm
- **TT-47-2024-BGTVT::p75-76::t1::6** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 75–76: Hàng 6 xác định Vết bánh xe (trước/sau); Đơn vị: mm.  
  - Nguồn: trang 75–76; ô nguồn: ST T: 6; Thông số kỹ thuật: Vết bánh xe (trước/sau); Xe cơ giới sau cải tạo: [trống]; Xe cơ giới trước cải tạo: [trống]; Đơn vị: mm
- **TT-47-2024-BGTVT::p75-76::t1::7** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 75–76: Hàng 7 xác định Khối lượng bản thân; Đơn vị: kg.  
  - Nguồn: trang 75–76; ô nguồn: ST T: 7; Thông số kỹ thuật: Khối lượng bản thân; Xe cơ giới sau cải tạo: [trống]; Xe cơ giới trước cải tạo: [trống]; Đơn vị: kg
- **TT-47-2024-BGTVT::p75-76::t1::8** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 75–76: Hàng 8 xác định Số người cho phép chở (ngồi/đứng/nằm): (không bao gồm người lái); Đơn vị: người.  
  - Nguồn: trang 75–76; ô nguồn: ST T: 8; Thông số kỹ thuật: Số người cho phép chở (ngồi/đứng/nằm): (không bao gồm người lái); Xe cơ giới sau cải tạo: [trống]; Xe cơ giới trước cải tạo: [trống]; Đơn vị: người
- **TT-47-2024-BGTVT::p75-76::t1::9** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 75–76: Hàng 9 xác định Khối lượng hàng chuyên chở cho phép tham gia giao thông; Đơn vị: kg.  
  - Nguồn: trang 75–76; ô nguồn: ST T: 9; Thông số kỹ thuật: Khối lượng hàng chuyên chở cho phép tham gia giao thông; Xe cơ giới sau cải tạo: [trống]; Xe cơ giới trước cải tạo: [trống]; Đơn vị: kg
- **TT-47-2024-BGTVT::p75-76::t1::10** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 75–76: Hàng 10 xác định Khối lượng toàn bộ cho phép tham gia giao thông; Đơn vị: kg.  
  - Nguồn: trang 75–76; ô nguồn: ST T: 10; Thông số kỹ thuật: Khối lượng toàn bộ cho phép tham gia giao thông; Xe cơ giới sau cải tạo: [trống]; Xe cơ giới trước cải tạo: [trống]; Đơn vị: kg
- **TT-47-2024-BGTVT::p75-76::t1::11** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 75–76: Hàng 11 của biểu mẫu có trường Động cơ; các giá trị chi tiết chưa được điền.  
  - Nguồn: trang 75–76; ô nguồn: ST T: 11; Thông số kỹ thuật: Động cơ; Xe cơ giới sau cải tạo: [trống]; Xe cơ giới trước cải tạo: [trống]; Đơn vị: [trống]
- **TT-47-2024-BGTVT::p75-76::t1::r12** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 75–76: Biểu mẫu có trường: Các thông số kỹ thuật khác của xe cơ giới nếu có thay đổi do cải tạo; giá trị chi tiết cần điền hiện đang để trống.  
  - Nguồn: trang 75–76; ô nguồn: ST T: …; Thông số kỹ thuật: Các thông số kỹ thuật khác của xe cơ giới nếu có thay đổi do cải tạo; Xe cơ giới sau cải tạo: [trống]; Xe cơ giới trước cải tạo: [trống]; Đơn vị: [trống]

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 43. TT-47-2024-BGTVT::p77::t1

- Văn bản: `TT-47-2024-BGTVT`; PDF trang: `77`; loại: `generic_table`; trạng thái: `needs_semantic_review`.
- Source hash: `sha256:598c52de3efe7362053ee99940b3d272765cf4f052b555ee1f3eab243f84d6a0`.

### Bảng chuẩn hóa đối chiếu PDF

| STT | Thông số kỹ thuật | Đơn vị | Xe máy chuyên dùng trước cải tạo | Xe máy chuyên dùng sau cải tạo |
| --- | --- | --- | --- | --- |
| STT | Thông số kỹ thuật | Đơn vị | Xe máy chuyên dùng trước cải tạo | Xe máy chuyên dùng sau cải tạo |
| 1 | Loại phương tiện |  |  |  |
| 2 | Kích thước bao (dài x rộng x cao) | mm |  |  |
| 3 | Ký hiệu/loại động cơ |  |  |  |
| 4 | Công suất lớn nhất/tốc độ quay | kW/rpm |  |  |
| 5 | Khối lượng bản thân | kg |  |  |

### Facts / schema dùng cho embedding

- **TT-47-2024-BGTVT::p77::t1::1** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 77–77: Hàng 1 của biểu mẫu có trường Loại phương tiện; các giá trị chi tiết chưa được điền.  
  - Nguồn: trang 77; ô nguồn: STT: 1; Thông số kỹ thuật: Loại phương tiện; Xe máy chuyên dùng sau cải tạo: [trống]; Xe máy chuyên dùng trước cải tạo: [trống]; Đơn vị: [trống]
- **TT-47-2024-BGTVT::p77::t1::2** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 77–77: Hàng 2 xác định Kích thước bao (dài x rộng x cao); Đơn vị: mm.  
  - Nguồn: trang 77; ô nguồn: STT: 2; Thông số kỹ thuật: Kích thước bao (dài x rộng x cao); Xe máy chuyên dùng sau cải tạo: [trống]; Xe máy chuyên dùng trước cải tạo: [trống]; Đơn vị: mm
- **TT-47-2024-BGTVT::p77::t1::3** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 77–77: Hàng 3 của biểu mẫu có trường Ký hiệu/loại động cơ; các giá trị chi tiết chưa được điền.  
  - Nguồn: trang 77; ô nguồn: STT: 3; Thông số kỹ thuật: Ký hiệu/loại động cơ; Xe máy chuyên dùng sau cải tạo: [trống]; Xe máy chuyên dùng trước cải tạo: [trống]; Đơn vị: [trống]
- **TT-47-2024-BGTVT::p77::t1::4** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 77–77: Hàng 4 xác định Công suất lớn nhất/tốc độ quay; Đơn vị: kW/rpm.  
  - Nguồn: trang 77; ô nguồn: STT: 4; Thông số kỹ thuật: Công suất lớn nhất/tốc độ quay; Xe máy chuyên dùng sau cải tạo: [trống]; Xe máy chuyên dùng trước cải tạo: [trống]; Đơn vị: kW/rpm
- **TT-47-2024-BGTVT::p77::t1::5** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 77–77: Hàng 5 xác định Khối lượng bản thân; Đơn vị: kg.  
  - Nguồn: trang 77; ô nguồn: STT: 5; Thông số kỹ thuật: Khối lượng bản thân; Xe máy chuyên dùng sau cải tạo: [trống]; Xe máy chuyên dùng trước cải tạo: [trống]; Đơn vị: kg

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 44. TT-47-2024-BGTVT::p77::t2

- Văn bản: `TT-47-2024-BGTVT`; PDF trang: `77`; loại: `generic_table`; trạng thái: `needs_semantic_review`.
- Source hash: `sha256:42f52b2800526b00b3afdfe822253572544f3817f50e224cba5588778e4a69c3`.

### Bảng chuẩn hóa đối chiếu PDF

| STT | Thông số kỹ thuật | Đơn vị | Xe máy chuyên dùng trước cải tạo | Xe máy chuyên dùng sau cải tạo |
| --- | --- | --- | --- | --- |
| STT | Thông số kỹ thuật | Đơn vị | Xe máy chuyên dùng trước cải tạo | Xe máy chuyên dùng sau cải tạo |
| 1 |  |  |  |  |

### Facts / schema dùng cho embedding

- **TT-47-2024-BGTVT::p77::t2::r1** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 77–77: Biểu mẫu có các trường/cột: STT; Thông số kỹ thuật; Đơn vị; Xe máy chuyên dùng trước cải tạo; Xe máy chuyên dùng sau cải tạo; chưa có giá trị được điền.  
  - Nguồn: trang 77; ô nguồn: STT: [trống]; Thông số kỹ thuật: [trống]; Xe máy chuyên dùng sau cải tạo: [trống]; Xe máy chuyên dùng trước cải tạo: [trống]; Đơn vị: [trống]

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 45. TT-47-2024-BGTVT::p78::t1

- Văn bản: `TT-47-2024-BGTVT`; PDF trang: `78`; loại: `generic_table`; trạng thái: `needs_semantic_review`.
- Source hash: `sha256:fba2cad9e4d2fcd3e8f9a80cf7c4c15a3fed1f3d6aabf24e9cdb295d03f8c64a`.

### Bảng chuẩn hóa đối chiếu PDF

| STT | Thông số kỹ thuật | Đơn vị | Xe mô tô, xe gắn máy trước cải tạo | Xe mô tô, xe gắn máy sau cải tạo |
| --- | --- | --- | --- | --- |
| STT | Thông số kỹ thuật | Đơn vị | Xe mô tô, xe gắn máy trước cải tạo | Xe mô tô, xe gắn máy sau cải tạo |
| 1 | Loại phương tiện |  |  |  |
| 2 | Kích thước bao (dài x rộng x cao) | mm |  |  |
| 3 | Chiều dài cơ sở | mm |  |  |
| 4 | Khối lượng bản thân | kg |  |  |
| 5 | Số người cho phép chở | người |  |  |
| 6 | Khối lượng toàn bộ | kg |  |  |
| 7 | Động cơ |  |  |  |
| ..... | Các thông số kỹ thuật khác của xe mô tô, xe gắn máy nếu có thay đổi |  |  |  |

### Facts / schema dùng cho embedding

- **TT-47-2024-BGTVT::p78::t1::1** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 78–78: Hàng 1 của biểu mẫu có trường Loại phương tiện; các giá trị chi tiết chưa được điền.  
  - Nguồn: trang 78; ô nguồn: STT: 1; Thông số kỹ thuật: Loại phương tiện; Xe mô tô, xe gắn máy sau cải tạo: [trống]; Xe mô tô, xe gắn máy trước cải tạo: [trống]; Đơn vị: [trống]
- **TT-47-2024-BGTVT::p78::t1::2** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 78–78: Hàng 2 xác định Kích thước bao (dài x rộng x cao); Đơn vị: mm.  
  - Nguồn: trang 78; ô nguồn: STT: 2; Thông số kỹ thuật: Kích thước bao (dài x rộng x cao); Xe mô tô, xe gắn máy sau cải tạo: [trống]; Xe mô tô, xe gắn máy trước cải tạo: [trống]; Đơn vị: mm
- **TT-47-2024-BGTVT::p78::t1::3** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 78–78: Hàng 3 xác định Chiều dài cơ sở; Đơn vị: mm.  
  - Nguồn: trang 78; ô nguồn: STT: 3; Thông số kỹ thuật: Chiều dài cơ sở; Xe mô tô, xe gắn máy sau cải tạo: [trống]; Xe mô tô, xe gắn máy trước cải tạo: [trống]; Đơn vị: mm
- **TT-47-2024-BGTVT::p78::t1::4** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 78–78: Hàng 4 xác định Khối lượng bản thân; Đơn vị: kg.  
  - Nguồn: trang 78; ô nguồn: STT: 4; Thông số kỹ thuật: Khối lượng bản thân; Xe mô tô, xe gắn máy sau cải tạo: [trống]; Xe mô tô, xe gắn máy trước cải tạo: [trống]; Đơn vị: kg
- **TT-47-2024-BGTVT::p78::t1::5** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 78–78: Hàng 5 xác định Số người cho phép chở; Đơn vị: người.  
  - Nguồn: trang 78; ô nguồn: STT: 5; Thông số kỹ thuật: Số người cho phép chở; Xe mô tô, xe gắn máy sau cải tạo: [trống]; Xe mô tô, xe gắn máy trước cải tạo: [trống]; Đơn vị: người
- **TT-47-2024-BGTVT::p78::t1::6** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 78–78: Hàng 6 xác định Khối lượng toàn bộ; Đơn vị: kg.  
  - Nguồn: trang 78; ô nguồn: STT: 6; Thông số kỹ thuật: Khối lượng toàn bộ; Xe mô tô, xe gắn máy sau cải tạo: [trống]; Xe mô tô, xe gắn máy trước cải tạo: [trống]; Đơn vị: kg
- **TT-47-2024-BGTVT::p78::t1::7** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 78–78: Hàng 7 của biểu mẫu có trường Động cơ; các giá trị chi tiết chưa được điền.  
  - Nguồn: trang 78; ô nguồn: STT: 7; Thông số kỹ thuật: Động cơ; Xe mô tô, xe gắn máy sau cải tạo: [trống]; Xe mô tô, xe gắn máy trước cải tạo: [trống]; Đơn vị: [trống]
- **TT-47-2024-BGTVT::p78::t1::r8** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 78–78: Biểu mẫu có trường: Các thông số kỹ thuật khác của xe mô tô, xe gắn máy nếu có thay đổi; giá trị chi tiết cần điền hiện đang để trống.  
  - Nguồn: trang 78; ô nguồn: STT: .....; Thông số kỹ thuật: Các thông số kỹ thuật khác của xe mô tô, xe gắn máy nếu có thay đổi; Xe mô tô, xe gắn máy sau cải tạo: [trống]; Xe mô tô, xe gắn máy trước cải tạo: [trống]; Đơn vị: [trống]

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 46. TT-47-2024-BGTVT::p80::t1

- Văn bản: `TT-47-2024-BGTVT`; PDF trang: `80`; loại: `generic_table`; trạng thái: `needs_semantic_review`.
- Source hash: `sha256:44194c50998f5c3f2e8bfd33f318a2e833f63c32fdff17e17a6a994383809dad`.

### Bảng chuẩn hóa đối chiếu PDF

| TT | Biển đăng ký | Số động cơ | Số khung | Ký hiệu thiết kế |
| --- | --- | --- | --- | --- |
| TT | Biển đăng ký | Số động cơ | Số khung | Ký hiệu thiết kế |

### Facts / schema dùng cho embedding

- **TT-47-2024-BGTVT::p80::t1::r1** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 80–80: Biểu mẫu có các trường/cột: TT; Biển đăng ký; Số động cơ; Số khung; Ký hiệu thiết kế; chưa có giá trị được điền.  
  - Nguồn: trang 80; ô nguồn: Biển đăng ký: [trống]; Ký hiệu thiết kế: [trống]; Số khung: [trống]; Số động cơ: [trống]; TT: [trống]

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 47. TT-47-2024-BGTVT::p80::t2

- Văn bản: `TT-47-2024-BGTVT`; PDF trang: `80`; loại: `generic_table`; trạng thái: `needs_semantic_review`.
- Source hash: `sha256:8ca7d00c8a4c553cf43295513a661684c2be581774b5e6d25caee7c70f2d42fe`.

### Bảng chuẩn hóa đối chiếu PDF

| TT | Thông số kỹ thuật | Đơn vị | Xe cơ giới trước cải tạo | Xe cơ giới sau cải tạo |
| --- | --- | --- | --- | --- |
| TT | Thông số kỹ thuật | Đơn vị | Xe cơ giới trước cải tạo | Xe cơ giới sau cải tạo |
| 1 | Loại phương tiện | --- |  |  |
| 2 | Kích thước bao ngoài (dài x rộng x cao) | mm |  |  |
| 3 | Khoảng cách trục | mm |  |  |
| 4 | Vết bánh xe (trước/sau) | mm |  |  |
| 5 | Khối lượng bản thân | kg |  |  |
| 6 | Số người cho phép chở (ngồi/đứng/nằm): (không bao gồm người lái) | người |  |  |
| 7 | Khối lượng hàng chuyên chở cho phép lớn nhất | kg |  |  |
| 8 | Khối lượng toàn bộ cho phép lớn nhất | kg |  |  |
| … | Các thông số kỹ thuật khác của xe cơ giới có thay đổi sau cải tạo |  |  |  |

### Facts / schema dùng cho embedding

- **TT-47-2024-BGTVT::p80::t2::1** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 80–80: Hàng 1 xác định Loại phương tiện; Đơn vị: không áp dụng.  
  - Nguồn: trang 80; ô nguồn: TT: 1; Thông số kỹ thuật: Loại phương tiện; Xe cơ giới sau cải tạo: [trống]; Xe cơ giới trước cải tạo: [trống]; Đơn vị: ---
- **TT-47-2024-BGTVT::p80::t2::2** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 80–80: Hàng 2 xác định Kích thước bao ngoài (dài x rộng x cao); Đơn vị: mm.  
  - Nguồn: trang 80; ô nguồn: TT: 2; Thông số kỹ thuật: Kích thước bao ngoài (dài x rộng x cao); Xe cơ giới sau cải tạo: [trống]; Xe cơ giới trước cải tạo: [trống]; Đơn vị: mm
- **TT-47-2024-BGTVT::p80::t2::3** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 80–80: Hàng 3 xác định Khoảng cách trục; Đơn vị: mm.  
  - Nguồn: trang 80; ô nguồn: TT: 3; Thông số kỹ thuật: Khoảng cách trục; Xe cơ giới sau cải tạo: [trống]; Xe cơ giới trước cải tạo: [trống]; Đơn vị: mm
- **TT-47-2024-BGTVT::p80::t2::4** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 80–80: Hàng 4 xác định Vết bánh xe (trước/sau); Đơn vị: mm.  
  - Nguồn: trang 80; ô nguồn: TT: 4; Thông số kỹ thuật: Vết bánh xe (trước/sau); Xe cơ giới sau cải tạo: [trống]; Xe cơ giới trước cải tạo: [trống]; Đơn vị: mm
- **TT-47-2024-BGTVT::p80::t2::5** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 80–80: Hàng 5 xác định Khối lượng bản thân; Đơn vị: kg.  
  - Nguồn: trang 80; ô nguồn: TT: 5; Thông số kỹ thuật: Khối lượng bản thân; Xe cơ giới sau cải tạo: [trống]; Xe cơ giới trước cải tạo: [trống]; Đơn vị: kg
- **TT-47-2024-BGTVT::p80::t2::6** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 80–80: Hàng 6 xác định Số người cho phép chở (ngồi/đứng/nằm): (không bao gồm người lái); Đơn vị: người.  
  - Nguồn: trang 80; ô nguồn: TT: 6; Thông số kỹ thuật: Số người cho phép chở (ngồi/đứng/nằm): (không bao gồm người lái); Xe cơ giới sau cải tạo: [trống]; Xe cơ giới trước cải tạo: [trống]; Đơn vị: người
- **TT-47-2024-BGTVT::p80::t2::7** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 80–80: Hàng 7 xác định Khối lượng hàng chuyên chở cho phép lớn nhất; Đơn vị: kg.  
  - Nguồn: trang 80; ô nguồn: TT: 7; Thông số kỹ thuật: Khối lượng hàng chuyên chở cho phép lớn nhất; Xe cơ giới sau cải tạo: [trống]; Xe cơ giới trước cải tạo: [trống]; Đơn vị: kg
- **TT-47-2024-BGTVT::p80::t2::8** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 80–80: Hàng 8 xác định Khối lượng toàn bộ cho phép lớn nhất; Đơn vị: kg.  
  - Nguồn: trang 80; ô nguồn: TT: 8; Thông số kỹ thuật: Khối lượng toàn bộ cho phép lớn nhất; Xe cơ giới sau cải tạo: [trống]; Xe cơ giới trước cải tạo: [trống]; Đơn vị: kg
- **TT-47-2024-BGTVT::p80::t2::r9** [needs_semantic_review] — Trong TT-47-2024-BGTVT, bảng tại PDF trang 80–80: Biểu mẫu có trường: Các thông số kỹ thuật khác của xe cơ giới có thay đổi sau cải tạo; giá trị chi tiết cần điền hiện đang để trống.  
  - Nguồn: trang 80; ô nguồn: TT: …; Thông số kỹ thuật: Các thông số kỹ thuật khác của xe cơ giới có thay đổi sau cải tạo; Xe cơ giới sau cải tạo: [trống]; Xe cơ giới trước cải tạo: [trống]; Đơn vị: [trống]

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 48. TT-51-2025-BCA::p4::t1

- Văn bản: `TT-51-2025-BCA`; PDF trang: `4`; loại: `code_directory`; trạng thái: `verified_manual_source`.
- Source hash: `sha256:72001aaa9e481b7d3f002264d9c97b84137f309addf7e5097365045cc769454b`.

### Bảng chuẩn hóa đối chiếu PDF

| STT | Tên địa phương | Ký hiệu |
| --- | --- | --- |
| 1 | An Giang | 67, 68 |
| 2 | Bắc Ninh | 98, 99 |
| 3 | Cà Mau | 69, 94 |
| 4 | Cần Thơ | 65, 83, 95 |
| 5 | Cao Bằng | 11 |
| 6 | Đà Nẵng | 43, 92 |
| 7 | Đắk Lắk | 47, 78 |
| 8 | Điện Biên | 27 |
| 9 | Đồng Nai | 39, 60, 93 |
| 10 | Đồng Tháp | 63, 66 |
| 11 | Gia Lai | 77, 81 |
| 12 | Hà Nội | 29, 30 đến 33, 40 |
| 13 | Hà Tĩnh | 38 |
| 14 | Hải Phòng | 15, 16, 34 |
| 15 | Hưng Yên | 17, 89 |
| 16 | Khánh Hòa | 79, 85 |
| 17 | Lai Châu | 25 |
| 18 | Lâm Đồng | 48, 49, 86 |
| 19 | Lạng Sơn | 12 |
| 20 | Lào Cai | 21, 24 |
| 21 | Nghệ An | 37 |
| 22 | Ninh Bình | 18, 35, 90 |
| 23 | Phú Thọ | 19, 28, 88 |
| 24 | Quảng Ngãi | 76, 82 |
| 25 | Quảng Ninh | 14 |
| 26 | Quảng Trị | 73, 74 |
| 27 | Sơn La | 26 |
| 28 | Tây Ninh | 62, 70 |
| 29 | Thái Nguyên | 20, 97 |
| 30 | Thanh Hóa | 36 |
| 31 | Thừa Thiên Huế | 75 |
| 32 | Thành phố Hồ Chí Minh | 41; 50, 51 đến 59; 61, 72 |
| 33 | Tuyên Quang | 22, 23 |
| 34 | Vĩnh Long | 64, 71, 84 |
| 35 | Cục Cảnh sát giao thông | 80 |

### Facts / schema dùng cho embedding

- **TT-51-2025-BCA::p4::t1::1** [verified_manual_source] — Bảng ký hiệu biển số xe trong nước: STT: 1; Tên địa phương: An Giang; Ký hiệu: 67, 68.  
  - Nguồn: trang 4; ô nguồn: Ký hiệu: 67, 68; STT: 1; Tên địa phương: An Giang
- **TT-51-2025-BCA::p4::t1::2** [verified_manual_source] — Bảng ký hiệu biển số xe trong nước: STT: 2; Tên địa phương: Bắc Ninh; Ký hiệu: 98, 99.  
  - Nguồn: trang 4; ô nguồn: Ký hiệu: 98, 99; STT: 2; Tên địa phương: Bắc Ninh
- **TT-51-2025-BCA::p4::t1::3** [verified_manual_source] — Bảng ký hiệu biển số xe trong nước: STT: 3; Tên địa phương: Cà Mau; Ký hiệu: 69, 94.  
  - Nguồn: trang 4; ô nguồn: Ký hiệu: 69, 94; STT: 3; Tên địa phương: Cà Mau
- **TT-51-2025-BCA::p4::t1::4** [verified_manual_source] — Bảng ký hiệu biển số xe trong nước: STT: 4; Tên địa phương: Cần Thơ; Ký hiệu: 65, 83, 95.  
  - Nguồn: trang 4; ô nguồn: Ký hiệu: 65, 83, 95; STT: 4; Tên địa phương: Cần Thơ
- **TT-51-2025-BCA::p4::t1::5** [verified_manual_source] — Bảng ký hiệu biển số xe trong nước: STT: 5; Tên địa phương: Cao Bằng; Ký hiệu: 11.  
  - Nguồn: trang 4; ô nguồn: Ký hiệu: 11; STT: 5; Tên địa phương: Cao Bằng
- **TT-51-2025-BCA::p4::t1::6** [verified_manual_source] — Bảng ký hiệu biển số xe trong nước: STT: 6; Tên địa phương: Đà Nẵng; Ký hiệu: 43, 92.  
  - Nguồn: trang 4; ô nguồn: Ký hiệu: 43, 92; STT: 6; Tên địa phương: Đà Nẵng
- **TT-51-2025-BCA::p4::t1::7** [verified_manual_source] — Bảng ký hiệu biển số xe trong nước: STT: 7; Tên địa phương: Đắk Lắk; Ký hiệu: 47, 78.  
  - Nguồn: trang 4; ô nguồn: Ký hiệu: 47, 78; STT: 7; Tên địa phương: Đắk Lắk
- **TT-51-2025-BCA::p4::t1::8** [verified_manual_source] — Bảng ký hiệu biển số xe trong nước: STT: 8; Tên địa phương: Điện Biên; Ký hiệu: 27.  
  - Nguồn: trang 4; ô nguồn: Ký hiệu: 27; STT: 8; Tên địa phương: Điện Biên
- **TT-51-2025-BCA::p4::t1::9** [verified_manual_source] — Bảng ký hiệu biển số xe trong nước: STT: 9; Tên địa phương: Đồng Nai; Ký hiệu: 39, 60, 93.  
  - Nguồn: trang 4; ô nguồn: Ký hiệu: 39, 60, 93; STT: 9; Tên địa phương: Đồng Nai
- **TT-51-2025-BCA::p4::t1::10** [verified_manual_source] — Bảng ký hiệu biển số xe trong nước: STT: 10; Tên địa phương: Đồng Tháp; Ký hiệu: 63, 66.  
  - Nguồn: trang 4; ô nguồn: Ký hiệu: 63, 66; STT: 10; Tên địa phương: Đồng Tháp
- **TT-51-2025-BCA::p4::t1::11** [verified_manual_source] — Bảng ký hiệu biển số xe trong nước: STT: 11; Tên địa phương: Gia Lai; Ký hiệu: 77, 81.  
  - Nguồn: trang 4; ô nguồn: Ký hiệu: 77, 81; STT: 11; Tên địa phương: Gia Lai
- **TT-51-2025-BCA::p4::t1::12** [verified_manual_source] — Bảng ký hiệu biển số xe trong nước: STT: 12; Tên địa phương: Hà Nội; Ký hiệu: 29, 30 đến 33, 40.  
  - Nguồn: trang 4; ô nguồn: Ký hiệu: 29, 30 đến 33, 40; STT: 12; Tên địa phương: Hà Nội
- **TT-51-2025-BCA::p4::t1::13** [verified_manual_source] — Bảng ký hiệu biển số xe trong nước: STT: 13; Tên địa phương: Hà Tĩnh; Ký hiệu: 38.  
  - Nguồn: trang 4; ô nguồn: Ký hiệu: 38; STT: 13; Tên địa phương: Hà Tĩnh
- **TT-51-2025-BCA::p4::t1::14** [verified_manual_source] — Bảng ký hiệu biển số xe trong nước: STT: 14; Tên địa phương: Hải Phòng; Ký hiệu: 15, 16, 34.  
  - Nguồn: trang 4; ô nguồn: Ký hiệu: 15, 16, 34; STT: 14; Tên địa phương: Hải Phòng
- **TT-51-2025-BCA::p4::t1::15** [verified_manual_source] — Bảng ký hiệu biển số xe trong nước: STT: 15; Tên địa phương: Hưng Yên; Ký hiệu: 17, 89.  
  - Nguồn: trang 4; ô nguồn: Ký hiệu: 17, 89; STT: 15; Tên địa phương: Hưng Yên
- **TT-51-2025-BCA::p4::t1::16** [verified_manual_source] — Bảng ký hiệu biển số xe trong nước: STT: 16; Tên địa phương: Khánh Hòa; Ký hiệu: 79, 85.  
  - Nguồn: trang 4; ô nguồn: Ký hiệu: 79, 85; STT: 16; Tên địa phương: Khánh Hòa
- **TT-51-2025-BCA::p4::t1::17** [verified_manual_source] — Bảng ký hiệu biển số xe trong nước: STT: 17; Tên địa phương: Lai Châu; Ký hiệu: 25.  
  - Nguồn: trang 4; ô nguồn: Ký hiệu: 25; STT: 17; Tên địa phương: Lai Châu
- **TT-51-2025-BCA::p4::t1::18** [verified_manual_source] — Bảng ký hiệu biển số xe trong nước: STT: 18; Tên địa phương: Lâm Đồng; Ký hiệu: 48, 49, 86.  
  - Nguồn: trang 4; ô nguồn: Ký hiệu: 48, 49, 86; STT: 18; Tên địa phương: Lâm Đồng
- **TT-51-2025-BCA::p4::t1::19** [verified_manual_source] — Bảng ký hiệu biển số xe trong nước: STT: 19; Tên địa phương: Lạng Sơn; Ký hiệu: 12.  
  - Nguồn: trang 4; ô nguồn: Ký hiệu: 12; STT: 19; Tên địa phương: Lạng Sơn
- **TT-51-2025-BCA::p4::t1::20** [verified_manual_source] — Bảng ký hiệu biển số xe trong nước: STT: 20; Tên địa phương: Lào Cai; Ký hiệu: 21, 24.  
  - Nguồn: trang 4; ô nguồn: Ký hiệu: 21, 24; STT: 20; Tên địa phương: Lào Cai
- **TT-51-2025-BCA::p4::t1::21** [verified_manual_source] — Bảng ký hiệu biển số xe trong nước: STT: 21; Tên địa phương: Nghệ An; Ký hiệu: 37.  
  - Nguồn: trang 4; ô nguồn: Ký hiệu: 37; STT: 21; Tên địa phương: Nghệ An
- **TT-51-2025-BCA::p4::t1::22** [verified_manual_source] — Bảng ký hiệu biển số xe trong nước: STT: 22; Tên địa phương: Ninh Bình; Ký hiệu: 18, 35, 90.  
  - Nguồn: trang 4; ô nguồn: Ký hiệu: 18, 35, 90; STT: 22; Tên địa phương: Ninh Bình
- **TT-51-2025-BCA::p4::t1::23** [verified_manual_source] — Bảng ký hiệu biển số xe trong nước: STT: 23; Tên địa phương: Phú Thọ; Ký hiệu: 19, 28, 88.  
  - Nguồn: trang 4; ô nguồn: Ký hiệu: 19, 28, 88; STT: 23; Tên địa phương: Phú Thọ
- **TT-51-2025-BCA::p4::t1::24** [verified_manual_source] — Bảng ký hiệu biển số xe trong nước: STT: 24; Tên địa phương: Quảng Ngãi; Ký hiệu: 76, 82.  
  - Nguồn: trang 4; ô nguồn: Ký hiệu: 76, 82; STT: 24; Tên địa phương: Quảng Ngãi
- **TT-51-2025-BCA::p4::t1::25** [verified_manual_source] — Bảng ký hiệu biển số xe trong nước: STT: 25; Tên địa phương: Quảng Ninh; Ký hiệu: 14.  
  - Nguồn: trang 4; ô nguồn: Ký hiệu: 14; STT: 25; Tên địa phương: Quảng Ninh
- **TT-51-2025-BCA::p4::t1::26** [verified_manual_source] — Bảng ký hiệu biển số xe trong nước: STT: 26; Tên địa phương: Quảng Trị; Ký hiệu: 73, 74.  
  - Nguồn: trang 4; ô nguồn: Ký hiệu: 73, 74; STT: 26; Tên địa phương: Quảng Trị
- **TT-51-2025-BCA::p4::t1::27** [verified_manual_source] — Bảng ký hiệu biển số xe trong nước: STT: 27; Tên địa phương: Sơn La; Ký hiệu: 26.  
  - Nguồn: trang 4; ô nguồn: Ký hiệu: 26; STT: 27; Tên địa phương: Sơn La
- **TT-51-2025-BCA::p4::t1::28** [verified_manual_source] — Bảng ký hiệu biển số xe trong nước: STT: 28; Tên địa phương: Tây Ninh; Ký hiệu: 62, 70.  
  - Nguồn: trang 4; ô nguồn: Ký hiệu: 62, 70; STT: 28; Tên địa phương: Tây Ninh
- **TT-51-2025-BCA::p4::t1::29** [verified_manual_source] — Bảng ký hiệu biển số xe trong nước: STT: 29; Tên địa phương: Thái Nguyên; Ký hiệu: 20, 97.  
  - Nguồn: trang 4; ô nguồn: Ký hiệu: 20, 97; STT: 29; Tên địa phương: Thái Nguyên
- **TT-51-2025-BCA::p4::t1::30** [verified_manual_source] — Bảng ký hiệu biển số xe trong nước: STT: 30; Tên địa phương: Thanh Hóa; Ký hiệu: 36.  
  - Nguồn: trang 4; ô nguồn: Ký hiệu: 36; STT: 30; Tên địa phương: Thanh Hóa
- **TT-51-2025-BCA::p4::t1::31** [verified_manual_source] — Bảng ký hiệu biển số xe trong nước: STT: 31; Tên địa phương: Thừa Thiên Huế; Ký hiệu: 75.  
  - Nguồn: trang 4; ô nguồn: Ký hiệu: 75; STT: 31; Tên địa phương: Thừa Thiên Huế
- **TT-51-2025-BCA::p4::t1::32** [verified_manual_source] — Bảng ký hiệu biển số xe trong nước: STT: 32; Tên địa phương: Thành phố Hồ Chí Minh; Ký hiệu: 41; 50, 51 đến 59; 61, 72.  
  - Nguồn: trang 4; ô nguồn: Ký hiệu: 41; 50, 51 đến 59; 61, 72; STT: 32; Tên địa phương: Thành phố Hồ Chí Minh
- **TT-51-2025-BCA::p4::t1::33** [verified_manual_source] — Bảng ký hiệu biển số xe trong nước: STT: 33; Tên địa phương: Tuyên Quang; Ký hiệu: 22, 23.  
  - Nguồn: trang 4; ô nguồn: Ký hiệu: 22, 23; STT: 33; Tên địa phương: Tuyên Quang
- **TT-51-2025-BCA::p4::t1::34** [verified_manual_source] — Bảng ký hiệu biển số xe trong nước: STT: 34; Tên địa phương: Vĩnh Long; Ký hiệu: 64, 71, 84.  
  - Nguồn: trang 4; ô nguồn: Ký hiệu: 64, 71, 84; STT: 34; Tên địa phương: Vĩnh Long
- **TT-51-2025-BCA::p4::t1::35** [verified_manual_source] — Bảng ký hiệu biển số xe trong nước: STT: 35; Tên địa phương: Cục Cảnh sát giao thông; Ký hiệu: 80.  
  - Nguồn: trang 4; ô nguồn: Ký hiệu: 80; STT: 35; Tên địa phương: Cục Cảnh sát giao thông

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 49. TT-65-2024-BCA::p9::t1

- Văn bản: `TT-65-2024-BCA`; PDF trang: `9`; loại: `form_schema`; trạng thái: `verified_manual_source`.
- Source hash: `sha256:bb759e2f863543145c2653d0c5aad57f678eb91e5eb424d012fed74aad02b00e`.

### Bảng chuẩn hóa đối chiếu PDF

| Số điểm tối đa | Số điểm đạt được | Kết luận | Cán bộ kiểm tra ký và ghi rõ họ tên (CB1, CB2) | Người dự kiểm tra, người phiên dịch (nếu có) ký tên (điểm chỉ) |
| --- | --- | --- | --- | --- |

### Facts / schema dùng cho embedding

- **TT-65-2024-BCA::p9::t1::schema** [verified_manual_source] — I. Kết quả kiểm tra lý thuyết kiến thức pháp luật là mẫu trống; lược đồ trường gồm: Số điểm tối đa; Số điểm đạt được; Kết luận; Cán bộ kiểm tra ký và ghi rõ họ tên (CB1, CB2); Người dự kiểm tra, người phiên dịch (nếu có) ký tên (điểm chỉ).  
  - Nguồn: trang 9; ô nguồn: (form trống/schema, không có giá trị)

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 50. TT-65-2024-BCA::p9::t2

- Văn bản: `TT-65-2024-BCA`; PDF trang: `9`; loại: `form_schema`; trạng thái: `verified_manual_source`.
- Source hash: `sha256:bb759e2f863543145c2653d0c5aad57f678eb91e5eb424d012fed74aad02b00e`.

### Bảng chuẩn hóa đối chiếu PDF

| Số điểm tối đa | Số điểm đạt được | Kết luận | Cán bộ kiểm tra ký và ghi rõ họ tên (CB1, CB2) | Người dự kiểm tra, người phiên dịch (nếu có) ký tên (điểm chỉ) |
| --- | --- | --- | --- | --- |

### Facts / schema dùng cho embedding

- **TT-65-2024-BCA::p9::t2::schema** [verified_manual_source] — II. Kết quả kiểm tra kiến thức pháp luật theo mô phỏng là mẫu trống; lược đồ trường gồm: Số điểm tối đa; Số điểm đạt được; Kết luận; Cán bộ kiểm tra ký và ghi rõ họ tên (CB1, CB2); Người dự kiểm tra, người phiên dịch (nếu có) ký tên (điểm chỉ).  
  - Nguồn: trang 9; ô nguồn: (form trống/schema, không có giá trị)

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 51. TT-79-2024-BCA::p56::t1

- Văn bản: `TT-79-2024-BCA`; PDF trang: `56`; loại: `organization_directory`; trạng thái: `verified_manual_source`.
- Source hash: `sha256:718a4b4ed6c2c44b646dcc29802d60e523bec806bbad7c3359f8228110dff025`.

### Bảng chuẩn hóa đối chiếu PDF

| STT | Tên cơ quan, đơn vị |
| --- | --- |
| 1 | Văn phòng và các Ban của Trung ương Đảng |
| 2 | Văn phòng Chủ tịch nước |
| 3 | Văn phòng Quốc hội |
| 4 | Văn phòng các Bộ, cơ quan ngang Bộ, các cơ quan thuộc Chính phủ |
| 5 | Văn phòng cơ quan Trung ương các tổ chức chính trị- xã hội (Mặt trận Tổ quốc Việt Nam, Công đoàn Việt Nam, Đoàn Thanh niên Cộng sản Hồ Chí Minh, Hội Liên hiệp Phụ nữ Việt Nam, Hội Cựu chiến binh Việt Nam, Hội Nông dân Việt Nam) |
| 6 | Văn phòng Viện Kiểm sát nhân dân tối cao |
| 7 | Văn phòng Toà án nhân dân tối cao |
| 8 | Văn phòng Kiểm toán Nhà nước |

### Facts / schema dùng cho embedding

- **TT-79-2024-BCA::p56::t1::1** [verified_manual_source] — Các cơ quan, đơn vị đăng ký xe tại Cục Cảnh sát giao thông: STT: 1; Tên cơ quan, đơn vị: Văn phòng và các Ban của Trung ương Đảng.  
  - Nguồn: trang 56; ô nguồn: STT: 1; Tên cơ quan, đơn vị: Văn phòng và các Ban của Trung ương Đảng
- **TT-79-2024-BCA::p56::t1::2** [verified_manual_source] — Các cơ quan, đơn vị đăng ký xe tại Cục Cảnh sát giao thông: STT: 2; Tên cơ quan, đơn vị: Văn phòng Chủ tịch nước.  
  - Nguồn: trang 56; ô nguồn: STT: 2; Tên cơ quan, đơn vị: Văn phòng Chủ tịch nước
- **TT-79-2024-BCA::p56::t1::3** [verified_manual_source] — Các cơ quan, đơn vị đăng ký xe tại Cục Cảnh sát giao thông: STT: 3; Tên cơ quan, đơn vị: Văn phòng Quốc hội.  
  - Nguồn: trang 56; ô nguồn: STT: 3; Tên cơ quan, đơn vị: Văn phòng Quốc hội
- **TT-79-2024-BCA::p56::t1::4** [verified_manual_source] — Các cơ quan, đơn vị đăng ký xe tại Cục Cảnh sát giao thông: STT: 4; Tên cơ quan, đơn vị: Văn phòng các Bộ, cơ quan ngang Bộ, các cơ quan thuộc Chính phủ.  
  - Nguồn: trang 56; ô nguồn: STT: 4; Tên cơ quan, đơn vị: Văn phòng các Bộ, cơ quan ngang Bộ, các cơ quan thuộc Chính phủ
- **TT-79-2024-BCA::p56::t1::5** [verified_manual_source] — Các cơ quan, đơn vị đăng ký xe tại Cục Cảnh sát giao thông: STT: 5; Tên cơ quan, đơn vị: Văn phòng cơ quan Trung ương các tổ chức chính trị- xã hội (Mặt trận Tổ quốc Việt Nam, Công đoàn Việt Nam, Đoàn Thanh niên Cộng sản Hồ Chí Minh, Hội Liên hiệp Phụ nữ Việt Nam, Hội Cựu chiến binh Việt Nam, Hội Nông dân Việt Nam).  
  - Nguồn: trang 56; ô nguồn: STT: 5; Tên cơ quan, đơn vị: Văn phòng cơ quan Trung ương các tổ chức chính trị- xã hội (Mặt trận Tổ quốc Việt Nam, Công đoàn Việt Nam, Đoàn Thanh niên Cộng sản Hồ Chí Minh, Hội Liên hiệp Phụ nữ Việt Nam, Hội Cựu chiến binh Việt Nam, Hội Nông dân Việt Nam)
- **TT-79-2024-BCA::p56::t1::6** [verified_manual_source] — Các cơ quan, đơn vị đăng ký xe tại Cục Cảnh sát giao thông: STT: 6; Tên cơ quan, đơn vị: Văn phòng Viện Kiểm sát nhân dân tối cao.  
  - Nguồn: trang 56; ô nguồn: STT: 6; Tên cơ quan, đơn vị: Văn phòng Viện Kiểm sát nhân dân tối cao
- **TT-79-2024-BCA::p56::t1::7** [verified_manual_source] — Các cơ quan, đơn vị đăng ký xe tại Cục Cảnh sát giao thông: STT: 7; Tên cơ quan, đơn vị: Văn phòng Toà án nhân dân tối cao.  
  - Nguồn: trang 56; ô nguồn: STT: 7; Tên cơ quan, đơn vị: Văn phòng Toà án nhân dân tối cao
- **TT-79-2024-BCA::p56::t1::8** [verified_manual_source] — Các cơ quan, đơn vị đăng ký xe tại Cục Cảnh sát giao thông: STT: 8; Tên cơ quan, đơn vị: Văn phòng Kiểm toán Nhà nước.  
  - Nguồn: trang 56; ô nguồn: STT: 8; Tên cơ quan, đơn vị: Văn phòng Kiểm toán Nhà nước

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 52. TT-79-2024-BCA::p57::t1

- Văn bản: `TT-79-2024-BCA`; PDF trang: `57`; loại: `code_directory`; trạng thái: `verified_manual_source`.
- Source hash: `sha256:f517b7579bf4118a13f30822b587233cc619778a50c7e2d4f4c7afbfce2668dd`.

### Bảng chuẩn hóa đối chiếu PDF

| STT | Tên địa phương | Ký hiệu |
| --- | --- | --- |
| 1 | Cao Bằng | 11 |
| 2 | Lạng Sơn | 12 |
| 3 | Quảng Ninh | 14 |
| 4 | Hải Phòng | 15-16 |
| 5 | Thái Bình | 17 |
| 6 | Nam Định | 18 |
| 7 | Phú Thọ | 19 |
| 8 | Thái Nguyên | 20 |
| 9 | Yên Bái | 21 |
| 10 | Tuyên Quang | 22 |
| 11 | Hà Giang | 23 |
| 12 | Lào Cai | 24 |
| 13 | Lai Châu | 25 |
| 14 | Sơn La | 26 |
| 15 | Điện Biên | 27 |
| 16 | Hoà Bình | 28 |
| 17 | Hà Nội | Từ 29 đến 33 và 40 |
| 18 | Hải Dương | 34 |
| 19 | Ninh Bình | 35 |
| 20 | Thanh Hoá | 36 |
| 21 | Nghệ An | 37 |
| 22 | Hà Tĩnh | 38 |
| 23 | Đà Nẵng | 43 |
| 24 | Đắk Lắk | 47 |
| 25 | Đắk Nông | 48 |
| 26 | Lâm Đồng | 49 |
| 27 | TP. Hồ Chí Minh | 41; từ 50 đến 59 |
| 28 | Đồng Nai | 39; 60 |
| 29 | Bình Dương | 61 |
| 30 | Long An | 62 |
| 31 | Tiền Giang | 63 |
| 32 | Vĩnh Long | 64 |
| 33 | Cần Thơ | 65 |
| 34 | Đồng Tháp | 66 |
| 35 | An Giang | 67 |
| 36 | Kiên Giang | 68 |
| 37 | Cà Mau | 69 |
| 38 | Tây Ninh | 70 |
| 39 | Bến Tre | 71 |
| 40 | Bà Rịa - Vũng Tàu | 72 |
| 41 | Quảng Bình | 73 |
| 42 | Quảng Trị | 74 |
| 43 | Thừa Thiên Huế | 75 |
| 44 | Quảng Ngãi | 76 |
| 45 | Bình Định | 77 |
| 46 | Phú Yên | 78 |
| 47 | Khánh Hoà | 79 |
| 48 | Cục Cảnh sát giao thông | 80 |
| 49 | Gia Lai | 81 |
| 50 | Kon Tum | 82 |
| 51 | Sóc Trăng | 83 |
| 52 | Trà Vinh | 84 |
| 53 | Ninh Thuận | 85 |
| 54 | Bình Thuận | 86 |
| 55 | Vĩnh Phúc | 88 |
| 56 | Hưng Yên | 89 |
| 57 | Hà Nam | 90 |
| 58 | Quảng Nam | 92 |
| 59 | Bình Phước | 93 |
| 60 | Bạc Liêu | 94 |
| 61 | Hậu Giang | 95 |
| 62 | Bắc Cạn | 97 |
| 63 | Bắc Giang | 98 |
| 64 | Bắc Ninh | 99 |

### Facts / schema dùng cho embedding

- **TT-79-2024-BCA::p57::t1::1** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 1; Tên địa phương: Cao Bằng; Ký hiệu: 11.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 11; STT: 1; Tên địa phương: Cao Bằng
- **TT-79-2024-BCA::p57::t1::2** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 2; Tên địa phương: Lạng Sơn; Ký hiệu: 12.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 12; STT: 2; Tên địa phương: Lạng Sơn
- **TT-79-2024-BCA::p57::t1::3** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 3; Tên địa phương: Quảng Ninh; Ký hiệu: 14.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 14; STT: 3; Tên địa phương: Quảng Ninh
- **TT-79-2024-BCA::p57::t1::4** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 4; Tên địa phương: Hải Phòng; Ký hiệu: 15-16.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 15-16; STT: 4; Tên địa phương: Hải Phòng
- **TT-79-2024-BCA::p57::t1::5** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 5; Tên địa phương: Thái Bình; Ký hiệu: 17.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 17; STT: 5; Tên địa phương: Thái Bình
- **TT-79-2024-BCA::p57::t1::6** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 6; Tên địa phương: Nam Định; Ký hiệu: 18.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 18; STT: 6; Tên địa phương: Nam Định
- **TT-79-2024-BCA::p57::t1::7** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 7; Tên địa phương: Phú Thọ; Ký hiệu: 19.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 19; STT: 7; Tên địa phương: Phú Thọ
- **TT-79-2024-BCA::p57::t1::8** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 8; Tên địa phương: Thái Nguyên; Ký hiệu: 20.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 20; STT: 8; Tên địa phương: Thái Nguyên
- **TT-79-2024-BCA::p57::t1::9** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 9; Tên địa phương: Yên Bái; Ký hiệu: 21.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 21; STT: 9; Tên địa phương: Yên Bái
- **TT-79-2024-BCA::p57::t1::10** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 10; Tên địa phương: Tuyên Quang; Ký hiệu: 22.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 22; STT: 10; Tên địa phương: Tuyên Quang
- **TT-79-2024-BCA::p57::t1::11** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 11; Tên địa phương: Hà Giang; Ký hiệu: 23.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 23; STT: 11; Tên địa phương: Hà Giang
- **TT-79-2024-BCA::p57::t1::12** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 12; Tên địa phương: Lào Cai; Ký hiệu: 24.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 24; STT: 12; Tên địa phương: Lào Cai
- **TT-79-2024-BCA::p57::t1::13** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 13; Tên địa phương: Lai Châu; Ký hiệu: 25.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 25; STT: 13; Tên địa phương: Lai Châu
- **TT-79-2024-BCA::p57::t1::14** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 14; Tên địa phương: Sơn La; Ký hiệu: 26.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 26; STT: 14; Tên địa phương: Sơn La
- **TT-79-2024-BCA::p57::t1::15** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 15; Tên địa phương: Điện Biên; Ký hiệu: 27.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 27; STT: 15; Tên địa phương: Điện Biên
- **TT-79-2024-BCA::p57::t1::16** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 16; Tên địa phương: Hoà Bình; Ký hiệu: 28.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 28; STT: 16; Tên địa phương: Hoà Bình
- **TT-79-2024-BCA::p57::t1::17** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 17; Tên địa phương: Hà Nội; Ký hiệu: Từ 29 đến 33 và 40.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: Từ 29 đến 33 và 40; STT: 17; Tên địa phương: Hà Nội
- **TT-79-2024-BCA::p57::t1::18** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 18; Tên địa phương: Hải Dương; Ký hiệu: 34.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 34; STT: 18; Tên địa phương: Hải Dương
- **TT-79-2024-BCA::p57::t1::19** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 19; Tên địa phương: Ninh Bình; Ký hiệu: 35.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 35; STT: 19; Tên địa phương: Ninh Bình
- **TT-79-2024-BCA::p57::t1::20** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 20; Tên địa phương: Thanh Hoá; Ký hiệu: 36.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 36; STT: 20; Tên địa phương: Thanh Hoá
- **TT-79-2024-BCA::p57::t1::21** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 21; Tên địa phương: Nghệ An; Ký hiệu: 37.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 37; STT: 21; Tên địa phương: Nghệ An
- **TT-79-2024-BCA::p57::t1::22** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 22; Tên địa phương: Hà Tĩnh; Ký hiệu: 38.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 38; STT: 22; Tên địa phương: Hà Tĩnh
- **TT-79-2024-BCA::p57::t1::23** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 23; Tên địa phương: Đà Nẵng; Ký hiệu: 43.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 43; STT: 23; Tên địa phương: Đà Nẵng
- **TT-79-2024-BCA::p57::t1::24** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 24; Tên địa phương: Đắk Lắk; Ký hiệu: 47.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 47; STT: 24; Tên địa phương: Đắk Lắk
- **TT-79-2024-BCA::p57::t1::25** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 25; Tên địa phương: Đắk Nông; Ký hiệu: 48.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 48; STT: 25; Tên địa phương: Đắk Nông
- **TT-79-2024-BCA::p57::t1::26** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 26; Tên địa phương: Lâm Đồng; Ký hiệu: 49.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 49; STT: 26; Tên địa phương: Lâm Đồng
- **TT-79-2024-BCA::p57::t1::27** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 27; Tên địa phương: TP. Hồ Chí Minh; Ký hiệu: 41; từ 50 đến 59.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 41; từ 50 đến 59; STT: 27; Tên địa phương: TP. Hồ Chí Minh
- **TT-79-2024-BCA::p57::t1::28** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 28; Tên địa phương: Đồng Nai; Ký hiệu: 39; 60.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 39; 60; STT: 28; Tên địa phương: Đồng Nai
- **TT-79-2024-BCA::p57::t1::29** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 29; Tên địa phương: Bình Dương; Ký hiệu: 61.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 61; STT: 29; Tên địa phương: Bình Dương
- **TT-79-2024-BCA::p57::t1::30** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 30; Tên địa phương: Long An; Ký hiệu: 62.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 62; STT: 30; Tên địa phương: Long An
- **TT-79-2024-BCA::p57::t1::31** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 31; Tên địa phương: Tiền Giang; Ký hiệu: 63.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 63; STT: 31; Tên địa phương: Tiền Giang
- **TT-79-2024-BCA::p57::t1::32** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 32; Tên địa phương: Vĩnh Long; Ký hiệu: 64.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 64; STT: 32; Tên địa phương: Vĩnh Long
- **TT-79-2024-BCA::p57::t1::33** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 33; Tên địa phương: Cần Thơ; Ký hiệu: 65.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 65; STT: 33; Tên địa phương: Cần Thơ
- **TT-79-2024-BCA::p57::t1::34** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 34; Tên địa phương: Đồng Tháp; Ký hiệu: 66.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 66; STT: 34; Tên địa phương: Đồng Tháp
- **TT-79-2024-BCA::p57::t1::35** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 35; Tên địa phương: An Giang; Ký hiệu: 67.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 67; STT: 35; Tên địa phương: An Giang
- **TT-79-2024-BCA::p57::t1::36** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 36; Tên địa phương: Kiên Giang; Ký hiệu: 68.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 68; STT: 36; Tên địa phương: Kiên Giang
- **TT-79-2024-BCA::p57::t1::37** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 37; Tên địa phương: Cà Mau; Ký hiệu: 69.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 69; STT: 37; Tên địa phương: Cà Mau
- **TT-79-2024-BCA::p57::t1::38** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 38; Tên địa phương: Tây Ninh; Ký hiệu: 70.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 70; STT: 38; Tên địa phương: Tây Ninh
- **TT-79-2024-BCA::p57::t1::39** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 39; Tên địa phương: Bến Tre; Ký hiệu: 71.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 71; STT: 39; Tên địa phương: Bến Tre
- **TT-79-2024-BCA::p57::t1::40** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 40; Tên địa phương: Bà Rịa - Vũng Tàu; Ký hiệu: 72.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 72; STT: 40; Tên địa phương: Bà Rịa - Vũng Tàu
- **TT-79-2024-BCA::p57::t1::41** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 41; Tên địa phương: Quảng Bình; Ký hiệu: 73.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 73; STT: 41; Tên địa phương: Quảng Bình
- **TT-79-2024-BCA::p57::t1::42** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 42; Tên địa phương: Quảng Trị; Ký hiệu: 74.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 74; STT: 42; Tên địa phương: Quảng Trị
- **TT-79-2024-BCA::p57::t1::43** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 43; Tên địa phương: Thừa Thiên Huế; Ký hiệu: 75.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 75; STT: 43; Tên địa phương: Thừa Thiên Huế
- **TT-79-2024-BCA::p57::t1::44** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 44; Tên địa phương: Quảng Ngãi; Ký hiệu: 76.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 76; STT: 44; Tên địa phương: Quảng Ngãi
- **TT-79-2024-BCA::p57::t1::45** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 45; Tên địa phương: Bình Định; Ký hiệu: 77.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 77; STT: 45; Tên địa phương: Bình Định
- **TT-79-2024-BCA::p57::t1::46** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 46; Tên địa phương: Phú Yên; Ký hiệu: 78.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 78; STT: 46; Tên địa phương: Phú Yên
- **TT-79-2024-BCA::p57::t1::47** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 47; Tên địa phương: Khánh Hoà; Ký hiệu: 79.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 79; STT: 47; Tên địa phương: Khánh Hoà
- **TT-79-2024-BCA::p57::t1::48** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 48; Tên địa phương: Cục Cảnh sát giao thông; Ký hiệu: 80.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 80; STT: 48; Tên địa phương: Cục Cảnh sát giao thông
- **TT-79-2024-BCA::p57::t1::49** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 49; Tên địa phương: Gia Lai; Ký hiệu: 81.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 81; STT: 49; Tên địa phương: Gia Lai
- **TT-79-2024-BCA::p57::t1::50** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 50; Tên địa phương: Kon Tum; Ký hiệu: 82.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 82; STT: 50; Tên địa phương: Kon Tum
- **TT-79-2024-BCA::p57::t1::51** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 51; Tên địa phương: Sóc Trăng; Ký hiệu: 83.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 83; STT: 51; Tên địa phương: Sóc Trăng
- **TT-79-2024-BCA::p57::t1::52** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 52; Tên địa phương: Trà Vinh; Ký hiệu: 84.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 84; STT: 52; Tên địa phương: Trà Vinh
- **TT-79-2024-BCA::p57::t1::53** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 53; Tên địa phương: Ninh Thuận; Ký hiệu: 85.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 85; STT: 53; Tên địa phương: Ninh Thuận
- **TT-79-2024-BCA::p57::t1::54** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 54; Tên địa phương: Bình Thuận; Ký hiệu: 86.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 86; STT: 54; Tên địa phương: Bình Thuận
- **TT-79-2024-BCA::p57::t1::55** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 55; Tên địa phương: Vĩnh Phúc; Ký hiệu: 88.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 88; STT: 55; Tên địa phương: Vĩnh Phúc
- **TT-79-2024-BCA::p57::t1::56** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 56; Tên địa phương: Hưng Yên; Ký hiệu: 89.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 89; STT: 56; Tên địa phương: Hưng Yên
- **TT-79-2024-BCA::p57::t1::57** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 57; Tên địa phương: Hà Nam; Ký hiệu: 90.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 90; STT: 57; Tên địa phương: Hà Nam
- **TT-79-2024-BCA::p57::t1::58** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 58; Tên địa phương: Quảng Nam; Ký hiệu: 92.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 92; STT: 58; Tên địa phương: Quảng Nam
- **TT-79-2024-BCA::p57::t1::59** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 59; Tên địa phương: Bình Phước; Ký hiệu: 93.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 93; STT: 59; Tên địa phương: Bình Phước
- **TT-79-2024-BCA::p57::t1::60** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 60; Tên địa phương: Bạc Liêu; Ký hiệu: 94.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 94; STT: 60; Tên địa phương: Bạc Liêu
- **TT-79-2024-BCA::p57::t1::61** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 61; Tên địa phương: Hậu Giang; Ký hiệu: 95.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 95; STT: 61; Tên địa phương: Hậu Giang
- **TT-79-2024-BCA::p57::t1::62** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 62; Tên địa phương: Bắc Cạn; Ký hiệu: 97.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 97; STT: 62; Tên địa phương: Bắc Cạn
- **TT-79-2024-BCA::p57::t1::63** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 63; Tên địa phương: Bắc Giang; Ký hiệu: 98.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 98; STT: 63; Tên địa phương: Bắc Giang
- **TT-79-2024-BCA::p57::t1::64** [verified_manual_source] — Ký hiệu biển số xe trong nước: STT: 64; Tên địa phương: Bắc Ninh; Ký hiệu: 99.  
  - Nguồn: trang 57; ô nguồn: Ký hiệu: 99; STT: 64; Tên địa phương: Bắc Ninh

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 53. TT-79-2024-BCA::p58::t1

- Văn bản: `TT-79-2024-BCA`; PDF trang: `58`; loại: `code_directory`; trạng thái: `verified_manual_source`.
- Source hash: `sha256:e46f6d14a16a88809c6a102557a66878c69a2899d02e6fb22cba6c2bd4d5428e`.

### Bảng chuẩn hóa đối chiếu PDF

| STT | TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ | KÝ HIỆU |
| --- | --- | --- |
| 1. | ÁO | 001 - 005 |
| 2. | AN BA NI | 006 - 010 |
| 3. | ANH VÀ BẮC AILEN | 011 - 015 |
| 4. | AI CẬP | 016 - 020 |
| 5. | A ZEC BAI ZAN | 021 - 025 |
| 6. | ẤN ĐỘ | 026 - 030 |
| 7. | ĂNG GÔ LA | 031 - 035 |
| 8. | AP GA NI XTAN | 036 - 040 |
| 9. | AN GIÊ RI | 041 - 045 |
| 10. | AC HEN TI NA | 046 - 050 |
| 11. | ÁC MÊ NI A | 051 - 055 |
| 12. | AI XƠ LEN | 056 - 060 |
| 13. | BỈ | 061 - 065 |
| 14. | BA LAN | 066 - 070 |
| 15. | BỒ ĐÀO NHA | 071 -075 |
| 16. | BUN GA RI | 076 - 080 |
| 17. | BUỐC KI NA PHA XÔ | 081 - 085 |
| 18. | BRA XIN | 086 - 090 |
| 19. | BĂNG LA ĐÉT | 091 - 095 |
| 20. | BÊ LA RÚT | 096 - 100 |
| 21. | BÔ LI VI A | 101 - 105 |
| 22. | BÊ NANH | 106 - 110 |
| 23. | BRU NÂY | 111 - 115 |
| 24. | BU RUN ĐI | 116 - 120 |
| 25. | CU BA | 121 - 125 |
| 26. | CỐT ĐI VOA | 126 - 130 |
| 27. | CÔNG GÔ (BRAZAVILLE-I) | 131 - 135 |
| 28. | CÔNG GÔ (DA-I-A) | 136 - 140 |
| 29. | CHI LÊ | 141 - 145 |

### Facts / schema dùng cho embedding

- **TT-79-2024-BCA::p58::t1::1.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 1.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: ÁO; KÝ HIỆU: 001 - 005.  
  - Nguồn: trang 58; ô nguồn: KÝ HIỆU: 001 - 005; STT: 1.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: ÁO
- **TT-79-2024-BCA::p58::t1::2.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 2.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: AN BA NI; KÝ HIỆU: 006 - 010.  
  - Nguồn: trang 58; ô nguồn: KÝ HIỆU: 006 - 010; STT: 2.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: AN BA NI
- **TT-79-2024-BCA::p58::t1::3.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 3.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: ANH VÀ BẮC AILEN; KÝ HIỆU: 011 - 015.  
  - Nguồn: trang 58; ô nguồn: KÝ HIỆU: 011 - 015; STT: 3.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: ANH VÀ BẮC AILEN
- **TT-79-2024-BCA::p58::t1::4.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 4.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: AI CẬP; KÝ HIỆU: 016 - 020.  
  - Nguồn: trang 58; ô nguồn: KÝ HIỆU: 016 - 020; STT: 4.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: AI CẬP
- **TT-79-2024-BCA::p58::t1::5.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 5.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: A ZEC BAI ZAN; KÝ HIỆU: 021 - 025.  
  - Nguồn: trang 58; ô nguồn: KÝ HIỆU: 021 - 025; STT: 5.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: A ZEC BAI ZAN
- **TT-79-2024-BCA::p58::t1::6.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 6.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: ẤN ĐỘ; KÝ HIỆU: 026 - 030.  
  - Nguồn: trang 58; ô nguồn: KÝ HIỆU: 026 - 030; STT: 6.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: ẤN ĐỘ
- **TT-79-2024-BCA::p58::t1::7.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 7.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: ĂNG GÔ LA; KÝ HIỆU: 031 - 035.  
  - Nguồn: trang 58; ô nguồn: KÝ HIỆU: 031 - 035; STT: 7.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: ĂNG GÔ LA
- **TT-79-2024-BCA::p58::t1::8.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 8.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: AP GA NI XTAN; KÝ HIỆU: 036 - 040.  
  - Nguồn: trang 58; ô nguồn: KÝ HIỆU: 036 - 040; STT: 8.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: AP GA NI XTAN
- **TT-79-2024-BCA::p58::t1::9.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 9.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: AN GIÊ RI; KÝ HIỆU: 041 - 045.  
  - Nguồn: trang 58; ô nguồn: KÝ HIỆU: 041 - 045; STT: 9.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: AN GIÊ RI
- **TT-79-2024-BCA::p58::t1::10.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 10.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: AC HEN TI NA; KÝ HIỆU: 046 - 050.  
  - Nguồn: trang 58; ô nguồn: KÝ HIỆU: 046 - 050; STT: 10.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: AC HEN TI NA
- **TT-79-2024-BCA::p58::t1::11.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 11.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: ÁC MÊ NI A; KÝ HIỆU: 051 - 055.  
  - Nguồn: trang 58; ô nguồn: KÝ HIỆU: 051 - 055; STT: 11.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: ÁC MÊ NI A
- **TT-79-2024-BCA::p58::t1::12.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 12.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: AI XƠ LEN; KÝ HIỆU: 056 - 060.  
  - Nguồn: trang 58; ô nguồn: KÝ HIỆU: 056 - 060; STT: 12.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: AI XƠ LEN
- **TT-79-2024-BCA::p58::t1::13.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 13.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: BỈ; KÝ HIỆU: 061 - 065.  
  - Nguồn: trang 58; ô nguồn: KÝ HIỆU: 061 - 065; STT: 13.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: BỈ
- **TT-79-2024-BCA::p58::t1::14.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 14.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: BA LAN; KÝ HIỆU: 066 - 070.  
  - Nguồn: trang 58; ô nguồn: KÝ HIỆU: 066 - 070; STT: 14.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: BA LAN
- **TT-79-2024-BCA::p58::t1::15.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 15.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: BỒ ĐÀO NHA; KÝ HIỆU: 071 -075.  
  - Nguồn: trang 58; ô nguồn: KÝ HIỆU: 071 -075; STT: 15.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: BỒ ĐÀO NHA
- **TT-79-2024-BCA::p58::t1::16.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 16.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: BUN GA RI; KÝ HIỆU: 076 - 080.  
  - Nguồn: trang 58; ô nguồn: KÝ HIỆU: 076 - 080; STT: 16.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: BUN GA RI
- **TT-79-2024-BCA::p58::t1::17.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 17.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: BUỐC KI NA PHA XÔ; KÝ HIỆU: 081 - 085.  
  - Nguồn: trang 58; ô nguồn: KÝ HIỆU: 081 - 085; STT: 17.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: BUỐC KI NA PHA XÔ
- **TT-79-2024-BCA::p58::t1::18.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 18.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: BRA XIN; KÝ HIỆU: 086 - 090.  
  - Nguồn: trang 58; ô nguồn: KÝ HIỆU: 086 - 090; STT: 18.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: BRA XIN
- **TT-79-2024-BCA::p58::t1::19.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 19.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: BĂNG LA ĐÉT; KÝ HIỆU: 091 - 095.  
  - Nguồn: trang 58; ô nguồn: KÝ HIỆU: 091 - 095; STT: 19.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: BĂNG LA ĐÉT
- **TT-79-2024-BCA::p58::t1::20.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 20.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: BÊ LA RÚT; KÝ HIỆU: 096 - 100.  
  - Nguồn: trang 58; ô nguồn: KÝ HIỆU: 096 - 100; STT: 20.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: BÊ LA RÚT
- **TT-79-2024-BCA::p58::t1::21.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 21.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: BÔ LI VI A; KÝ HIỆU: 101 - 105.  
  - Nguồn: trang 58; ô nguồn: KÝ HIỆU: 101 - 105; STT: 21.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: BÔ LI VI A
- **TT-79-2024-BCA::p58::t1::22.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 22.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: BÊ NANH; KÝ HIỆU: 106 - 110.  
  - Nguồn: trang 58; ô nguồn: KÝ HIỆU: 106 - 110; STT: 22.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: BÊ NANH
- **TT-79-2024-BCA::p58::t1::23.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 23.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: BRU NÂY; KÝ HIỆU: 111 - 115.  
  - Nguồn: trang 58; ô nguồn: KÝ HIỆU: 111 - 115; STT: 23.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: BRU NÂY
- **TT-79-2024-BCA::p58::t1::24.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 24.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: BU RUN ĐI; KÝ HIỆU: 116 - 120.  
  - Nguồn: trang 58; ô nguồn: KÝ HIỆU: 116 - 120; STT: 24.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: BU RUN ĐI
- **TT-79-2024-BCA::p58::t1::25.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 25.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: CU BA; KÝ HIỆU: 121 - 125.  
  - Nguồn: trang 58; ô nguồn: KÝ HIỆU: 121 - 125; STT: 25.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: CU BA
- **TT-79-2024-BCA::p58::t1::26.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 26.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: CỐT ĐI VOA; KÝ HIỆU: 126 - 130.  
  - Nguồn: trang 58; ô nguồn: KÝ HIỆU: 126 - 130; STT: 26.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: CỐT ĐI VOA
- **TT-79-2024-BCA::p58::t1::27.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 27.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: CÔNG GÔ (BRAZAVILLE-I); KÝ HIỆU: 131 - 135.  
  - Nguồn: trang 58; ô nguồn: KÝ HIỆU: 131 - 135; STT: 27.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: CÔNG GÔ (BRAZAVILLE-I)
- **TT-79-2024-BCA::p58::t1::28.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 28.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: CÔNG GÔ (DA-I-A); KÝ HIỆU: 136 - 140.  
  - Nguồn: trang 58; ô nguồn: KÝ HIỆU: 136 - 140; STT: 28.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: CÔNG GÔ (DA-I-A)
- **TT-79-2024-BCA::p58::t1::29.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 29.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: CHI LÊ; KÝ HIỆU: 141 - 145.  
  - Nguồn: trang 58; ô nguồn: KÝ HIỆU: 141 - 145; STT: 29.; TÊN NƯỚC, VÙNG LÃNH THỔ, TỔ CHỨC QUỐC TẾ: CHI LÊ

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 54. TT-79-2024-BCA::p59::t1

- Văn bản: `TT-79-2024-BCA`; PDF trang: `59`; loại: `code_directory`; trạng thái: `verified_manual_source`.
- Source hash: `sha256:f7b9864fe3ddc305949d9201ca528ed0945b0aa021a6a175530628070b82601e`.

### Bảng chuẩn hóa đối chiếu PDF

| STT | Tên nước, vùng lãnh thổ | Ký hiệu |
| --- | --- | --- |
| 30. | CÔ LÔM BI A | 146 - 150 |
| 31. | CA MƠ RUN | 151 - 155 |
| 32. | CA NA DA | 156 - 160 |
| 33. | CÔ OÉT | 161 - 165 |
| 34. | CAM PU CHIA | 166 -170 |
| 35. | CƯ RƠ GƯ XTAN | 171 - 175 |
| 36. | CA TA | 176 - 180 |
| 37. | CÁP VE | 181 - 185 |
| 38. | CỐT XTA RI CA | 186 - 190 |
| 39. | ĐỨC | 191 - 195 |
| 40. | DĂM BI A | 196 - 200 |
| 41. | DIM BA BU Ê | 201 - 205 |
| 42. | ĐAN MẠCH | 206 - 210 |
| 43. | Ê CU A ĐO | 211 - 215 |
| 44. | Ê RI TƠ RÊ | 216 - 220 |
| 45. | ÊTI Ô PIA | 221 - 225 |
| 46. | EX TÔ NIA | 226 - 230 |
| 47. | GUYANA | 231 - 235 |
| 48. | GA BÔNG | 236 - 240 |
| 49. | GĂM BI A | 241 - 245 |
| 50. | GI BU TI | 246 - 250 |
| 51. | GRU DI A | 251 - 255 |
| 52. | GIOÓC ĐA NI | 256 - 260 |
| 53. | GHI NÊ | 261 - 265 |
| 54. | GA NA | 266 - 270 |
| 55. | GHI NÊ BÍT XAO | 271 - 275 |
| 56. | GRÊ NA ĐA | 276 - 280 |
| 57. | GHI NÊ XÍCH ĐẠO | 281 - 285 |
| 58. | GOA TÊ MA LA | 286 - 290 |
| 59. | HUNG GA RI | 291 - 295 |
| 60. | HOA KỲ | 296 - 300; 771 -775 |
| 61. | HÀ LAN | 301 - 305 |
| 62. | HY LẠP | 306 - 310 |
| 63. | HA MAI CA | 311 - 315 |

### Facts / schema dùng cho embedding

- **TT-79-2024-BCA::p59::t1::30.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 30.; Tên nước, vùng lãnh thổ: CÔ LÔM BI A; Ký hiệu: 146 - 150.  
  - Nguồn: trang 59; ô nguồn: Ký hiệu: 146 - 150; STT: 30.; Tên nước, vùng lãnh thổ: CÔ LÔM BI A
- **TT-79-2024-BCA::p59::t1::31.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 31.; Tên nước, vùng lãnh thổ: CA MƠ RUN; Ký hiệu: 151 - 155.  
  - Nguồn: trang 59; ô nguồn: Ký hiệu: 151 - 155; STT: 31.; Tên nước, vùng lãnh thổ: CA MƠ RUN
- **TT-79-2024-BCA::p59::t1::32.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 32.; Tên nước, vùng lãnh thổ: CA NA DA; Ký hiệu: 156 - 160.  
  - Nguồn: trang 59; ô nguồn: Ký hiệu: 156 - 160; STT: 32.; Tên nước, vùng lãnh thổ: CA NA DA
- **TT-79-2024-BCA::p59::t1::33.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 33.; Tên nước, vùng lãnh thổ: CÔ OÉT; Ký hiệu: 161 - 165.  
  - Nguồn: trang 59; ô nguồn: Ký hiệu: 161 - 165; STT: 33.; Tên nước, vùng lãnh thổ: CÔ OÉT
- **TT-79-2024-BCA::p59::t1::34.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 34.; Tên nước, vùng lãnh thổ: CAM PU CHIA; Ký hiệu: 166 -170.  
  - Nguồn: trang 59; ô nguồn: Ký hiệu: 166 -170; STT: 34.; Tên nước, vùng lãnh thổ: CAM PU CHIA
- **TT-79-2024-BCA::p59::t1::35.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 35.; Tên nước, vùng lãnh thổ: CƯ RƠ GƯ XTAN; Ký hiệu: 171 - 175.  
  - Nguồn: trang 59; ô nguồn: Ký hiệu: 171 - 175; STT: 35.; Tên nước, vùng lãnh thổ: CƯ RƠ GƯ XTAN
- **TT-79-2024-BCA::p59::t1::36.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 36.; Tên nước, vùng lãnh thổ: CA TA; Ký hiệu: 176 - 180.  
  - Nguồn: trang 59; ô nguồn: Ký hiệu: 176 - 180; STT: 36.; Tên nước, vùng lãnh thổ: CA TA
- **TT-79-2024-BCA::p59::t1::37.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 37.; Tên nước, vùng lãnh thổ: CÁP VE; Ký hiệu: 181 - 185.  
  - Nguồn: trang 59; ô nguồn: Ký hiệu: 181 - 185; STT: 37.; Tên nước, vùng lãnh thổ: CÁP VE
- **TT-79-2024-BCA::p59::t1::38.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 38.; Tên nước, vùng lãnh thổ: CỐT XTA RI CA; Ký hiệu: 186 - 190.  
  - Nguồn: trang 59; ô nguồn: Ký hiệu: 186 - 190; STT: 38.; Tên nước, vùng lãnh thổ: CỐT XTA RI CA
- **TT-79-2024-BCA::p59::t1::39.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 39.; Tên nước, vùng lãnh thổ: ĐỨC; Ký hiệu: 191 - 195.  
  - Nguồn: trang 59; ô nguồn: Ký hiệu: 191 - 195; STT: 39.; Tên nước, vùng lãnh thổ: ĐỨC
- **TT-79-2024-BCA::p59::t1::40.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 40.; Tên nước, vùng lãnh thổ: DĂM BI A; Ký hiệu: 196 - 200.  
  - Nguồn: trang 59; ô nguồn: Ký hiệu: 196 - 200; STT: 40.; Tên nước, vùng lãnh thổ: DĂM BI A
- **TT-79-2024-BCA::p59::t1::41.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 41.; Tên nước, vùng lãnh thổ: DIM BA BU Ê; Ký hiệu: 201 - 205.  
  - Nguồn: trang 59; ô nguồn: Ký hiệu: 201 - 205; STT: 41.; Tên nước, vùng lãnh thổ: DIM BA BU Ê
- **TT-79-2024-BCA::p59::t1::42.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 42.; Tên nước, vùng lãnh thổ: ĐAN MẠCH; Ký hiệu: 206 - 210.  
  - Nguồn: trang 59; ô nguồn: Ký hiệu: 206 - 210; STT: 42.; Tên nước, vùng lãnh thổ: ĐAN MẠCH
- **TT-79-2024-BCA::p59::t1::43.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 43.; Tên nước, vùng lãnh thổ: Ê CU A ĐO; Ký hiệu: 211 - 215.  
  - Nguồn: trang 59; ô nguồn: Ký hiệu: 211 - 215; STT: 43.; Tên nước, vùng lãnh thổ: Ê CU A ĐO
- **TT-79-2024-BCA::p59::t1::44.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 44.; Tên nước, vùng lãnh thổ: Ê RI TƠ RÊ; Ký hiệu: 216 - 220.  
  - Nguồn: trang 59; ô nguồn: Ký hiệu: 216 - 220; STT: 44.; Tên nước, vùng lãnh thổ: Ê RI TƠ RÊ
- **TT-79-2024-BCA::p59::t1::45.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 45.; Tên nước, vùng lãnh thổ: ÊTI Ô PIA; Ký hiệu: 221 - 225.  
  - Nguồn: trang 59; ô nguồn: Ký hiệu: 221 - 225; STT: 45.; Tên nước, vùng lãnh thổ: ÊTI Ô PIA
- **TT-79-2024-BCA::p59::t1::46.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 46.; Tên nước, vùng lãnh thổ: EX TÔ NIA; Ký hiệu: 226 - 230.  
  - Nguồn: trang 59; ô nguồn: Ký hiệu: 226 - 230; STT: 46.; Tên nước, vùng lãnh thổ: EX TÔ NIA
- **TT-79-2024-BCA::p59::t1::47.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 47.; Tên nước, vùng lãnh thổ: GUYANA; Ký hiệu: 231 - 235.  
  - Nguồn: trang 59; ô nguồn: Ký hiệu: 231 - 235; STT: 47.; Tên nước, vùng lãnh thổ: GUYANA
- **TT-79-2024-BCA::p59::t1::48.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 48.; Tên nước, vùng lãnh thổ: GA BÔNG; Ký hiệu: 236 - 240.  
  - Nguồn: trang 59; ô nguồn: Ký hiệu: 236 - 240; STT: 48.; Tên nước, vùng lãnh thổ: GA BÔNG
- **TT-79-2024-BCA::p59::t1::49.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 49.; Tên nước, vùng lãnh thổ: GĂM BI A; Ký hiệu: 241 - 245.  
  - Nguồn: trang 59; ô nguồn: Ký hiệu: 241 - 245; STT: 49.; Tên nước, vùng lãnh thổ: GĂM BI A
- **TT-79-2024-BCA::p59::t1::50.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 50.; Tên nước, vùng lãnh thổ: GI BU TI; Ký hiệu: 246 - 250.  
  - Nguồn: trang 59; ô nguồn: Ký hiệu: 246 - 250; STT: 50.; Tên nước, vùng lãnh thổ: GI BU TI
- **TT-79-2024-BCA::p59::t1::51.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 51.; Tên nước, vùng lãnh thổ: GRU DI A; Ký hiệu: 251 - 255.  
  - Nguồn: trang 59; ô nguồn: Ký hiệu: 251 - 255; STT: 51.; Tên nước, vùng lãnh thổ: GRU DI A
- **TT-79-2024-BCA::p59::t1::52.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 52.; Tên nước, vùng lãnh thổ: GIOÓC ĐA NI; Ký hiệu: 256 - 260.  
  - Nguồn: trang 59; ô nguồn: Ký hiệu: 256 - 260; STT: 52.; Tên nước, vùng lãnh thổ: GIOÓC ĐA NI
- **TT-79-2024-BCA::p59::t1::53.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 53.; Tên nước, vùng lãnh thổ: GHI NÊ; Ký hiệu: 261 - 265.  
  - Nguồn: trang 59; ô nguồn: Ký hiệu: 261 - 265; STT: 53.; Tên nước, vùng lãnh thổ: GHI NÊ
- **TT-79-2024-BCA::p59::t1::54.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 54.; Tên nước, vùng lãnh thổ: GA NA; Ký hiệu: 266 - 270.  
  - Nguồn: trang 59; ô nguồn: Ký hiệu: 266 - 270; STT: 54.; Tên nước, vùng lãnh thổ: GA NA
- **TT-79-2024-BCA::p59::t1::55.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 55.; Tên nước, vùng lãnh thổ: GHI NÊ BÍT XAO; Ký hiệu: 271 - 275.  
  - Nguồn: trang 59; ô nguồn: Ký hiệu: 271 - 275; STT: 55.; Tên nước, vùng lãnh thổ: GHI NÊ BÍT XAO
- **TT-79-2024-BCA::p59::t1::56.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 56.; Tên nước, vùng lãnh thổ: GRÊ NA ĐA; Ký hiệu: 276 - 280.  
  - Nguồn: trang 59; ô nguồn: Ký hiệu: 276 - 280; STT: 56.; Tên nước, vùng lãnh thổ: GRÊ NA ĐA
- **TT-79-2024-BCA::p59::t1::57.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 57.; Tên nước, vùng lãnh thổ: GHI NÊ XÍCH ĐẠO; Ký hiệu: 281 - 285.  
  - Nguồn: trang 59; ô nguồn: Ký hiệu: 281 - 285; STT: 57.; Tên nước, vùng lãnh thổ: GHI NÊ XÍCH ĐẠO
- **TT-79-2024-BCA::p59::t1::58.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 58.; Tên nước, vùng lãnh thổ: GOA TÊ MA LA; Ký hiệu: 286 - 290.  
  - Nguồn: trang 59; ô nguồn: Ký hiệu: 286 - 290; STT: 58.; Tên nước, vùng lãnh thổ: GOA TÊ MA LA
- **TT-79-2024-BCA::p59::t1::59.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 59.; Tên nước, vùng lãnh thổ: HUNG GA RI; Ký hiệu: 291 - 295.  
  - Nguồn: trang 59; ô nguồn: Ký hiệu: 291 - 295; STT: 59.; Tên nước, vùng lãnh thổ: HUNG GA RI
- **TT-79-2024-BCA::p59::t1::60.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 60.; Tên nước, vùng lãnh thổ: HOA KỲ; Ký hiệu: 296 - 300; 771 -775.  
  - Nguồn: trang 59; ô nguồn: Ký hiệu: 296 - 300; 771 -775; STT: 60.; Tên nước, vùng lãnh thổ: HOA KỲ
- **TT-79-2024-BCA::p59::t1::61.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 61.; Tên nước, vùng lãnh thổ: HÀ LAN; Ký hiệu: 301 - 305.  
  - Nguồn: trang 59; ô nguồn: Ký hiệu: 301 - 305; STT: 61.; Tên nước, vùng lãnh thổ: HÀ LAN
- **TT-79-2024-BCA::p59::t1::62.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 62.; Tên nước, vùng lãnh thổ: HY LẠP; Ký hiệu: 306 - 310.  
  - Nguồn: trang 59; ô nguồn: Ký hiệu: 306 - 310; STT: 62.; Tên nước, vùng lãnh thổ: HY LẠP
- **TT-79-2024-BCA::p59::t1::63.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 63.; Tên nước, vùng lãnh thổ: HA MAI CA; Ký hiệu: 311 - 315.  
  - Nguồn: trang 59; ô nguồn: Ký hiệu: 311 - 315; STT: 63.; Tên nước, vùng lãnh thổ: HA MAI CA

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 55. TT-79-2024-BCA::p60::t1

- Văn bản: `TT-79-2024-BCA`; PDF trang: `60`; loại: `code_directory`; trạng thái: `verified_manual_source`.
- Source hash: `sha256:cbb4f2d9629354d25d212f446c45be70aa8db72e3d85dc1fadb4aa06c1f7fb31`.

### Bảng chuẩn hóa đối chiếu PDF

| STT | Tên quốc gia | Ký hiệu |
| --- | --- | --- |
| 64. | IN ĐÔ NÊ XIA | 316 - 320 |
| 65. | IRAN | 321 - 325 |
| 66. | IRẮC | 326 - 330 |
| 67. | I TA LI A | 331 - 335 |
| 68. | IXRAEN | 336 - 340 |
| 69. | KA DẮC TAN | 341 - 345 |
| 70. | LÀO | 346 - 350 |
| 71. | LI BĂNG | 351 - 355 |
| 72. | LI BI | 356 - 360 |
| 73. | LUC XĂM BUA | 361 - 365 |
| 74. | LÍT VA | 366 - 370 |
| 75. | LÁT VIA | 371 - 375 |
| 76. | MY AN MA | 376 - 380 |
| 77. | MÔNG CỔ | 381 - 385 |
| 78. | MÔ DĂM BÍCH | 386 - 390 |
| 79. | MA ĐA GAT XCA | 391 - 395 |
| 80. | MÔN ĐÔ VA | 396 - 400 |
| 81. | MAN ĐI VƠ | 401 - 405 |
| 82. | MÊ HI CÔ | 406 - 410 |
| 83. | MALI | 411 - 415 |
| 84. | MA LAY XIA | 416 - 420 |
| 85. | MAROC | 421 - 425 |
| 86. | MÔ RI TA NI | 426 - 430 |
| 87. | MAN TA | 431 - 435 |
| 88. | MAC XAN | 436 - 440 |
| 89. | NGA | 441 - 445 |
| 90. | NHẬT BẢN | 446 - 450; 776 - 780 |
| 91. | NI CA RA GOA | 451 - 455 |
| 92. | NIU DI LÂN | 456 - 460 |
| 93. | NIGIÊ | 461 - 465 |
| 94. | NI GIÊ RI A | 466 - 470 |
| 95. | NA MI BI A | 471 - 475 |
| 96. | NÊPAN | 476 - 480 |
| 97. | NAM PHI | 481 -485 |

### Facts / schema dùng cho embedding

- **TT-79-2024-BCA::p60::t1::64.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 64.; Tên quốc gia: IN ĐÔ NÊ XIA; Ký hiệu: 316 - 320.  
  - Nguồn: trang 60; ô nguồn: Ký hiệu: 316 - 320; STT: 64.; Tên quốc gia: IN ĐÔ NÊ XIA
- **TT-79-2024-BCA::p60::t1::65.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 65.; Tên quốc gia: IRAN; Ký hiệu: 321 - 325.  
  - Nguồn: trang 60; ô nguồn: Ký hiệu: 321 - 325; STT: 65.; Tên quốc gia: IRAN
- **TT-79-2024-BCA::p60::t1::66.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 66.; Tên quốc gia: IRẮC; Ký hiệu: 326 - 330.  
  - Nguồn: trang 60; ô nguồn: Ký hiệu: 326 - 330; STT: 66.; Tên quốc gia: IRẮC
- **TT-79-2024-BCA::p60::t1::67.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 67.; Tên quốc gia: I TA LI A; Ký hiệu: 331 - 335.  
  - Nguồn: trang 60; ô nguồn: Ký hiệu: 331 - 335; STT: 67.; Tên quốc gia: I TA LI A
- **TT-79-2024-BCA::p60::t1::68.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 68.; Tên quốc gia: IXRAEN; Ký hiệu: 336 - 340.  
  - Nguồn: trang 60; ô nguồn: Ký hiệu: 336 - 340; STT: 68.; Tên quốc gia: IXRAEN
- **TT-79-2024-BCA::p60::t1::69.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 69.; Tên quốc gia: KA DẮC TAN; Ký hiệu: 341 - 345.  
  - Nguồn: trang 60; ô nguồn: Ký hiệu: 341 - 345; STT: 69.; Tên quốc gia: KA DẮC TAN
- **TT-79-2024-BCA::p60::t1::70.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 70.; Tên quốc gia: LÀO; Ký hiệu: 346 - 350.  
  - Nguồn: trang 60; ô nguồn: Ký hiệu: 346 - 350; STT: 70.; Tên quốc gia: LÀO
- **TT-79-2024-BCA::p60::t1::71.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 71.; Tên quốc gia: LI BĂNG; Ký hiệu: 351 - 355.  
  - Nguồn: trang 60; ô nguồn: Ký hiệu: 351 - 355; STT: 71.; Tên quốc gia: LI BĂNG
- **TT-79-2024-BCA::p60::t1::72.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 72.; Tên quốc gia: LI BI; Ký hiệu: 356 - 360.  
  - Nguồn: trang 60; ô nguồn: Ký hiệu: 356 - 360; STT: 72.; Tên quốc gia: LI BI
- **TT-79-2024-BCA::p60::t1::73.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 73.; Tên quốc gia: LUC XĂM BUA; Ký hiệu: 361 - 365.  
  - Nguồn: trang 60; ô nguồn: Ký hiệu: 361 - 365; STT: 73.; Tên quốc gia: LUC XĂM BUA
- **TT-79-2024-BCA::p60::t1::74.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 74.; Tên quốc gia: LÍT VA; Ký hiệu: 366 - 370.  
  - Nguồn: trang 60; ô nguồn: Ký hiệu: 366 - 370; STT: 74.; Tên quốc gia: LÍT VA
- **TT-79-2024-BCA::p60::t1::75.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 75.; Tên quốc gia: LÁT VIA; Ký hiệu: 371 - 375.  
  - Nguồn: trang 60; ô nguồn: Ký hiệu: 371 - 375; STT: 75.; Tên quốc gia: LÁT VIA
- **TT-79-2024-BCA::p60::t1::76.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 76.; Tên quốc gia: MY AN MA; Ký hiệu: 376 - 380.  
  - Nguồn: trang 60; ô nguồn: Ký hiệu: 376 - 380; STT: 76.; Tên quốc gia: MY AN MA
- **TT-79-2024-BCA::p60::t1::77.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 77.; Tên quốc gia: MÔNG CỔ; Ký hiệu: 381 - 385.  
  - Nguồn: trang 60; ô nguồn: Ký hiệu: 381 - 385; STT: 77.; Tên quốc gia: MÔNG CỔ
- **TT-79-2024-BCA::p60::t1::78.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 78.; Tên quốc gia: MÔ DĂM BÍCH; Ký hiệu: 386 - 390.  
  - Nguồn: trang 60; ô nguồn: Ký hiệu: 386 - 390; STT: 78.; Tên quốc gia: MÔ DĂM BÍCH
- **TT-79-2024-BCA::p60::t1::79.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 79.; Tên quốc gia: MA ĐA GAT XCA; Ký hiệu: 391 - 395.  
  - Nguồn: trang 60; ô nguồn: Ký hiệu: 391 - 395; STT: 79.; Tên quốc gia: MA ĐA GAT XCA
- **TT-79-2024-BCA::p60::t1::80.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 80.; Tên quốc gia: MÔN ĐÔ VA; Ký hiệu: 396 - 400.  
  - Nguồn: trang 60; ô nguồn: Ký hiệu: 396 - 400; STT: 80.; Tên quốc gia: MÔN ĐÔ VA
- **TT-79-2024-BCA::p60::t1::81.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 81.; Tên quốc gia: MAN ĐI VƠ; Ký hiệu: 401 - 405.  
  - Nguồn: trang 60; ô nguồn: Ký hiệu: 401 - 405; STT: 81.; Tên quốc gia: MAN ĐI VƠ
- **TT-79-2024-BCA::p60::t1::82.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 82.; Tên quốc gia: MÊ HI CÔ; Ký hiệu: 406 - 410.  
  - Nguồn: trang 60; ô nguồn: Ký hiệu: 406 - 410; STT: 82.; Tên quốc gia: MÊ HI CÔ
- **TT-79-2024-BCA::p60::t1::83.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 83.; Tên quốc gia: MALI; Ký hiệu: 411 - 415.  
  - Nguồn: trang 60; ô nguồn: Ký hiệu: 411 - 415; STT: 83.; Tên quốc gia: MALI
- **TT-79-2024-BCA::p60::t1::84.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 84.; Tên quốc gia: MA LAY XIA; Ký hiệu: 416 - 420.  
  - Nguồn: trang 60; ô nguồn: Ký hiệu: 416 - 420; STT: 84.; Tên quốc gia: MA LAY XIA
- **TT-79-2024-BCA::p60::t1::85.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 85.; Tên quốc gia: MAROC; Ký hiệu: 421 - 425.  
  - Nguồn: trang 60; ô nguồn: Ký hiệu: 421 - 425; STT: 85.; Tên quốc gia: MAROC
- **TT-79-2024-BCA::p60::t1::86.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 86.; Tên quốc gia: MÔ RI TA NI; Ký hiệu: 426 - 430.  
  - Nguồn: trang 60; ô nguồn: Ký hiệu: 426 - 430; STT: 86.; Tên quốc gia: MÔ RI TA NI
- **TT-79-2024-BCA::p60::t1::87.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 87.; Tên quốc gia: MAN TA; Ký hiệu: 431 - 435.  
  - Nguồn: trang 60; ô nguồn: Ký hiệu: 431 - 435; STT: 87.; Tên quốc gia: MAN TA
- **TT-79-2024-BCA::p60::t1::88.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 88.; Tên quốc gia: MAC XAN; Ký hiệu: 436 - 440.  
  - Nguồn: trang 60; ô nguồn: Ký hiệu: 436 - 440; STT: 88.; Tên quốc gia: MAC XAN
- **TT-79-2024-BCA::p60::t1::89.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 89.; Tên quốc gia: NGA; Ký hiệu: 441 - 445.  
  - Nguồn: trang 60; ô nguồn: Ký hiệu: 441 - 445; STT: 89.; Tên quốc gia: NGA
- **TT-79-2024-BCA::p60::t1::90.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 90.; Tên quốc gia: NHẬT BẢN; Ký hiệu: 446 - 450; 776 - 780.  
  - Nguồn: trang 60; ô nguồn: Ký hiệu: 446 - 450; 776 - 780; STT: 90.; Tên quốc gia: NHẬT BẢN
- **TT-79-2024-BCA::p60::t1::91.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 91.; Tên quốc gia: NI CA RA GOA; Ký hiệu: 451 - 455.  
  - Nguồn: trang 60; ô nguồn: Ký hiệu: 451 - 455; STT: 91.; Tên quốc gia: NI CA RA GOA
- **TT-79-2024-BCA::p60::t1::92.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 92.; Tên quốc gia: NIU DI LÂN; Ký hiệu: 456 - 460.  
  - Nguồn: trang 60; ô nguồn: Ký hiệu: 456 - 460; STT: 92.; Tên quốc gia: NIU DI LÂN
- **TT-79-2024-BCA::p60::t1::93.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 93.; Tên quốc gia: NIGIÊ; Ký hiệu: 461 - 465.  
  - Nguồn: trang 60; ô nguồn: Ký hiệu: 461 - 465; STT: 93.; Tên quốc gia: NIGIÊ
- **TT-79-2024-BCA::p60::t1::94.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 94.; Tên quốc gia: NI GIÊ RI A; Ký hiệu: 466 - 470.  
  - Nguồn: trang 60; ô nguồn: Ký hiệu: 466 - 470; STT: 94.; Tên quốc gia: NI GIÊ RI A
- **TT-79-2024-BCA::p60::t1::95.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 95.; Tên quốc gia: NA MI BI A; Ký hiệu: 471 - 475.  
  - Nguồn: trang 60; ô nguồn: Ký hiệu: 471 - 475; STT: 95.; Tên quốc gia: NA MI BI A
- **TT-79-2024-BCA::p60::t1::96.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 96.; Tên quốc gia: NÊPAN; Ký hiệu: 476 - 480.  
  - Nguồn: trang 60; ô nguồn: Ký hiệu: 476 - 480; STT: 96.; Tên quốc gia: NÊPAN
- **TT-79-2024-BCA::p60::t1::97.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 97.; Tên quốc gia: NAM PHI; Ký hiệu: 481 -485.  
  - Nguồn: trang 60; ô nguồn: Ký hiệu: 481 -485; STT: 97.; Tên quốc gia: NAM PHI

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 56. TT-79-2024-BCA::p61::t1

- Văn bản: `TT-79-2024-BCA`; PDF trang: `61`; loại: `code_directory`; trạng thái: `verified_manual_source`.
- Source hash: `sha256:1aca3c96e54565e6ffea77ef5a66c3d0920f4da5e4cbe3a97336e32ed797513d`.

### Bảng chuẩn hóa đối chiếu PDF

| STT | Tên quốc gia | Ký hiệu |
| --- | --- | --- |
| 98. | SERBIA | 486 - 490 |
| 99. | NA UY | 491 - 495 |
| 100. | Ô MAN | 496 - 500 |
| 101. | Ô XTƠ RÂY LIA | 501 - 505 |
| 102. | PHÁP | 506 - 510 |
| 103. | PHI GA | 511 - 515 |
| 104. | PA KI XTAN | 516 - 520 |
| 105. | PHẦN LAN | 521 - 525 |
| 106. | PHI LIP PIN | 526 - 530 |
| 107. | PA LE XTIN | 531 - 535 |
| 108. | PA NA MA | 536 - 540 |
| 109. | PA PUA NIU GHI NÊ | 541 - 545 |
| 110. | TỔ CHỨC QUỐC TẾ | 546 - 550 |
| 111. | RU AN ĐA | 551 - 555 |
| 112. | RU MA NI | 556- 560 |
| 113. | SÁT | 561 - 565 |
| 114. | SÉC | 566 - 570 |
| 115. | SÍP | 571 - 575 |
| 116. | TÂY BAN NHA | 576 - 580 |
| 117. | THỤY ĐIỂN | 581 - 585 |
| 118. | TAN DA NI A | 586 - 590 |
| 119. | TÔ GÔ | 591 - 595 |
| 120. | TÁT GI KI XTAN | 596 - 600 |
| 121. | TRUNG HOA | 601 - 605 |
| 122. | THÁI LAN | 606 - 610 |
| 123. | TUỐC MÊ NI XTAN | 611 - 615 |
| 124. | TUY NI DI | 616 - 620 |
| 125. | THỔ NHĨ KỲ | 621 - 625 |
| 126. | THỤY SỸ | 626 - 630 |
| 127. | TRIỀU TIÊN | 631 - 635 |
| 128. | HÀN QUỐC | 636 - 640 |
| 129. | TIỂU VƯƠNG QUỐC Ả RẬP | 641 - 645 |
| 130. | TÂY XA MOA | 646 - 650 |
| 131. | U CRAI NA | 651 - 655 |

### Facts / schema dùng cho embedding

- **TT-79-2024-BCA::p61::t1::98.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 98.; Tên quốc gia: SERBIA; Ký hiệu: 486 - 490.  
  - Nguồn: trang 61; ô nguồn: Ký hiệu: 486 - 490; STT: 98.; Tên quốc gia: SERBIA
- **TT-79-2024-BCA::p61::t1::99.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 99.; Tên quốc gia: NA UY; Ký hiệu: 491 - 495.  
  - Nguồn: trang 61; ô nguồn: Ký hiệu: 491 - 495; STT: 99.; Tên quốc gia: NA UY
- **TT-79-2024-BCA::p61::t1::100.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 100.; Tên quốc gia: Ô MAN; Ký hiệu: 496 - 500.  
  - Nguồn: trang 61; ô nguồn: Ký hiệu: 496 - 500; STT: 100.; Tên quốc gia: Ô MAN
- **TT-79-2024-BCA::p61::t1::101.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 101.; Tên quốc gia: Ô XTƠ RÂY LIA; Ký hiệu: 501 - 505.  
  - Nguồn: trang 61; ô nguồn: Ký hiệu: 501 - 505; STT: 101.; Tên quốc gia: Ô XTƠ RÂY LIA
- **TT-79-2024-BCA::p61::t1::102.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 102.; Tên quốc gia: PHÁP; Ký hiệu: 506 - 510.  
  - Nguồn: trang 61; ô nguồn: Ký hiệu: 506 - 510; STT: 102.; Tên quốc gia: PHÁP
- **TT-79-2024-BCA::p61::t1::103.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 103.; Tên quốc gia: PHI GA; Ký hiệu: 511 - 515.  
  - Nguồn: trang 61; ô nguồn: Ký hiệu: 511 - 515; STT: 103.; Tên quốc gia: PHI GA
- **TT-79-2024-BCA::p61::t1::104.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 104.; Tên quốc gia: PA KI XTAN; Ký hiệu: 516 - 520.  
  - Nguồn: trang 61; ô nguồn: Ký hiệu: 516 - 520; STT: 104.; Tên quốc gia: PA KI XTAN
- **TT-79-2024-BCA::p61::t1::105.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 105.; Tên quốc gia: PHẦN LAN; Ký hiệu: 521 - 525.  
  - Nguồn: trang 61; ô nguồn: Ký hiệu: 521 - 525; STT: 105.; Tên quốc gia: PHẦN LAN
- **TT-79-2024-BCA::p61::t1::106.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 106.; Tên quốc gia: PHI LIP PIN; Ký hiệu: 526 - 530.  
  - Nguồn: trang 61; ô nguồn: Ký hiệu: 526 - 530; STT: 106.; Tên quốc gia: PHI LIP PIN
- **TT-79-2024-BCA::p61::t1::107.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 107.; Tên quốc gia: PA LE XTIN; Ký hiệu: 531 - 535.  
  - Nguồn: trang 61; ô nguồn: Ký hiệu: 531 - 535; STT: 107.; Tên quốc gia: PA LE XTIN
- **TT-79-2024-BCA::p61::t1::108.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 108.; Tên quốc gia: PA NA MA; Ký hiệu: 536 - 540.  
  - Nguồn: trang 61; ô nguồn: Ký hiệu: 536 - 540; STT: 108.; Tên quốc gia: PA NA MA
- **TT-79-2024-BCA::p61::t1::109.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 109.; Tên quốc gia: PA PUA NIU GHI NÊ; Ký hiệu: 541 - 545.  
  - Nguồn: trang 61; ô nguồn: Ký hiệu: 541 - 545; STT: 109.; Tên quốc gia: PA PUA NIU GHI NÊ
- **TT-79-2024-BCA::p61::t1::110.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 110.; Tên quốc gia: TỔ CHỨC QUỐC TẾ; Ký hiệu: 546 - 550.  
  - Nguồn: trang 61; ô nguồn: Ký hiệu: 546 - 550; STT: 110.; Tên quốc gia: TỔ CHỨC QUỐC TẾ
- **TT-79-2024-BCA::p61::t1::111.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 111.; Tên quốc gia: RU AN ĐA; Ký hiệu: 551 - 555.  
  - Nguồn: trang 61; ô nguồn: Ký hiệu: 551 - 555; STT: 111.; Tên quốc gia: RU AN ĐA
- **TT-79-2024-BCA::p61::t1::112.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 112.; Tên quốc gia: RU MA NI; Ký hiệu: 556- 560.  
  - Nguồn: trang 61; ô nguồn: Ký hiệu: 556- 560; STT: 112.; Tên quốc gia: RU MA NI
- **TT-79-2024-BCA::p61::t1::113.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 113.; Tên quốc gia: SÁT; Ký hiệu: 561 - 565.  
  - Nguồn: trang 61; ô nguồn: Ký hiệu: 561 - 565; STT: 113.; Tên quốc gia: SÁT
- **TT-79-2024-BCA::p61::t1::114.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 114.; Tên quốc gia: SÉC; Ký hiệu: 566 - 570.  
  - Nguồn: trang 61; ô nguồn: Ký hiệu: 566 - 570; STT: 114.; Tên quốc gia: SÉC
- **TT-79-2024-BCA::p61::t1::115.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 115.; Tên quốc gia: SÍP; Ký hiệu: 571 - 575.  
  - Nguồn: trang 61; ô nguồn: Ký hiệu: 571 - 575; STT: 115.; Tên quốc gia: SÍP
- **TT-79-2024-BCA::p61::t1::116.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 116.; Tên quốc gia: TÂY BAN NHA; Ký hiệu: 576 - 580.  
  - Nguồn: trang 61; ô nguồn: Ký hiệu: 576 - 580; STT: 116.; Tên quốc gia: TÂY BAN NHA
- **TT-79-2024-BCA::p61::t1::117.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 117.; Tên quốc gia: THỤY ĐIỂN; Ký hiệu: 581 - 585.  
  - Nguồn: trang 61; ô nguồn: Ký hiệu: 581 - 585; STT: 117.; Tên quốc gia: THỤY ĐIỂN
- **TT-79-2024-BCA::p61::t1::118.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 118.; Tên quốc gia: TAN DA NI A; Ký hiệu: 586 - 590.  
  - Nguồn: trang 61; ô nguồn: Ký hiệu: 586 - 590; STT: 118.; Tên quốc gia: TAN DA NI A
- **TT-79-2024-BCA::p61::t1::119.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 119.; Tên quốc gia: TÔ GÔ; Ký hiệu: 591 - 595.  
  - Nguồn: trang 61; ô nguồn: Ký hiệu: 591 - 595; STT: 119.; Tên quốc gia: TÔ GÔ
- **TT-79-2024-BCA::p61::t1::120.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 120.; Tên quốc gia: TÁT GI KI XTAN; Ký hiệu: 596 - 600.  
  - Nguồn: trang 61; ô nguồn: Ký hiệu: 596 - 600; STT: 120.; Tên quốc gia: TÁT GI KI XTAN
- **TT-79-2024-BCA::p61::t1::121.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 121.; Tên quốc gia: TRUNG HOA; Ký hiệu: 601 - 605.  
  - Nguồn: trang 61; ô nguồn: Ký hiệu: 601 - 605; STT: 121.; Tên quốc gia: TRUNG HOA
- **TT-79-2024-BCA::p61::t1::122.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 122.; Tên quốc gia: THÁI LAN; Ký hiệu: 606 - 610.  
  - Nguồn: trang 61; ô nguồn: Ký hiệu: 606 - 610; STT: 122.; Tên quốc gia: THÁI LAN
- **TT-79-2024-BCA::p61::t1::123.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 123.; Tên quốc gia: TUỐC MÊ NI XTAN; Ký hiệu: 611 - 615.  
  - Nguồn: trang 61; ô nguồn: Ký hiệu: 611 - 615; STT: 123.; Tên quốc gia: TUỐC MÊ NI XTAN
- **TT-79-2024-BCA::p61::t1::124.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 124.; Tên quốc gia: TUY NI DI; Ký hiệu: 616 - 620.  
  - Nguồn: trang 61; ô nguồn: Ký hiệu: 616 - 620; STT: 124.; Tên quốc gia: TUY NI DI
- **TT-79-2024-BCA::p61::t1::125.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 125.; Tên quốc gia: THỔ NHĨ KỲ; Ký hiệu: 621 - 625.  
  - Nguồn: trang 61; ô nguồn: Ký hiệu: 621 - 625; STT: 125.; Tên quốc gia: THỔ NHĨ KỲ
- **TT-79-2024-BCA::p61::t1::126.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 126.; Tên quốc gia: THỤY SỸ; Ký hiệu: 626 - 630.  
  - Nguồn: trang 61; ô nguồn: Ký hiệu: 626 - 630; STT: 126.; Tên quốc gia: THỤY SỸ
- **TT-79-2024-BCA::p61::t1::127.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 127.; Tên quốc gia: TRIỀU TIÊN; Ký hiệu: 631 - 635.  
  - Nguồn: trang 61; ô nguồn: Ký hiệu: 631 - 635; STT: 127.; Tên quốc gia: TRIỀU TIÊN
- **TT-79-2024-BCA::p61::t1::128.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 128.; Tên quốc gia: HÀN QUỐC; Ký hiệu: 636 - 640.  
  - Nguồn: trang 61; ô nguồn: Ký hiệu: 636 - 640; STT: 128.; Tên quốc gia: HÀN QUỐC
- **TT-79-2024-BCA::p61::t1::129.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 129.; Tên quốc gia: TIỂU VƯƠNG QUỐC Ả RẬP; Ký hiệu: 641 - 645.  
  - Nguồn: trang 61; ô nguồn: Ký hiệu: 641 - 645; STT: 129.; Tên quốc gia: TIỂU VƯƠNG QUỐC Ả RẬP
- **TT-79-2024-BCA::p61::t1::130.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 130.; Tên quốc gia: TÂY XA MOA; Ký hiệu: 646 - 650.  
  - Nguồn: trang 61; ô nguồn: Ký hiệu: 646 - 650; STT: 130.; Tên quốc gia: TÂY XA MOA
- **TT-79-2024-BCA::p61::t1::131.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 131.; Tên quốc gia: U CRAI NA; Ký hiệu: 651 - 655.  
  - Nguồn: trang 61; ô nguồn: Ký hiệu: 651 - 655; STT: 131.; Tên quốc gia: U CRAI NA

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 57. TT-79-2024-BCA::p62::t1

- Văn bản: `TT-79-2024-BCA`; PDF trang: `62`; loại: `code_directory`; trạng thái: `verified_manual_source`.
- Source hash: `sha256:8888ea86d7caea9df5f387d2da9bdf2a99fc19579f4a6b9531fb1cabbc0f220b`.

### Bảng chuẩn hóa đối chiếu PDF

| STT | Tên | Ký hiệu |
| --- | --- | --- |
| 132. | U DƠ BÊ KI XTAN | 656 - 660 |
| 133. | U GAN ĐA | 661 - 665 |
| 134. | U RU GOAY | 666 - 670 |
| 135. | VANUATU | 671 - 675 |
| 136. | VÊ NÊ ZU Ê LA | 676 - 680 |
| 137. | XU ĐĂNG | 681 - 685 |
| 138. | XIÊ RA LÊ ÔN | 686 - 690 |
| 139. | SINGAPOR | 691 -695 |
| 140. | XRI LAN CA | 696 - 700 |
| 141. | XÔ MA LI | 701 -705 |
| 142. | XÊ NÊ GAN | 706 - 710 |
| 143. | XY RI | 711 - 715 |
| 144. | XA RA UY | 716 - 720 |
| 145. | XÂY SEN | 721 - 725 |
| 146. | XAO TÔ MÊ VÀ PRIN XI PE | 726 - 730 |
| 147. | XLÔ VA KIA | 731 - 735 |
| 148. | Y Ê MEN | 736 - 740 |
| 149. | CÔNG QUỐC LIECHTENSTEIN | 741 - 745 |
| 150. | HỒNG KÔNG | 746 - 750 |
| 151. | ĐÀI BẮC - TRUNG HOA | 885 - 890 |
| 152. | ĐÔNG TI MO | 751 - 755 |
| 153. | PHÁI ĐOÀN ỦY BAN CHÂU ÂU (EU) | 756 - 760 |
| 154. | Ả RẬP XÊ ÚT | 761 -765 |
| 155. | LIBERIA | 766 - 770 |
| 156. | CỘNG HÒA HAI TI | 781 - 785 |
| 157. | PÊ RU | 786 - 790 |
| 158. | ANDORRA | 791 |
| 159. | ANGUILLA | 792 |
| 160. | ANTIGUA VÀ BARBUDA | 793 |
| 161. | BAHAMAS | 794 |
| 162. | BAHRAIN | 795 |
| 163. | BARBADOS | 796 |
| 164. | BELIZE | 797 |
| 165. | BERMUDE | 798 |

### Facts / schema dùng cho embedding

- **TT-79-2024-BCA::p62::t1::132.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 132.; Tên: U DƠ BÊ KI XTAN; Ký hiệu: 656 - 660.  
  - Nguồn: trang 62; ô nguồn: Ký hiệu: 656 - 660; STT: 132.; Tên: U DƠ BÊ KI XTAN
- **TT-79-2024-BCA::p62::t1::133.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 133.; Tên: U GAN ĐA; Ký hiệu: 661 - 665.  
  - Nguồn: trang 62; ô nguồn: Ký hiệu: 661 - 665; STT: 133.; Tên: U GAN ĐA
- **TT-79-2024-BCA::p62::t1::134.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 134.; Tên: U RU GOAY; Ký hiệu: 666 - 670.  
  - Nguồn: trang 62; ô nguồn: Ký hiệu: 666 - 670; STT: 134.; Tên: U RU GOAY
- **TT-79-2024-BCA::p62::t1::135.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 135.; Tên: VANUATU; Ký hiệu: 671 - 675.  
  - Nguồn: trang 62; ô nguồn: Ký hiệu: 671 - 675; STT: 135.; Tên: VANUATU
- **TT-79-2024-BCA::p62::t1::136.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 136.; Tên: VÊ NÊ ZU Ê LA; Ký hiệu: 676 - 680.  
  - Nguồn: trang 62; ô nguồn: Ký hiệu: 676 - 680; STT: 136.; Tên: VÊ NÊ ZU Ê LA
- **TT-79-2024-BCA::p62::t1::137.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 137.; Tên: XU ĐĂNG; Ký hiệu: 681 - 685.  
  - Nguồn: trang 62; ô nguồn: Ký hiệu: 681 - 685; STT: 137.; Tên: XU ĐĂNG
- **TT-79-2024-BCA::p62::t1::138.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 138.; Tên: XIÊ RA LÊ ÔN; Ký hiệu: 686 - 690.  
  - Nguồn: trang 62; ô nguồn: Ký hiệu: 686 - 690; STT: 138.; Tên: XIÊ RA LÊ ÔN
- **TT-79-2024-BCA::p62::t1::139.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 139.; Tên: SINGAPOR; Ký hiệu: 691 -695.  
  - Nguồn: trang 62; ô nguồn: Ký hiệu: 691 -695; STT: 139.; Tên: SINGAPOR
- **TT-79-2024-BCA::p62::t1::140.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 140.; Tên: XRI LAN CA; Ký hiệu: 696 - 700.  
  - Nguồn: trang 62; ô nguồn: Ký hiệu: 696 - 700; STT: 140.; Tên: XRI LAN CA
- **TT-79-2024-BCA::p62::t1::141.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 141.; Tên: XÔ MA LI; Ký hiệu: 701 -705.  
  - Nguồn: trang 62; ô nguồn: Ký hiệu: 701 -705; STT: 141.; Tên: XÔ MA LI
- **TT-79-2024-BCA::p62::t1::142.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 142.; Tên: XÊ NÊ GAN; Ký hiệu: 706 - 710.  
  - Nguồn: trang 62; ô nguồn: Ký hiệu: 706 - 710; STT: 142.; Tên: XÊ NÊ GAN
- **TT-79-2024-BCA::p62::t1::143.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 143.; Tên: XY RI; Ký hiệu: 711 - 715.  
  - Nguồn: trang 62; ô nguồn: Ký hiệu: 711 - 715; STT: 143.; Tên: XY RI
- **TT-79-2024-BCA::p62::t1::144.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 144.; Tên: XA RA UY; Ký hiệu: 716 - 720.  
  - Nguồn: trang 62; ô nguồn: Ký hiệu: 716 - 720; STT: 144.; Tên: XA RA UY
- **TT-79-2024-BCA::p62::t1::145.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 145.; Tên: XÂY SEN; Ký hiệu: 721 - 725.  
  - Nguồn: trang 62; ô nguồn: Ký hiệu: 721 - 725; STT: 145.; Tên: XÂY SEN
- **TT-79-2024-BCA::p62::t1::146.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 146.; Tên: XAO TÔ MÊ VÀ PRIN XI PE; Ký hiệu: 726 - 730.  
  - Nguồn: trang 62; ô nguồn: Ký hiệu: 726 - 730; STT: 146.; Tên: XAO TÔ MÊ VÀ PRIN XI PE
- **TT-79-2024-BCA::p62::t1::147.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 147.; Tên: XLÔ VA KIA; Ký hiệu: 731 - 735.  
  - Nguồn: trang 62; ô nguồn: Ký hiệu: 731 - 735; STT: 147.; Tên: XLÔ VA KIA
- **TT-79-2024-BCA::p62::t1::148.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 148.; Tên: Y Ê MEN; Ký hiệu: 736 - 740.  
  - Nguồn: trang 62; ô nguồn: Ký hiệu: 736 - 740; STT: 148.; Tên: Y Ê MEN
- **TT-79-2024-BCA::p62::t1::149.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 149.; Tên: CÔNG QUỐC LIECHTENSTEIN; Ký hiệu: 741 - 745.  
  - Nguồn: trang 62; ô nguồn: Ký hiệu: 741 - 745; STT: 149.; Tên: CÔNG QUỐC LIECHTENSTEIN
- **TT-79-2024-BCA::p62::t1::150.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 150.; Tên: HỒNG KÔNG; Ký hiệu: 746 - 750.  
  - Nguồn: trang 62; ô nguồn: Ký hiệu: 746 - 750; STT: 150.; Tên: HỒNG KÔNG
- **TT-79-2024-BCA::p62::t1::151.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 151.; Tên: ĐÀI BẮC - TRUNG HOA; Ký hiệu: 885 - 890.  
  - Nguồn: trang 62; ô nguồn: Ký hiệu: 885 - 890; STT: 151.; Tên: ĐÀI BẮC - TRUNG HOA
- **TT-79-2024-BCA::p62::t1::152.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 152.; Tên: ĐÔNG TI MO; Ký hiệu: 751 - 755.  
  - Nguồn: trang 62; ô nguồn: Ký hiệu: 751 - 755; STT: 152.; Tên: ĐÔNG TI MO
- **TT-79-2024-BCA::p62::t1::153.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 153.; Tên: PHÁI ĐOÀN ỦY BAN CHÂU ÂU (EU); Ký hiệu: 756 - 760.  
  - Nguồn: trang 62; ô nguồn: Ký hiệu: 756 - 760; STT: 153.; Tên: PHÁI ĐOÀN ỦY BAN CHÂU ÂU (EU)
- **TT-79-2024-BCA::p62::t1::154.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 154.; Tên: Ả RẬP XÊ ÚT; Ký hiệu: 761 -765.  
  - Nguồn: trang 62; ô nguồn: Ký hiệu: 761 -765; STT: 154.; Tên: Ả RẬP XÊ ÚT
- **TT-79-2024-BCA::p62::t1::155.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 155.; Tên: LIBERIA; Ký hiệu: 766 - 770.  
  - Nguồn: trang 62; ô nguồn: Ký hiệu: 766 - 770; STT: 155.; Tên: LIBERIA
- **TT-79-2024-BCA::p62::t1::156.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 156.; Tên: CỘNG HÒA HAI TI; Ký hiệu: 781 - 785.  
  - Nguồn: trang 62; ô nguồn: Ký hiệu: 781 - 785; STT: 156.; Tên: CỘNG HÒA HAI TI
- **TT-79-2024-BCA::p62::t1::157.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 157.; Tên: PÊ RU; Ký hiệu: 786 - 790.  
  - Nguồn: trang 62; ô nguồn: Ký hiệu: 786 - 790; STT: 157.; Tên: PÊ RU
- **TT-79-2024-BCA::p62::t1::158.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 158.; Tên: ANDORRA; Ký hiệu: 791.  
  - Nguồn: trang 62; ô nguồn: Ký hiệu: 791; STT: 158.; Tên: ANDORRA
- **TT-79-2024-BCA::p62::t1::159.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 159.; Tên: ANGUILLA; Ký hiệu: 792.  
  - Nguồn: trang 62; ô nguồn: Ký hiệu: 792; STT: 159.; Tên: ANGUILLA
- **TT-79-2024-BCA::p62::t1::160.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 160.; Tên: ANTIGUA VÀ BARBUDA; Ký hiệu: 793.  
  - Nguồn: trang 62; ô nguồn: Ký hiệu: 793; STT: 160.; Tên: ANTIGUA VÀ BARBUDA
- **TT-79-2024-BCA::p62::t1::161.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 161.; Tên: BAHAMAS; Ký hiệu: 794.  
  - Nguồn: trang 62; ô nguồn: Ký hiệu: 794; STT: 161.; Tên: BAHAMAS
- **TT-79-2024-BCA::p62::t1::162.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 162.; Tên: BAHRAIN; Ký hiệu: 795.  
  - Nguồn: trang 62; ô nguồn: Ký hiệu: 795; STT: 162.; Tên: BAHRAIN
- **TT-79-2024-BCA::p62::t1::163.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 163.; Tên: BARBADOS; Ký hiệu: 796.  
  - Nguồn: trang 62; ô nguồn: Ký hiệu: 796; STT: 163.; Tên: BARBADOS
- **TT-79-2024-BCA::p62::t1::164.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 164.; Tên: BELIZE; Ký hiệu: 797.  
  - Nguồn: trang 62; ô nguồn: Ký hiệu: 797; STT: 164.; Tên: BELIZE
- **TT-79-2024-BCA::p62::t1::165.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 165.; Tên: BERMUDE; Ký hiệu: 798.  
  - Nguồn: trang 62; ô nguồn: Ký hiệu: 798; STT: 165.; Tên: BERMUDE

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 58. TT-79-2024-BCA::p63::t1

- Văn bản: `TT-79-2024-BCA`; PDF trang: `63`; loại: `code_directory`; trạng thái: `verified_manual_source`.
- Source hash: `sha256:1c8290bdcdb6aeff727b64fa6cacbdaace054ed8274e0137b38809ff6caf23d4`.

### Bảng chuẩn hóa đối chiếu PDF

| STT | Tên quốc gia/vùng lãnh thổ | Ký hiệu |
| --- | --- | --- |
| 166. | BHUTAN | 799 |
| 167. | BOSNA VÀ HERCEGOVINA | 800 |
| 168. | AI LEN | 801 - 805 |
| 169. | KENYA | 806 |
| 170. | BOTSWANA | 807 |
| 171. | COMOROS | 808 |
| 172. | CỘNG HÒA DOMINICA | 809 |
| 173. | CỘNG HÒA MACEDONIA | 810 |
| 174. | CỘNG HÒA TRUNG PHI | 811 |
| 175. | CROATIA | 812 |
| 176. | CURACAO | 813 |
| 177. | DOMINICA | 814 |
| 178. | EL SALVADOR | 815 |
| 179. | HONDURAS | 816 |
| 180. | KIRIBATI | 817 |
| 181. | LESOTHO | 818 |
| 182. | LIÊN BANG MICRONESIA | 819 |
| 183. | MALAWI | 820 |
| 184. | MAURITIUS | 821 |
| 185. | MONACO | 822 |
| 186. | MONTENEGRO | 823 |
| 187. | NAM SUDAN | 824 |
| 188. | NAURU | 825 |
| 189. | NIUE | 826 |
| 190. | PALAU | 827 |
| 191. | PARAGUAY | 828 |
| 192. | QUẦN ĐẢO COOK | 829 |
| 193. | PUERTO RICO | 830 |
| 194. | QUẦN ĐẢO BẮC MARIANA | 831 |
| 195. | QUẦN ĐẢO SOLOMON | 832 |
| 196. | SAINT KITTS VÀ NEVIS | 833 |
| 197. | SAINT LUCIA | 834 |
| 198. | SAINT VINCENT VÀ GRENADINES | 835 |
| 199. | SAN MARINO | 836 |

### Facts / schema dùng cho embedding

- **TT-79-2024-BCA::p63::t1::166.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 166.; Tên quốc gia/vùng lãnh thổ: BHUTAN; Ký hiệu: 799.  
  - Nguồn: trang 63; ô nguồn: Ký hiệu: 799; STT: 166.; Tên quốc gia/vùng lãnh thổ: BHUTAN
- **TT-79-2024-BCA::p63::t1::167.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 167.; Tên quốc gia/vùng lãnh thổ: BOSNA VÀ HERCEGOVINA; Ký hiệu: 800.  
  - Nguồn: trang 63; ô nguồn: Ký hiệu: 800; STT: 167.; Tên quốc gia/vùng lãnh thổ: BOSNA VÀ HERCEGOVINA
- **TT-79-2024-BCA::p63::t1::168.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 168.; Tên quốc gia/vùng lãnh thổ: AI LEN; Ký hiệu: 801 - 805.  
  - Nguồn: trang 63; ô nguồn: Ký hiệu: 801 - 805; STT: 168.; Tên quốc gia/vùng lãnh thổ: AI LEN
- **TT-79-2024-BCA::p63::t1::169.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 169.; Tên quốc gia/vùng lãnh thổ: KENYA; Ký hiệu: 806.  
  - Nguồn: trang 63; ô nguồn: Ký hiệu: 806; STT: 169.; Tên quốc gia/vùng lãnh thổ: KENYA
- **TT-79-2024-BCA::p63::t1::170.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 170.; Tên quốc gia/vùng lãnh thổ: BOTSWANA; Ký hiệu: 807.  
  - Nguồn: trang 63; ô nguồn: Ký hiệu: 807; STT: 170.; Tên quốc gia/vùng lãnh thổ: BOTSWANA
- **TT-79-2024-BCA::p63::t1::171.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 171.; Tên quốc gia/vùng lãnh thổ: COMOROS; Ký hiệu: 808.  
  - Nguồn: trang 63; ô nguồn: Ký hiệu: 808; STT: 171.; Tên quốc gia/vùng lãnh thổ: COMOROS
- **TT-79-2024-BCA::p63::t1::172.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 172.; Tên quốc gia/vùng lãnh thổ: CỘNG HÒA DOMINICA; Ký hiệu: 809.  
  - Nguồn: trang 63; ô nguồn: Ký hiệu: 809; STT: 172.; Tên quốc gia/vùng lãnh thổ: CỘNG HÒA DOMINICA
- **TT-79-2024-BCA::p63::t1::173.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 173.; Tên quốc gia/vùng lãnh thổ: CỘNG HÒA MACEDONIA; Ký hiệu: 810.  
  - Nguồn: trang 63; ô nguồn: Ký hiệu: 810; STT: 173.; Tên quốc gia/vùng lãnh thổ: CỘNG HÒA MACEDONIA
- **TT-79-2024-BCA::p63::t1::174.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 174.; Tên quốc gia/vùng lãnh thổ: CỘNG HÒA TRUNG PHI; Ký hiệu: 811.  
  - Nguồn: trang 63; ô nguồn: Ký hiệu: 811; STT: 174.; Tên quốc gia/vùng lãnh thổ: CỘNG HÒA TRUNG PHI
- **TT-79-2024-BCA::p63::t1::175.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 175.; Tên quốc gia/vùng lãnh thổ: CROATIA; Ký hiệu: 812.  
  - Nguồn: trang 63; ô nguồn: Ký hiệu: 812; STT: 175.; Tên quốc gia/vùng lãnh thổ: CROATIA
- **TT-79-2024-BCA::p63::t1::176.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 176.; Tên quốc gia/vùng lãnh thổ: CURACAO; Ký hiệu: 813.  
  - Nguồn: trang 63; ô nguồn: Ký hiệu: 813; STT: 176.; Tên quốc gia/vùng lãnh thổ: CURACAO
- **TT-79-2024-BCA::p63::t1::177.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 177.; Tên quốc gia/vùng lãnh thổ: DOMINICA; Ký hiệu: 814.  
  - Nguồn: trang 63; ô nguồn: Ký hiệu: 814; STT: 177.; Tên quốc gia/vùng lãnh thổ: DOMINICA
- **TT-79-2024-BCA::p63::t1::178.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 178.; Tên quốc gia/vùng lãnh thổ: EL SALVADOR; Ký hiệu: 815.  
  - Nguồn: trang 63; ô nguồn: Ký hiệu: 815; STT: 178.; Tên quốc gia/vùng lãnh thổ: EL SALVADOR
- **TT-79-2024-BCA::p63::t1::179.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 179.; Tên quốc gia/vùng lãnh thổ: HONDURAS; Ký hiệu: 816.  
  - Nguồn: trang 63; ô nguồn: Ký hiệu: 816; STT: 179.; Tên quốc gia/vùng lãnh thổ: HONDURAS
- **TT-79-2024-BCA::p63::t1::180.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 180.; Tên quốc gia/vùng lãnh thổ: KIRIBATI; Ký hiệu: 817.  
  - Nguồn: trang 63; ô nguồn: Ký hiệu: 817; STT: 180.; Tên quốc gia/vùng lãnh thổ: KIRIBATI
- **TT-79-2024-BCA::p63::t1::181.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 181.; Tên quốc gia/vùng lãnh thổ: LESOTHO; Ký hiệu: 818.  
  - Nguồn: trang 63; ô nguồn: Ký hiệu: 818; STT: 181.; Tên quốc gia/vùng lãnh thổ: LESOTHO
- **TT-79-2024-BCA::p63::t1::182.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 182.; Tên quốc gia/vùng lãnh thổ: LIÊN BANG MICRONESIA; Ký hiệu: 819.  
  - Nguồn: trang 63; ô nguồn: Ký hiệu: 819; STT: 182.; Tên quốc gia/vùng lãnh thổ: LIÊN BANG MICRONESIA
- **TT-79-2024-BCA::p63::t1::183.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 183.; Tên quốc gia/vùng lãnh thổ: MALAWI; Ký hiệu: 820.  
  - Nguồn: trang 63; ô nguồn: Ký hiệu: 820; STT: 183.; Tên quốc gia/vùng lãnh thổ: MALAWI
- **TT-79-2024-BCA::p63::t1::184.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 184.; Tên quốc gia/vùng lãnh thổ: MAURITIUS; Ký hiệu: 821.  
  - Nguồn: trang 63; ô nguồn: Ký hiệu: 821; STT: 184.; Tên quốc gia/vùng lãnh thổ: MAURITIUS
- **TT-79-2024-BCA::p63::t1::185.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 185.; Tên quốc gia/vùng lãnh thổ: MONACO; Ký hiệu: 822.  
  - Nguồn: trang 63; ô nguồn: Ký hiệu: 822; STT: 185.; Tên quốc gia/vùng lãnh thổ: MONACO
- **TT-79-2024-BCA::p63::t1::186.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 186.; Tên quốc gia/vùng lãnh thổ: MONTENEGRO; Ký hiệu: 823.  
  - Nguồn: trang 63; ô nguồn: Ký hiệu: 823; STT: 186.; Tên quốc gia/vùng lãnh thổ: MONTENEGRO
- **TT-79-2024-BCA::p63::t1::187.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 187.; Tên quốc gia/vùng lãnh thổ: NAM SUDAN; Ký hiệu: 824.  
  - Nguồn: trang 63; ô nguồn: Ký hiệu: 824; STT: 187.; Tên quốc gia/vùng lãnh thổ: NAM SUDAN
- **TT-79-2024-BCA::p63::t1::188.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 188.; Tên quốc gia/vùng lãnh thổ: NAURU; Ký hiệu: 825.  
  - Nguồn: trang 63; ô nguồn: Ký hiệu: 825; STT: 188.; Tên quốc gia/vùng lãnh thổ: NAURU
- **TT-79-2024-BCA::p63::t1::189.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 189.; Tên quốc gia/vùng lãnh thổ: NIUE; Ký hiệu: 826.  
  - Nguồn: trang 63; ô nguồn: Ký hiệu: 826; STT: 189.; Tên quốc gia/vùng lãnh thổ: NIUE
- **TT-79-2024-BCA::p63::t1::190.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 190.; Tên quốc gia/vùng lãnh thổ: PALAU; Ký hiệu: 827.  
  - Nguồn: trang 63; ô nguồn: Ký hiệu: 827; STT: 190.; Tên quốc gia/vùng lãnh thổ: PALAU
- **TT-79-2024-BCA::p63::t1::191.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 191.; Tên quốc gia/vùng lãnh thổ: PARAGUAY; Ký hiệu: 828.  
  - Nguồn: trang 63; ô nguồn: Ký hiệu: 828; STT: 191.; Tên quốc gia/vùng lãnh thổ: PARAGUAY
- **TT-79-2024-BCA::p63::t1::192.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 192.; Tên quốc gia/vùng lãnh thổ: QUẦN ĐẢO COOK; Ký hiệu: 829.  
  - Nguồn: trang 63; ô nguồn: Ký hiệu: 829; STT: 192.; Tên quốc gia/vùng lãnh thổ: QUẦN ĐẢO COOK
- **TT-79-2024-BCA::p63::t1::193.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 193.; Tên quốc gia/vùng lãnh thổ: PUERTO RICO; Ký hiệu: 830.  
  - Nguồn: trang 63; ô nguồn: Ký hiệu: 830; STT: 193.; Tên quốc gia/vùng lãnh thổ: PUERTO RICO
- **TT-79-2024-BCA::p63::t1::194.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 194.; Tên quốc gia/vùng lãnh thổ: QUẦN ĐẢO BẮC MARIANA; Ký hiệu: 831.  
  - Nguồn: trang 63; ô nguồn: Ký hiệu: 831; STT: 194.; Tên quốc gia/vùng lãnh thổ: QUẦN ĐẢO BẮC MARIANA
- **TT-79-2024-BCA::p63::t1::195.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 195.; Tên quốc gia/vùng lãnh thổ: QUẦN ĐẢO SOLOMON; Ký hiệu: 832.  
  - Nguồn: trang 63; ô nguồn: Ký hiệu: 832; STT: 195.; Tên quốc gia/vùng lãnh thổ: QUẦN ĐẢO SOLOMON
- **TT-79-2024-BCA::p63::t1::196.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 196.; Tên quốc gia/vùng lãnh thổ: SAINT KITTS VÀ NEVIS; Ký hiệu: 833.  
  - Nguồn: trang 63; ô nguồn: Ký hiệu: 833; STT: 196.; Tên quốc gia/vùng lãnh thổ: SAINT KITTS VÀ NEVIS
- **TT-79-2024-BCA::p63::t1::197.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 197.; Tên quốc gia/vùng lãnh thổ: SAINT LUCIA; Ký hiệu: 834.  
  - Nguồn: trang 63; ô nguồn: Ký hiệu: 834; STT: 197.; Tên quốc gia/vùng lãnh thổ: SAINT LUCIA
- **TT-79-2024-BCA::p63::t1::198.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 198.; Tên quốc gia/vùng lãnh thổ: SAINT VINCENT VÀ GRENADINES; Ký hiệu: 835.  
  - Nguồn: trang 63; ô nguồn: Ký hiệu: 835; STT: 198.; Tên quốc gia/vùng lãnh thổ: SAINT VINCENT VÀ GRENADINES
- **TT-79-2024-BCA::p63::t1::199.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 199.; Tên quốc gia/vùng lãnh thổ: SAN MARINO; Ký hiệu: 836.  
  - Nguồn: trang 63; ô nguồn: Ký hiệu: 836; STT: 199.; Tên quốc gia/vùng lãnh thổ: SAN MARINO

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:


---

## 59. TT-79-2024-BCA::p64::t1

- Văn bản: `TT-79-2024-BCA`; PDF trang: `64`; loại: `code_directory`; trạng thái: `verified_manual_source`.
- Source hash: `sha256:1c5da9eb8cc77199941d3bc1a6574ff079fafd61cd51900d283b5669a55cd732`.

### Bảng chuẩn hóa đối chiếu PDF

| STT | Tên quốc gia | Ký hiệu |
| --- | --- | --- |
| 200. | SLOVENIA | 837 |
| 201. | SURINAME | 838 |
| 202. | SWAZILAND | 839 |
| 203. | TONGA | 840 |
| 204. | TRINIDAD VÀ TOBAGO | 841 |
| 205. | TUVALU | 842 |
| 206. | VATICAN | 843 |

### Facts / schema dùng cho embedding

- **TT-79-2024-BCA::p64::t1::200.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 200.; Tên quốc gia: SLOVENIA; Ký hiệu: 837.  
  - Nguồn: trang 64; ô nguồn: Ký hiệu: 837; STT: 200.; Tên quốc gia: SLOVENIA
- **TT-79-2024-BCA::p64::t1::201.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 201.; Tên quốc gia: SURINAME; Ký hiệu: 838.  
  - Nguồn: trang 64; ô nguồn: Ký hiệu: 838; STT: 201.; Tên quốc gia: SURINAME
- **TT-79-2024-BCA::p64::t1::202.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 202.; Tên quốc gia: SWAZILAND; Ký hiệu: 839.  
  - Nguồn: trang 64; ô nguồn: Ký hiệu: 839; STT: 202.; Tên quốc gia: SWAZILAND
- **TT-79-2024-BCA::p64::t1::203.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 203.; Tên quốc gia: TONGA; Ký hiệu: 840.  
  - Nguồn: trang 64; ô nguồn: Ký hiệu: 840; STT: 203.; Tên quốc gia: TONGA
- **TT-79-2024-BCA::p64::t1::204.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 204.; Tên quốc gia: TRINIDAD VÀ TOBAGO; Ký hiệu: 841.  
  - Nguồn: trang 64; ô nguồn: Ký hiệu: 841; STT: 204.; Tên quốc gia: TRINIDAD VÀ TOBAGO
- **TT-79-2024-BCA::p64::t1::205.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 205.; Tên quốc gia: TUVALU; Ký hiệu: 842.  
  - Nguồn: trang 64; ô nguồn: Ký hiệu: 842; STT: 205.; Tên quốc gia: TUVALU
- **TT-79-2024-BCA::p64::t1::206.** [verified_manual_source] — Ký hiệu biển số của tổ chức, cá nhân nước ngoài: STT: 206.; Tên quốc gia: VATICAN; Ký hiệu: 843.  
  - Nguồn: trang 64; ô nguồn: Ký hiệu: 843; STT: 206.; Tên quốc gia: VATICAN

### Checklist

- [ ] Header/cột đúng
- [ ] Hàng/thứ tự/giá trị khớp PDF
- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa
- [ ] Không có fact thừa/mất
- [ ] Truy ngược được về trang/ô nguồn
- Kết luận: `PASS` / `FIX`
- Ghi chú:
