# Gói review chuyển hóa bảng — 2026-09-09

> Mục đích: rà thủ công một chỗ trước khi đưa semantic facts vào pipeline embedding. Không cần mở từng file riêng.
> Cách dùng: đối chiếu **Bảng chuẩn hóa** với PDF theo trang/vùng; kiểm tra **Semantic facts**; cuối mỗi mục đánh dấu `PASS` hoặc `FIX`.

## Tổng quan

- Nguồn sidecar: `data/laws/curation/tables_v1/all_20260907`
- Vùng được chấp nhận: **38**
- Bảng logic sau khi ghép trang: **35**
- Đã pilot/đối chiếu hình ảnh: **1**
- Chờ review thủ công: **34**
- Bundle này chỉ phục vụ review; chưa tự động thay thế index BM25/dense production.

## Mục lục nhanh

| # | Table ID | Văn bản | Trang | Facts | Trạng thái | Rủi ro |
|---:|---|---|---:|---:|---|---|
| 1 | [LAW-DUONGBO-2024::p67::t1](#law-duongbo-2024-p67-t1) | LAW-DUONGBO-2024 | 67 | 2 | CHỜ REVIEW | cần rà semantic; suy luận header |
| 2 | [LAW-DUONGBO-2024::p67::t3](#law-duongbo-2024-p67-t3) | LAW-DUONGBO-2024 | 67 | 1 | CHỜ REVIEW | cần rà semantic |
| 3 | [TT-47-2024-BGTVT::p30::t1](#tt-47-2024-bgtvt-p30-t1) | TT-47-2024-BGTVT | 30 | 1 | CHỜ REVIEW | cần rà semantic |
| 4 | [TT-47-2024-BGTVT::p30::t2](#tt-47-2024-bgtvt-p30-t2) | TT-47-2024-BGTVT | 30 | 1 | CHỜ REVIEW | cần rà semantic |
| 5 | [TT-47-2024-BGTVT::p33::t1](#tt-47-2024-bgtvt-p33-t1) | TT-47-2024-BGTVT | 33 | 1 | CHỜ REVIEW | cần rà semantic |
| 6 | [TT-47-2024-BGTVT::p36::t1](#tt-47-2024-bgtvt-p36-t1) | TT-47-2024-BGTVT | 36 | 7 | CHỜ REVIEW | cần rà semantic; suy luận header; form/schema |
| 7 | [TT-47-2024-BGTVT::p36::t2](#tt-47-2024-bgtvt-p36-t2) | TT-47-2024-BGTVT | 36 | 11 | CHỜ REVIEW | cần rà semantic; suy luận header; form/schema |
| 8 | [TT-47-2024-BGTVT::p37::t1](#tt-47-2024-bgtvt-p37-t1) | TT-47-2024-BGTVT | 37 | 9 | CHỜ REVIEW | cần rà semantic; suy luận header; form/schema |
| 9 | [TT-47-2024-BGTVT::p38::t1](#tt-47-2024-bgtvt-p38-t1) | TT-47-2024-BGTVT | 38 | 6 | CHỜ REVIEW | cần rà semantic; suy luận header; form/schema |
| 10 | [TT-47-2024-BGTVT::p38::t2](#tt-47-2024-bgtvt-p38-t2) | TT-47-2024-BGTVT | 38 | 7 | CHỜ REVIEW | cần rà semantic; suy luận header; form/schema |
| 11 | [TT-47-2024-BGTVT::p38::t3](#tt-47-2024-bgtvt-p38-t3) | TT-47-2024-BGTVT | 38 | 1 | CHỜ REVIEW | cần rà semantic |
| 12 | [TT-47-2024-BGTVT::p39::t1](#tt-47-2024-bgtvt-p39-t1) | TT-47-2024-BGTVT | 39 | 11 | CHỜ REVIEW | cần rà semantic |
| 13 | [TT-47-2024-BGTVT::p43-44::t1](#tt-47-2024-bgtvt-p43-44-t1) | TT-47-2024-BGTVT | 43–44 | 24 | CHỜ REVIEW | cần rà semantic; ghép nhiều trang; nhiều vùng crop |
| 14 | [TT-47-2024-BGTVT::p49::t1](#tt-47-2024-bgtvt-p49-t1) | TT-47-2024-BGTVT | 49 | 9 | CHỜ REVIEW | cần rà semantic; suy luận header; form/schema |
| 15 | [TT-47-2024-BGTVT::p49::t2](#tt-47-2024-bgtvt-p49-t2) | TT-47-2024-BGTVT | 49 | 16 | CHỜ REVIEW | cần rà semantic; suy luận header; form/schema |
| 16 | [TT-47-2024-BGTVT::p50::t1](#tt-47-2024-bgtvt-p50-t1) | TT-47-2024-BGTVT | 50 | 5 | CHỜ REVIEW | cần rà semantic; suy luận header; form/schema |
| 17 | [TT-47-2024-BGTVT::p50::t3](#tt-47-2024-bgtvt-p50-t3) | TT-47-2024-BGTVT | 50 | 2 | CHỜ REVIEW | cần rà semantic; suy luận header; form/schema |
| 18 | [TT-47-2024-BGTVT::p52-53::t1](#tt-47-2024-bgtvt-p52-53-t1) | TT-47-2024-BGTVT | 52–53 | 18 | PASS pilot | đã pilot/đối chiếu; ghép nhiều trang |
| 19 | [TT-47-2024-BGTVT::p55::t1](#tt-47-2024-bgtvt-p55-t1) | TT-47-2024-BGTVT | 55 | 6 | CHỜ REVIEW | cần rà semantic |
| 20 | [TT-47-2024-BGTVT::p59::t1](#tt-47-2024-bgtvt-p59-t1) | TT-47-2024-BGTVT | 59 | 1 | CHỜ REVIEW | cần rà semantic |
| 21 | [TT-47-2024-BGTVT::p59::t2](#tt-47-2024-bgtvt-p59-t2) | TT-47-2024-BGTVT | 59 | 1 | CHỜ REVIEW | cần rà semantic |
| 22 | [TT-47-2024-BGTVT::p59::t3](#tt-47-2024-bgtvt-p59-t3) | TT-47-2024-BGTVT | 59 | 1 | CHỜ REVIEW | cần rà semantic |
| 23 | [TT-47-2024-BGTVT::p59::t4](#tt-47-2024-bgtvt-p59-t4) | TT-47-2024-BGTVT | 59 | 1 | CHỜ REVIEW | cần rà semantic |
| 24 | [TT-47-2024-BGTVT::p63-64::t1](#tt-47-2024-bgtvt-p63-64-t1) | TT-47-2024-BGTVT | 63–64 | 23 | CHỜ REVIEW | cần rà semantic; ghép nhiều trang; nhiều vùng crop |
| 25 | [TT-47-2024-BGTVT::p65::t1](#tt-47-2024-bgtvt-p65-t1) | TT-47-2024-BGTVT | 65 | 5 | CHỜ REVIEW | cần rà semantic |
| 26 | [TT-47-2024-BGTVT::p68::t1](#tt-47-2024-bgtvt-p68-t1) | TT-47-2024-BGTVT | 68 | 1 | CHỜ REVIEW | cần rà semantic |
| 27 | [TT-47-2024-BGTVT::p68::t2](#tt-47-2024-bgtvt-p68-t2) | TT-47-2024-BGTVT | 68 | 1 | CHỜ REVIEW | cần rà semantic |
| 28 | [TT-47-2024-BGTVT::p70::t1](#tt-47-2024-bgtvt-p70-t1) | TT-47-2024-BGTVT | 70 | 1 | CHỜ REVIEW | cần rà semantic |
| 29 | [TT-47-2024-BGTVT::p70::t2](#tt-47-2024-bgtvt-p70-t2) | TT-47-2024-BGTVT | 70 | 1 | CHỜ REVIEW | cần rà semantic |
| 30 | [TT-47-2024-BGTVT::p75-76::t1](#tt-47-2024-bgtvt-p75-76-t1) | TT-47-2024-BGTVT | 75–76 | 12 | CHỜ REVIEW | cần rà semantic; ghép nhiều trang; nhiều vùng crop |
| 31 | [TT-47-2024-BGTVT::p77::t1](#tt-47-2024-bgtvt-p77-t1) | TT-47-2024-BGTVT | 77 | 5 | CHỜ REVIEW | cần rà semantic |
| 32 | [TT-47-2024-BGTVT::p77::t2](#tt-47-2024-bgtvt-p77-t2) | TT-47-2024-BGTVT | 77 | 1 | CHỜ REVIEW | cần rà semantic |
| 33 | [TT-47-2024-BGTVT::p78::t1](#tt-47-2024-bgtvt-p78-t1) | TT-47-2024-BGTVT | 78 | 8 | CHỜ REVIEW | cần rà semantic |
| 34 | [TT-47-2024-BGTVT::p80::t1](#tt-47-2024-bgtvt-p80-t1) | TT-47-2024-BGTVT | 80 | 1 | CHỜ REVIEW | cần rà semantic |
| 35 | [TT-47-2024-BGTVT::p80::t2](#tt-47-2024-bgtvt-p80-t2) | TT-47-2024-BGTVT | 80 | 9 | CHỜ REVIEW | cần rà semantic |

---

## 1. LAW-DUONGBO-2024::p67::t1

- **Văn bản:** `LAW-DUONGBO-2024`
- **Trang PDF:** `67`
- **Loại/mode:** `generic_table` / `no_header`
- **Trạng thái:** `needs_semantic_review`
- **Source hash:** `sha256:7a7f9fcf83a01d59061c6f5de5b35e99fa0ff5a617d8e07d362927e2d31926a0`
- **Vùng nguồn:** p.67, candidate #1, bbox=[63.79, 463.08, 531.55, 614.16]

### A. Bảng chuẩn hóa để đối chiếu PDF

| Mã mục | Nội dung/quy định | Cơ quan/văn bản |
| --- | --- | --- |
| 1.1 | Phí sử dụng đường bộ thu qua đầu phương tiện đối với xe ô tô | Chính phủ |
| 1.1a | Phí sử dụng đường bộ cao tốc đối với phương tiện lưu thông trên đường bộ cao tốc thuộc sở hữu toàn dân do Nhà nước đại diện chủ sở hữu và trực tiếp quản lý, khai thác | Chính phủ đối với đường bộ cao tốc do Bộ Giao thông vận tải quản lý; Hội đồng nhân dân cấp tỉnh đối với đường bộ cao tốc do địa phương quản lý |

### A2. Dòng semantic (cột → giá trị)

> Mỗi hàng được viết lại theo dạng `tên cột=giá trị`; ô trống được giữ nguyên dưới dạng `(trống trong bản gốc)`. Dòng tiêu đề lặp bị bỏ qua, còn dòng nhóm/merged vẫn giữ để đối chiếu bố cục.

- Cột chuẩn: Mã mục; Nội dung/quy định; Cơ quan/văn bản
- Hàng 1.1: Mã mục=1.1; Nội dung/quy định=Phí sử dụng đường bộ thu qua đầu phương tiện đối với xe ô tô; Cơ quan/văn bản=Chính phủ
- Hàng 1: Mã mục=1.1a; Nội dung/quy định=Phí sử dụng đường bộ cao tốc đối với phương tiện lưu thông trên đường bộ cao tốc thuộc sở hữu toàn dân do Nhà nước đại diện chủ sở hữu và trực tiếp quản lý, khai thác; Cơ quan/văn bản=Chính phủ đối với đường bộ cao tốc do Bộ Giao thông vận tải quản lý; Hội đồng nhân dân cấp tỉnh đối với đường bộ cao tốc do địa phương quản lý

**Thao tác parser:** append_row=1

### B. Semantic facts dự kiến dùng cho embedding

- **LAW-DUONGBO-2024::p67::t1::1.1** — Trong LAW-DUONGBO-2024, bảng tại PDF trang 67–67: Hàng 1.1 xác định Phí sử dụng đường bộ thu qua đầu phương tiện đối với xe ô tô; Cơ quan/văn bản: Chính phủ.
  - Nguồn: trang 67; hàng 1.1; ô nguồn: Cơ quan/văn bản=Chính phủ; Mã mục=1.1; Nội dung/quy định=Phí sử dụng đường bộ thu qua đầu phương tiện đối với xe ô tô; confidence=0.85
- **LAW-DUONGBO-2024::p67::t1::1.1a** — Trong LAW-DUONGBO-2024, bảng tại PDF trang 67–67: Hàng 1.1a xác định 1.1a; Nội dung/quy định: Phí sử dụng đường bộ cao tốc đối với phương tiện lưu thông trên đường bộ cao tốc thuộc sở hữu toàn dân do Nhà nước đại diện chủ sở hữu và trực tiếp quản lý, khai thác; Cơ quan/văn bản: Chính phủ đối với đường bộ cao tốc do Bộ Giao thông vận tải quản lý; Hội đồng nhân dân cấp tỉnh đối với đường bộ cao tốc do địa phương quản lý.
  - Nguồn: trang 67; hàng 1.1a; ô nguồn: Cơ quan/văn bản=Chính phủ đối với đường bộ cao tốc do Bộ Giao thông vận tải quản lý; Hội đồng nhân dân cấp tỉnh đối với đường bộ cao tốc do địa phương quản lý; Mã mục=1.1a; Nội dung/quy định=Phí sử dụng đường bộ cao tốc đối với phương tiện lưu thông trên đường bộ cao tốc thuộc sở hữu toàn dân do Nhà nước đại diện chủ sở hữu và trực tiếp quản lý, khai thác; confidence=0.85

### C. Checklist review

- [ ] Header/cột được nhận diện đúng
- [ ] Từng hàng, thứ tự và nội dung khớp PDF
- [ ] Merged cell/hàng tiếp nối giữa các trang đúng
- [ ] Số, đơn vị, ký hiệu, `x`, `---`, ô trống đúng nghĩa
- [ ] Không có fact thừa hoặc mất fact
- [ ] Có thể truy ngược fact về đúng trang/hàng/ô nguồn
- **Kết luận:** `PASS` / `FIX`
- **Ghi chú:**


---

## 2. LAW-DUONGBO-2024::p67::t3

- **Văn bản:** `LAW-DUONGBO-2024`
- **Trang PDF:** `67`
- **Loại/mode:** `generic_table` / `header`
- **Trạng thái:** `needs_semantic_review`
- **Source hash:** `sha256:b24aa892b8ced71c49568295958c7a19ae2cef02b0ad7a901cfaf21623dd1da4`
- **Vùng nguồn:** p.67, candidate #3, bbox=[63.79, 709.8, 531.55, 758.88]

### A. Bảng chuẩn hóa để đối chiếu PDF

| STT | TÊN QUY HOẠCH | VĂN BẢN QUY ĐỊNH |
| --- | --- | --- |
| STT | TÊN QUY HOẠCH | VĂN BẢN QUY ĐỊNH |
| 23 | Quy hoạch kết cấu hạ tầng đường bộ | Luật Đường bộ số 35/2024/QH15 |

### A2. Dòng semantic (cột → giá trị)

> Mỗi hàng được viết lại theo dạng `tên cột=giá trị`; ô trống được giữ nguyên dưới dạng `(trống trong bản gốc)`. Dòng tiêu đề lặp bị bỏ qua, còn dòng nhóm/merged vẫn giữ để đối chiếu bố cục.

- Cột chuẩn: STT; TÊN QUY HOẠCH; VĂN BẢN QUY ĐỊNH
- Hàng 23: STT=23; TÊN QUY HOẠCH=Quy hoạch kết cấu hạ tầng đường bộ; VĂN BẢN QUY ĐỊNH=Luật Đường bộ số 35/2024/QH15

**Thao tác parser:** append_row=1

### B. Semantic facts dự kiến dùng cho embedding

- **LAW-DUONGBO-2024::p67::t3::23** — Trong LAW-DUONGBO-2024, bảng tại PDF trang 67–67: Hàng 23 xác định Quy hoạch kết cấu hạ tầng đường bộ; VĂN BẢN QUY ĐỊNH: Luật Đường bộ số 35/2024/QH15.
  - Nguồn: trang 67; hàng 23; ô nguồn: STT=23; TÊN QUY HOẠCH=Quy hoạch kết cấu hạ tầng đường bộ; VĂN BẢN QUY ĐỊNH=Luật Đường bộ số 35/2024/QH15; confidence=0.92

### C. Checklist review

- [ ] Header/cột được nhận diện đúng
- [ ] Từng hàng, thứ tự và nội dung khớp PDF
- [ ] Merged cell/hàng tiếp nối giữa các trang đúng
- [ ] Số, đơn vị, ký hiệu, `x`, `---`, ô trống đúng nghĩa
- [ ] Không có fact thừa hoặc mất fact
- [ ] Có thể truy ngược fact về đúng trang/hàng/ô nguồn
- **Kết luận:** `PASS` / `FIX`
- **Ghi chú:**


---

## 3. TT-47-2024-BGTVT::p30::t1

- **Văn bản:** `TT-47-2024-BGTVT`
- **Trang PDF:** `30`
- **Loại/mode:** `generic_table` / `header`
- **Trạng thái:** `needs_semantic_review`
- **Source hash:** `sha256:5066f95d7f6e05dfe4b2212fc07c00e23b8ea75a9b87f88ccf0324a2290c12bb`
- **Vùng nguồn:** p.30, candidate #1, bbox=[77.78, 94.08, 545.65, 189.6]

### A. Bảng chuẩn hóa để đối chiếu PDF

| TT | Ký hiệu ĐC | Loại ĐC | Công suất lớn nhất |
| --- | --- | --- | --- |
| Loại ắc quy/điện áp-dung lượng (V-kWh): |  |  |  |
| TT | Ký hiệu ĐC | Loại ĐC | Công suất lớn nhất |
| 1 |  |  |  |
| 2 |  |  |  |
| 3 |  |  |  |

### A2. Dòng semantic (cột → giá trị)

> Mỗi hàng được viết lại theo dạng `tên cột=giá trị`; ô trống được giữ nguyên dưới dạng `(trống trong bản gốc)`. Dòng tiêu đề lặp bị bỏ qua, còn dòng nhóm/merged vẫn giữ để đối chiếu bố cục.

- Cột chuẩn: TT; Ký hiệu ĐC; Loại ĐC; Công suất lớn nhất
- Hàng không đánh số 1 (Loại ắc quy/điện áp-dung lượng (V-kWh):): TT=Loại ắc quy/điện áp-dung lượng (V-kWh):; Ký hiệu ĐC=(trống trong bản gốc); Loại ĐC=(trống trong bản gốc); Công suất lớn nhất=(trống trong bản gốc)
- Hàng 1: TT=1; Ký hiệu ĐC=(trống trong bản gốc); Loại ĐC=(trống trong bản gốc); Công suất lớn nhất=(trống trong bản gốc)
- Hàng 2: TT=2; Ký hiệu ĐC=(trống trong bản gốc); Loại ĐC=(trống trong bản gốc); Công suất lớn nhất=(trống trong bản gốc)
- Hàng 3: TT=3; Ký hiệu ĐC=(trống trong bản gốc); Loại ĐC=(trống trong bản gốc); Công suất lớn nhất=(trống trong bản gốc)

**Thao tác parser:** append_row=4

### B. Semantic facts dự kiến dùng cho embedding

- **TT-47-2024-BGTVT::p30::t1::r1** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 30–30: Biểu mẫu có các trường/cột: TT; Ký hiệu ĐC; Loại ĐC; Công suất lớn nhất; chưa có giá trị được điền.
  - Nguồn: trang 30; hàng (không đánh số); ô nguồn: (các ô trống/biểu mẫu); confidence=0.8

### C. Checklist review

- [ ] Header/cột được nhận diện đúng
- [ ] Từng hàng, thứ tự và nội dung khớp PDF
- [ ] Merged cell/hàng tiếp nối giữa các trang đúng
- [ ] Số, đơn vị, ký hiệu, `x`, `---`, ô trống đúng nghĩa
- [ ] Không có fact thừa hoặc mất fact
- [ ] Có thể truy ngược fact về đúng trang/hàng/ô nguồn
- **Kết luận:** `PASS` / `FIX`
- **Ghi chú:**


---

## 4. TT-47-2024-BGTVT::p30::t2

- **Văn bản:** `TT-47-2024-BGTVT`
- **Trang PDF:** `30`
- **Loại/mode:** `generic_table` / `header`
- **Trạng thái:** `needs_semantic_review`
- **Source hash:** `sha256:9cb7bd028de082f21a80dfd5baee48c6e1b9064711f721aa1c6fd43a7223ecb3`
- **Vùng nguồn:** p.30, candidate #2, bbox=[77.78, 357.48, 545.65, 433.92]

### A. Bảng chuẩn hóa để đối chiếu PDF

| Kiểu treo | Kiểu giảm chấn | Số lốp | Cỡ lốp |
| --- | --- | --- | --- |
| Thông tin các trục |  |  |  |
| Kiểu treo | Kiểu giảm chấn | Số lốp | Cỡ lốp |

### A2. Dòng semantic (cột → giá trị)

> Mỗi hàng được viết lại theo dạng `tên cột=giá trị`; ô trống được giữ nguyên dưới dạng `(trống trong bản gốc)`. Dòng tiêu đề lặp bị bỏ qua, còn dòng nhóm/merged vẫn giữ để đối chiếu bố cục.

- Cột chuẩn: Kiểu treo; Kiểu giảm chấn; Số lốp; Cỡ lốp
- Hàng không đánh số 1 (Thông tin các trục): Kiểu treo=Thông tin các trục; Kiểu giảm chấn=(trống trong bản gốc); Số lốp=(trống trong bản gốc); Cỡ lốp=(trống trong bản gốc)

**Thao tác parser:** append_row=1; drop_blank_layout_row=2

### B. Semantic facts dự kiến dùng cho embedding

- **TT-47-2024-BGTVT::p30::t2::r1** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 30–30: Biểu mẫu có các trường/cột: Kiểu treo; Kiểu giảm chấn; Số lốp; Cỡ lốp; chưa có giá trị được điền.
  - Nguồn: trang 30; hàng (không đánh số); ô nguồn: (các ô trống/biểu mẫu); confidence=0.8

### C. Checklist review

- [ ] Header/cột được nhận diện đúng
- [ ] Từng hàng, thứ tự và nội dung khớp PDF
- [ ] Merged cell/hàng tiếp nối giữa các trang đúng
- [ ] Số, đơn vị, ký hiệu, `x`, `---`, ô trống đúng nghĩa
- [ ] Không có fact thừa hoặc mất fact
- [ ] Có thể truy ngược fact về đúng trang/hàng/ô nguồn
- **Kết luận:** `PASS` / `FIX`
- **Ghi chú:**


---

## 5. TT-47-2024-BGTVT::p33::t1

- **Văn bản:** `TT-47-2024-BGTVT`
- **Trang PDF:** `33`
- **Loại/mode:** `generic_table` / `header`
- **Trạng thái:** `needs_semantic_review`
- **Source hash:** `sha256:003690c39cd4a165e5d27dbf706c06595fd748983c07f61f0cd324a77c46e574`
- **Vùng nguồn:** p.33, candidate #1, bbox=[85.2, 605.28, 538.68, 633.96]

### A. Bảng chuẩn hóa để đối chiếu PDF

| Thông số kỹ thuật(5) | Giá trị | Đơn vị |
| --- | --- | --- |
| Thông số kỹ thuật(5) | Giá trị | Đơn vị |

### A2. Dòng semantic (cột → giá trị)

> Mỗi hàng được viết lại theo dạng `tên cột=giá trị`; ô trống được giữ nguyên dưới dạng `(trống trong bản gốc)`. Dòng tiêu đề lặp bị bỏ qua, còn dòng nhóm/merged vẫn giữ để đối chiếu bố cục.

- Cột chuẩn: Thông số kỹ thuật(5); Giá trị; Đơn vị

**Thao tác parser:** drop_blank_layout_row=1

### B. Semantic facts dự kiến dùng cho embedding

- **TT-47-2024-BGTVT::p33::t1::r1** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 33–33: Biểu mẫu có các trường/cột: Thông số kỹ thuật(5); Giá trị; Đơn vị; chưa có giá trị được điền.
  - Nguồn: trang 33; hàng (không đánh số); ô nguồn: (các ô trống/biểu mẫu); confidence=0.8

### C. Checklist review

- [ ] Header/cột được nhận diện đúng
- [ ] Từng hàng, thứ tự và nội dung khớp PDF
- [ ] Merged cell/hàng tiếp nối giữa các trang đúng
- [ ] Số, đơn vị, ký hiệu, `x`, `---`, ô trống đúng nghĩa
- [ ] Không có fact thừa hoặc mất fact
- [ ] Có thể truy ngược fact về đúng trang/hàng/ô nguồn
- **Kết luận:** `PASS` / `FIX`
- **Ghi chú:**


---

## 6. TT-47-2024-BGTVT::p36::t1

- **Văn bản:** `TT-47-2024-BGTVT`
- **Trang PDF:** `36`
- **Loại/mode:** `form_schema` / `form`
- **Trạng thái:** `needs_semantic_review`
- **Source hash:** `sha256:e2e525defa8b54b152f6da658c3e66230ce6cb391c37a902ec9c293116a24630`
- **Vùng nguồn:** p.36, candidate #1, bbox=[85.32, 262.68, 538.44, 415.92]

### A. Bảng chuẩn hóa để đối chiếu PDF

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

### A2. Dòng semantic (cột → giá trị)

> Mỗi hàng được viết lại theo dạng `tên cột=giá trị`; ô trống được giữ nguyên dưới dạng `(trống trong bản gốc)`. Dòng tiêu đề lặp bị bỏ qua, còn dòng nhóm/merged vẫn giữ để đối chiếu bố cục.

- Cột chuẩn: Trường/hạng mục; Giá trị
- Hàng không đánh số 1 (Biển số:): Trường/hạng mục=Biển số:; Giá trị=Tình trạng phương tiện:
- Hàng không đánh số 2 (Loại phương tiện:): Trường/hạng mục=Loại phương tiện:; Giá trị=Mã số VIN:
- Hàng không đánh số 3 (Sử dụng năng lượng sạch, năng lượng xanh, thân thiện môi trường: [ ]): Trường/hạng mục=Sử dụng năng lượng sạch, năng lượng xanh, thân thiện môi trường: [ ]; Giá trị=(trống trong bản gốc)
- Hàng không đánh số 4 (Cho phép tự động hóa:): Trường/hạng mục=Cho phép tự động hóa:; Giá trị=[ ] Một phần / [ ] Toàn phần
- Hàng không đánh số 5 (Nhãn hiệu/Tên thương mại:): Trường/hạng mục=Nhãn hiệu/Tên thương mại:; Giá trị=Mã kiểu loại:
- Hàng không đánh số 6 (Số khung:): Trường/hạng mục=Số khung:; Giá trị=Vị trí:
- Hàng không đánh số 7 (Số động cơ:): Trường/hạng mục=Số động cơ:; Giá trị=Vị trí:
- Hàng không đánh số 8 (Năm sản xuất:): Trường/hạng mục=Năm sản xuất:; Giá trị=Nước sản xuất:

**Thao tác parser:** append_row=7

### B. Semantic facts dự kiến dùng cho embedding

- **TT-47-2024-BGTVT::p36::t1::Biển số:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 36–36: Biểu mẫu có các trường: Biển số; Tình trạng phương tiện; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 36; hàng Biển số:; ô nguồn: Giá trị=Tình trạng phương tiện:; Trường/hạng mục=Biển số:; confidence=0.85
- **TT-47-2024-BGTVT::p36::t1::Loại phương tiện:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 36–36: Biểu mẫu có các trường: Loại phương tiện; Mã số VIN; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 36; hàng Loại phương tiện:; ô nguồn: Giá trị=Mã số VIN:; Trường/hạng mục=Loại phương tiện:; confidence=0.85
- **TT-47-2024-BGTVT::p36::t1::Cho phép tự động hóa:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 36–36: Biểu mẫu có các trường: Cho phép tự động hóa; [ ] Một phần / [ ] Toàn phần; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 36; hàng Cho phép tự động hóa:; ô nguồn: Giá trị=[ ] Một phần / [ ] Toàn phần; Trường/hạng mục=Cho phép tự động hóa:; confidence=0.85
- **TT-47-2024-BGTVT::p36::t1::Nhãn hiệu/Tên thương mại:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 36–36: Biểu mẫu có các trường: Nhãn hiệu/Tên thương mại; Mã kiểu loại; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 36; hàng Nhãn hiệu/Tên thương mại:; ô nguồn: Giá trị=Mã kiểu loại:; Trường/hạng mục=Nhãn hiệu/Tên thương mại:; confidence=0.85
- **TT-47-2024-BGTVT::p36::t1::Số khung:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 36–36: Biểu mẫu có các trường: Số khung; Vị trí; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 36; hàng Số khung:; ô nguồn: Giá trị=Vị trí:; Trường/hạng mục=Số khung:; confidence=0.85
- **TT-47-2024-BGTVT::p36::t1::Số động cơ:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 36–36: Biểu mẫu có các trường: Số động cơ; Vị trí; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 36; hàng Số động cơ:; ô nguồn: Giá trị=Vị trí:; Trường/hạng mục=Số động cơ:; confidence=0.85
- **TT-47-2024-BGTVT::p36::t1::Năm sản xuất:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 36–36: Biểu mẫu có các trường: Năm sản xuất; Nước sản xuất; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 36; hàng Năm sản xuất:; ô nguồn: Giá trị=Nước sản xuất:; Trường/hạng mục=Năm sản xuất:; confidence=0.85

### C. Checklist review

- [ ] Header/cột được nhận diện đúng
- [ ] Từng hàng, thứ tự và nội dung khớp PDF
- [ ] Merged cell/hàng tiếp nối giữa các trang đúng
- [ ] Số, đơn vị, ký hiệu, `x`, `---`, ô trống đúng nghĩa
- [ ] Không có fact thừa hoặc mất fact
- [ ] Có thể truy ngược fact về đúng trang/hàng/ô nguồn
- **Kết luận:** `PASS` / `FIX`
- **Ghi chú:**


---

## 7. TT-47-2024-BGTVT::p36::t2

- **Văn bản:** `TT-47-2024-BGTVT`
- **Trang PDF:** `36`
- **Loại/mode:** `form_schema` / `form`
- **Trạng thái:** `needs_semantic_review`
- **Source hash:** `sha256:fd91a0f2a41b4169a742f3fd7b19b6cf7f3d7580c3b5c1f9a066d97f1f5de09d`
- **Vùng nguồn:** p.36, candidate #2, bbox=[85.32, 444.48, 538.44, 768.12]

### A. Bảng chuẩn hóa để đối chiếu PDF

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

### A2. Dòng semantic (cột → giá trị)

> Mỗi hàng được viết lại theo dạng `tên cột=giá trị`; ô trống được giữ nguyên dưới dạng `(trống trong bản gốc)`. Dòng tiêu đề lặp bị bỏ qua, còn dòng nhóm/merged vẫn giữ để đối chiếu bố cục.

- Cột chuẩn: Trường/hạng mục; Giá trị
- Hàng không đánh số 1 (Thông số kích thước, khối lượng cơ bản): Trường/hạng mục=Thông số kích thước, khối lượng cơ bản; Giá trị=(trống trong bản gốc)
- Hàng không đánh số 2 (Kích thước bao (DxRxC) (mm):): Trường/hạng mục=Kích thước bao (DxRxC) (mm):; Giá trị=Kích thước lòng/ bao thùng xe/ bao xi téc (mm):
- Hàng không đánh số 3 (Công thức bánh xe:): Trường/hạng mục=Công thức bánh xe:; Giá trị=Vết bánh xe (mm):
- Hàng không đánh số 4 (Khoảng cách trục (mm):): Trường/hạng mục=Khoảng cách trục (mm):; Giá trị=Số người cho phép chở (ngồi/đứng/nằm): (không bao gồm người lái)
- Hàng không đánh số 5 (Khối lượng bản thân (kg):): Trường/hạng mục=Khối lượng bản thân (kg):; Giá trị=Khối lượng kéo theo thiết kế/ cho phép lớn nhất (kg): /
- Hàng không đánh số 6 (Khối lượng hàng chuyên chở theo thiết kế/ cho phép lớn nhất (kg):): Trường/hạng mục=Khối lượng hàng chuyên chở theo thiết kế/ cho phép lớn nhất (kg):; Giá trị=(trống trong bản gốc)
- Hàng không đánh số 7 (Khối lượng toàn bộ theo thiết kế/ cho phép lớn nhất (kg) :): Trường/hạng mục=Khối lượng toàn bộ theo thiết kế/ cho phép lớn nhất (kg) :; Giá trị=(trống trong bản gốc)
- Hàng không đánh số 8 (Động cơ đốt trong): Trường/hạng mục=Động cơ đốt trong; Giá trị=(trống trong bản gốc)
- Hàng không đánh số 9 (Ký hiệu:): Trường/hạng mục=Ký hiệu:; Giá trị=Loại động cơ:
- Hàng không đánh số 10 (Loại nhiên liệu:): Trường/hạng mục=Loại nhiên liệu:; Giá trị=Thể tích làm việc (cm³):
- Hàng không đánh số 11 (Xe Hybrid: [ ] Có sạc ngoài / [ ] Không có sạc ngoài): Trường/hạng mục=Xe Hybrid: [ ] Có sạc ngoài / [ ] Không có sạc ngoài; Giá trị=Mô men xoắn lớn nhất/ Tốc độ quay (N.m/rpm): /
- Hàng không đánh số 12 (Công suất lớn nhất/Tốc độ quay (kW/rpm):): Trường/hạng mục=Công suất lớn nhất/Tốc độ quay (kW/rpm):; Giá trị=(trống trong bản gốc)
- Hàng không đánh số 13 (Động cơ điện): Trường/hạng mục=Động cơ điện; Giá trị=(trống trong bản gốc)
- Hàng không đánh số 14 (Ký hiệu:): Trường/hạng mục=Ký hiệu:; Giá trị=Loại động cơ:

**Thao tác parser:** append_row=13

### B. Semantic facts dự kiến dùng cho embedding

- **TT-47-2024-BGTVT::p36::t2::Kích thước bao (DxRxC) (mm):** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 36–36: Biểu mẫu có các trường: Kích thước bao (DxRxC) (mm); Kích thước lòng/ bao thùng xe/ bao xi téc (mm); giá trị cần điền hiện đang để trống.
  - Nguồn: trang 36; hàng Kích thước bao (DxRxC) (mm):; ô nguồn: Giá trị=Kích thước lòng/ bao thùng xe/ bao xi téc (mm):; Trường/hạng mục=Kích thước bao (DxRxC) (mm):; confidence=0.85
- **TT-47-2024-BGTVT::p36::t2::Công thức bánh xe:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 36–36: Biểu mẫu có các trường: Công thức bánh xe; Vết bánh xe (mm); giá trị cần điền hiện đang để trống.
  - Nguồn: trang 36; hàng Công thức bánh xe:; ô nguồn: Giá trị=Vết bánh xe (mm):; Trường/hạng mục=Công thức bánh xe:; confidence=0.85
- **TT-47-2024-BGTVT::p36::t2::Khoảng cách trục (mm):** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 36–36: Biểu mẫu có các trường: Khoảng cách trục (mm); Số người cho phép chở (ngồi/đứng/nằm): (không bao gồm người lái); giá trị cần điền hiện đang để trống.
  - Nguồn: trang 36; hàng Khoảng cách trục (mm):; ô nguồn: Giá trị=Số người cho phép chở (ngồi/đứng/nằm): (không bao gồm người lái); Trường/hạng mục=Khoảng cách trục (mm):; confidence=0.85
- **TT-47-2024-BGTVT::p36::t2::Khối lượng bản thân (kg):** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 36–36: Biểu mẫu có các trường: Khối lượng bản thân (kg); Khối lượng kéo theo thiết kế/ cho phép lớn nhất (kg): /; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 36; hàng Khối lượng bản thân (kg):; ô nguồn: Giá trị=Khối lượng kéo theo thiết kế/ cho phép lớn nhất (kg): /; Trường/hạng mục=Khối lượng bản thân (kg):; confidence=0.85
- **TT-47-2024-BGTVT::p36::t2::Khối lượng hàng chuyên chở theo thiết kế/ cho phép lớn nhất (kg):** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 36–36: Biểu mẫu có các trường: Khối lượng hàng chuyên chở theo thiết kế/ cho phép lớn nhất (kg); giá trị cần điền hiện đang để trống.
  - Nguồn: trang 36; hàng Khối lượng hàng chuyên chở theo thiết kế/ cho phép lớn nhất (kg):; ô nguồn: Trường/hạng mục=Khối lượng hàng chuyên chở theo thiết kế/ cho phép lớn nhất (kg):; confidence=0.85
- **TT-47-2024-BGTVT::p36::t2::Khối lượng toàn bộ theo thiết kế/ cho phép lớn nhất (kg) :** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 36–36: Biểu mẫu có các trường: Khối lượng toàn bộ theo thiết kế/ cho phép lớn nhất (kg); giá trị cần điền hiện đang để trống.
  - Nguồn: trang 36; hàng Khối lượng toàn bộ theo thiết kế/ cho phép lớn nhất (kg) :; ô nguồn: Trường/hạng mục=Khối lượng toàn bộ theo thiết kế/ cho phép lớn nhất (kg) :; confidence=0.85
- **TT-47-2024-BGTVT::p36::t2::Ký hiệu:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 36–36: Biểu mẫu có các trường: Ký hiệu; Loại động cơ; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 36; hàng Ký hiệu:; ô nguồn: Giá trị=Loại động cơ:; Trường/hạng mục=Ký hiệu:; confidence=0.85
- **TT-47-2024-BGTVT::p36::t2::Loại nhiên liệu:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 36–36: Biểu mẫu có các trường: Loại nhiên liệu; Thể tích làm việc (cm³); giá trị cần điền hiện đang để trống.
  - Nguồn: trang 36; hàng Loại nhiên liệu:; ô nguồn: Giá trị=Thể tích làm việc (cm³):; Trường/hạng mục=Loại nhiên liệu:; confidence=0.85
- **TT-47-2024-BGTVT::p36::t2::Xe Hybrid: [ ] Có sạc ngoài / [ ] Không có sạc ngoài** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 36–36: Biểu mẫu có các trường: Xe Hybrid: [ ] Có sạc ngoài / [ ] Không có sạc ngoài; Mô men xoắn lớn nhất/ Tốc độ quay (N.m/rpm): /; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 36; hàng Xe Hybrid: [ ] Có sạc ngoài / [ ] Không có sạc ngoài; ô nguồn: Giá trị=Mô men xoắn lớn nhất/ Tốc độ quay (N.m/rpm): /; Trường/hạng mục=Xe Hybrid: [ ] Có sạc ngoài / [ ] Không có sạc ngoài; confidence=0.85
- **TT-47-2024-BGTVT::p36::t2::Công suất lớn nhất/Tốc độ quay (kW/rpm):** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 36–36: Biểu mẫu có các trường: Công suất lớn nhất/Tốc độ quay (kW/rpm); giá trị cần điền hiện đang để trống.
  - Nguồn: trang 36; hàng Công suất lớn nhất/Tốc độ quay (kW/rpm):; ô nguồn: Trường/hạng mục=Công suất lớn nhất/Tốc độ quay (kW/rpm):; confidence=0.85
- **TT-47-2024-BGTVT::p36::t2::Ký hiệu:::n2** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 36–36: Biểu mẫu có các trường: Ký hiệu; Loại động cơ; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 36; hàng Ký hiệu:; ô nguồn: Giá trị=Loại động cơ:; Trường/hạng mục=Ký hiệu:; confidence=0.85

### C. Checklist review

- [ ] Header/cột được nhận diện đúng
- [ ] Từng hàng, thứ tự và nội dung khớp PDF
- [ ] Merged cell/hàng tiếp nối giữa các trang đúng
- [ ] Số, đơn vị, ký hiệu, `x`, `---`, ô trống đúng nghĩa
- [ ] Không có fact thừa hoặc mất fact
- [ ] Có thể truy ngược fact về đúng trang/hàng/ô nguồn
- **Kết luận:** `PASS` / `FIX`
- **Ghi chú:**


---

## 8. TT-47-2024-BGTVT::p37::t1

- **Văn bản:** `TT-47-2024-BGTVT`
- **Trang PDF:** `37`
- **Loại/mode:** `form_schema` / `form`
- **Trạng thái:** `needs_semantic_review`
- **Source hash:** `sha256:65496fec113a5bb29a5bc853859501f897722acad481144402758adf83abd5fe`
- **Vùng nguồn:** p.37, candidate #1, bbox=[85.32, 56.88, 538.44, 376.32]

### A. Bảng chuẩn hóa để đối chiếu PDF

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

### A2. Dòng semantic (cột → giá trị)

> Mỗi hàng được viết lại theo dạng `tên cột=giá trị`; ô trống được giữ nguyên dưới dạng `(trống trong bản gốc)`. Dòng tiêu đề lặp bị bỏ qua, còn dòng nhóm/merged vẫn giữ để đối chiếu bố cục.

- Cột chuẩn: Mục; Hạng mục; Nội dung; Kết luận
- Hàng không đánh số 1 (Công suất lớn nhất của động cơ điện (kW):): Mục=Công suất lớn nhất của động cơ điện (kW):; Hạng mục=(trống trong bản gốc); Nội dung=Loại ắc quy/điện áp-dung lượng (V-kWh):; Kết luận=(trống trong bản gốc)
- Hàng không đánh số 2 (Hệ thống truyền lực): Mục=Hệ thống truyền lực; Hạng mục=(trống trong bản gốc); Nội dung=(trống trong bản gốc); Kết luận=(trống trong bản gốc)
- Hàng không đánh số 3 (Kiểu ly hợp:): Mục=Kiểu ly hợp:; Hạng mục=(trống trong bản gốc); Nội dung=Dẫn động ly hợp:; Kết luận=(trống trong bản gốc)
- Hàng không đánh số 4 (Kiểu hộp số chính: Số cấp tiến:): Mục=Kiểu hộp số chính: Số cấp tiến:; Hạng mục=(trống trong bản gốc); Nội dung=Có hộp số phụ: Số cấp tiến:; Kết luận=(trống trong bản gốc)
- Hàng không đánh số 5 (Trục dẫn hướng:): Mục=Trục dẫn hướng:; Hạng mục=(trống trong bản gốc); Nội dung=Trục chủ động:; Kết luận=(trống trong bản gốc)
- Hàng không đánh số 6 (Hệ thống lái): Mục=Hệ thống lái; Hạng mục=(trống trong bản gốc); Nội dung=(trống trong bản gốc); Kết luận=(trống trong bản gốc)
- Hàng không đánh số 7 (Kiểu cơ cấu lái:): Mục=Kiểu cơ cấu lái:; Hạng mục=(trống trong bản gốc); Nội dung=Kiểu dẫn động:; Kết luận=(trống trong bản gốc)
- Hàng không đánh số 8 (Hệ thống phanh): Mục=Hệ thống phanh; Hạng mục=(trống trong bản gốc); Nội dung=(trống trong bản gốc); Kết luận=(trống trong bản gốc)
- Hàng không đánh số 9 (Cơ cấu phanh: (trục 1, trục 2, …)): Mục=Cơ cấu phanh: (trục 1, trục 2, …); Hạng mục=(trống trong bản gốc); Nội dung=Kiểu dẫn động phanh chính:; Kết luận=(trống trong bản gốc)
- Hàng không đánh số 10 (Loại phanh đỗ:): Mục=Loại phanh đỗ:; Hạng mục=(trống trong bản gốc); Nội dung=Loại phanh bổ trợ:; Kết luận=(trống trong bản gốc)
- Hàng không đánh số 11 (Thông tin các trục): Mục=Thông tin các trục; Hạng mục=(trống trong bản gốc); Nội dung=(trống trong bản gốc); Kết luận=(trống trong bản gốc)
- Hàng không đánh số 12 (Kiểu treo): Mục=Kiểu treo; Hạng mục=Kiểu giảm chấn; Nội dung=Số lốp; Kết luận=Cỡ lốp
- Hàng không đánh số 13 (Thiết bị đặc trưng:): Mục=Thiết bị đặc trưng:; Hạng mục=(trống trong bản gốc); Nội dung=(trống trong bản gốc); Kết luận=(trống trong bản gốc)
- Hàng không đánh số 14 ((Mô tả thiết bị đặc trưng nếu có)): Mục=(Mô tả thiết bị đặc trưng nếu có); Hạng mục=(trống trong bản gốc); Nội dung=(trống trong bản gốc); Kết luận=(trống trong bản gốc)

**Thao tác parser:** append_row=13; drop_blank_layout_row=2

### B. Semantic facts dự kiến dùng cho embedding

- **TT-47-2024-BGTVT::p37::t1::Công suất lớn nhất của động cơ điện (kW):** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 37–37: Biểu mẫu có các trường: Công suất lớn nhất của động cơ điện (kW); Loại ắc quy/điện áp-dung lượng (V-kWh); giá trị cần điền hiện đang để trống.
  - Nguồn: trang 37; hàng Công suất lớn nhất của động cơ điện (kW):; ô nguồn: Mục=Công suất lớn nhất của động cơ điện (kW):; Nội dung=Loại ắc quy/điện áp-dung lượng (V-kWh):; confidence=0.85
- **TT-47-2024-BGTVT::p37::t1::Kiểu ly hợp:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 37–37: Biểu mẫu có các trường: Kiểu ly hợp; Dẫn động ly hợp; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 37; hàng Kiểu ly hợp:; ô nguồn: Mục=Kiểu ly hợp:; Nội dung=Dẫn động ly hợp:; confidence=0.85
- **TT-47-2024-BGTVT::p37::t1::Kiểu hộp số chính: Số cấp tiến:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 37–37: Biểu mẫu có các trường: Kiểu hộp số chính: Số cấp tiến; Có hộp số phụ: Số cấp tiến; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 37; hàng Kiểu hộp số chính: Số cấp tiến:; ô nguồn: Mục=Kiểu hộp số chính: Số cấp tiến:; Nội dung=Có hộp số phụ: Số cấp tiến:; confidence=0.85
- **TT-47-2024-BGTVT::p37::t1::Trục dẫn hướng:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 37–37: Biểu mẫu có các trường: Trục dẫn hướng; Trục chủ động; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 37; hàng Trục dẫn hướng:; ô nguồn: Mục=Trục dẫn hướng:; Nội dung=Trục chủ động:; confidence=0.85
- **TT-47-2024-BGTVT::p37::t1::Kiểu cơ cấu lái:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 37–37: Biểu mẫu có các trường: Kiểu cơ cấu lái; Kiểu dẫn động; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 37; hàng Kiểu cơ cấu lái:; ô nguồn: Mục=Kiểu cơ cấu lái:; Nội dung=Kiểu dẫn động:; confidence=0.85
- **TT-47-2024-BGTVT::p37::t1::Cơ cấu phanh: (trục 1, trục 2, …)** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 37–37: Biểu mẫu có các trường: Cơ cấu phanh: (trục 1, trục 2, …); Kiểu dẫn động phanh chính; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 37; hàng Cơ cấu phanh: (trục 1, trục 2, …); ô nguồn: Mục=Cơ cấu phanh: (trục 1, trục 2, …); Nội dung=Kiểu dẫn động phanh chính:; confidence=0.85
- **TT-47-2024-BGTVT::p37::t1::Loại phanh đỗ:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 37–37: Biểu mẫu có các trường: Loại phanh đỗ; Loại phanh bổ trợ; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 37; hàng Loại phanh đỗ:; ô nguồn: Mục=Loại phanh đỗ:; Nội dung=Loại phanh bổ trợ:; confidence=0.85
- **TT-47-2024-BGTVT::p37::t1::Kiểu treo** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 37–37: Biểu mẫu có các trường: Kiểu treo; Kiểu giảm chấn; Số lốp; Cỡ lốp; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 37; hàng Kiểu treo; ô nguồn: Hạng mục=Kiểu giảm chấn; Kết luận=Cỡ lốp; Mục=Kiểu treo; Nội dung=Số lốp; confidence=0.85
- **TT-47-2024-BGTVT::p37::t1::Thiết bị đặc trưng:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 37–37: Biểu mẫu có các trường: Thiết bị đặc trưng; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 37; hàng Thiết bị đặc trưng:; ô nguồn: Mục=Thiết bị đặc trưng:; confidence=0.85

### C. Checklist review

- [ ] Header/cột được nhận diện đúng
- [ ] Từng hàng, thứ tự và nội dung khớp PDF
- [ ] Merged cell/hàng tiếp nối giữa các trang đúng
- [ ] Số, đơn vị, ký hiệu, `x`, `---`, ô trống đúng nghĩa
- [ ] Không có fact thừa hoặc mất fact
- [ ] Có thể truy ngược fact về đúng trang/hàng/ô nguồn
- **Kết luận:** `PASS` / `FIX`
- **Ghi chú:**


---

## 9. TT-47-2024-BGTVT::p38::t1

- **Văn bản:** `TT-47-2024-BGTVT`
- **Trang PDF:** `38`
- **Loại/mode:** `form_schema` / `form`
- **Trạng thái:** `needs_semantic_review`
- **Source hash:** `sha256:4792366b9fc70ef73be77890e16b34fb84b541219f198967f4bec0d47228d2f7`
- **Vùng nguồn:** p.38, candidate #1, bbox=[85.32, 176.04, 544.32, 280.56]

### A. Bảng chuẩn hóa để đối chiếu PDF

| Trường/hạng mục | Giá trị |
| --- | --- |
| Biển số: | Tình trạng phương tiện: |
| Loại phương tiện: | Mã số VIN: |
| Nhãn hiệu/Tên thương mại: | Mã kiểu loại: |
| Số khung: | Vị trí: |
| Số động cơ: | Vị trí: |
| Năm sản xuất: | Nước sản xuất: |

### A2. Dòng semantic (cột → giá trị)

> Mỗi hàng được viết lại theo dạng `tên cột=giá trị`; ô trống được giữ nguyên dưới dạng `(trống trong bản gốc)`. Dòng tiêu đề lặp bị bỏ qua, còn dòng nhóm/merged vẫn giữ để đối chiếu bố cục.

- Cột chuẩn: Trường/hạng mục; Giá trị
- Hàng không đánh số 1 (Biển số:): Trường/hạng mục=Biển số:; Giá trị=Tình trạng phương tiện:
- Hàng không đánh số 2 (Loại phương tiện:): Trường/hạng mục=Loại phương tiện:; Giá trị=Mã số VIN:
- Hàng không đánh số 3 (Nhãn hiệu/Tên thương mại:): Trường/hạng mục=Nhãn hiệu/Tên thương mại:; Giá trị=Mã kiểu loại:
- Hàng không đánh số 4 (Số khung:): Trường/hạng mục=Số khung:; Giá trị=Vị trí:
- Hàng không đánh số 5 (Số động cơ:): Trường/hạng mục=Số động cơ:; Giá trị=Vị trí:
- Hàng không đánh số 6 (Năm sản xuất:): Trường/hạng mục=Năm sản xuất:; Giá trị=Nước sản xuất:

**Thao tác parser:** append_row=5

### B. Semantic facts dự kiến dùng cho embedding

- **TT-47-2024-BGTVT::p38::t1::Biển số:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 38–38: Biểu mẫu có các trường: Biển số; Tình trạng phương tiện; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 38; hàng Biển số:; ô nguồn: Giá trị=Tình trạng phương tiện:; Trường/hạng mục=Biển số:; confidence=0.85
- **TT-47-2024-BGTVT::p38::t1::Loại phương tiện:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 38–38: Biểu mẫu có các trường: Loại phương tiện; Mã số VIN; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 38; hàng Loại phương tiện:; ô nguồn: Giá trị=Mã số VIN:; Trường/hạng mục=Loại phương tiện:; confidence=0.85
- **TT-47-2024-BGTVT::p38::t1::Nhãn hiệu/Tên thương mại:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 38–38: Biểu mẫu có các trường: Nhãn hiệu/Tên thương mại; Mã kiểu loại; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 38; hàng Nhãn hiệu/Tên thương mại:; ô nguồn: Giá trị=Mã kiểu loại:; Trường/hạng mục=Nhãn hiệu/Tên thương mại:; confidence=0.85
- **TT-47-2024-BGTVT::p38::t1::Số khung:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 38–38: Biểu mẫu có các trường: Số khung; Vị trí; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 38; hàng Số khung:; ô nguồn: Giá trị=Vị trí:; Trường/hạng mục=Số khung:; confidence=0.85
- **TT-47-2024-BGTVT::p38::t1::Số động cơ:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 38–38: Biểu mẫu có các trường: Số động cơ; Vị trí; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 38; hàng Số động cơ:; ô nguồn: Giá trị=Vị trí:; Trường/hạng mục=Số động cơ:; confidence=0.85
- **TT-47-2024-BGTVT::p38::t1::Năm sản xuất:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 38–38: Biểu mẫu có các trường: Năm sản xuất; Nước sản xuất; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 38; hàng Năm sản xuất:; ô nguồn: Giá trị=Nước sản xuất:; Trường/hạng mục=Năm sản xuất:; confidence=0.85

### C. Checklist review

- [ ] Header/cột được nhận diện đúng
- [ ] Từng hàng, thứ tự và nội dung khớp PDF
- [ ] Merged cell/hàng tiếp nối giữa các trang đúng
- [ ] Số, đơn vị, ký hiệu, `x`, `---`, ô trống đúng nghĩa
- [ ] Không có fact thừa hoặc mất fact
- [ ] Có thể truy ngược fact về đúng trang/hàng/ô nguồn
- **Kết luận:** `PASS` / `FIX`
- **Ghi chú:**


---

## 10. TT-47-2024-BGTVT::p38::t2

- **Văn bản:** `TT-47-2024-BGTVT`
- **Trang PDF:** `38`
- **Loại/mode:** `form_schema` / `form`
- **Trạng thái:** `needs_semantic_review`
- **Source hash:** `sha256:fedf415228c2c0326f54be3dc50ec1b8eccfcfab5b030d57699ed87c5ed42b05`
- **Vùng nguồn:** p.38, candidate #2, bbox=[85.32, 309.12, 544.32, 477.96]

### A. Bảng chuẩn hóa để đối chiếu PDF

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

### A2. Dòng semantic (cột → giá trị)

> Mỗi hàng được viết lại theo dạng `tên cột=giá trị`; ô trống được giữ nguyên dưới dạng `(trống trong bản gốc)`. Dòng tiêu đề lặp bị bỏ qua, còn dòng nhóm/merged vẫn giữ để đối chiếu bố cục.

- Cột chuẩn: Trường/hạng mục; Giá trị
- Hàng không đánh số 1 (Khối lượng bản thân (kg):): Trường/hạng mục=Khối lượng bản thân (kg):; Giá trị=(trống trong bản gốc)
- Hàng không đánh số 2 (Kích thước bao (DxRxC) (mm):): Trường/hạng mục=Kích thước bao (DxRxC) (mm):; Giá trị=(trống trong bản gốc)
- Hàng không đánh số 3 (Động cơ đốt trong): Trường/hạng mục=Động cơ đốt trong; Giá trị=Động cơ điện
- Hàng không đánh số 4 (- Ký hiệu, loại động cơ:): Trường/hạng mục=- Ký hiệu, loại động cơ:; Giá trị=- Ký hiệu, loại động cơ:
- Hàng không đánh số 5 (- Loại nhiên liệu:): Trường/hạng mục=- Loại nhiên liệu:; Giá trị=- Công suất lớn nhất (kW):
- Hàng không đánh số 6 (- Công suất lớn nhất/Tốc độ quay (kW/rpm):): Trường/hạng mục=- Công suất lớn nhất/Tốc độ quay (kW/rpm):; Giá trị=(trống trong bản gốc)
- Hàng không đánh số 7 (- Loại ắc quy/điện áp-dung lượng (V-kWh):): Trường/hạng mục=- Loại ắc quy/điện áp-dung lượng (V-kWh):; Giá trị=(trống trong bản gốc)
- Hàng không đánh số 8 (Vận tốc di chuyển lớn nhất (km/h):): Trường/hạng mục=Vận tốc di chuyển lớn nhất (km/h):; Giá trị=(trống trong bản gốc)

**Thao tác parser:** append_row=7

### B. Semantic facts dự kiến dùng cho embedding

- **TT-47-2024-BGTVT::p38::t2::Kích thước bao (DxRxC) (mm):** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 38–38: Biểu mẫu có các trường: Kích thước bao (DxRxC) (mm); giá trị cần điền hiện đang để trống.
  - Nguồn: trang 38; hàng Kích thước bao (DxRxC) (mm):; ô nguồn: Trường/hạng mục=Kích thước bao (DxRxC) (mm):; confidence=0.85
- **TT-47-2024-BGTVT::p38::t2::Động cơ đốt trong** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 38–38: Biểu mẫu có các trường: Động cơ đốt trong; Động cơ điện; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 38; hàng Động cơ đốt trong; ô nguồn: Giá trị=Động cơ điện; Trường/hạng mục=Động cơ đốt trong; confidence=0.85
- **TT-47-2024-BGTVT::p38::t2::- Ký hiệu, loại động cơ:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 38–38: Biểu mẫu có các trường: - Ký hiệu, loại động cơ; - Ký hiệu, loại động cơ; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 38; hàng - Ký hiệu, loại động cơ:; ô nguồn: Giá trị=- Ký hiệu, loại động cơ:; Trường/hạng mục=- Ký hiệu, loại động cơ:; confidence=0.85
- **TT-47-2024-BGTVT::p38::t2::- Loại nhiên liệu:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 38–38: Biểu mẫu có các trường: - Loại nhiên liệu; - Công suất lớn nhất (kW); giá trị cần điền hiện đang để trống.
  - Nguồn: trang 38; hàng - Loại nhiên liệu:; ô nguồn: Giá trị=- Công suất lớn nhất (kW):; Trường/hạng mục=- Loại nhiên liệu:; confidence=0.85
- **TT-47-2024-BGTVT::p38::t2::- Công suất lớn nhất/Tốc độ quay (kW/rpm):** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 38–38: Biểu mẫu có các trường: - Công suất lớn nhất/Tốc độ quay (kW/rpm); giá trị cần điền hiện đang để trống.
  - Nguồn: trang 38; hàng - Công suất lớn nhất/Tốc độ quay (kW/rpm):; ô nguồn: Trường/hạng mục=- Công suất lớn nhất/Tốc độ quay (kW/rpm):; confidence=0.85
- **TT-47-2024-BGTVT::p38::t2::- Loại ắc quy/điện áp-dung lượng (V-kWh):** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 38–38: Biểu mẫu có các trường: - Loại ắc quy/điện áp-dung lượng (V-kWh); giá trị cần điền hiện đang để trống.
  - Nguồn: trang 38; hàng - Loại ắc quy/điện áp-dung lượng (V-kWh):; ô nguồn: Trường/hạng mục=- Loại ắc quy/điện áp-dung lượng (V-kWh):; confidence=0.85
- **TT-47-2024-BGTVT::p38::t2::Vận tốc di chuyển lớn nhất (km/h):** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 38–38: Biểu mẫu có các trường: Vận tốc di chuyển lớn nhất (km/h); giá trị cần điền hiện đang để trống.
  - Nguồn: trang 38; hàng Vận tốc di chuyển lớn nhất (km/h):; ô nguồn: Trường/hạng mục=Vận tốc di chuyển lớn nhất (km/h):; confidence=0.85

### C. Checklist review

- [ ] Header/cột được nhận diện đúng
- [ ] Từng hàng, thứ tự và nội dung khớp PDF
- [ ] Merged cell/hàng tiếp nối giữa các trang đúng
- [ ] Số, đơn vị, ký hiệu, `x`, `---`, ô trống đúng nghĩa
- [ ] Không có fact thừa hoặc mất fact
- [ ] Có thể truy ngược fact về đúng trang/hàng/ô nguồn
- **Kết luận:** `PASS` / `FIX`
- **Ghi chú:**


---

## 11. TT-47-2024-BGTVT::p38::t3

- **Văn bản:** `TT-47-2024-BGTVT`
- **Trang PDF:** `38`
- **Loại/mode:** `generic_table` / `header`
- **Trạng thái:** `needs_semantic_review`
- **Source hash:** `sha256:dcbc96b9b39b738d02d1aef23248d92354f1209f6b22e11b75926eb8def54568`
- **Vùng nguồn:** p.38, candidate #3, bbox=[85.32, 506.52, 560.04, 549.48]

### A. Bảng chuẩn hóa để đối chiếu PDF

| Thông số kỹ thuật | Giá trị | Đơn vị |
| --- | --- | --- |
| Thông số kỹ thuật | Giá trị | Đơn vị |

### A2. Dòng semantic (cột → giá trị)

> Mỗi hàng được viết lại theo dạng `tên cột=giá trị`; ô trống được giữ nguyên dưới dạng `(trống trong bản gốc)`. Dòng tiêu đề lặp bị bỏ qua, còn dòng nhóm/merged vẫn giữ để đối chiếu bố cục.

- Cột chuẩn: Thông số kỹ thuật; Giá trị; Đơn vị

**Thao tác parser:** drop_blank_layout_row=2

### B. Semantic facts dự kiến dùng cho embedding

- **TT-47-2024-BGTVT::p38::t3::r1** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 38–38: Biểu mẫu có các trường/cột: Thông số kỹ thuật; Giá trị; Đơn vị; chưa có giá trị được điền.
  - Nguồn: trang 38; hàng (không đánh số); ô nguồn: (các ô trống/biểu mẫu); confidence=0.8

### C. Checklist review

- [ ] Header/cột được nhận diện đúng
- [ ] Từng hàng, thứ tự và nội dung khớp PDF
- [ ] Merged cell/hàng tiếp nối giữa các trang đúng
- [ ] Số, đơn vị, ký hiệu, `x`, `---`, ô trống đúng nghĩa
- [ ] Không có fact thừa hoặc mất fact
- [ ] Có thể truy ngược fact về đúng trang/hàng/ô nguồn
- **Kết luận:** `PASS` / `FIX`
- **Ghi chú:**


---

## 12. TT-47-2024-BGTVT::p39::t1

- **Văn bản:** `TT-47-2024-BGTVT`
- **Trang PDF:** `39`
- **Loại/mode:** `generic_table` / `header`
- **Trạng thái:** `needs_semantic_review`
- **Source hash:** `sha256:13f5b5a137ab6b4797aebf2212dd597afe34154cd29e7ccd1f8470753e7a31ae`
- **Vùng nguồn:** p.39, candidate #1, bbox=[70.68, 357.6, 552.96, 689.76]

### A. Bảng chuẩn hóa để đối chiếu PDF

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

### A2. Dòng semantic (cột → giá trị)

> Mỗi hàng được viết lại theo dạng `tên cột=giá trị`; ô trống được giữ nguyên dưới dạng `(trống trong bản gốc)`. Dòng tiêu đề lặp bị bỏ qua, còn dòng nhóm/merged vẫn giữ để đối chiếu bố cục.

- Cột chuẩn: Danh mục; Lần kiểm định trong ngày — Lần 1; Lần kiểm định trong ngày — Lần 2; Lần kiểm định trong ngày — Lần 3; Ghi chú
- Dòng bố cục/nhóm: Danh mục=Danh mục; Lần kiểm định trong ngày — Lần 1=Lần kiểm định trong ngày; Ghi chú=Ghi chú
- Hàng không đánh số 1 (Lần 1): Danh mục=(trống trong bản gốc); Lần kiểm định trong ngày — Lần 1=Lần 1; Lần kiểm định trong ngày — Lần 2=Lần 2; Lần kiểm định trong ngày — Lần 3=Lần 3; Ghi chú=(trống trong bản gốc)
- Hàng 1: Danh mục=1. Danh mục tiếp nhận hồ sơ; Lần kiểm định trong ngày — Lần 1=(trống trong bản gốc); Lần kiểm định trong ngày — Lần 2=(trống trong bản gốc); Lần kiểm định trong ngày — Lần 3=(trống trong bản gốc); Ghi chú=(trống trong bản gốc)
- Hàng không đánh số 2 (Giấy tờ về đăng ký xe): Danh mục=Giấy tờ về đăng ký xe; Lần kiểm định trong ngày — Lần 1=[ ]; Lần kiểm định trong ngày — Lần 2=[ ]; Lần kiểm định trong ngày — Lần 3=[ ]; Ghi chú=(trống trong bản gốc)
- Hàng không đánh số 3 (Bản chính Chứng nhận đăng ký xe tạm thời): Danh mục=Bản chính Chứng nhận đăng ký xe tạm thời; Lần kiểm định trong ngày — Lần 1=[ ]; Lần kiểm định trong ngày — Lần 2=[ ]; Lần kiểm định trong ngày — Lần 3=[ ]; Ghi chú=(trống trong bản gốc)
- Hàng không đánh số 4 (Bản chà số khung, số động cơ): Danh mục=Bản chà số khung, số động cơ; Lần kiểm định trong ngày — Lần 1=[ ]; Lần kiểm định trong ngày — Lần 2=[ ]; Lần kiểm định trong ngày — Lần 3=[ ]; Ghi chú=(trống trong bản gốc)
- Hàng không đánh số 5 (Bản sao Phiếu kiểm tra chất lượng xuất xưởng): Danh mục=Bản sao Phiếu kiểm tra chất lượng xuất xưởng; Lần kiểm định trong ngày — Lần 1=[ ]; Lần kiểm định trong ngày — Lần 2=[ ]; Lần kiểm định trong ngày — Lần 3=[ ]; Ghi chú=(trống trong bản gốc)
- Hàng không đánh số 6 (Văn bản đề nghị kiểm định ATKT và BVMT xe cơ giới chạy rà trước khi thử nghiệm khí thải): Danh mục=Văn bản đề nghị kiểm định ATKT và BVMT xe cơ giới chạy rà trước khi thử nghiệm khí thải; Lần kiểm định trong ngày — Lần 1=[ ]; Lần kiểm định trong ngày — Lần 2=[ ]; Lần kiểm định trong ngày — Lần 3=[ ]; Ghi chú=(trống trong bản gốc)
- Hàng không đánh số 7 (Đơn đề nghị cấp lại GCN kiểm định, tem kiểm định): Danh mục=Đơn đề nghị cấp lại GCN kiểm định, tem kiểm định; Lần kiểm định trong ngày — Lần 1=[ ]; Lần kiểm định trong ngày — Lần 2=[ ]; Lần kiểm định trong ngày — Lần 3=[ ]; Ghi chú=(trống trong bản gốc)
- Hàng không đánh số 8 (Bản chính Giấy chứng nhận cải tạo): Danh mục=Bản chính Giấy chứng nhận cải tạo; Lần kiểm định trong ngày — Lần 1=[ ]; Lần kiểm định trong ngày — Lần 2=[ ]; Lần kiểm định trong ngày — Lần 3=[ ]; Ghi chú=(trống trong bản gốc)
- Hàng không đánh số 9 (GCN kết quả kiểm định còn hiệu lực đối với thiết bị nâng, xi téc): Danh mục=GCN kết quả kiểm định còn hiệu lực đối với thiết bị nâng, xi téc; Lần kiểm định trong ngày — Lần 1=[ ]; Lần kiểm định trong ngày — Lần 2=[ ]; Lần kiểm định trong ngày — Lần 3=[ ]; Ghi chú=(trống trong bản gốc)
- Hàng không đánh số 10 (Văn bản đề nghị kiểm định ngoài cơ sở đăng kiểm): Danh mục=Văn bản đề nghị kiểm định ngoài cơ sở đăng kiểm; Lần kiểm định trong ngày — Lần 1=[ ]; Lần kiểm định trong ngày — Lần 2=[ ]; Lần kiểm định trong ngày — Lần 3=[ ]; Ghi chú=(trống trong bản gốc)
- Hàng 2: Danh mục=2. Hồ sơ kiểm định; Lần kiểm định trong ngày — Lần 1=(trống trong bản gốc); Lần kiểm định trong ngày — Lần 2=(trống trong bản gốc); Lần kiểm định trong ngày — Lần 3=(trống trong bản gốc); Ghi chú=(trống trong bản gốc)
- Hàng không đánh số 11 (Số phiếu kiểm định): Danh mục=Số phiếu kiểm định; Lần kiểm định trong ngày — Lần 1=(trống trong bản gốc); Lần kiểm định trong ngày — Lần 2=(trống trong bản gốc); Lần kiểm định trong ngày — Lần 3=(trống trong bản gốc); Ghi chú=(trống trong bản gốc)
- Hàng không đánh số 12 (Số quản lý hồ sơ phương tiện): Danh mục=Số quản lý hồ sơ phương tiện; Lần kiểm định trong ngày — Lần 1=(trống trong bản gốc); Lần kiểm định trong ngày — Lần 2=(trống trong bản gốc); Lần kiểm định trong ngày — Lần 3=(trống trong bản gốc); Ghi chú=(trống trong bản gốc)

**Thao tác parser:** append_row=14

### B. Semantic facts dự kiến dùng cho embedding

- **TT-47-2024-BGTVT::p39::t1::Giấy tờ về đăng ký xe** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 39–39: Hàng Giấy tờ về đăng ký xe xác định Giấy tờ về đăng ký xe; Lần kiểm định trong ngày — Lần 1: [ ]; Lần kiểm định trong ngày — Lần 2: [ ]; Lần kiểm định trong ngày — Lần 3: [ ] .
  - Nguồn: trang 39; hàng Giấy tờ về đăng ký xe; ô nguồn: Danh mục=Giấy tờ về đăng ký xe; Lần kiểm định trong ngày — Lần 1=[ ]; Lần kiểm định trong ngày — Lần 2=[ ]; Lần kiểm định trong ngày — Lần 3=[ ]; confidence=0.92
- **TT-47-2024-BGTVT::p39::t1::Bản chính Chứng nhận đăng ký xe tạm thời** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 39–39: Hàng Bản chính Chứng nhận đăng ký xe tạm thời xác định Bản chính Chứng nhận đăng ký xe tạm thời; Lần kiểm định trong ngày — Lần 1: [ ]; Lần kiểm định trong ngày — Lần 2: [ ]; Lần kiểm định trong ngày — Lần 3: [ ] .
  - Nguồn: trang 39; hàng Bản chính Chứng nhận đăng ký xe tạm thời; ô nguồn: Danh mục=Bản chính Chứng nhận đăng ký xe tạm thời; Lần kiểm định trong ngày — Lần 1=[ ]; Lần kiểm định trong ngày — Lần 2=[ ]; Lần kiểm định trong ngày — Lần 3=[ ]; confidence=0.92
- **TT-47-2024-BGTVT::p39::t1::Bản chà số khung, số động cơ** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 39–39: Hàng Bản chà số khung, số động cơ xác định Bản chà số khung, số động cơ; Lần kiểm định trong ngày — Lần 1: [ ]; Lần kiểm định trong ngày — Lần 2: [ ]; Lần kiểm định trong ngày — Lần 3: [ ] .
  - Nguồn: trang 39; hàng Bản chà số khung, số động cơ; ô nguồn: Danh mục=Bản chà số khung, số động cơ; Lần kiểm định trong ngày — Lần 1=[ ]; Lần kiểm định trong ngày — Lần 2=[ ]; Lần kiểm định trong ngày — Lần 3=[ ]; confidence=0.92
- **TT-47-2024-BGTVT::p39::t1::Bản sao Phiếu kiểm tra chất lượng xuất xưởng** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 39–39: Hàng Bản sao Phiếu kiểm tra chất lượng xuất xưởng xác định Bản sao Phiếu kiểm tra chất lượng xuất xưởng; Lần kiểm định trong ngày — Lần 1: [ ]; Lần kiểm định trong ngày — Lần 2: [ ]; Lần kiểm định trong ngày — Lần 3: [ ] .
  - Nguồn: trang 39; hàng Bản sao Phiếu kiểm tra chất lượng xuất xưởng; ô nguồn: Danh mục=Bản sao Phiếu kiểm tra chất lượng xuất xưởng; Lần kiểm định trong ngày — Lần 1=[ ]; Lần kiểm định trong ngày — Lần 2=[ ]; Lần kiểm định trong ngày — Lần 3=[ ]; confidence=0.92
- **TT-47-2024-BGTVT::p39::t1::Văn bản đề nghị kiểm định ATKT và BVMT xe cơ giới chạy rà trước khi thử nghiệm khí thải** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 39–39: Hàng Văn bản đề nghị kiểm định ATKT và BVMT xe cơ giới chạy rà trước khi thử nghiệm khí thải xác định Văn bản đề nghị kiểm định ATKT và BVMT xe cơ giới chạy rà trước khi thử nghiệm khí thải; Lần kiểm định trong ngày — Lần 1: [ ]; Lần kiểm định trong ngày — Lần 2: [ ]; Lần kiểm định trong ngày — Lần 3: [ ] .
  - Nguồn: trang 39; hàng Văn bản đề nghị kiểm định ATKT và BVMT xe cơ giới chạy rà trước khi thử nghiệm khí thải; ô nguồn: Danh mục=Văn bản đề nghị kiểm định ATKT và BVMT xe cơ giới chạy rà trước khi thử nghiệm khí thải; Lần kiểm định trong ngày — Lần 1=[ ]; Lần kiểm định trong ngày — Lần 2=[ ]; Lần kiểm định trong ngày — Lần 3=[ ]; confidence=0.92
- **TT-47-2024-BGTVT::p39::t1::Đơn đề nghị cấp lại GCN kiểm định, tem kiểm định** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 39–39: Hàng Đơn đề nghị cấp lại GCN kiểm định, tem kiểm định xác định Đơn đề nghị cấp lại GCN kiểm định, tem kiểm định; Lần kiểm định trong ngày — Lần 1: [ ]; Lần kiểm định trong ngày — Lần 2: [ ]; Lần kiểm định trong ngày — Lần 3: [ ] .
  - Nguồn: trang 39; hàng Đơn đề nghị cấp lại GCN kiểm định, tem kiểm định; ô nguồn: Danh mục=Đơn đề nghị cấp lại GCN kiểm định, tem kiểm định; Lần kiểm định trong ngày — Lần 1=[ ]; Lần kiểm định trong ngày — Lần 2=[ ]; Lần kiểm định trong ngày — Lần 3=[ ]; confidence=0.92
- **TT-47-2024-BGTVT::p39::t1::Bản chính Giấy chứng nhận cải tạo** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 39–39: Hàng Bản chính Giấy chứng nhận cải tạo xác định Bản chính Giấy chứng nhận cải tạo; Lần kiểm định trong ngày — Lần 1: [ ]; Lần kiểm định trong ngày — Lần 2: [ ]; Lần kiểm định trong ngày — Lần 3: [ ] .
  - Nguồn: trang 39; hàng Bản chính Giấy chứng nhận cải tạo; ô nguồn: Danh mục=Bản chính Giấy chứng nhận cải tạo; Lần kiểm định trong ngày — Lần 1=[ ]; Lần kiểm định trong ngày — Lần 2=[ ]; Lần kiểm định trong ngày — Lần 3=[ ]; confidence=0.92
- **TT-47-2024-BGTVT::p39::t1::GCN kết quả kiểm định còn hiệu lực đối với thiết bị nâng, xi téc** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 39–39: Hàng GCN kết quả kiểm định còn hiệu lực đối với thiết bị nâng, xi téc xác định GCN kết quả kiểm định còn hiệu lực đối với thiết bị nâng, xi téc; Lần kiểm định trong ngày — Lần 1: [ ]; Lần kiểm định trong ngày — Lần 2: [ ]; Lần kiểm định trong ngày — Lần 3: [ ] .
  - Nguồn: trang 39; hàng GCN kết quả kiểm định còn hiệu lực đối với thiết bị nâng, xi téc; ô nguồn: Danh mục=GCN kết quả kiểm định còn hiệu lực đối với thiết bị nâng, xi téc; Lần kiểm định trong ngày — Lần 1=[ ]; Lần kiểm định trong ngày — Lần 2=[ ]; Lần kiểm định trong ngày — Lần 3=[ ]; confidence=0.92
- **TT-47-2024-BGTVT::p39::t1::Văn bản đề nghị kiểm định ngoài cơ sở đăng kiểm** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 39–39: Hàng Văn bản đề nghị kiểm định ngoài cơ sở đăng kiểm xác định Văn bản đề nghị kiểm định ngoài cơ sở đăng kiểm; Lần kiểm định trong ngày — Lần 1: [ ]; Lần kiểm định trong ngày — Lần 2: [ ]; Lần kiểm định trong ngày — Lần 3: [ ] .
  - Nguồn: trang 39; hàng Văn bản đề nghị kiểm định ngoài cơ sở đăng kiểm; ô nguồn: Danh mục=Văn bản đề nghị kiểm định ngoài cơ sở đăng kiểm; Lần kiểm định trong ngày — Lần 1=[ ]; Lần kiểm định trong ngày — Lần 2=[ ]; Lần kiểm định trong ngày — Lần 3=[ ]; confidence=0.92
- **TT-47-2024-BGTVT::p39::t1::Số phiếu kiểm định** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 39–39: Hàng Số phiếu kiểm định của biểu mẫu có trường Số phiếu kiểm định; các giá trị chi tiết chưa được điền.
  - Nguồn: trang 39; hàng Số phiếu kiểm định; ô nguồn: Danh mục=Số phiếu kiểm định; confidence=0.92
- **TT-47-2024-BGTVT::p39::t1::Số quản lý hồ sơ phương tiện** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 39–39: Hàng Số quản lý hồ sơ phương tiện của biểu mẫu có trường Số quản lý hồ sơ phương tiện; các giá trị chi tiết chưa được điền.
  - Nguồn: trang 39; hàng Số quản lý hồ sơ phương tiện; ô nguồn: Danh mục=Số quản lý hồ sơ phương tiện; confidence=0.92

### C. Checklist review

- [ ] Header/cột được nhận diện đúng
- [ ] Từng hàng, thứ tự và nội dung khớp PDF
- [ ] Merged cell/hàng tiếp nối giữa các trang đúng
- [ ] Số, đơn vị, ký hiệu, `x`, `---`, ô trống đúng nghĩa
- [ ] Không có fact thừa hoặc mất fact
- [ ] Có thể truy ngược fact về đúng trang/hàng/ô nguồn
- **Kết luận:** `PASS` / `FIX`
- **Ghi chú:**


---

## 13. TT-47-2024-BGTVT::p43-44::t1

- **Văn bản:** `TT-47-2024-BGTVT`
- **Trang PDF:** `43–44`
- **Loại/mode:** `generic_table` / `header`
- **Trạng thái:** `needs_semantic_review`
- **Source hash:** `sha256:e9d4b704e0714523c6ca16a3b4da9b022ab8dcad8f0a306f896330c20e9b8a31`
- **Vùng nguồn:** p.43, candidate #1, bbox=[63.84, 528.24, 559.8, 769.2]; p.44, candidate #1, bbox=[63.84, 56.88, 559.8, 589.44]

### A. Bảng chuẩn hóa để đối chiếu PDF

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

### A2. Dòng semantic (cột → giá trị)

> Mỗi hàng được viết lại theo dạng `tên cột=giá trị`; ô trống được giữ nguyên dưới dạng `(trống trong bản gốc)`. Dòng tiêu đề lặp bị bỏ qua, còn dòng nhóm/merged vẫn giữ để đối chiếu bố cục.

- Cột chuẩn: TT; Loại phương tiện; Chu kỳ (tháng) — Chu kỳ đầu (1); Chu kỳ (tháng) — Chu kỳ định kỳ (2)
- Dòng bố cục/nhóm: TT=TT; Loại phương tiện=Loại phương tiện; Chu kỳ (tháng) — Chu kỳ đầu (1)=Chu kỳ (tháng)
- Dòng bố cục/nhóm: Chu kỳ (tháng) — Chu kỳ đầu (1)=Chu kỳ đầu (1); Chu kỳ (tháng) — Chu kỳ định kỳ (2)=Chu kỳ định kỳ (2)
- Hàng 1: TT=1. Ô tô chở người đến 08 chỗ (không kể chỗ của người của lái xe) không kinh doanh vận tải; Loại phương tiện=(trống trong bản gốc); Chu kỳ (tháng) — Chu kỳ đầu (1)=36; Chu kỳ (tháng) — Chu kỳ định kỳ (2)=(trống trong bản gốc)
- Hàng 1.1: TT=1.1; Loại phương tiện=Thời gian sản xuất đến 07 năm; Chu kỳ (tháng) — Chu kỳ đầu (1)=(trống trong bản gốc); Chu kỳ (tháng) — Chu kỳ định kỳ (2)=24
- Hàng 1.2: TT=1.2; Loại phương tiện=Thời gian sản xuất trên 07 năm đến 20 năm; Chu kỳ (tháng) — Chu kỳ đầu (1)=(trống trong bản gốc); Chu kỳ (tháng) — Chu kỳ định kỳ (2)=12
- Hàng 1.3: TT=1.3; Loại phương tiện=Thời gian sản xuất trên 20 năm; Chu kỳ (tháng) — Chu kỳ đầu (1)=(trống trong bản gốc); Chu kỳ (tháng) — Chu kỳ định kỳ (2)=06
- Hàng 2: TT=2. Ô tô chở người các loại đến 08 chỗ (không kể chỗ của người của lái xe) có kinh doanh vận tải; Loại phương tiện=(trống trong bản gốc); Chu kỳ (tháng) — Chu kỳ đầu (1)=24; Chu kỳ (tháng) — Chu kỳ định kỳ (2)=(trống trong bản gốc)
- Hàng 2.1: TT=2.1; Loại phương tiện=Thời gian sản xuất đến 05 năm; Chu kỳ (tháng) — Chu kỳ đầu (1)=(trống trong bản gốc); Chu kỳ (tháng) — Chu kỳ định kỳ (2)=12
- Hàng 2.2: TT=2.2; Loại phương tiện=Thời gian sản xuất trên 05 năm; Chu kỳ (tháng) — Chu kỳ đầu (1)=(trống trong bản gốc); Chu kỳ (tháng) — Chu kỳ định kỳ (2)=06
- Hàng 2.3: TT=2.3; Loại phương tiện=Có cải tạo (3); Chu kỳ (tháng) — Chu kỳ đầu (1)=12; Chu kỳ (tháng) — Chu kỳ định kỳ (2)=06
- Hàng 3: TT=3. Ô tô chở người các loại trên 08 chỗ (không kể chỗ của người của lái xe) và ô tô chở người chuyên dùng; Loại phương tiện=(trống trong bản gốc); Chu kỳ (tháng) — Chu kỳ đầu (1)=24; Chu kỳ (tháng) — Chu kỳ định kỳ (2)=(trống trong bản gốc)
- Hàng 3.1: TT=3.1; Loại phương tiện=Thời gian sản xuất đến 05 năm; Chu kỳ (tháng) — Chu kỳ đầu (1)=(trống trong bản gốc); Chu kỳ (tháng) — Chu kỳ định kỳ (2)=12
- Hàng 3.2: TT=3.2; Loại phương tiện=Thời gian sản xuất trên 05 năm; Chu kỳ (tháng) — Chu kỳ đầu (1)=(trống trong bản gốc); Chu kỳ (tháng) — Chu kỳ định kỳ (2)=06
- Hàng 3.3: TT=3.3; Loại phương tiện=Có cải tạo (3); Chu kỳ (tháng) — Chu kỳ đầu (1)=12; Chu kỳ (tháng) — Chu kỳ định kỳ (2)=06
- Hàng 3.4: TT=3.4; Loại phương tiện=Ô tô chở người các loại trên 08 chỗ (không kể chỗ của người của lái xe), đã sản xuất từ 15 năm trở lên (kể cả ô tô chở người trên 08 chỗ (không kể chỗ của người của lái xe) đã cải tạo thành ô tô chở người đến 08 chỗ (không kể chỗ của người của lái xe)); Chu kỳ (tháng) — Chu kỳ đầu (1)=(trống trong bản gốc); Chu kỳ (tháng) — Chu kỳ định kỳ (2)=03
- Hàng 4: TT=4. Ô tô tải các loại, ô tô chuyên dùng, ô tô đầu kéo, rơ moóc, sơmi rơ moóc; Loại phương tiện=(trống trong bản gốc); Chu kỳ (tháng) — Chu kỳ đầu (1)=24; Chu kỳ (tháng) — Chu kỳ định kỳ (2)=(trống trong bản gốc)
- Hàng 4.1: TT=4.1; Loại phương tiện=Ô tô tải các loại, ô tô chuyên dùng, ô tô đầu kéo có thời gian sản xuất đến 07 năm; rơ moóc, sơmi rơ moóc có thời gian sản xuất đến 12 năm; Chu kỳ (tháng) — Chu kỳ đầu (1)=(trống trong bản gốc); Chu kỳ (tháng) — Chu kỳ định kỳ (2)=12
- Hàng 4.2: TT=4.2; Loại phương tiện=Ô tô tải các loại, ô tô chuyên dùng, ô tô đầu kéo có thời gian sản xuất trên 07 năm; rơ moóc, sơmi rơ moóc có thời gian sản xuất trên 12 năm; Chu kỳ (tháng) — Chu kỳ đầu (1)=(trống trong bản gốc); Chu kỳ (tháng) — Chu kỳ định kỳ (2)=06
- Hàng 4.3: TT=4.3; Loại phương tiện=Có cải tạo (3); Chu kỳ (tháng) — Chu kỳ đầu (1)=12; Chu kỳ (tháng) — Chu kỳ định kỳ (2)=06
- Hàng 5: TT=5. Xe chở người bốn bánh có gắn động cơ; Loại phương tiện=(trống trong bản gốc); Chu kỳ (tháng) — Chu kỳ đầu (1)=18; Chu kỳ (tháng) — Chu kỳ định kỳ (2)=12
- Hàng 6: TT=6. Xe chở hàng bốn bánh có gắn động cơ; Loại phương tiện=(trống trong bản gốc); Chu kỳ (tháng) — Chu kỳ đầu (1)=12; Chu kỳ (tháng) — Chu kỳ định kỳ (2)=06
- Hàng 7: TT=7. Xe máy chuyên dùng; Loại phương tiện=(trống trong bản gốc); Chu kỳ (tháng) — Chu kỳ đầu (1)=18; Chu kỳ (tháng) — Chu kỳ định kỳ (2)=12
- Hàng 8: TT=8. Xe mô tô, xe gắn máy; Loại phương tiện=(trống trong bản gốc); Chu kỳ (tháng) — Chu kỳ đầu (1)=Chu kỳ kiểm định (tháng); Chu kỳ (tháng) — Chu kỳ định kỳ (2)=(trống trong bản gốc)
- Hàng 8.1: TT=8.1; Loại phương tiện=Thời gian sản xuất đến 05 năm; Chu kỳ (tháng) — Chu kỳ đầu (1)=60 (4); Chu kỳ (tháng) — Chu kỳ định kỳ (2)=(trống trong bản gốc)
- Hàng 8.2: TT=8.2; Loại phương tiện=Thời gian sản xuất trên 05 năm đến 12 năm; Chu kỳ (tháng) — Chu kỳ đầu (1)=24; Chu kỳ (tháng) — Chu kỳ định kỳ (2)=(trống trong bản gốc)
- Hàng 8.3: TT=8.3; Loại phương tiện=Thời gian sản xuất trên 12 năm; Chu kỳ (tháng) — Chu kỳ đầu (1)=12; Chu kỳ (tháng) — Chu kỳ định kỳ (2)=(trống trong bản gốc)

**Thao tác parser:** append_row=25

### B. Semantic facts dự kiến dùng cho embedding

- **TT-47-2024-BGTVT::p43-44::t1::1. Ô tô chở người đến 08 chỗ (không kể chỗ của người của lái xe) không kinh doanh vận tải** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 1. Ô tô chở người đến 08 chỗ (không kể chỗ của người của lái xe) không kinh doanh vận tải xác định 1. Ô tô chở người đến 08 chỗ (không kể chỗ của người của lái xe) không kinh doanh vận tải; Chu kỳ (tháng) — Chu kỳ đầu (1): 36.
  - Nguồn: trang 43–44; hàng 1. Ô tô chở người đến 08 chỗ (không kể chỗ của người của lái xe) không kinh doanh vận tải; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1)=36; TT=1. Ô tô chở người đến 08 chỗ (không kể chỗ của người của lái xe) không kinh doanh vận tải; confidence=0.92
- **TT-47-2024-BGTVT::p43-44::t1::1.1** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 1.1 xác định Thời gian sản xuất đến 07 năm; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 24.
  - Nguồn: trang 43–44; hàng 1.1; ô nguồn: Chu kỳ (tháng) — Chu kỳ định kỳ (2)=24; Loại phương tiện=Thời gian sản xuất đến 07 năm; TT=1.1; confidence=0.92
- **TT-47-2024-BGTVT::p43-44::t1::1.2** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 1.2 xác định Thời gian sản xuất trên 07 năm đến 20 năm; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 12.
  - Nguồn: trang 43–44; hàng 1.2; ô nguồn: Chu kỳ (tháng) — Chu kỳ định kỳ (2)=12; Loại phương tiện=Thời gian sản xuất trên 07 năm đến 20 năm; TT=1.2; confidence=0.92
- **TT-47-2024-BGTVT::p43-44::t1::1.3** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 1.3 xác định Thời gian sản xuất trên 20 năm; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 06.
  - Nguồn: trang 43–44; hàng 1.3; ô nguồn: Chu kỳ (tháng) — Chu kỳ định kỳ (2)=06; Loại phương tiện=Thời gian sản xuất trên 20 năm; TT=1.3; confidence=0.92
- **TT-47-2024-BGTVT::p43-44::t1::2. Ô tô chở người các loại đến 08 chỗ (không kể chỗ của người của lái xe) có kinh doanh vận tải** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 2. Ô tô chở người các loại đến 08 chỗ (không kể chỗ của người của lái xe) có kinh doanh vận tải xác định 2. Ô tô chở người các loại đến 08 chỗ (không kể chỗ của người của lái xe) có kinh doanh vận tải; Chu kỳ (tháng) — Chu kỳ đầu (1): 24.
  - Nguồn: trang 43–44; hàng 2. Ô tô chở người các loại đến 08 chỗ (không kể chỗ của người của lái xe) có kinh doanh vận tải; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1)=24; TT=2. Ô tô chở người các loại đến 08 chỗ (không kể chỗ của người của lái xe) có kinh doanh vận tải; confidence=0.92
- **TT-47-2024-BGTVT::p43-44::t1::2.1** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 2.1 xác định Thời gian sản xuất đến 05 năm; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 12.
  - Nguồn: trang 43–44; hàng 2.1; ô nguồn: Chu kỳ (tháng) — Chu kỳ định kỳ (2)=12; Loại phương tiện=Thời gian sản xuất đến 05 năm; TT=2.1; confidence=0.92
- **TT-47-2024-BGTVT::p43-44::t1::2.2** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 2.2 xác định Thời gian sản xuất trên 05 năm; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 06.
  - Nguồn: trang 43–44; hàng 2.2; ô nguồn: Chu kỳ (tháng) — Chu kỳ định kỳ (2)=06; Loại phương tiện=Thời gian sản xuất trên 05 năm; TT=2.2; confidence=0.92
- **TT-47-2024-BGTVT::p43-44::t1::2.3** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 2.3 xác định Có cải tạo (3); Chu kỳ (tháng) — Chu kỳ đầu (1): 12; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 06.
  - Nguồn: trang 43–44; hàng 2.3; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1)=12; Chu kỳ (tháng) — Chu kỳ định kỳ (2)=06; Loại phương tiện=Có cải tạo (3); TT=2.3; confidence=0.92
- **TT-47-2024-BGTVT::p43-44::t1::3. Ô tô chở người các loại trên 08 chỗ (không kể chỗ của người của lái xe) và ô tô chở người chuyên dùng** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 3. Ô tô chở người các loại trên 08 chỗ (không kể chỗ của người của lái xe) và ô tô chở người chuyên dùng xác định 3. Ô tô chở người các loại trên 08 chỗ (không kể chỗ của người của lái xe) và ô tô chở người chuyên dùng; Chu kỳ (tháng) — Chu kỳ đầu (1): 24.
  - Nguồn: trang 43–44; hàng 3. Ô tô chở người các loại trên 08 chỗ (không kể chỗ của người của lái xe) và ô tô chở người chuyên dùng; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1)=24; TT=3. Ô tô chở người các loại trên 08 chỗ (không kể chỗ của người của lái xe) và ô tô chở người chuyên dùng; confidence=0.92
- **TT-47-2024-BGTVT::p43-44::t1::3.1** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 3.1 xác định Thời gian sản xuất đến 05 năm; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 12.
  - Nguồn: trang 43–44; hàng 3.1; ô nguồn: Chu kỳ (tháng) — Chu kỳ định kỳ (2)=12; Loại phương tiện=Thời gian sản xuất đến 05 năm; TT=3.1; confidence=0.92
- **TT-47-2024-BGTVT::p43-44::t1::3.2** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 3.2 xác định Thời gian sản xuất trên 05 năm; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 06.
  - Nguồn: trang 43–44; hàng 3.2; ô nguồn: Chu kỳ (tháng) — Chu kỳ định kỳ (2)=06; Loại phương tiện=Thời gian sản xuất trên 05 năm; TT=3.2; confidence=0.92
- **TT-47-2024-BGTVT::p43-44::t1::3.3** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 3.3 xác định Có cải tạo (3); Chu kỳ (tháng) — Chu kỳ đầu (1): 12; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 06.
  - Nguồn: trang 43–44; hàng 3.3; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1)=12; Chu kỳ (tháng) — Chu kỳ định kỳ (2)=06; Loại phương tiện=Có cải tạo (3); TT=3.3; confidence=0.92
- **TT-47-2024-BGTVT::p43-44::t1::3.4** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 3.4 xác định Ô tô chở người các loại trên 08 chỗ (không kể chỗ của người của lái xe), đã sản xuất từ 15 năm trở lên (kể cả ô tô chở người trên 08 chỗ (không kể chỗ của người của lái xe) đã cải tạo thành ô tô chở người đến 08 chỗ (không kể chỗ của người của lái xe)); Chu kỳ (tháng) — Chu kỳ định kỳ (2): 03.
  - Nguồn: trang 43–44; hàng 3.4; ô nguồn: Chu kỳ (tháng) — Chu kỳ định kỳ (2)=03; Loại phương tiện=Ô tô chở người các loại trên 08 chỗ (không kể chỗ của người của lái xe), đã sản xuất từ 15 năm trở lên (kể cả ô tô chở người trên 08 chỗ (không kể chỗ của người của lái xe) đã cải tạo thành ô tô chở người đến 08 chỗ (không kể chỗ của người của lái xe)); TT=3.4; confidence=0.92
- **TT-47-2024-BGTVT::p43-44::t1::4. Ô tô tải các loại, ô tô chuyên dùng, ô tô đầu kéo, rơ moóc, sơmi rơ moóc** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 4. Ô tô tải các loại, ô tô chuyên dùng, ô tô đầu kéo, rơ moóc, sơmi rơ moóc xác định 4. Ô tô tải các loại, ô tô chuyên dùng, ô tô đầu kéo, rơ moóc, sơmi rơ moóc; Chu kỳ (tháng) — Chu kỳ đầu (1): 24.
  - Nguồn: trang 43–44; hàng 4. Ô tô tải các loại, ô tô chuyên dùng, ô tô đầu kéo, rơ moóc, sơmi rơ moóc; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1)=24; TT=4. Ô tô tải các loại, ô tô chuyên dùng, ô tô đầu kéo, rơ moóc, sơmi rơ moóc; confidence=0.92
- **TT-47-2024-BGTVT::p43-44::t1::4.1** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 4.1 xác định Ô tô tải các loại, ô tô chuyên dùng, ô tô đầu kéo có thời gian sản xuất đến 07 năm; rơ moóc, sơmi rơ moóc có thời gian sản xuất đến 12 năm; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 12.
  - Nguồn: trang 43–44; hàng 4.1; ô nguồn: Chu kỳ (tháng) — Chu kỳ định kỳ (2)=12; Loại phương tiện=Ô tô tải các loại, ô tô chuyên dùng, ô tô đầu kéo có thời gian sản xuất đến 07 năm; rơ moóc, sơmi rơ moóc có thời gian sản xuất đến 12 năm; TT=4.1; confidence=0.92
- **TT-47-2024-BGTVT::p43-44::t1::4.2** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 4.2 xác định Ô tô tải các loại, ô tô chuyên dùng, ô tô đầu kéo có thời gian sản xuất trên 07 năm; rơ moóc, sơmi rơ moóc có thời gian sản xuất trên 12 năm; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 06.
  - Nguồn: trang 43–44; hàng 4.2; ô nguồn: Chu kỳ (tháng) — Chu kỳ định kỳ (2)=06; Loại phương tiện=Ô tô tải các loại, ô tô chuyên dùng, ô tô đầu kéo có thời gian sản xuất trên 07 năm; rơ moóc, sơmi rơ moóc có thời gian sản xuất trên 12 năm; TT=4.2; confidence=0.92
- **TT-47-2024-BGTVT::p43-44::t1::4.3** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 4.3 xác định Có cải tạo (3); Chu kỳ (tháng) — Chu kỳ đầu (1): 12; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 06.
  - Nguồn: trang 43–44; hàng 4.3; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1)=12; Chu kỳ (tháng) — Chu kỳ định kỳ (2)=06; Loại phương tiện=Có cải tạo (3); TT=4.3; confidence=0.92
- **TT-47-2024-BGTVT::p43-44::t1::5. Xe chở người bốn bánh có gắn động cơ** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 5. Xe chở người bốn bánh có gắn động cơ xác định 5. Xe chở người bốn bánh có gắn động cơ; Chu kỳ (tháng) — Chu kỳ đầu (1): 18; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 12.
  - Nguồn: trang 43–44; hàng 5. Xe chở người bốn bánh có gắn động cơ; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1)=18; Chu kỳ (tháng) — Chu kỳ định kỳ (2)=12; TT=5. Xe chở người bốn bánh có gắn động cơ; confidence=0.92
- **TT-47-2024-BGTVT::p43-44::t1::6. Xe chở hàng bốn bánh có gắn động cơ** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 6. Xe chở hàng bốn bánh có gắn động cơ xác định 6. Xe chở hàng bốn bánh có gắn động cơ; Chu kỳ (tháng) — Chu kỳ đầu (1): 12; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 06.
  - Nguồn: trang 43–44; hàng 6. Xe chở hàng bốn bánh có gắn động cơ; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1)=12; Chu kỳ (tháng) — Chu kỳ định kỳ (2)=06; TT=6. Xe chở hàng bốn bánh có gắn động cơ; confidence=0.92
- **TT-47-2024-BGTVT::p43-44::t1::7. Xe máy chuyên dùng** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 7. Xe máy chuyên dùng xác định 7. Xe máy chuyên dùng; Chu kỳ (tháng) — Chu kỳ đầu (1): 18; Chu kỳ (tháng) — Chu kỳ định kỳ (2): 12.
  - Nguồn: trang 43–44; hàng 7. Xe máy chuyên dùng; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1)=18; Chu kỳ (tháng) — Chu kỳ định kỳ (2)=12; TT=7. Xe máy chuyên dùng; confidence=0.92
- **TT-47-2024-BGTVT::p43-44::t1::8. Xe mô tô, xe gắn máy** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 8. Xe mô tô, xe gắn máy xác định 8. Xe mô tô, xe gắn máy; Chu kỳ (tháng) — Chu kỳ đầu (1): Chu kỳ kiểm định (tháng).
  - Nguồn: trang 43–44; hàng 8. Xe mô tô, xe gắn máy; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1)=Chu kỳ kiểm định (tháng); TT=8. Xe mô tô, xe gắn máy; confidence=0.92
- **TT-47-2024-BGTVT::p43-44::t1::8.1** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 8.1 xác định Thời gian sản xuất đến 05 năm; Chu kỳ (tháng) — Chu kỳ đầu (1): 60 (4).
  - Nguồn: trang 43–44; hàng 8.1; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1)=60 (4); Loại phương tiện=Thời gian sản xuất đến 05 năm; TT=8.1; confidence=0.92
- **TT-47-2024-BGTVT::p43-44::t1::8.2** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 8.2 xác định Thời gian sản xuất trên 05 năm đến 12 năm; Chu kỳ (tháng) — Chu kỳ đầu (1): 24.
  - Nguồn: trang 43–44; hàng 8.2; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1)=24; Loại phương tiện=Thời gian sản xuất trên 05 năm đến 12 năm; TT=8.2; confidence=0.92
- **TT-47-2024-BGTVT::p43-44::t1::8.3** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 43–44: Hàng 8.3 xác định Thời gian sản xuất trên 12 năm; Chu kỳ (tháng) — Chu kỳ đầu (1): 12.
  - Nguồn: trang 43–44; hàng 8.3; ô nguồn: Chu kỳ (tháng) — Chu kỳ đầu (1)=12; Loại phương tiện=Thời gian sản xuất trên 12 năm; TT=8.3; confidence=0.92

### C. Checklist review

- [ ] Header/cột được nhận diện đúng
- [ ] Từng hàng, thứ tự và nội dung khớp PDF
- [ ] Merged cell/hàng tiếp nối giữa các trang đúng
- [ ] Số, đơn vị, ký hiệu, `x`, `---`, ô trống đúng nghĩa
- [ ] Không có fact thừa hoặc mất fact
- [ ] Có thể truy ngược fact về đúng trang/hàng/ô nguồn
- **Kết luận:** `PASS` / `FIX`
- **Ghi chú:**


---

## 14. TT-47-2024-BGTVT::p49::t1

- **Văn bản:** `TT-47-2024-BGTVT`
- **Trang PDF:** `49`
- **Loại/mode:** `form_schema` / `form`
- **Trạng thái:** `needs_semantic_review`
- **Source hash:** `sha256:0c6cb10b43833d2dd24e379ed82a42fb4bcc1133a799330d34f4e24760ecff24`
- **Vùng nguồn:** p.49, candidate #1, bbox=[85.32, 162.36, 538.44, 343.8]

### A. Bảng chuẩn hóa để đối chiếu PDF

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

### A2. Dòng semantic (cột → giá trị)

> Mỗi hàng được viết lại theo dạng `tên cột=giá trị`; ô trống được giữ nguyên dưới dạng `(trống trong bản gốc)`. Dòng tiêu đề lặp bị bỏ qua, còn dòng nhóm/merged vẫn giữ để đối chiếu bố cục.

- Cột chuẩn: Trường/hạng mục; Giá trị
- Hàng không đánh số 1 (Cơ sở nhập khẩu:): Trường/hạng mục=Cơ sở nhập khẩu:; Giá trị=Điện thoại:
- Hàng không đánh số 2 (Địa chỉ:): Trường/hạng mục=Địa chỉ:; Giá trị=(trống trong bản gốc)
- Hàng không đánh số 3 (Loại phương tiện:): Trường/hạng mục=Loại phương tiện:; Giá trị=Mã số VIN:
- Hàng không đánh số 4 (Sử dụng năng lượng sạch, năng lượng xanh, thân thiện môi trường:): Trường/hạng mục=Sử dụng năng lượng sạch, năng lượng xanh, thân thiện môi trường:; Giá trị=[ ]
- Hàng không đánh số 5 (Cho phép tự động hóa:): Trường/hạng mục=Cho phép tự động hóa:; Giá trị=[ ] Một phần / [ ] Toàn phần
- Hàng không đánh số 6 (Nhãn hiệu/Tên thương mại:): Trường/hạng mục=Nhãn hiệu/Tên thương mại:; Giá trị=Mã kiểu loại:
- Hàng không đánh số 7 (Số khung:): Trường/hạng mục=Số khung:; Giá trị=Vị trí:
- Hàng không đánh số 8 (Số động cơ:): Trường/hạng mục=Số động cơ:; Giá trị=Vị trí:
- Hàng không đánh số 9 (Năm sản xuất:): Trường/hạng mục=Năm sản xuất:; Giá trị=Nước sản xuất:

**Thao tác parser:** append_row=8

### B. Semantic facts dự kiến dùng cho embedding

- **TT-47-2024-BGTVT::p49::t1::Cơ sở nhập khẩu:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Cơ sở nhập khẩu; Điện thoại; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 49; hàng Cơ sở nhập khẩu:; ô nguồn: Giá trị=Điện thoại:; Trường/hạng mục=Cơ sở nhập khẩu:; confidence=0.85
- **TT-47-2024-BGTVT::p49::t1::Địa chỉ:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Địa chỉ; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 49; hàng Địa chỉ:; ô nguồn: Trường/hạng mục=Địa chỉ:; confidence=0.85
- **TT-47-2024-BGTVT::p49::t1::Loại phương tiện:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Loại phương tiện; Mã số VIN; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 49; hàng Loại phương tiện:; ô nguồn: Giá trị=Mã số VIN:; Trường/hạng mục=Loại phương tiện:; confidence=0.85
- **TT-47-2024-BGTVT::p49::t1::Sử dụng năng lượng sạch, năng lượng xanh, thân thiện môi trường:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Sử dụng năng lượng sạch, năng lượng xanh, thân thiện môi trường; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 49; hàng Sử dụng năng lượng sạch, năng lượng xanh, thân thiện môi trường:; ô nguồn: Giá trị=[ ]; Trường/hạng mục=Sử dụng năng lượng sạch, năng lượng xanh, thân thiện môi trường:; confidence=0.85
- **TT-47-2024-BGTVT::p49::t1::Cho phép tự động hóa:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Cho phép tự động hóa; [ ] Một phần / [ ] Toàn phần; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 49; hàng Cho phép tự động hóa:; ô nguồn: Giá trị=[ ] Một phần / [ ] Toàn phần; Trường/hạng mục=Cho phép tự động hóa:; confidence=0.85
- **TT-47-2024-BGTVT::p49::t1::Nhãn hiệu/Tên thương mại:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Nhãn hiệu/Tên thương mại; Mã kiểu loại; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 49; hàng Nhãn hiệu/Tên thương mại:; ô nguồn: Giá trị=Mã kiểu loại:; Trường/hạng mục=Nhãn hiệu/Tên thương mại:; confidence=0.85
- **TT-47-2024-BGTVT::p49::t1::Số khung:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Số khung; Vị trí; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 49; hàng Số khung:; ô nguồn: Giá trị=Vị trí:; Trường/hạng mục=Số khung:; confidence=0.85
- **TT-47-2024-BGTVT::p49::t1::Số động cơ:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Số động cơ; Vị trí; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 49; hàng Số động cơ:; ô nguồn: Giá trị=Vị trí:; Trường/hạng mục=Số động cơ:; confidence=0.85
- **TT-47-2024-BGTVT::p49::t1::Năm sản xuất:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Năm sản xuất; Nước sản xuất; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 49; hàng Năm sản xuất:; ô nguồn: Giá trị=Nước sản xuất:; Trường/hạng mục=Năm sản xuất:; confidence=0.85

### C. Checklist review

- [ ] Header/cột được nhận diện đúng
- [ ] Từng hàng, thứ tự và nội dung khớp PDF
- [ ] Merged cell/hàng tiếp nối giữa các trang đúng
- [ ] Số, đơn vị, ký hiệu, `x`, `---`, ô trống đúng nghĩa
- [ ] Không có fact thừa hoặc mất fact
- [ ] Có thể truy ngược fact về đúng trang/hàng/ô nguồn
- **Kết luận:** `PASS` / `FIX`
- **Ghi chú:**


---

## 15. TT-47-2024-BGTVT::p49::t2

- **Văn bản:** `TT-47-2024-BGTVT`
- **Trang PDF:** `49`
- **Loại/mode:** `form_schema` / `form`
- **Trạng thái:** `needs_semantic_review`
- **Source hash:** `sha256:ce615ccbd4b47c57ed9e6191ce6ac3d3b3d839d16956ac96167514821b93e14a`
- **Vùng nguồn:** p.49, candidate #2, bbox=[85.32, 364.08, 538.44, 777.12]

### A. Bảng chuẩn hóa để đối chiếu PDF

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

### A2. Dòng semantic (cột → giá trị)

> Mỗi hàng được viết lại theo dạng `tên cột=giá trị`; ô trống được giữ nguyên dưới dạng `(trống trong bản gốc)`. Dòng tiêu đề lặp bị bỏ qua, còn dòng nhóm/merged vẫn giữ để đối chiếu bố cục.

- Cột chuẩn: Trường/hạng mục; Giá trị
- Hàng không đánh số 1 (Thông số kích thước, khối lượng cơ bản): Trường/hạng mục=Thông số kích thước, khối lượng cơ bản; Giá trị=(trống trong bản gốc)
- Hàng không đánh số 2 (Kích thước bao (DxRxC) (mm):): Trường/hạng mục=Kích thước bao (DxRxC) (mm):; Giá trị=(trống trong bản gốc)
- Hàng không đánh số 3 (Kích thước lòng/bao thùng xe/ bao ngoài xi téc (mm):): Trường/hạng mục=Kích thước lòng/bao thùng xe/ bao ngoài xi téc (mm):; Giá trị=(trống trong bản gốc)
- Hàng không đánh số 4 (Công thức bánh xe:): Trường/hạng mục=Công thức bánh xe:; Giá trị=Vết bánh xe (mm):
- Hàng không đánh số 5 (Khoảng cách trục (mm):): Trường/hạng mục=Khoảng cách trục (mm):; Giá trị=Số người cho phép chở (ngồi/đứng/nằm): (không bao gồm người lái)
- Hàng không đánh số 6 (Khối lượng bản thân (kg):): Trường/hạng mục=Khối lượng bản thân (kg):; Giá trị=Khối lượng kéo theo thiết kế/cho phép lớn nhất (kg): /
- Hàng không đánh số 7 (Khối lượng hàng chuyên chở theo thiết kế (kg):): Trường/hạng mục=Khối lượng hàng chuyên chở theo thiết kế (kg):; Giá trị=Khối lượng hàng chuyên chở cho phép lớn nhất (kg):
- Hàng không đánh số 8 (Khối lượng toàn bộ theo thiết kế (kg):): Trường/hạng mục=Khối lượng toàn bộ theo thiết kế (kg):; Giá trị=Khối lượng toàn bộ cho phép lớn nhất (kg):
- Hàng không đánh số 9 (Động cơ đốt trong): Trường/hạng mục=Động cơ đốt trong; Giá trị=(trống trong bản gốc)
- Hàng không đánh số 10 (Ký hiệu:): Trường/hạng mục=Ký hiệu:; Giá trị=Loại động cơ:
- Hàng không đánh số 11 (Loại nhiên liệu:): Trường/hạng mục=Loại nhiên liệu:; Giá trị=Thể tích làm việc (cm³):
- Hàng không đánh số 12 (Xe hybrid: [ ] Có sạc ngoài / [ ] Không có sạc ngoài): Trường/hạng mục=Xe hybrid: [ ] Có sạc ngoài / [ ] Không có sạc ngoài; Giá trị=Mô men xoắn lớn nhất/Tốc độ quay (N.m/rpm):
- Hàng không đánh số 13 (Công suất lớn nhất/Tốc độ quay (kW/rpm):): Trường/hạng mục=Công suất lớn nhất/Tốc độ quay (kW/rpm):; Giá trị=(trống trong bản gốc)
- Hàng không đánh số 14 (Động cơ điện): Trường/hạng mục=Động cơ điện; Giá trị=(trống trong bản gốc)
- Hàng không đánh số 15 (Ký hiệu:): Trường/hạng mục=Ký hiệu:; Giá trị=Loại động cơ:
- Hàng không đánh số 16 (Công suất lớn nhất của động cơ điện (kW):): Trường/hạng mục=Công suất lớn nhất của động cơ điện (kW):; Giá trị=Loại ắc quy/điện áp-dung lượng (V-kWh):
- Hàng không đánh số 17 (Hệ thống truyền lực): Trường/hạng mục=Hệ thống truyền lực; Giá trị=(trống trong bản gốc)
- Hàng không đánh số 18 (Kiểu ly hợp:): Trường/hạng mục=Kiểu ly hợp:; Giá trị=Dẫn động ly hợp:
- Hàng không đánh số 19 (Kiểu hộp số chính: Số cấp tiến:): Trường/hạng mục=Kiểu hộp số chính: Số cấp tiến:; Giá trị=Có hộp số phụ: Số cấp tiến:
- Hàng không đánh số 20 (Trục dẫn hướng:): Trường/hạng mục=Trục dẫn hướng:; Giá trị=Trục chủ động:

**Thao tác parser:** append_row=19

### B. Semantic facts dự kiến dùng cho embedding

- **TT-47-2024-BGTVT::p49::t2::Kích thước bao (DxRxC) (mm):** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Kích thước bao (DxRxC) (mm); giá trị cần điền hiện đang để trống.
  - Nguồn: trang 49; hàng Kích thước bao (DxRxC) (mm):; ô nguồn: Trường/hạng mục=Kích thước bao (DxRxC) (mm):; confidence=0.85
- **TT-47-2024-BGTVT::p49::t2::Kích thước lòng/bao thùng xe/ bao ngoài xi téc (mm):** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Kích thước lòng/bao thùng xe/ bao ngoài xi téc (mm); giá trị cần điền hiện đang để trống.
  - Nguồn: trang 49; hàng Kích thước lòng/bao thùng xe/ bao ngoài xi téc (mm):; ô nguồn: Trường/hạng mục=Kích thước lòng/bao thùng xe/ bao ngoài xi téc (mm):; confidence=0.85
- **TT-47-2024-BGTVT::p49::t2::Công thức bánh xe:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Công thức bánh xe; Vết bánh xe (mm); giá trị cần điền hiện đang để trống.
  - Nguồn: trang 49; hàng Công thức bánh xe:; ô nguồn: Giá trị=Vết bánh xe (mm):; Trường/hạng mục=Công thức bánh xe:; confidence=0.85
- **TT-47-2024-BGTVT::p49::t2::Khoảng cách trục (mm):** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Khoảng cách trục (mm); Số người cho phép chở (ngồi/đứng/nằm): (không bao gồm người lái); giá trị cần điền hiện đang để trống.
  - Nguồn: trang 49; hàng Khoảng cách trục (mm):; ô nguồn: Giá trị=Số người cho phép chở (ngồi/đứng/nằm): (không bao gồm người lái); Trường/hạng mục=Khoảng cách trục (mm):; confidence=0.85
- **TT-47-2024-BGTVT::p49::t2::Khối lượng bản thân (kg):** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Khối lượng bản thân (kg); Khối lượng kéo theo thiết kế/cho phép lớn nhất (kg): /; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 49; hàng Khối lượng bản thân (kg):; ô nguồn: Giá trị=Khối lượng kéo theo thiết kế/cho phép lớn nhất (kg): /; Trường/hạng mục=Khối lượng bản thân (kg):; confidence=0.85
- **TT-47-2024-BGTVT::p49::t2::Khối lượng hàng chuyên chở theo thiết kế (kg):** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Khối lượng hàng chuyên chở theo thiết kế (kg); Khối lượng hàng chuyên chở cho phép lớn nhất (kg); giá trị cần điền hiện đang để trống.
  - Nguồn: trang 49; hàng Khối lượng hàng chuyên chở theo thiết kế (kg):; ô nguồn: Giá trị=Khối lượng hàng chuyên chở cho phép lớn nhất (kg):; Trường/hạng mục=Khối lượng hàng chuyên chở theo thiết kế (kg):; confidence=0.85
- **TT-47-2024-BGTVT::p49::t2::Khối lượng toàn bộ theo thiết kế (kg):** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Khối lượng toàn bộ theo thiết kế (kg); Khối lượng toàn bộ cho phép lớn nhất (kg); giá trị cần điền hiện đang để trống.
  - Nguồn: trang 49; hàng Khối lượng toàn bộ theo thiết kế (kg):; ô nguồn: Giá trị=Khối lượng toàn bộ cho phép lớn nhất (kg):; Trường/hạng mục=Khối lượng toàn bộ theo thiết kế (kg):; confidence=0.85
- **TT-47-2024-BGTVT::p49::t2::Ký hiệu:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Ký hiệu; Loại động cơ; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 49; hàng Ký hiệu:; ô nguồn: Giá trị=Loại động cơ:; Trường/hạng mục=Ký hiệu:; confidence=0.85
- **TT-47-2024-BGTVT::p49::t2::Loại nhiên liệu:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Loại nhiên liệu; Thể tích làm việc (cm³); giá trị cần điền hiện đang để trống.
  - Nguồn: trang 49; hàng Loại nhiên liệu:; ô nguồn: Giá trị=Thể tích làm việc (cm³):; Trường/hạng mục=Loại nhiên liệu:; confidence=0.85
- **TT-47-2024-BGTVT::p49::t2::Xe hybrid: [ ] Có sạc ngoài / [ ] Không có sạc ngoài** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Xe hybrid: [ ] Có sạc ngoài / [ ] Không có sạc ngoài; Mô men xoắn lớn nhất/Tốc độ quay (N.m/rpm); giá trị cần điền hiện đang để trống.
  - Nguồn: trang 49; hàng Xe hybrid: [ ] Có sạc ngoài / [ ] Không có sạc ngoài; ô nguồn: Giá trị=Mô men xoắn lớn nhất/Tốc độ quay (N.m/rpm):; Trường/hạng mục=Xe hybrid: [ ] Có sạc ngoài / [ ] Không có sạc ngoài; confidence=0.85
- **TT-47-2024-BGTVT::p49::t2::Công suất lớn nhất/Tốc độ quay (kW/rpm):** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Công suất lớn nhất/Tốc độ quay (kW/rpm); giá trị cần điền hiện đang để trống.
  - Nguồn: trang 49; hàng Công suất lớn nhất/Tốc độ quay (kW/rpm):; ô nguồn: Trường/hạng mục=Công suất lớn nhất/Tốc độ quay (kW/rpm):; confidence=0.85
- **TT-47-2024-BGTVT::p49::t2::Ký hiệu:::n2** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Ký hiệu; Loại động cơ; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 49; hàng Ký hiệu:; ô nguồn: Giá trị=Loại động cơ:; Trường/hạng mục=Ký hiệu:; confidence=0.85
- **TT-47-2024-BGTVT::p49::t2::Công suất lớn nhất của động cơ điện (kW):** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Công suất lớn nhất của động cơ điện (kW); Loại ắc quy/điện áp-dung lượng (V-kWh); giá trị cần điền hiện đang để trống.
  - Nguồn: trang 49; hàng Công suất lớn nhất của động cơ điện (kW):; ô nguồn: Giá trị=Loại ắc quy/điện áp-dung lượng (V-kWh):; Trường/hạng mục=Công suất lớn nhất của động cơ điện (kW):; confidence=0.85
- **TT-47-2024-BGTVT::p49::t2::Kiểu ly hợp:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Kiểu ly hợp; Dẫn động ly hợp; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 49; hàng Kiểu ly hợp:; ô nguồn: Giá trị=Dẫn động ly hợp:; Trường/hạng mục=Kiểu ly hợp:; confidence=0.85
- **TT-47-2024-BGTVT::p49::t2::Kiểu hộp số chính: Số cấp tiến:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Kiểu hộp số chính: Số cấp tiến; Có hộp số phụ: Số cấp tiến; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 49; hàng Kiểu hộp số chính: Số cấp tiến:; ô nguồn: Giá trị=Có hộp số phụ: Số cấp tiến:; Trường/hạng mục=Kiểu hộp số chính: Số cấp tiến:; confidence=0.85
- **TT-47-2024-BGTVT::p49::t2::Trục dẫn hướng:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 49–49: Biểu mẫu có các trường: Trục dẫn hướng; Trục chủ động; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 49; hàng Trục dẫn hướng:; ô nguồn: Giá trị=Trục chủ động:; Trường/hạng mục=Trục dẫn hướng:; confidence=0.85

### C. Checklist review

- [ ] Header/cột được nhận diện đúng
- [ ] Từng hàng, thứ tự và nội dung khớp PDF
- [ ] Merged cell/hàng tiếp nối giữa các trang đúng
- [ ] Số, đơn vị, ký hiệu, `x`, `---`, ô trống đúng nghĩa
- [ ] Không có fact thừa hoặc mất fact
- [ ] Có thể truy ngược fact về đúng trang/hàng/ô nguồn
- **Kết luận:** `PASS` / `FIX`
- **Ghi chú:**


---

## 16. TT-47-2024-BGTVT::p50::t1

- **Văn bản:** `TT-47-2024-BGTVT`
- **Trang PDF:** `50`
- **Loại/mode:** `form_schema` / `form`
- **Trạng thái:** `needs_semantic_review`
- **Source hash:** `sha256:4b1aea3ec5762c9003be779cf21c10699e74814f9916b7089f80f77bef344a88`
- **Vùng nguồn:** p.50, candidate #1, bbox=[85.25, 56.88, 538.8, 245.04]

### A. Bảng chuẩn hóa để đối chiếu PDF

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

### A2. Dòng semantic (cột → giá trị)

> Mỗi hàng được viết lại theo dạng `tên cột=giá trị`; ô trống được giữ nguyên dưới dạng `(trống trong bản gốc)`. Dòng tiêu đề lặp bị bỏ qua, còn dòng nhóm/merged vẫn giữ để đối chiếu bố cục.

- Cột chuẩn: Mục; Hạng mục; Nội dung; Kết luận
- Hàng không đánh số 1 (Hệ thống lái): Mục=Hệ thống lái; Hạng mục=(trống trong bản gốc); Nội dung=(trống trong bản gốc); Kết luận=(trống trong bản gốc)
- Hàng không đánh số 2 (Kiểu cơ cấu lái:): Mục=Kiểu cơ cấu lái:; Hạng mục=(trống trong bản gốc); Nội dung=Kiểu dẫn động:; Kết luận=(trống trong bản gốc)
- Hàng không đánh số 3 (Hệ thống phanh): Mục=Hệ thống phanh; Hạng mục=(trống trong bản gốc); Nội dung=(trống trong bản gốc); Kết luận=(trống trong bản gốc)
- Hàng không đánh số 4 (Cơ cấu phanh: (trục 1, trục 2, …)): Mục=Cơ cấu phanh: (trục 1, trục 2, …); Hạng mục=(trống trong bản gốc); Nội dung=Kiểu dẫn động phanh chính:; Kết luận=(trống trong bản gốc)
- Hàng không đánh số 5 (Loại phanh đỗ:): Mục=Loại phanh đỗ:; Hạng mục=(trống trong bản gốc); Nội dung=Loại phanh bổ trợ:; Kết luận=(trống trong bản gốc)
- Hàng không đánh số 6 (Thông tin các trục): Mục=Thông tin các trục; Hạng mục=(trống trong bản gốc); Nội dung=(trống trong bản gốc); Kết luận=(trống trong bản gốc)
- Hàng không đánh số 7 (Kiểu treo): Mục=Kiểu treo; Hạng mục=Kiểu giảm chấn; Nội dung=Số lốp; Kết luận=Cỡ lốp
- Hàng không đánh số 8 (Thiết bị đặc trưng:): Mục=Thiết bị đặc trưng:; Hạng mục=(trống trong bản gốc); Nội dung=(trống trong bản gốc); Kết luận=(trống trong bản gốc)
- Hàng không đánh số 9 ((Mô tả thiết bị đặc trưng nếu có)): Mục=(Mô tả thiết bị đặc trưng nếu có); Hạng mục=(trống trong bản gốc); Nội dung=(trống trong bản gốc); Kết luận=(trống trong bản gốc)

**Thao tác parser:** append_row=8; drop_blank_layout_row=2

### B. Semantic facts dự kiến dùng cho embedding

- **TT-47-2024-BGTVT::p50::t1::Kiểu cơ cấu lái:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 50–50: Biểu mẫu có các trường: Kiểu cơ cấu lái; Kiểu dẫn động; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 50; hàng Kiểu cơ cấu lái:; ô nguồn: Mục=Kiểu cơ cấu lái:; Nội dung=Kiểu dẫn động:; confidence=0.85
- **TT-47-2024-BGTVT::p50::t1::Cơ cấu phanh: (trục 1, trục 2, …)** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 50–50: Biểu mẫu có các trường: Cơ cấu phanh: (trục 1, trục 2, …); Kiểu dẫn động phanh chính; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 50; hàng Cơ cấu phanh: (trục 1, trục 2, …); ô nguồn: Mục=Cơ cấu phanh: (trục 1, trục 2, …); Nội dung=Kiểu dẫn động phanh chính:; confidence=0.85
- **TT-47-2024-BGTVT::p50::t1::Loại phanh đỗ:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 50–50: Biểu mẫu có các trường: Loại phanh đỗ; Loại phanh bổ trợ; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 50; hàng Loại phanh đỗ:; ô nguồn: Mục=Loại phanh đỗ:; Nội dung=Loại phanh bổ trợ:; confidence=0.85
- **TT-47-2024-BGTVT::p50::t1::Kiểu treo** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 50–50: Biểu mẫu có các trường: Kiểu treo; Kiểu giảm chấn; Số lốp; Cỡ lốp; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 50; hàng Kiểu treo; ô nguồn: Hạng mục=Kiểu giảm chấn; Kết luận=Cỡ lốp; Mục=Kiểu treo; Nội dung=Số lốp; confidence=0.85
- **TT-47-2024-BGTVT::p50::t1::Thiết bị đặc trưng:** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 50–50: Biểu mẫu có các trường: Thiết bị đặc trưng; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 50; hàng Thiết bị đặc trưng:; ô nguồn: Mục=Thiết bị đặc trưng:; confidence=0.85

### C. Checklist review

- [ ] Header/cột được nhận diện đúng
- [ ] Từng hàng, thứ tự và nội dung khớp PDF
- [ ] Merged cell/hàng tiếp nối giữa các trang đúng
- [ ] Số, đơn vị, ký hiệu, `x`, `---`, ô trống đúng nghĩa
- [ ] Không có fact thừa hoặc mất fact
- [ ] Có thể truy ngược fact về đúng trang/hàng/ô nguồn
- **Kết luận:** `PASS` / `FIX`
- **Ghi chú:**


---

## 17. TT-47-2024-BGTVT::p50::t3

- **Văn bản:** `TT-47-2024-BGTVT`
- **Trang PDF:** `50`
- **Loại/mode:** `form_schema` / `form`
- **Trạng thái:** `needs_semantic_review`
- **Source hash:** `sha256:24a0357c811723ddebbea9bf653392b099ef8726fe323a87327a7a74a7bd0c3c`
- **Vùng nguồn:** p.50, candidate #3, bbox=[85.25, 621.72, 574.08, 753.84]

### A. Bảng chuẩn hóa để đối chiếu PDF

| Mục | Hạng mục | Nội dung | Kết luận |
| --- | --- | --- | --- |
| Đường kiểm tra phanh(1): ……………………………………………….….................. |  |  |  |
| Thời gian kiểm định: …………………………………………………………………. |  |  |  |
| Địa điểm kiểm định: …………………………………………………………………. |  |  |  |
|  |  |  | ……., ngày… tháng… năm .... Người đề nghị (ký và ghi rõ họ tên) |

### A2. Dòng semantic (cột → giá trị)

> Mỗi hàng được viết lại theo dạng `tên cột=giá trị`; ô trống được giữ nguyên dưới dạng `(trống trong bản gốc)`. Dòng tiêu đề lặp bị bỏ qua, còn dòng nhóm/merged vẫn giữ để đối chiếu bố cục.

- Cột chuẩn: Mục; Hạng mục; Nội dung; Kết luận
- Hàng không đánh số 1 (Đường kiểm tra phanh(1): ……………………………………………….…..................): Mục=Đường kiểm tra phanh(1): ……………………………………………….…..................; Hạng mục=(trống trong bản gốc); Nội dung=(trống trong bản gốc); Kết luận=(trống trong bản gốc)
- Hàng không đánh số 2 (Thời gian kiểm định: ………………………………………………………………….): Mục=Thời gian kiểm định: ………………………………………………………………….; Hạng mục=(trống trong bản gốc); Nội dung=(trống trong bản gốc); Kết luận=(trống trong bản gốc)
- Hàng không đánh số 3 (Địa điểm kiểm định: ………………………………………………………………….): Mục=Địa điểm kiểm định: ………………………………………………………………….; Hạng mục=(trống trong bản gốc); Nội dung=(trống trong bản gốc); Kết luận=(trống trong bản gốc)
- Dòng bố cục/nhóm: Kết luận=……., ngày… tháng… năm .... Người đề nghị (ký và ghi rõ họ tên)

**Thao tác parser:** append_row=3; drop_blank_layout_row=2

### B. Semantic facts dự kiến dùng cho embedding

- **TT-47-2024-BGTVT::p50::t3::Thời gian kiểm định: ………………………………………………………………….** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 50–50: Biểu mẫu có các trường: Thời gian kiểm định; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 50; hàng Thời gian kiểm định: ………………………………………………………………….; ô nguồn: Mục=Thời gian kiểm định: ………………………………………………………………….; confidence=0.85
- **TT-47-2024-BGTVT::p50::t3::Địa điểm kiểm định: ………………………………………………………………….** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 50–50: Biểu mẫu có các trường: Địa điểm kiểm định; giá trị cần điền hiện đang để trống.
  - Nguồn: trang 50; hàng Địa điểm kiểm định: ………………………………………………………………….; ô nguồn: Mục=Địa điểm kiểm định: ………………………………………………………………….; confidence=0.85

### C. Checklist review

- [ ] Header/cột được nhận diện đúng
- [ ] Từng hàng, thứ tự và nội dung khớp PDF
- [ ] Merged cell/hàng tiếp nối giữa các trang đúng
- [ ] Số, đơn vị, ký hiệu, `x`, `---`, ô trống đúng nghĩa
- [ ] Không có fact thừa hoặc mất fact
- [ ] Có thể truy ngược fact về đúng trang/hàng/ô nguồn
- **Kết luận:** `PASS` / `FIX`
- **Ghi chú:**


---

## 18. TT-47-2024-BGTVT::p52-53::t1

- **Văn bản:** `TT-47-2024-BGTVT`
- **Trang PDF:** `52–53`
- **Loại/mode:** `inspection_checklist_form` / ``
- **Trạng thái:** `verified_visual`
- **Source hash:** `sha256:73223e60c8dfedde06873d32fcec08c74bed34db081ec6fd98626ed250aa58a2`
- **Vùng nguồn:** p.53, candidate #1

### A. Bảng chuẩn hóa để đối chiếu PDF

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

### A2. Dòng semantic (cột → giá trị)

> Mỗi hàng được viết lại theo dạng `tên cột=giá trị`; ô trống được giữ nguyên dưới dạng `(trống trong bản gốc)`. Dòng tiêu đề lặp bị bỏ qua, còn dòng nhóm/merged vẫn giữ để đối chiếu bố cục.

- Cột chuẩn: TT; Hạng mục kiểm tra; Nội dung kiểm tra; Kết luận (1)
- Hàng I: TT=I. THÔNG SỐ KỸ THUẬT CỦA XE; Hạng mục kiểm tra=(trống trong bản gốc); Nội dung kiểm tra=(trống trong bản gốc); Kết luận (1)=(trống trong bản gốc)
- Hàng 1: TT=1; Hạng mục kiểm tra=Thông số kỹ thuật cơ bản; Nội dung kiểm tra=- Khối lượng bản thân - Kích thước bao (Dài x Rộng x Cao): Động cơ: - Ký hiệu/loại động cơ - Loại nhiên liệu; Kết luận (1)=(trống trong bản gốc)
- Hàng 2: TT=2; Hạng mục kiểm tra=Thông số kỹ thuật đặc trưng (2); Nội dung kiểm tra=(trống trong bản gốc); Kết luận (1)=(trống trong bản gốc)
- Hàng không đánh số 1 (II. KẾT QUẢ KIỂM TRA AN TOÀN KỸ THUẬT VÀ BẢO VỆ MÔI TRƯỜNG): TT=II. KẾT QUẢ KIỂM TRA AN TOÀN KỸ THUẬT VÀ BẢO VỆ MÔI TRƯỜNG; Hạng mục kiểm tra=(trống trong bản gốc); Nội dung kiểm tra=(trống trong bản gốc); Kết luận (1)=(trống trong bản gốc)
- Hàng 3: TT=3; Hạng mục kiểm tra=Yêu cầu chung; Nội dung kiểm tra=- Số khung, số động cơ; - Hình dáng, kích thước trọng lượng và kết cấu chung; - Thân vỏ, buồng lái; khung và sàn bệ chính.; Kết luận (1)=(trống trong bản gốc)
- Hàng 4: TT=4; Hạng mục kiểm tra=Động cơ và hệ thống truyền động; Nội dung kiểm tra=- Tình trạng chung, sự hoạt động; - Đối với hệ thống truyền động cơ khí (tình trạng hoạt động; ly hợp); - Đối với hệ thống truyền động thuỷ lực (tình trạng hoạt động; các bơm thuỷ lực, động cơ thuỷ lực; các bộ phận thuỷ lực; dầu thủy lực).; Kết luận (1)=(trống trong bản gốc)
- Hàng 5: TT=5; Hạng mục kiểm tra=Hệ thống di chuyển; Nội dung kiểm tra=- Tình trạng chung, sự hoạt động; - Hệ truyền lực di chuyển (các cụm, tổng thành của hệ truyền lực di chuyển; hệ truyền lực cơ khí/hệ truyền lực thuỷ lực); - Bánh xe (bánh lốp / bánh thép/bánh xích).; Kết luận (1)=(trống trong bản gốc)
- Hàng 6: TT=6; Hạng mục kiểm tra=Hệ thống lái và điều khiển; Nội dung kiểm tra=- Lái bằng vô lăng (vô lăng lái; trục lái; thanh và đòn dẫn động lái; hệ thống trợ lực lái thuỷ lực); - Lái bằng cần lái (cần lái thuỷ lực, hành trình tự do của tay nắm điều khiển cần lái); - Tình trạng hoạt động; lực điều khiển; các chi tiết của hệ thống điều khiển; các thiết bị chỉ thị; cơ cấu hạn chế hành trình.; Kết luận (1)=(trống trong bản gốc)
- Hàng 7: TT=7; Hạng mục kiểm tra=Hệ thống phanh(3); Nội dung kiểm tra=- Yêu cầu chung: dầu phanh hoặc khí nén; đường ống dẫn dầu phanh hoặc khí nén; cơ cấu điều khiển; hành trình bàn đạp phanh; bình chứa khí nén; lực điều khiển cơ cấu phanh; - Yêu cầu đối với đường thử phanh; - Yêu cầu đối với hiệu quả phanh.; Kết luận (1)=(trống trong bản gốc)
- Hàng 8: TT=8; Hạng mục kiểm tra=Hệ thống treo; Nội dung kiểm tra=- Sự lắp đặt và hoạt động.; Kết luận (1)=(trống trong bản gốc)
- Hàng 9: TT=9; Hạng mục kiểm tra=Hệ thống nhiên liệu; Nội dung kiểm tra=- Yêu cầu đối với hệ thống nhiên liệu xăng hoặc điêzen; - Yêu cầu đối với hệ thống nhiên liệu khí hóa lỏng (LPG), khí thiên nhiên nén (CNG).; Kết luận (1)=(trống trong bản gốc)
- Hàng 10: TT=10; Hạng mục kiểm tra=Hệ thống điện; Nội dung kiểm tra=- Tình trạng chung, sự lắp đặt.; Kết luận (1)=(trống trong bản gốc)
- Hàng 11: TT=11; Hạng mục kiểm tra=Khung và thân vỏ; Nội dung kiểm tra=- Tình trạng chung, sự lắp đặt.; Kết luận (1)=(trống trong bản gốc)
- Hàng 12: TT=12; Hạng mục kiểm tra=Ghế ngồi trong khoang người lái; Nội dung kiểm tra=- Sự lắp đặt, hoạt động.; Kết luận (1)=(trống trong bản gốc)
- Hàng 13: TT=13; Hạng mục kiểm tra=Hệ thống chiếu sáng và tín hiệu; Nội dung kiểm tra=- Đèn chiếu sáng phía trước(5); - Đèn tín hiệu; - Còi điện(5).; Kết luận (1)=(trống trong bản gốc)
- Hàng 14: TT=14; Hạng mục kiểm tra=Gương chiếu hậu, thiết bị quan sát; Nội dung kiểm tra=- Sự lắp đặt, hoạt động.; Kết luận (1)=(trống trong bản gốc)
- Hàng 15: TT=15; Hạng mục kiểm tra=Hệ thống gạt nước; Nội dung kiểm tra=- Tình trạng chung, sự hoạt động.; Kết luận (1)=(trống trong bản gốc)
- Hàng 16: TT=16; Hạng mục kiểm tra=Đồng hồ tốc độ; các đồng hồ đo khác (nếu có); Nội dung kiểm tra=- Sự hoạt động và hiển thị.; Kết luận (1)=(trống trong bản gốc)
- Hàng 17: TT=17; Hạng mục kiểm tra=Hệ thống công tác; Nội dung kiểm tra=- Tình trạng hoạt động, sự lắp đặt; kết cấu của hệ thống; định vị khi di chuyển.; Kết luận (1)=(trống trong bản gốc)
- Hàng 18: TT=18; Hạng mục kiểm tra=Quy định về bảo vệ môi trường(4)(5); Nội dung kiểm tra=- Đối với xe sử dụng động cơ cháy do nén; - Đối với xe sử dụng động cơ cháy cưỡng bức; - Tiếng ồn(5).; Kết luận (1)=(trống trong bản gốc)

**Hiệu chỉnh nhìn thấy/đã ghi nhận:**
- `"Đồi với"`

**Thao tác parser:** append_row=20; append_to_previous_row=3; drop_blank_layout_row=4

### B. Semantic facts dự kiến dùng cho embedding

- **TT-47-2024-BGTVT::p52-53::t1::1** — Trong Mẫu số 02, Phiếu kiểm định xe máy chuyên dùng: Mục kiểm tra số 1 là Thông số kỹ thuật cơ bản; nội dung kiểm tra gồm: - Khối lượng bản thân - Kích thước bao (Dài x Rộng x Cao): Động cơ: - Ký hiệu/loại động cơ - Loại nhiên liệu.
  - Nguồn: trang 52; hàng 1; ô nguồn: Hạng mục kiểm tra=Thông số kỹ thuật cơ bản; Nội dung kiểm tra=- Khối lượng bản thân - Kích thước bao (Dài x Rộng x Cao): Động cơ: - Ký hiệu/loại động cơ - Loại nhiên liệu; TT=1; confidence=1.0
- **TT-47-2024-BGTVT::p52-53::t1::2** — Trong Mẫu số 02, Phiếu kiểm định xe máy chuyên dùng: Mục kiểm tra số 2 là Thông số kỹ thuật đặc trưng (2); đây là vùng biểu mẫu để ghi thông số kỹ thuật đặc trưng.
  - Nguồn: trang 52; hàng 2; ô nguồn: Hạng mục kiểm tra=Thông số kỹ thuật đặc trưng (2); TT=2; confidence=1.0
- **TT-47-2024-BGTVT::p52-53::t1::3** — Trong Mẫu số 02, Phiếu kiểm định xe máy chuyên dùng: Mục kiểm tra số 3 là Yêu cầu chung; nội dung kiểm tra gồm: - Số khung, số động cơ; - Hình dáng, kích thước trọng lượng và kết cấu chung; - Thân vỏ, buồng lái; khung và sàn bệ chính.
  - Nguồn: trang 52; hàng 3; ô nguồn: Hạng mục kiểm tra=Yêu cầu chung; Nội dung kiểm tra=- Số khung, số động cơ; - Hình dáng, kích thước trọng lượng và kết cấu chung; - Thân vỏ, buồng lái; khung và sàn bệ chính.; TT=3; confidence=1.0
- **TT-47-2024-BGTVT::p52-53::t1::4** — Trong Mẫu số 02, Phiếu kiểm định xe máy chuyên dùng: Mục kiểm tra số 4 là Động cơ và hệ thống truyền động; nội dung kiểm tra gồm: - Tình trạng chung, sự hoạt động; - Đối với hệ thống truyền động cơ khí (tình trạng hoạt động; ly hợp); - Đối với hệ thống truyền động thuỷ lực (tình trạng hoạt động; các bơm thuỷ lực, động cơ thuỷ lực; các bộ phận thuỷ lực; dầu thủy lực).
  - Nguồn: trang 52; hàng 4; ô nguồn: Hạng mục kiểm tra=Động cơ và hệ thống truyền động; Nội dung kiểm tra=- Tình trạng chung, sự hoạt động; - Đối với hệ thống truyền động cơ khí (tình trạng hoạt động; ly hợp); - Đối với hệ thống truyền động thuỷ lực (tình trạng hoạt động; các bơm thuỷ lực, động cơ thuỷ lực; các bộ phận thuỷ lực; dầu thủy lực).; TT=4; confidence=1.0
- **TT-47-2024-BGTVT::p52-53::t1::5** — Trong Mẫu số 02, Phiếu kiểm định xe máy chuyên dùng: Mục kiểm tra số 5 là Hệ thống di chuyển; nội dung kiểm tra gồm: - Tình trạng chung, sự hoạt động; - Hệ truyền lực di chuyển (các cụm, tổng thành của hệ truyền lực di chuyển; hệ truyền lực cơ khí/hệ truyền lực thuỷ lực); - Bánh xe (bánh lốp / bánh thép/bánh xích).
  - Nguồn: trang 52; hàng 5; ô nguồn: Hạng mục kiểm tra=Hệ thống di chuyển; Nội dung kiểm tra=- Tình trạng chung, sự hoạt động; - Hệ truyền lực di chuyển (các cụm, tổng thành của hệ truyền lực di chuyển; hệ truyền lực cơ khí/hệ truyền lực thuỷ lực); - Bánh xe (bánh lốp / bánh thép/bánh xích).; TT=5; confidence=1.0
- **TT-47-2024-BGTVT::p52-53::t1::6** — Trong Mẫu số 02, Phiếu kiểm định xe máy chuyên dùng: Mục kiểm tra số 6 là Hệ thống lái và điều khiển; nội dung kiểm tra gồm: - Lái bằng vô lăng (vô lăng lái; trục lái; thanh và đòn dẫn động lái; hệ thống trợ lực lái thuỷ lực); - Lái bằng cần lái (cần lái thuỷ lực, hành trình tự do của tay nắm điều khiển cần lái); - Tình trạng hoạt động; lực điều khiển; các chi tiết của hệ thống điều khiển; các thiết bị chỉ thị; cơ cấu hạn chế hành trình.
  - Nguồn: trang 52; hàng 6; ô nguồn: Hạng mục kiểm tra=Hệ thống lái và điều khiển; Nội dung kiểm tra=- Lái bằng vô lăng (vô lăng lái; trục lái; thanh và đòn dẫn động lái; hệ thống trợ lực lái thuỷ lực); - Lái bằng cần lái (cần lái thuỷ lực, hành trình tự do của tay nắm điều khiển cần lái); - Tình trạng hoạt động; lực điều khiển; các chi tiết của hệ thống điều khiển; các thiết bị chỉ thị; cơ cấu hạn chế hành trình.; TT=6; confidence=1.0
- **TT-47-2024-BGTVT::p52-53::t1::7** — Trong Mẫu số 02, Phiếu kiểm định xe máy chuyên dùng: Mục kiểm tra số 7 là Hệ thống phanh(3); nội dung kiểm tra gồm: - Yêu cầu chung: dầu phanh hoặc khí nén; đường ống dẫn dầu phanh hoặc khí nén; cơ cấu điều khiển; hành trình bàn đạp phanh; bình chứa khí nén; lực điều khiển cơ cấu phanh; - Yêu cầu đối với đường thử phanh; - Yêu cầu đối với hiệu quả phanh.
  - Nguồn: trang 53; hàng 7; ô nguồn: Hạng mục kiểm tra=Hệ thống phanh(3); Nội dung kiểm tra=- Yêu cầu chung: dầu phanh hoặc khí nén; đường ống dẫn dầu phanh hoặc khí nén; cơ cấu điều khiển; hành trình bàn đạp phanh; bình chứa khí nén; lực điều khiển cơ cấu phanh; - Yêu cầu đối với đường thử phanh; - Yêu cầu đối với hiệu quả phanh.; TT=7; confidence=1.0
- **TT-47-2024-BGTVT::p52-53::t1::8** — Trong Mẫu số 02, Phiếu kiểm định xe máy chuyên dùng: Mục kiểm tra số 8 là Hệ thống treo; nội dung kiểm tra gồm: - Sự lắp đặt và hoạt động.
  - Nguồn: trang 53; hàng 8; ô nguồn: Hạng mục kiểm tra=Hệ thống treo; Nội dung kiểm tra=- Sự lắp đặt và hoạt động.; TT=8; confidence=1.0
- **TT-47-2024-BGTVT::p52-53::t1::9** — Trong Mẫu số 02, Phiếu kiểm định xe máy chuyên dùng: Mục kiểm tra số 9 là Hệ thống nhiên liệu; nội dung kiểm tra gồm: - Yêu cầu đối với hệ thống nhiên liệu xăng hoặc điêzen; - Yêu cầu đối với hệ thống nhiên liệu khí hóa lỏng (LPG), khí thiên nhiên nén (CNG).
  - Nguồn: trang 53; hàng 9; ô nguồn: Hạng mục kiểm tra=Hệ thống nhiên liệu; Nội dung kiểm tra=- Yêu cầu đối với hệ thống nhiên liệu xăng hoặc điêzen; - Yêu cầu đối với hệ thống nhiên liệu khí hóa lỏng (LPG), khí thiên nhiên nén (CNG).; TT=9; confidence=1.0
- **TT-47-2024-BGTVT::p52-53::t1::10** — Trong Mẫu số 02, Phiếu kiểm định xe máy chuyên dùng: Mục kiểm tra số 10 là Hệ thống điện; nội dung kiểm tra gồm: - Tình trạng chung, sự lắp đặt.
  - Nguồn: trang 53; hàng 10; ô nguồn: Hạng mục kiểm tra=Hệ thống điện; Nội dung kiểm tra=- Tình trạng chung, sự lắp đặt.; TT=10; confidence=1.0
- **TT-47-2024-BGTVT::p52-53::t1::11** — Trong Mẫu số 02, Phiếu kiểm định xe máy chuyên dùng: Mục kiểm tra số 11 là Khung và thân vỏ; nội dung kiểm tra gồm: - Tình trạng chung, sự lắp đặt.
  - Nguồn: trang 53; hàng 11; ô nguồn: Hạng mục kiểm tra=Khung và thân vỏ; Nội dung kiểm tra=- Tình trạng chung, sự lắp đặt.; TT=11; confidence=1.0
- **TT-47-2024-BGTVT::p52-53::t1::12** — Trong Mẫu số 02, Phiếu kiểm định xe máy chuyên dùng: Mục kiểm tra số 12 là Ghế ngồi trong khoang người lái; nội dung kiểm tra gồm: - Sự lắp đặt, hoạt động.
  - Nguồn: trang 53; hàng 12; ô nguồn: Hạng mục kiểm tra=Ghế ngồi trong khoang người lái; Nội dung kiểm tra=- Sự lắp đặt, hoạt động.; TT=12; confidence=1.0
- **TT-47-2024-BGTVT::p52-53::t1::13** — Trong Mẫu số 02, Phiếu kiểm định xe máy chuyên dùng: Mục kiểm tra số 13 là Hệ thống chiếu sáng và tín hiệu; nội dung kiểm tra gồm: - Đèn chiếu sáng phía trước(5); - Đèn tín hiệu; - Còi điện(5).
  - Nguồn: trang 53; hàng 13; ô nguồn: Hạng mục kiểm tra=Hệ thống chiếu sáng và tín hiệu; Nội dung kiểm tra=- Đèn chiếu sáng phía trước(5); - Đèn tín hiệu; - Còi điện(5).; TT=13; confidence=1.0
- **TT-47-2024-BGTVT::p52-53::t1::14** — Trong Mẫu số 02, Phiếu kiểm định xe máy chuyên dùng: Mục kiểm tra số 14 là Gương chiếu hậu, thiết bị quan sát; nội dung kiểm tra gồm: - Sự lắp đặt, hoạt động.
  - Nguồn: trang 53; hàng 14; ô nguồn: Hạng mục kiểm tra=Gương chiếu hậu, thiết bị quan sát; Nội dung kiểm tra=- Sự lắp đặt, hoạt động.; TT=14; confidence=1.0
- **TT-47-2024-BGTVT::p52-53::t1::15** — Trong Mẫu số 02, Phiếu kiểm định xe máy chuyên dùng: Mục kiểm tra số 15 là Hệ thống gạt nước; nội dung kiểm tra gồm: - Tình trạng chung, sự hoạt động.
  - Nguồn: trang 53; hàng 15; ô nguồn: Hạng mục kiểm tra=Hệ thống gạt nước; Nội dung kiểm tra=- Tình trạng chung, sự hoạt động.; TT=15; confidence=1.0
- **TT-47-2024-BGTVT::p52-53::t1::16** — Trong Mẫu số 02, Phiếu kiểm định xe máy chuyên dùng: Mục kiểm tra số 16 là Đồng hồ tốc độ; các đồng hồ đo khác (nếu có); nội dung kiểm tra gồm: - Sự hoạt động và hiển thị.
  - Nguồn: trang 53; hàng 16; ô nguồn: Hạng mục kiểm tra=Đồng hồ tốc độ; các đồng hồ đo khác (nếu có); Nội dung kiểm tra=- Sự hoạt động và hiển thị.; TT=16; confidence=1.0
- **TT-47-2024-BGTVT::p52-53::t1::17** — Trong Mẫu số 02, Phiếu kiểm định xe máy chuyên dùng: Mục kiểm tra số 17 là Hệ thống công tác; nội dung kiểm tra gồm: - Tình trạng hoạt động, sự lắp đặt; kết cấu của hệ thống; định vị khi di chuyển.
  - Nguồn: trang 53; hàng 17; ô nguồn: Hạng mục kiểm tra=Hệ thống công tác; Nội dung kiểm tra=- Tình trạng hoạt động, sự lắp đặt; kết cấu của hệ thống; định vị khi di chuyển.; TT=17; confidence=1.0
- **TT-47-2024-BGTVT::p52-53::t1::18** — Trong Mẫu số 02, Phiếu kiểm định xe máy chuyên dùng: Mục kiểm tra số 18 là Quy định về bảo vệ môi trường(4)(5); nội dung kiểm tra gồm: - Đối với xe sử dụng động cơ cháy do nén; - Đối với xe sử dụng động cơ cháy cưỡng bức; - Tiếng ồn(5).
  - Nguồn: trang 53; hàng 18; ô nguồn: Hạng mục kiểm tra=Quy định về bảo vệ môi trường(4)(5); Nội dung kiểm tra=- Đối với xe sử dụng động cơ cháy do nén; - Đối với xe sử dụng động cơ cháy cưỡng bức; - Tiếng ồn(5).; TT=18; confidence=1.0

### C. Checklist review

- [ ] Header/cột được nhận diện đúng
- [ ] Từng hàng, thứ tự và nội dung khớp PDF
- [ ] Merged cell/hàng tiếp nối giữa các trang đúng
- [ ] Số, đơn vị, ký hiệu, `x`, `---`, ô trống đúng nghĩa
- [ ] Không có fact thừa hoặc mất fact
- [ ] Có thể truy ngược fact về đúng trang/hàng/ô nguồn
- **Kết luận:** `PASS` / `FIX`
- **Ghi chú:**


---

## 19. TT-47-2024-BGTVT::p55::t1

- **Văn bản:** `TT-47-2024-BGTVT`
- **Trang PDF:** `55`
- **Loại/mode:** `generic_table` / `header`
- **Trạng thái:** `needs_semantic_review`
- **Source hash:** `sha256:a60e3c37741d41afca0ca7b8f995d3fdd407d51c57f8aee1ee8bda8ab8e48644`
- **Vùng nguồn:** p.55, candidate #1, bbox=[85.64, 287.04, 538.44, 435.48]

### A. Bảng chuẩn hóa để đối chiếu PDF

| Thông số | Giá trị | Kết luận |
| --- | --- | --- |
| Thông số | Giá trị | Kết luận |
| Nồng độ CO (%) |  |  |
| Nồng độ HC (ppm) |  |  |
| Tốc độ động cơ (rpm) (min/max) |  |  |
| Độ khói trung bình (%) |  |  |
| Sai lệch lớn nhất các lần đo |  |  |
| Thời gian gia tốc lớn nhất (s) | Ký xác nhận: |  |

### A2. Dòng semantic (cột → giá trị)

> Mỗi hàng được viết lại theo dạng `tên cột=giá trị`; ô trống được giữ nguyên dưới dạng `(trống trong bản gốc)`. Dòng tiêu đề lặp bị bỏ qua, còn dòng nhóm/merged vẫn giữ để đối chiếu bố cục.

- Cột chuẩn: Thông số; Giá trị; Kết luận
- Hàng không đánh số 1 (Nồng độ CO (%)): Thông số=Nồng độ CO (%); Giá trị=(trống trong bản gốc); Kết luận=(trống trong bản gốc)
- Hàng không đánh số 2 (Nồng độ HC (ppm)): Thông số=Nồng độ HC (ppm); Giá trị=(trống trong bản gốc); Kết luận=(trống trong bản gốc)
- Hàng không đánh số 3 (Tốc độ động cơ (rpm) (min/max)): Thông số=Tốc độ động cơ (rpm) (min/max); Giá trị=(trống trong bản gốc); Kết luận=(trống trong bản gốc)
- Hàng không đánh số 4 (Độ khói trung bình (%)): Thông số=Độ khói trung bình (%); Giá trị=(trống trong bản gốc); Kết luận=(trống trong bản gốc)
- Hàng không đánh số 5 (Sai lệch lớn nhất các lần đo): Thông số=Sai lệch lớn nhất các lần đo; Giá trị=(trống trong bản gốc); Kết luận=(trống trong bản gốc)
- Hàng không đánh số 6 (Thời gian gia tốc lớn nhất (s)): Thông số=Thời gian gia tốc lớn nhất (s); Giá trị=Ký xác nhận:; Kết luận=(trống trong bản gốc)

**Thao tác parser:** append_nested_detail_row=1; append_row=6

### B. Semantic facts dự kiến dùng cho embedding

- **TT-47-2024-BGTVT::p55::t1::Nồng độ CO (%)** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 55–55: Hàng Nồng độ CO (%) của biểu mẫu có trường Nồng độ CO (%); các giá trị chi tiết chưa được điền.
  - Nguồn: trang 55; hàng Nồng độ CO (%); ô nguồn: Thông số=Nồng độ CO (%); confidence=0.92
- **TT-47-2024-BGTVT::p55::t1::Nồng độ HC (ppm)** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 55–55: Hàng Nồng độ HC (ppm) của biểu mẫu có trường Nồng độ HC (ppm); các giá trị chi tiết chưa được điền.
  - Nguồn: trang 55; hàng Nồng độ HC (ppm); ô nguồn: Thông số=Nồng độ HC (ppm); confidence=0.92
- **TT-47-2024-BGTVT::p55::t1::Tốc độ động cơ (rpm) (min/max)** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 55–55: Hàng Tốc độ động cơ (rpm) (min/max) của biểu mẫu có trường Tốc độ động cơ (rpm) (min/max); các giá trị chi tiết chưa được điền.
  - Nguồn: trang 55; hàng Tốc độ động cơ (rpm) (min/max); ô nguồn: Thông số=Tốc độ động cơ (rpm) (min/max); confidence=0.92
- **TT-47-2024-BGTVT::p55::t1::Độ khói trung bình (%)** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 55–55: Hàng Độ khói trung bình (%) của biểu mẫu có trường Độ khói trung bình (%); các giá trị chi tiết chưa được điền.
  - Nguồn: trang 55; hàng Độ khói trung bình (%); ô nguồn: Thông số=Độ khói trung bình (%); confidence=0.92
- **TT-47-2024-BGTVT::p55::t1::Sai lệch lớn nhất các lần đo** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 55–55: Hàng Sai lệch lớn nhất các lần đo của biểu mẫu có trường Sai lệch lớn nhất các lần đo; các giá trị chi tiết chưa được điền.
  - Nguồn: trang 55; hàng Sai lệch lớn nhất các lần đo; ô nguồn: Thông số=Sai lệch lớn nhất các lần đo; confidence=0.92
- **TT-47-2024-BGTVT::p55::t1::Thời gian gia tốc lớn nhất (s)** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 55–55: Hàng Thời gian gia tốc lớn nhất (s) xác định Thời gian gia tốc lớn nhất (s); Giá trị: Ký xác nhận:.
  - Nguồn: trang 55; hàng Thời gian gia tốc lớn nhất (s); ô nguồn: Giá trị=Ký xác nhận:; Thông số=Thời gian gia tốc lớn nhất (s); confidence=0.92

### C. Checklist review

- [ ] Header/cột được nhận diện đúng
- [ ] Từng hàng, thứ tự và nội dung khớp PDF
- [ ] Merged cell/hàng tiếp nối giữa các trang đúng
- [ ] Số, đơn vị, ký hiệu, `x`, `---`, ô trống đúng nghĩa
- [ ] Không có fact thừa hoặc mất fact
- [ ] Có thể truy ngược fact về đúng trang/hàng/ô nguồn
- **Kết luận:** `PASS` / `FIX`
- **Ghi chú:**


---

## 20. TT-47-2024-BGTVT::p59::t1

- **Văn bản:** `TT-47-2024-BGTVT`
- **Trang PDF:** `59`
- **Loại/mode:** `generic_table` / `header`
- **Trạng thái:** `needs_semantic_review`
- **Source hash:** `sha256:ef3fe86cf63cffc084cf72c25dc0b0edbe5be28bcf4036f9b7d5e37ad8e9d46e`
- **Vùng nguồn:** p.59, candidate #1, bbox=[58.59, 222.0, 782.68, 281.16]

### A. Bảng chuẩn hóa để đối chiếu PDF

| STT | Số quản lý hồ sơ phương tiện | Biển số đăng ký | Số sêri Giấy chứng nhận, Tem kiểm định | Ghi chú |
| --- | --- | --- | --- | --- |
| STT | Số quản lý hồ sơ phương tiện | Biển số đăng ký | Số sêri Giấy chứng nhận, Tem kiểm định | Ghi chú |

### A2. Dòng semantic (cột → giá trị)

> Mỗi hàng được viết lại theo dạng `tên cột=giá trị`; ô trống được giữ nguyên dưới dạng `(trống trong bản gốc)`. Dòng tiêu đề lặp bị bỏ qua, còn dòng nhóm/merged vẫn giữ để đối chiếu bố cục.

- Cột chuẩn: STT; Số quản lý hồ sơ phương tiện; Biển số đăng ký; Số sêri Giấy chứng nhận, Tem kiểm định; Ghi chú

**Thao tác parser:** drop_blank_layout_row=1

### B. Semantic facts dự kiến dùng cho embedding

- **TT-47-2024-BGTVT::p59::t1::r1** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 59–59: Biểu mẫu có các trường/cột: STT; Số quản lý hồ sơ phương tiện; Biển số đăng ký; Số sêri Giấy chứng nhận, Tem kiểm định; Ghi chú; chưa có giá trị được điền.
  - Nguồn: trang 59; hàng (không đánh số); ô nguồn: (các ô trống/biểu mẫu); confidence=0.8

### C. Checklist review

- [ ] Header/cột được nhận diện đúng
- [ ] Từng hàng, thứ tự và nội dung khớp PDF
- [ ] Merged cell/hàng tiếp nối giữa các trang đúng
- [ ] Số, đơn vị, ký hiệu, `x`, `---`, ô trống đúng nghĩa
- [ ] Không có fact thừa hoặc mất fact
- [ ] Có thể truy ngược fact về đúng trang/hàng/ô nguồn
- **Kết luận:** `PASS` / `FIX`
- **Ghi chú:**


---

## 21. TT-47-2024-BGTVT::p59::t2

- **Văn bản:** `TT-47-2024-BGTVT`
- **Trang PDF:** `59`
- **Loại/mode:** `generic_table` / `header`
- **Trạng thái:** `needs_semantic_review`
- **Source hash:** `sha256:71675192cf3d8dad88f15fdb9ef99ac04752a6f60a4f34d630cdc0b6a14bfa2e`
- **Vùng nguồn:** p.59, candidate #2, bbox=[58.59, 310.2, 782.68, 365.04]

### A. Bảng chuẩn hóa để đối chiếu PDF

| STT | Số phiếu kiểm định | Biển số đăng ký | Số sêri Giấy chứng nhận, Tem kiểm định | Ghi chú | Chủ xe ký nhận |
| --- | --- | --- | --- | --- | --- |
| STT | Số phiếu kiểm định | Biển số đăng ký | Số sêri Giấy chứng nhận, Tem kiểm định | Ghi chú | Chủ xe ký nhận |

### A2. Dòng semantic (cột → giá trị)

> Mỗi hàng được viết lại theo dạng `tên cột=giá trị`; ô trống được giữ nguyên dưới dạng `(trống trong bản gốc)`. Dòng tiêu đề lặp bị bỏ qua, còn dòng nhóm/merged vẫn giữ để đối chiếu bố cục.

- Cột chuẩn: STT; Số phiếu kiểm định; Biển số đăng ký; Số sêri Giấy chứng nhận, Tem kiểm định; Ghi chú; Chủ xe ký nhận

**Thao tác parser:** drop_blank_layout_row=1

### B. Semantic facts dự kiến dùng cho embedding

- **TT-47-2024-BGTVT::p59::t2::r1** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 59–59: Biểu mẫu có các trường/cột: STT; Số phiếu kiểm định; Biển số đăng ký; Số sêri Giấy chứng nhận, Tem kiểm định; Ghi chú; Chủ xe ký nhận; chưa có giá trị được điền.
  - Nguồn: trang 59; hàng (không đánh số); ô nguồn: (các ô trống/biểu mẫu); confidence=0.8

### C. Checklist review

- [ ] Header/cột được nhận diện đúng
- [ ] Từng hàng, thứ tự và nội dung khớp PDF
- [ ] Merged cell/hàng tiếp nối giữa các trang đúng
- [ ] Số, đơn vị, ký hiệu, `x`, `---`, ô trống đúng nghĩa
- [ ] Không có fact thừa hoặc mất fact
- [ ] Có thể truy ngược fact về đúng trang/hàng/ô nguồn
- **Kết luận:** `PASS` / `FIX`
- **Ghi chú:**


---

## 22. TT-47-2024-BGTVT::p59::t3

- **Văn bản:** `TT-47-2024-BGTVT`
- **Trang PDF:** `59`
- **Loại/mode:** `generic_table` / `header`
- **Trạng thái:** `needs_semantic_review`
- **Source hash:** `sha256:91d47c49b9e2cdb5280badee59a814e250dc1b2d57fcce90bc7118df94bab2e4`
- **Vùng nguồn:** p.59, candidate #3, bbox=[58.59, 394.2, 782.68, 449.04]

### A. Bảng chuẩn hóa để đối chiếu PDF

| STT | Biển số đăng ký | Lý do cấp lại | Số sêri Giấy chứng nhận, Tem kiểm định | Ghi chú | Chủ xe ký nhận |
| --- | --- | --- | --- | --- | --- |
| STT | Biển số đăng ký | Lý do cấp lại | Số sêri Giấy chứng nhận, Tem kiểm định | Ghi chú | Chủ xe ký nhận |

### A2. Dòng semantic (cột → giá trị)

> Mỗi hàng được viết lại theo dạng `tên cột=giá trị`; ô trống được giữ nguyên dưới dạng `(trống trong bản gốc)`. Dòng tiêu đề lặp bị bỏ qua, còn dòng nhóm/merged vẫn giữ để đối chiếu bố cục.

- Cột chuẩn: STT; Biển số đăng ký; Lý do cấp lại; Số sêri Giấy chứng nhận, Tem kiểm định; Ghi chú; Chủ xe ký nhận

**Thao tác parser:** drop_blank_layout_row=1

### B. Semantic facts dự kiến dùng cho embedding

- **TT-47-2024-BGTVT::p59::t3::r1** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 59–59: Biểu mẫu có các trường/cột: STT; Biển số đăng ký; Lý do cấp lại; Số sêri Giấy chứng nhận, Tem kiểm định; Ghi chú; Chủ xe ký nhận; chưa có giá trị được điền.
  - Nguồn: trang 59; hàng (không đánh số); ô nguồn: (các ô trống/biểu mẫu); confidence=0.8

### C. Checklist review

- [ ] Header/cột được nhận diện đúng
- [ ] Từng hàng, thứ tự và nội dung khớp PDF
- [ ] Merged cell/hàng tiếp nối giữa các trang đúng
- [ ] Số, đơn vị, ký hiệu, `x`, `---`, ô trống đúng nghĩa
- [ ] Không có fact thừa hoặc mất fact
- [ ] Có thể truy ngược fact về đúng trang/hàng/ô nguồn
- **Kết luận:** `PASS` / `FIX`
- **Ghi chú:**


---

## 23. TT-47-2024-BGTVT::p59::t4

- **Văn bản:** `TT-47-2024-BGTVT`
- **Trang PDF:** `59`
- **Loại/mode:** `generic_table` / `header`
- **Trạng thái:** `needs_semantic_review`
- **Source hash:** `sha256:4b1944336c0b0316754e075476ec5a43ef46d2dd2fe0352b0776926821ce4963`
- **Vùng nguồn:** p.59, candidate #4, bbox=[58.59, 466.32, 510.0, 523.2]

### A. Bảng chuẩn hóa để đối chiếu PDF

| Số lượng xe — Miễn kiểm định | Số lượng xe — Kiểm định | Giấy chứng nhận, Tem kiểm định — Số lượng cấp | Giấy chứng nhận, Tem kiểm định — Số lượng hỏng | Giấy chứng nhận, Tem kiểm định — Seri hỏng |
| --- | --- | --- | --- | --- |
| Số lượng xe |  | Giấy chứng nhận, Tem kiểm định |  |  |
| Miễn kiểm định | Kiểm định | Số lượng cấp | Số lượng hỏng | Seri hỏng |

### A2. Dòng semantic (cột → giá trị)

> Mỗi hàng được viết lại theo dạng `tên cột=giá trị`; ô trống được giữ nguyên dưới dạng `(trống trong bản gốc)`. Dòng tiêu đề lặp bị bỏ qua, còn dòng nhóm/merged vẫn giữ để đối chiếu bố cục.

- Cột chuẩn: Số lượng xe — Miễn kiểm định; Số lượng xe — Kiểm định; Giấy chứng nhận, Tem kiểm định — Số lượng cấp; Giấy chứng nhận, Tem kiểm định — Số lượng hỏng; Giấy chứng nhận, Tem kiểm định — Seri hỏng
- Dòng bố cục/nhóm: Số lượng xe — Miễn kiểm định=Số lượng xe; Giấy chứng nhận, Tem kiểm định — Số lượng cấp=Giấy chứng nhận, Tem kiểm định
- Hàng không đánh số 1 (Miễn kiểm định): Số lượng xe — Miễn kiểm định=Miễn kiểm định; Số lượng xe — Kiểm định=Kiểm định; Giấy chứng nhận, Tem kiểm định — Số lượng cấp=Số lượng cấp; Giấy chứng nhận, Tem kiểm định — Số lượng hỏng=Số lượng hỏng; Giấy chứng nhận, Tem kiểm định — Seri hỏng=Seri hỏng

**Thao tác parser:** append_row=1

### B. Semantic facts dự kiến dùng cho embedding

- **TT-47-2024-BGTVT::p59::t4::r1** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 59–59: Biểu mẫu có các trường/cột: Số lượng xe — Miễn kiểm định; Số lượng xe — Kiểm định; Giấy chứng nhận, Tem kiểm định — Số lượng cấp; Giấy chứng nhận, Tem kiểm định — Số lượng hỏng; Giấy chứng nhận, Tem kiểm định — Seri hỏng; chưa có giá trị được điền.
  - Nguồn: trang 59; hàng (không đánh số); ô nguồn: (các ô trống/biểu mẫu); confidence=0.8

### C. Checklist review

- [ ] Header/cột được nhận diện đúng
- [ ] Từng hàng, thứ tự và nội dung khớp PDF
- [ ] Merged cell/hàng tiếp nối giữa các trang đúng
- [ ] Số, đơn vị, ký hiệu, `x`, `---`, ô trống đúng nghĩa
- [ ] Không có fact thừa hoặc mất fact
- [ ] Có thể truy ngược fact về đúng trang/hàng/ô nguồn
- **Kết luận:** `PASS` / `FIX`
- **Ghi chú:**


---

## 24. TT-47-2024-BGTVT::p63-64::t1

- **Văn bản:** `TT-47-2024-BGTVT`
- **Trang PDF:** `63–64`
- **Loại/mode:** `generic_table` / `header`
- **Trạng thái:** `needs_semantic_review`
- **Source hash:** `sha256:d456f7eb3e227be301437fb91fd46802211292b516183f37f3aac8d20c16690d`
- **Vùng nguồn:** p.63, candidate #1, bbox=[87.36, 457.08, 536.28, 780.24]; p.64, candidate #1, bbox=[87.36, 56.88, 536.28, 430.56]

### A. Bảng chuẩn hóa để đối chiếu PDF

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
| 10.1 | Xi téc — Vỏ xi téc ở trạng thái vận hành và trạng thái chịu áp suất (nếu có) | x | x |
| 10.2 | Xi téc — Mối hàn giữa xi téc và chân đỡ | x | x |
| 11 | Chốt kéo sơ mi rơ moóc; Liên kết chốt kéo với khung sơ mi rơ moóc | --- | x |
| 12 | Chốt hãm công-ten-nơ | --- | x |
| 13 | Liên kết giữa các bộ phận của trang thiết bị chuyên dùng; liên kết các trang thiết bị chuyên dùng với khung xe | x | x |
| 14 | Tính toán kiểm tra phụ tải điện (9) | x |  |
| 15 | Các tính toán khác (nếu có) (10) | x | x |

### A2. Dòng semantic (cột → giá trị)

> Mỗi hàng được viết lại theo dạng `tên cột=giá trị`; ô trống được giữ nguyên dưới dạng `(trống trong bản gốc)`. Dòng tiêu đề lặp bị bỏ qua, còn dòng nhóm/merged vẫn giữ để đối chiếu bố cục.

- Cột chuẩn: STT; Nội dung tính toán; Nội dung cải tạo — Xe ô tô; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc
- Dòng bố cục/nhóm: STT=STT; Nội dung tính toán=Nội dung tính toán; Nội dung cải tạo — Xe ô tô=Nội dung cải tạo
- Dòng bố cục/nhóm: Nội dung cải tạo — Xe ô tô=Xe ô tô; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=Rơ moóc, sơ mi rơ moóc
- Dòng nhóm: STT=a); Nội dung tính toán=Tính toán các đặc tính động học và động lực học
- Hàng 1: STT=1; Nội dung tính toán=Động lực học kéo và khả năng tăng tốc của xe; Nội dung cải tạo — Xe ô tô=x(1); Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=không áp dụng (ký hiệu --- trong bản gốc)
- Hàng 2: STT=2; Nội dung tính toán=Tính ổn định ngang, ổn định dọc của xe khi không tải và khi đầy tải; Nội dung cải tạo — Xe ô tô=x; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x
- Hàng 3: STT=3; Nội dung tính toán=Tính ổn định của xe khi quay vòng; Nội dung cải tạo — Xe ô tô=x; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=không áp dụng (ký hiệu --- trong bản gốc)
- Hàng 4: STT=4; Nội dung tính toán=Tính ổn định của xe có lắp cơ cấu chuyên dùng khi cơ cấu chuyên dùng hoạt động (2); Nội dung cải tạo — Xe ô tô=x; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x
- Hàng 5: STT=5; Nội dung tính toán=Động học lái; Nội dung cải tạo — Xe ô tô=x(3); Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x(4)
- Hàng 6: STT=6; Nội dung tính toán=Động học quay vòng của đoàn xe; Nội dung cải tạo — Xe ô tô=không áp dụng (ký hiệu --- trong bản gốc); Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x
- Hàng 7: STT=7; Nội dung tính toán=Động lực học khi phanh; Nội dung cải tạo — Xe ô tô=không áp dụng (ký hiệu --- trong bản gốc); Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x
- Hàng 8: STT=8; Nội dung tính toán=Động học cơ cấu nâng hạ thùng xe (5); Nội dung cải tạo — Xe ô tô=x; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x
- Dòng nhóm: STT=b); Nội dung tính toán=Tính toán kiểm nghiệm bền các chi tiết, tổng thành, hệ thống
- Hàng 1: STT=1; Nội dung tính toán=Khung xe; Nội dung cải tạo — Xe ô tô=x (6); Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x
- Hàng 2: STT=2; Nội dung tính toán=Khung xương của thân xe; dầm ngang sàn xe hoặc dầm ngang của thùng xe; liên kết của thân xe hoặc thùng xe với khung xe; thành thùng xe; mui phủ.; Nội dung cải tạo — Xe ô tô=x; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x
- Hàng 3: STT=3; Nội dung tính toán=Khung xương ghế và liên kết của ghế với sàn xe; Nội dung cải tạo — Xe ô tô=x; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x (7)
- Hàng 4: STT=4; Nội dung tính toán=Trục các đăng; Nội dung cải tạo — Xe ô tô=x (8); Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=không áp dụng (ký hiệu --- trong bản gốc)
- Hàng 5: STT=5; Nội dung tính toán=Cầu xe; Nội dung cải tạo — Xe ô tô=không áp dụng (ký hiệu --- trong bản gốc); Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x
- Hàng 6: STT=6; Nội dung tính toán=Lốp xe; Nội dung cải tạo — Xe ô tô=không áp dụng (ký hiệu --- trong bản gốc); Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x
- Hàng 7: STT=7; Nội dung tính toán=Cơ cấu lái; dẫn động lái; Nội dung cải tạo — Xe ô tô=không áp dụng (ký hiệu --- trong bản gốc); Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x (4)
- Hàng 8: STT=8; Nội dung tính toán=Cơ cấu phanh, dẫn động phanh; Nội dung cải tạo — Xe ô tô=không áp dụng (ký hiệu --- trong bản gốc); Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x
- Hàng 9: STT=9; Nội dung tính toán=Hệ thống treo; Nội dung cải tạo — Xe ô tô=không áp dụng (ký hiệu --- trong bản gốc); Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x
- Hàng 10.1: STT=10.1; Nội dung tính toán=Xi téc — Vỏ xi téc ở trạng thái vận hành và trạng thái chịu áp suất (nếu có); Nội dung cải tạo — Xe ô tô=x; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x
- Hàng 10.2: STT=10.2; Nội dung tính toán=Xi téc — Mối hàn giữa xi téc và chân đỡ; Nội dung cải tạo — Xe ô tô=x; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x
- Hàng 11: STT=11; Nội dung tính toán=Chốt kéo sơ mi rơ moóc; Liên kết chốt kéo với khung sơ mi rơ moóc; Nội dung cải tạo — Xe ô tô=không áp dụng (ký hiệu --- trong bản gốc); Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x
- Hàng 12: STT=12; Nội dung tính toán=Chốt hãm công-ten-nơ; Nội dung cải tạo — Xe ô tô=không áp dụng (ký hiệu --- trong bản gốc); Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x
- Hàng 13: STT=13; Nội dung tính toán=Liên kết giữa các bộ phận của trang thiết bị chuyên dùng; liên kết các trang thiết bị chuyên dùng với khung xe; Nội dung cải tạo — Xe ô tô=x; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x
- Hàng 14: STT=14; Nội dung tính toán=Tính toán kiểm tra phụ tải điện (9); Nội dung cải tạo — Xe ô tô=x; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=(trống trong bản gốc)
- Hàng 15: STT=15; Nội dung tính toán=Các tính toán khác (nếu có) (10); Nội dung cải tạo — Xe ô tô=x; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x

**Thao tác parser:** append_nested_detail_row=2; append_row=26; drop_blank_layout_row=1

### B. Semantic facts dự kiến dùng cho embedding

- **TT-47-2024-BGTVT::p63-64::t1::1** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 1 xác định Động lực học kéo và khả năng tăng tốc của xe; Nội dung cải tạo — Xe ô tô: có áp dụng (1); Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: không áp dụng.
  - Nguồn: trang 63–64; hàng 1; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=---; Nội dung cải tạo — Xe ô tô=x(1); Nội dung tính toán=Động lực học kéo và khả năng tăng tốc của xe; STT=1; confidence=0.92
- **TT-47-2024-BGTVT::p63-64::t1::2** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 2 xác định Tính ổn định ngang, ổn định dọc của xe khi không tải và khi đầy tải; Nội dung cải tạo — Xe ô tô: có áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng.
  - Nguồn: trang 63–64; hàng 2; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x; Nội dung cải tạo — Xe ô tô=x; Nội dung tính toán=Tính ổn định ngang, ổn định dọc của xe khi không tải và khi đầy tải; STT=2; confidence=0.92
- **TT-47-2024-BGTVT::p63-64::t1::3** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 3 xác định Tính ổn định của xe khi quay vòng; Nội dung cải tạo — Xe ô tô: có áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: không áp dụng.
  - Nguồn: trang 63–64; hàng 3; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=---; Nội dung cải tạo — Xe ô tô=x; Nội dung tính toán=Tính ổn định của xe khi quay vòng; STT=3; confidence=0.92
- **TT-47-2024-BGTVT::p63-64::t1::4** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 4 xác định Tính ổn định của xe có lắp cơ cấu chuyên dùng khi cơ cấu chuyên dùng hoạt động (2); Nội dung cải tạo — Xe ô tô: có áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng.
  - Nguồn: trang 63–64; hàng 4; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x; Nội dung cải tạo — Xe ô tô=x; Nội dung tính toán=Tính ổn định của xe có lắp cơ cấu chuyên dùng khi cơ cấu chuyên dùng hoạt động (2); STT=4; confidence=0.92
- **TT-47-2024-BGTVT::p63-64::t1::5** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 5 xác định Động học lái; Nội dung cải tạo — Xe ô tô: có áp dụng (3); Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng (4).
  - Nguồn: trang 63–64; hàng 5; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x(4); Nội dung cải tạo — Xe ô tô=x(3); Nội dung tính toán=Động học lái; STT=5; confidence=0.92
- **TT-47-2024-BGTVT::p63-64::t1::6** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 6 xác định Động học quay vòng của đoàn xe; Nội dung cải tạo — Xe ô tô: không áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng.
  - Nguồn: trang 63–64; hàng 6; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x; Nội dung cải tạo — Xe ô tô=---; Nội dung tính toán=Động học quay vòng của đoàn xe; STT=6; confidence=0.92
- **TT-47-2024-BGTVT::p63-64::t1::7** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 7 xác định Động lực học khi phanh; Nội dung cải tạo — Xe ô tô: không áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng.
  - Nguồn: trang 63–64; hàng 7; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x; Nội dung cải tạo — Xe ô tô=---; Nội dung tính toán=Động lực học khi phanh; STT=7; confidence=0.92
- **TT-47-2024-BGTVT::p63-64::t1::8** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 8 xác định Động học cơ cấu nâng hạ thùng xe (5); Nội dung cải tạo — Xe ô tô: có áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng.
  - Nguồn: trang 63–64; hàng 8; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x; Nội dung cải tạo — Xe ô tô=x; Nội dung tính toán=Động học cơ cấu nâng hạ thùng xe (5); STT=8; confidence=0.92
- **TT-47-2024-BGTVT::p63-64::t1::1::n2** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 1 xác định Khung xe; Nội dung cải tạo — Xe ô tô: có áp dụng (6); Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng.
  - Nguồn: trang 63–64; hàng 1; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x; Nội dung cải tạo — Xe ô tô=x (6); Nội dung tính toán=Khung xe; STT=1; confidence=0.92
- **TT-47-2024-BGTVT::p63-64::t1::2::n2** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 2 xác định Khung xương của thân xe; dầm ngang sàn xe hoặc dầm ngang của thùng xe; liên kết của thân xe hoặc thùng xe với khung xe; thành thùng xe; mui phủ.; Nội dung cải tạo — Xe ô tô: có áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng.
  - Nguồn: trang 63–64; hàng 2; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x; Nội dung cải tạo — Xe ô tô=x; Nội dung tính toán=Khung xương của thân xe; dầm ngang sàn xe hoặc dầm ngang của thùng xe; liên kết của thân xe hoặc thùng xe với khung xe; thành thùng xe; mui phủ.; STT=2; confidence=0.92
- **TT-47-2024-BGTVT::p63-64::t1::3::n2** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 3 xác định Khung xương ghế và liên kết của ghế với sàn xe; Nội dung cải tạo — Xe ô tô: có áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng (7).
  - Nguồn: trang 63–64; hàng 3; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x (7); Nội dung cải tạo — Xe ô tô=x; Nội dung tính toán=Khung xương ghế và liên kết của ghế với sàn xe; STT=3; confidence=0.92
- **TT-47-2024-BGTVT::p63-64::t1::4::n2** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 4 xác định Trục các đăng; Nội dung cải tạo — Xe ô tô: có áp dụng (8); Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: không áp dụng.
  - Nguồn: trang 63–64; hàng 4; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=---; Nội dung cải tạo — Xe ô tô=x (8); Nội dung tính toán=Trục các đăng; STT=4; confidence=0.92
- **TT-47-2024-BGTVT::p63-64::t1::5::n2** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 5 xác định Cầu xe; Nội dung cải tạo — Xe ô tô: không áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng.
  - Nguồn: trang 63–64; hàng 5; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x; Nội dung cải tạo — Xe ô tô=---; Nội dung tính toán=Cầu xe; STT=5; confidence=0.92
- **TT-47-2024-BGTVT::p63-64::t1::6::n2** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 6 xác định Lốp xe; Nội dung cải tạo — Xe ô tô: không áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng.
  - Nguồn: trang 63–64; hàng 6; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x; Nội dung cải tạo — Xe ô tô=---; Nội dung tính toán=Lốp xe; STT=6; confidence=0.92
- **TT-47-2024-BGTVT::p63-64::t1::7::n2** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 7 xác định Cơ cấu lái; dẫn động lái; Nội dung cải tạo — Xe ô tô: không áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng (4).
  - Nguồn: trang 63–64; hàng 7; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x (4); Nội dung cải tạo — Xe ô tô=---; Nội dung tính toán=Cơ cấu lái; dẫn động lái; STT=7; confidence=0.92
- **TT-47-2024-BGTVT::p63-64::t1::8::n2** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 8 xác định Cơ cấu phanh, dẫn động phanh; Nội dung cải tạo — Xe ô tô: không áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng.
  - Nguồn: trang 63–64; hàng 8; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x; Nội dung cải tạo — Xe ô tô=---; Nội dung tính toán=Cơ cấu phanh, dẫn động phanh; STT=8; confidence=0.92
- **TT-47-2024-BGTVT::p63-64::t1::9** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 9 xác định Hệ thống treo; Nội dung cải tạo — Xe ô tô: không áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng.
  - Nguồn: trang 63–64; hàng 9; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x; Nội dung cải tạo — Xe ô tô=---; Nội dung tính toán=Hệ thống treo; STT=9; confidence=0.92
- **TT-47-2024-BGTVT::p63-64::t1::10::10.1** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 10.1 xác định Xi téc — Vỏ xi téc ở trạng thái vận hành và trạng thái chịu áp suất (nếu có); Nội dung cải tạo — Xe ô tô: có áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng.
  - Nguồn: trang 63–64; hàng 10.1; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x; Nội dung cải tạo — Xe ô tô=x; Nội dung tính toán=Xi téc — Vỏ xi téc ở trạng thái vận hành và trạng thái chịu áp suất (nếu có); STT=10.1; confidence=0.92
- **TT-47-2024-BGTVT::p63-64::t1::10::10.2** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 10.2 xác định Xi téc — Mối hàn giữa xi téc và chân đỡ; Nội dung cải tạo — Xe ô tô: có áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng.
  - Nguồn: trang 63–64; hàng 10.2; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x; Nội dung cải tạo — Xe ô tô=x; Nội dung tính toán=Xi téc — Mối hàn giữa xi téc và chân đỡ; STT=10.2; confidence=0.92
- **TT-47-2024-BGTVT::p63-64::t1::11** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 11 xác định Chốt kéo sơ mi rơ moóc; Liên kết chốt kéo với khung sơ mi rơ moóc; Nội dung cải tạo — Xe ô tô: không áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng.
  - Nguồn: trang 63–64; hàng 11; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x; Nội dung cải tạo — Xe ô tô=---; Nội dung tính toán=Chốt kéo sơ mi rơ moóc; Liên kết chốt kéo với khung sơ mi rơ moóc; STT=11; confidence=0.92
- **TT-47-2024-BGTVT::p63-64::t1::12** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 12 xác định Chốt hãm công-ten-nơ; Nội dung cải tạo — Xe ô tô: không áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng.
  - Nguồn: trang 63–64; hàng 12; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x; Nội dung cải tạo — Xe ô tô=---; Nội dung tính toán=Chốt hãm công-ten-nơ; STT=12; confidence=0.92
- **TT-47-2024-BGTVT::p63-64::t1::13** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 13 xác định Liên kết giữa các bộ phận của trang thiết bị chuyên dùng; liên kết các trang thiết bị chuyên dùng với khung xe; Nội dung cải tạo — Xe ô tô: có áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng.
  - Nguồn: trang 63–64; hàng 13; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x; Nội dung cải tạo — Xe ô tô=x; Nội dung tính toán=Liên kết giữa các bộ phận của trang thiết bị chuyên dùng; liên kết các trang thiết bị chuyên dùng với khung xe; STT=13; confidence=0.92
- **TT-47-2024-BGTVT::p63-64::t1::14** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 14 xác định Tính toán kiểm tra phụ tải điện (9); Nội dung cải tạo — Xe ô tô: có áp dụng.
  - Nguồn: trang 63–64; hàng 14; ô nguồn: Nội dung cải tạo — Xe ô tô=x; Nội dung tính toán=Tính toán kiểm tra phụ tải điện (9); STT=14; confidence=0.92
- **TT-47-2024-BGTVT::p63-64::t1::15** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 63–64: Hàng 15 xác định Các tính toán khác (nếu có) (10); Nội dung cải tạo — Xe ô tô: có áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc: có áp dụng.
  - Nguồn: trang 63–64; hàng 15; ô nguồn: Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=x; Nội dung cải tạo — Xe ô tô=x; Nội dung tính toán=Các tính toán khác (nếu có) (10); STT=15; confidence=0.92

### C. Checklist review

- [ ] Header/cột được nhận diện đúng
- [ ] Từng hàng, thứ tự và nội dung khớp PDF
- [ ] Merged cell/hàng tiếp nối giữa các trang đúng
- [ ] Số, đơn vị, ký hiệu, `x`, `---`, ô trống đúng nghĩa
- [ ] Không có fact thừa hoặc mất fact
- [ ] Có thể truy ngược fact về đúng trang/hàng/ô nguồn
- **Kết luận:** `PASS` / `FIX`
- **Ghi chú:**


---

## 25. TT-47-2024-BGTVT::p65::t1

- **Văn bản:** `TT-47-2024-BGTVT`
- **Trang PDF:** `65`
- **Loại/mode:** `generic_table` / `header`
- **Trạng thái:** `needs_semantic_review`
- **Source hash:** `sha256:2b42f6ef3e8c96ce10c47ad477e5e356417c04c49a376a050b4a98ce14e6a177`
- **Vùng nguồn:** p.65, candidate #1, bbox=[85.2, 662.4, 538.56, 782.76]

### A. Bảng chuẩn hóa để đối chiếu PDF

| STT | Nội dung tính toán | Nội dung cải tạo |
| --- | --- | --- |
| STT | Nội dung tính toán | Nội dung cải tạo |
| 1 | Tính toán cơ cấu di chuyển | --- |
| 2 | Tính toán cơ cấu quay | --- |
| 3 | Tính toán hệ thống công tác | x |
| 4 | Tính toán hệ thống thủy lực | x |
| 5 | Tính toán cơ cấu phanh, dẫn động phanh di chuyển | --- |

### A2. Dòng semantic (cột → giá trị)

> Mỗi hàng được viết lại theo dạng `tên cột=giá trị`; ô trống được giữ nguyên dưới dạng `(trống trong bản gốc)`. Dòng tiêu đề lặp bị bỏ qua, còn dòng nhóm/merged vẫn giữ để đối chiếu bố cục.

- Cột chuẩn: STT; Nội dung tính toán; Nội dung cải tạo
- Hàng 1: STT=1; Nội dung tính toán=Tính toán cơ cấu di chuyển; Nội dung cải tạo=không áp dụng (ký hiệu --- trong bản gốc)
- Hàng 2: STT=2; Nội dung tính toán=Tính toán cơ cấu quay; Nội dung cải tạo=không áp dụng (ký hiệu --- trong bản gốc)
- Hàng 3: STT=3; Nội dung tính toán=Tính toán hệ thống công tác; Nội dung cải tạo=x
- Hàng 4: STT=4; Nội dung tính toán=Tính toán hệ thống thủy lực; Nội dung cải tạo=x
- Hàng 5: STT=5; Nội dung tính toán=Tính toán cơ cấu phanh, dẫn động phanh di chuyển; Nội dung cải tạo=không áp dụng (ký hiệu --- trong bản gốc)

**Thao tác parser:** append_row=5

### B. Semantic facts dự kiến dùng cho embedding

- **TT-47-2024-BGTVT::p65::t1::1** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 65–65: Hàng 1 xác định Tính toán cơ cấu di chuyển; Nội dung cải tạo: không áp dụng.
  - Nguồn: trang 65; hàng 1; ô nguồn: Nội dung cải tạo=---; Nội dung tính toán=Tính toán cơ cấu di chuyển; STT=1; confidence=0.92
- **TT-47-2024-BGTVT::p65::t1::2** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 65–65: Hàng 2 xác định Tính toán cơ cấu quay; Nội dung cải tạo: không áp dụng.
  - Nguồn: trang 65; hàng 2; ô nguồn: Nội dung cải tạo=---; Nội dung tính toán=Tính toán cơ cấu quay; STT=2; confidence=0.92
- **TT-47-2024-BGTVT::p65::t1::3** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 65–65: Hàng 3 xác định Tính toán hệ thống công tác; Nội dung cải tạo: có áp dụng.
  - Nguồn: trang 65; hàng 3; ô nguồn: Nội dung cải tạo=x; Nội dung tính toán=Tính toán hệ thống công tác; STT=3; confidence=0.92
- **TT-47-2024-BGTVT::p65::t1::4** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 65–65: Hàng 4 xác định Tính toán hệ thống thủy lực; Nội dung cải tạo: có áp dụng.
  - Nguồn: trang 65; hàng 4; ô nguồn: Nội dung cải tạo=x; Nội dung tính toán=Tính toán hệ thống thủy lực; STT=4; confidence=0.92
- **TT-47-2024-BGTVT::p65::t1::5** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 65–65: Hàng 5 xác định Tính toán cơ cấu phanh, dẫn động phanh di chuyển; Nội dung cải tạo: không áp dụng.
  - Nguồn: trang 65; hàng 5; ô nguồn: Nội dung cải tạo=---; Nội dung tính toán=Tính toán cơ cấu phanh, dẫn động phanh di chuyển; STT=5; confidence=0.92

### C. Checklist review

- [ ] Header/cột được nhận diện đúng
- [ ] Từng hàng, thứ tự và nội dung khớp PDF
- [ ] Merged cell/hàng tiếp nối giữa các trang đúng
- [ ] Số, đơn vị, ký hiệu, `x`, `---`, ô trống đúng nghĩa
- [ ] Không có fact thừa hoặc mất fact
- [ ] Có thể truy ngược fact về đúng trang/hàng/ô nguồn
- **Kết luận:** `PASS` / `FIX`
- **Ghi chú:**


---

## 26. TT-47-2024-BGTVT::p68::t1

- **Văn bản:** `TT-47-2024-BGTVT`
- **Trang PDF:** `68`
- **Loại/mode:** `generic_table` / `header`
- **Trạng thái:** `needs_semantic_review`
- **Source hash:** `sha256:cd6c955023707a1ecbda4ec20d5cc258aba5cd2314a507d07fa4018d8a10c51c`
- **Vùng nguồn:** p.68, candidate #1, bbox=[85.18, 370.32, 567.34, 425.28]

### A. Bảng chuẩn hóa để đối chiếu PDF

| Biển số đăng ký | Số động cơ | Số khung | Loại phương tiện |
| --- | --- | --- | --- |
| Biển số đăng ký | Số động cơ | Số khung | Loại phương tiện |
| ... | … | … | … |

### A2. Dòng semantic (cột → giá trị)

> Mỗi hàng được viết lại theo dạng `tên cột=giá trị`; ô trống được giữ nguyên dưới dạng `(trống trong bản gốc)`. Dòng tiêu đề lặp bị bỏ qua, còn dòng nhóm/merged vẫn giữ để đối chiếu bố cục.

- Cột chuẩn: Biển số đăng ký; Số động cơ; Số khung; Loại phương tiện
- Hàng không đánh số 1 (...): Biển số đăng ký=...; Số động cơ=…; Số khung=…; Loại phương tiện=…

**Thao tác parser:** append_row=1

### B. Semantic facts dự kiến dùng cho embedding

- **TT-47-2024-BGTVT::p68::t1::r1** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 68–68: Biểu mẫu có các trường/cột: Biển số đăng ký; Số động cơ; Số khung; Loại phương tiện; chưa có giá trị được điền.
  - Nguồn: trang 68; hàng (không đánh số); ô nguồn: (các ô trống/biểu mẫu); confidence=0.8

### C. Checklist review

- [ ] Header/cột được nhận diện đúng
- [ ] Từng hàng, thứ tự và nội dung khớp PDF
- [ ] Merged cell/hàng tiếp nối giữa các trang đúng
- [ ] Số, đơn vị, ký hiệu, `x`, `---`, ô trống đúng nghĩa
- [ ] Không có fact thừa hoặc mất fact
- [ ] Có thể truy ngược fact về đúng trang/hàng/ô nguồn
- **Kết luận:** `PASS` / `FIX`
- **Ghi chú:**


---

## 27. TT-47-2024-BGTVT::p68::t2

- **Văn bản:** `TT-47-2024-BGTVT`
- **Trang PDF:** `68`
- **Loại/mode:** `generic_table` / `header`
- **Trạng thái:** `needs_semantic_review`
- **Source hash:** `sha256:df30e3e07f544698f55a7dddf1e95b449d35f14d388ac1d660f15d53ea8d98c0`
- **Vùng nguồn:** p.68, candidate #2, bbox=[85.18, 446.64, 567.34, 543.96]

### A. Bảng chuẩn hóa để đối chiếu PDF

| TT | Tổng thành, hệ thống, nội dung cải tạo(*) | Theo thiết kế (**) | Kết quả kiểm tra thực tế(***) |
| --- | --- | --- | --- |
| TT | Tổng thành, hệ thống, nội dung cải tạo(*) | Theo thiết kế (**) | Kết quả kiểm tra thực tế(***) |
| 1 |  |  |  |
| ... |  |  |  |

### A2. Dòng semantic (cột → giá trị)

> Mỗi hàng được viết lại theo dạng `tên cột=giá trị`; ô trống được giữ nguyên dưới dạng `(trống trong bản gốc)`. Dòng tiêu đề lặp bị bỏ qua, còn dòng nhóm/merged vẫn giữ để đối chiếu bố cục.

- Cột chuẩn: TT; Tổng thành, hệ thống, nội dung cải tạo(*); Theo thiết kế (**); Kết quả kiểm tra thực tế(***)
- Hàng 1: TT=1; Tổng thành, hệ thống, nội dung cải tạo(*)=(trống trong bản gốc); Theo thiết kế (**)=(trống trong bản gốc); Kết quả kiểm tra thực tế(***)=(trống trong bản gốc)
- Hàng không đánh số 1 (...): TT=...; Tổng thành, hệ thống, nội dung cải tạo(*)=(trống trong bản gốc); Theo thiết kế (**)=(trống trong bản gốc); Kết quả kiểm tra thực tế(***)=(trống trong bản gốc)

**Thao tác parser:** append_row=2

### B. Semantic facts dự kiến dùng cho embedding

- **TT-47-2024-BGTVT::p68::t2::r1** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 68–68: Biểu mẫu có các trường/cột: TT; Tổng thành, hệ thống, nội dung cải tạo(*); Theo thiết kế (**); Kết quả kiểm tra thực tế(***); chưa có giá trị được điền.
  - Nguồn: trang 68; hàng (không đánh số); ô nguồn: (các ô trống/biểu mẫu); confidence=0.8

### C. Checklist review

- [ ] Header/cột được nhận diện đúng
- [ ] Từng hàng, thứ tự và nội dung khớp PDF
- [ ] Merged cell/hàng tiếp nối giữa các trang đúng
- [ ] Số, đơn vị, ký hiệu, `x`, `---`, ô trống đúng nghĩa
- [ ] Không có fact thừa hoặc mất fact
- [ ] Có thể truy ngược fact về đúng trang/hàng/ô nguồn
- **Kết luận:** `PASS` / `FIX`
- **Ghi chú:**


---

## 28. TT-47-2024-BGTVT::p70::t1

- **Văn bản:** `TT-47-2024-BGTVT`
- **Trang PDF:** `70`
- **Loại/mode:** `generic_table` / `header`
- **Trạng thái:** `needs_semantic_review`
- **Source hash:** `sha256:cd6c955023707a1ecbda4ec20d5cc258aba5cd2314a507d07fa4018d8a10c51c`
- **Vùng nguồn:** p.70, candidate #1, bbox=[85.18, 373.92, 567.34, 428.88]

### A. Bảng chuẩn hóa để đối chiếu PDF

| Biển số đăng ký | Số động cơ | Số khung | Loại phương tiện |
| --- | --- | --- | --- |
| Biển số đăng ký | Số động cơ | Số khung | Loại phương tiện |
| ... | … | … | … |

### A2. Dòng semantic (cột → giá trị)

> Mỗi hàng được viết lại theo dạng `tên cột=giá trị`; ô trống được giữ nguyên dưới dạng `(trống trong bản gốc)`. Dòng tiêu đề lặp bị bỏ qua, còn dòng nhóm/merged vẫn giữ để đối chiếu bố cục.

- Cột chuẩn: Biển số đăng ký; Số động cơ; Số khung; Loại phương tiện
- Hàng không đánh số 1 (...): Biển số đăng ký=...; Số động cơ=…; Số khung=…; Loại phương tiện=…

**Thao tác parser:** append_row=1

### B. Semantic facts dự kiến dùng cho embedding

- **TT-47-2024-BGTVT::p70::t1::r1** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 70–70: Biểu mẫu có các trường/cột: Biển số đăng ký; Số động cơ; Số khung; Loại phương tiện; chưa có giá trị được điền.
  - Nguồn: trang 70; hàng (không đánh số); ô nguồn: (các ô trống/biểu mẫu); confidence=0.8

### C. Checklist review

- [ ] Header/cột được nhận diện đúng
- [ ] Từng hàng, thứ tự và nội dung khớp PDF
- [ ] Merged cell/hàng tiếp nối giữa các trang đúng
- [ ] Số, đơn vị, ký hiệu, `x`, `---`, ô trống đúng nghĩa
- [ ] Không có fact thừa hoặc mất fact
- [ ] Có thể truy ngược fact về đúng trang/hàng/ô nguồn
- **Kết luận:** `PASS` / `FIX`
- **Ghi chú:**


---

## 29. TT-47-2024-BGTVT::p70::t2

- **Văn bản:** `TT-47-2024-BGTVT`
- **Trang PDF:** `70`
- **Loại/mode:** `generic_table` / `header`
- **Trạng thái:** `needs_semantic_review`
- **Source hash:** `sha256:e4608e81b233fe07f4f480e5c32bd39c68517bc080e1bbc0ac33ff5fea860829`
- **Vùng nguồn:** p.70, candidate #2, bbox=[85.18, 450.24, 567.34, 547.56]

### A. Bảng chuẩn hóa để đối chiếu PDF

| TT | Tổng thành, hệ thống, nội dung cải tạo(*) | Theo thiết kế(**) | Kết quả kiểm tra thực tế(***) |
| --- | --- | --- | --- |
| TT | Tổng thành, hệ thống, nội dung cải tạo(*) | Theo thiết kế(**) | Kết quả kiểm tra thực tế(***) |
| 1 |  |  |  |
| ...... |  |  |  |

### A2. Dòng semantic (cột → giá trị)

> Mỗi hàng được viết lại theo dạng `tên cột=giá trị`; ô trống được giữ nguyên dưới dạng `(trống trong bản gốc)`. Dòng tiêu đề lặp bị bỏ qua, còn dòng nhóm/merged vẫn giữ để đối chiếu bố cục.

- Cột chuẩn: TT; Tổng thành, hệ thống, nội dung cải tạo(*); Theo thiết kế(**); Kết quả kiểm tra thực tế(***)
- Hàng 1: TT=1; Tổng thành, hệ thống, nội dung cải tạo(*)=(trống trong bản gốc); Theo thiết kế(**)=(trống trong bản gốc); Kết quả kiểm tra thực tế(***)=(trống trong bản gốc)
- Hàng không đánh số 1 (......): TT=......; Tổng thành, hệ thống, nội dung cải tạo(*)=(trống trong bản gốc); Theo thiết kế(**)=(trống trong bản gốc); Kết quả kiểm tra thực tế(***)=(trống trong bản gốc)

**Thao tác parser:** append_row=2

### B. Semantic facts dự kiến dùng cho embedding

- **TT-47-2024-BGTVT::p70::t2::r1** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 70–70: Biểu mẫu có các trường/cột: TT; Tổng thành, hệ thống, nội dung cải tạo(*); Theo thiết kế(**); Kết quả kiểm tra thực tế(***); chưa có giá trị được điền.
  - Nguồn: trang 70; hàng (không đánh số); ô nguồn: (các ô trống/biểu mẫu); confidence=0.8

### C. Checklist review

- [ ] Header/cột được nhận diện đúng
- [ ] Từng hàng, thứ tự và nội dung khớp PDF
- [ ] Merged cell/hàng tiếp nối giữa các trang đúng
- [ ] Số, đơn vị, ký hiệu, `x`, `---`, ô trống đúng nghĩa
- [ ] Không có fact thừa hoặc mất fact
- [ ] Có thể truy ngược fact về đúng trang/hàng/ô nguồn
- **Kết luận:** `PASS` / `FIX`
- **Ghi chú:**


---

## 30. TT-47-2024-BGTVT::p75-76::t1

- **Văn bản:** `TT-47-2024-BGTVT`
- **Trang PDF:** `75–76`
- **Loại/mode:** `generic_table` / `header`
- **Trạng thái:** `needs_semantic_review`
- **Source hash:** `sha256:3c847a749f0adb3ae87f348a221c12df0095abeeb56d5098a5f1a95f23568715`
- **Vùng nguồn:** p.75, candidate #1, bbox=[90.72, 525.96, 545.76, 745.32]; p.76, candidate #1, bbox=[90.72, 56.88, 545.76, 218.4]

### A. Bảng chuẩn hóa để đối chiếu PDF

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

### A2. Dòng semantic (cột → giá trị)

> Mỗi hàng được viết lại theo dạng `tên cột=giá trị`; ô trống được giữ nguyên dưới dạng `(trống trong bản gốc)`. Dòng tiêu đề lặp bị bỏ qua, còn dòng nhóm/merged vẫn giữ để đối chiếu bố cục.

- Cột chuẩn: ST T; Thông số kỹ thuật; Đơn vị; Xe cơ giới trước cải tạo; Xe cơ giới sau cải tạo
- Hàng 1: ST T=1; Thông số kỹ thuật=Loại phương tiện; Đơn vị=không áp dụng (ký hiệu --- trong bản gốc); Xe cơ giới trước cải tạo=(trống trong bản gốc); Xe cơ giới sau cải tạo=(trống trong bản gốc)
- Hàng 2: ST T=2; Thông số kỹ thuật=Xe sử dụng năng lượng sạch, năng lượng xanh, thân thiện môi trường; Đơn vị=không áp dụng (ký hiệu --- trong bản gốc); Xe cơ giới trước cải tạo=□ Có; Xe cơ giới sau cải tạo=□ Có
- Hàng 3: ST T=3; Thông số kỹ thuật=Cho phép tự động hóa điều khiển; Đơn vị=không áp dụng (ký hiệu --- trong bản gốc); Xe cơ giới trước cải tạo=□ Một phần □ Toàn phần; Xe cơ giới sau cải tạo=□ Một phần □ Toàn phần
- Hàng 4: ST T=4; Thông số kỹ thuật=Kích thước bao ngoài (dài x rộng x cao); Đơn vị=mm; Xe cơ giới trước cải tạo=(trống trong bản gốc); Xe cơ giới sau cải tạo=(trống trong bản gốc)
- Hàng 5: ST T=5; Thông số kỹ thuật=Khoảng cách trục; Đơn vị=mm; Xe cơ giới trước cải tạo=(trống trong bản gốc); Xe cơ giới sau cải tạo=(trống trong bản gốc)
- Hàng 6: ST T=6; Thông số kỹ thuật=Vết bánh xe (trước/sau); Đơn vị=mm; Xe cơ giới trước cải tạo=(trống trong bản gốc); Xe cơ giới sau cải tạo=(trống trong bản gốc)
- Hàng 7: ST T=7; Thông số kỹ thuật=Khối lượng bản thân; Đơn vị=kg; Xe cơ giới trước cải tạo=(trống trong bản gốc); Xe cơ giới sau cải tạo=(trống trong bản gốc)
- Hàng 8: ST T=8; Thông số kỹ thuật=Số người cho phép chở (ngồi/đứng/nằm): (không bao gồm người lái); Đơn vị=người; Xe cơ giới trước cải tạo=(trống trong bản gốc); Xe cơ giới sau cải tạo=(trống trong bản gốc)
- Hàng 9: ST T=9; Thông số kỹ thuật=Khối lượng hàng chuyên chở cho phép tham gia giao thông; Đơn vị=kg; Xe cơ giới trước cải tạo=(trống trong bản gốc); Xe cơ giới sau cải tạo=(trống trong bản gốc)
- Hàng 10: ST T=10; Thông số kỹ thuật=Khối lượng toàn bộ cho phép tham gia giao thông; Đơn vị=kg; Xe cơ giới trước cải tạo=(trống trong bản gốc); Xe cơ giới sau cải tạo=(trống trong bản gốc)
- Hàng 11: ST T=11; Thông số kỹ thuật=Động cơ; Đơn vị=(trống trong bản gốc); Xe cơ giới trước cải tạo=(trống trong bản gốc); Xe cơ giới sau cải tạo=(trống trong bản gốc)
- Hàng không đánh số 1 (…): ST T=…; Thông số kỹ thuật=Các thông số kỹ thuật khác của xe cơ giới nếu có thay đổi do cải tạo; Đơn vị=(trống trong bản gốc); Xe cơ giới trước cải tạo=(trống trong bản gốc); Xe cơ giới sau cải tạo=(trống trong bản gốc)

**Thao tác parser:** append_row=12

### B. Semantic facts dự kiến dùng cho embedding

- **TT-47-2024-BGTVT::p75-76::t1::1** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 75–76: Hàng 1 xác định Loại phương tiện; Đơn vị: không áp dụng.
  - Nguồn: trang 75–76; hàng 1; ô nguồn: ST T=1; Thông số kỹ thuật=Loại phương tiện; Đơn vị=---; confidence=0.92
- **TT-47-2024-BGTVT::p75-76::t1::2** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 75–76: Hàng 2 xác định Xe sử dụng năng lượng sạch, năng lượng xanh, thân thiện môi trường; Đơn vị: không áp dụng; Xe cơ giới trước cải tạo: □ Có; Xe cơ giới sau cải tạo: □ Có.
  - Nguồn: trang 75–76; hàng 2; ô nguồn: ST T=2; Thông số kỹ thuật=Xe sử dụng năng lượng sạch, năng lượng xanh, thân thiện môi trường; Xe cơ giới sau cải tạo=□ Có; Xe cơ giới trước cải tạo=□ Có; Đơn vị=---; confidence=0.92
- **TT-47-2024-BGTVT::p75-76::t1::3** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 75–76: Hàng 3 xác định Cho phép tự động hóa điều khiển; Đơn vị: không áp dụng; Xe cơ giới trước cải tạo: □ Một phần □ Toàn phần; Xe cơ giới sau cải tạo: □ Một phần □ Toàn phần.
  - Nguồn: trang 75–76; hàng 3; ô nguồn: ST T=3; Thông số kỹ thuật=Cho phép tự động hóa điều khiển; Xe cơ giới sau cải tạo=□ Một phần □ Toàn phần; Xe cơ giới trước cải tạo=□ Một phần □ Toàn phần; Đơn vị=---; confidence=0.92
- **TT-47-2024-BGTVT::p75-76::t1::4** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 75–76: Hàng 4 xác định Kích thước bao ngoài (dài x rộng x cao); Đơn vị: mm.
  - Nguồn: trang 75–76; hàng 4; ô nguồn: ST T=4; Thông số kỹ thuật=Kích thước bao ngoài (dài x rộng x cao); Đơn vị=mm; confidence=0.92
- **TT-47-2024-BGTVT::p75-76::t1::5** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 75–76: Hàng 5 xác định Khoảng cách trục; Đơn vị: mm.
  - Nguồn: trang 75–76; hàng 5; ô nguồn: ST T=5; Thông số kỹ thuật=Khoảng cách trục; Đơn vị=mm; confidence=0.92
- **TT-47-2024-BGTVT::p75-76::t1::6** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 75–76: Hàng 6 xác định Vết bánh xe (trước/sau); Đơn vị: mm.
  - Nguồn: trang 75–76; hàng 6; ô nguồn: ST T=6; Thông số kỹ thuật=Vết bánh xe (trước/sau); Đơn vị=mm; confidence=0.92
- **TT-47-2024-BGTVT::p75-76::t1::7** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 75–76: Hàng 7 xác định Khối lượng bản thân; Đơn vị: kg.
  - Nguồn: trang 75–76; hàng 7; ô nguồn: ST T=7; Thông số kỹ thuật=Khối lượng bản thân; Đơn vị=kg; confidence=0.92
- **TT-47-2024-BGTVT::p75-76::t1::8** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 75–76: Hàng 8 xác định Số người cho phép chở (ngồi/đứng/nằm): (không bao gồm người lái); Đơn vị: người.
  - Nguồn: trang 75–76; hàng 8; ô nguồn: ST T=8; Thông số kỹ thuật=Số người cho phép chở (ngồi/đứng/nằm): (không bao gồm người lái); Đơn vị=người; confidence=0.92
- **TT-47-2024-BGTVT::p75-76::t1::9** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 75–76: Hàng 9 xác định Khối lượng hàng chuyên chở cho phép tham gia giao thông; Đơn vị: kg.
  - Nguồn: trang 75–76; hàng 9; ô nguồn: ST T=9; Thông số kỹ thuật=Khối lượng hàng chuyên chở cho phép tham gia giao thông; Đơn vị=kg; confidence=0.92
- **TT-47-2024-BGTVT::p75-76::t1::10** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 75–76: Hàng 10 xác định Khối lượng toàn bộ cho phép tham gia giao thông; Đơn vị: kg.
  - Nguồn: trang 75–76; hàng 10; ô nguồn: ST T=10; Thông số kỹ thuật=Khối lượng toàn bộ cho phép tham gia giao thông; Đơn vị=kg; confidence=0.92
- **TT-47-2024-BGTVT::p75-76::t1::11** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 75–76: Hàng 11 của biểu mẫu có trường Động cơ; các giá trị chi tiết chưa được điền.
  - Nguồn: trang 75–76; hàng 11; ô nguồn: ST T=11; Thông số kỹ thuật=Động cơ; confidence=0.92
- **TT-47-2024-BGTVT::p75-76::t1::r12** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 75–76: Biểu mẫu có trường: Các thông số kỹ thuật khác của xe cơ giới nếu có thay đổi do cải tạo; giá trị chi tiết cần điền hiện đang để trống.
  - Nguồn: trang 75–76; hàng (không đánh số); ô nguồn: ST T=…; Thông số kỹ thuật=Các thông số kỹ thuật khác của xe cơ giới nếu có thay đổi do cải tạo; confidence=0.92

### C. Checklist review

- [ ] Header/cột được nhận diện đúng
- [ ] Từng hàng, thứ tự và nội dung khớp PDF
- [ ] Merged cell/hàng tiếp nối giữa các trang đúng
- [ ] Số, đơn vị, ký hiệu, `x`, `---`, ô trống đúng nghĩa
- [ ] Không có fact thừa hoặc mất fact
- [ ] Có thể truy ngược fact về đúng trang/hàng/ô nguồn
- **Kết luận:** `PASS` / `FIX`
- **Ghi chú:**


---

## 31. TT-47-2024-BGTVT::p77::t1

- **Văn bản:** `TT-47-2024-BGTVT`
- **Trang PDF:** `77`
- **Loại/mode:** `generic_table` / `header`
- **Trạng thái:** `needs_semantic_review`
- **Source hash:** `sha256:598c52de3efe7362053ee99940b3d272765cf4f052b555ee1f3eab243f84d6a0`
- **Vùng nguồn:** p.77, candidate #1, bbox=[85.31, 139.8, 552.6, 277.2]

### A. Bảng chuẩn hóa để đối chiếu PDF

| STT | Thông số kỹ thuật | Đơn vị | Xe máy chuyên dùng trước cải tạo | Xe máy chuyên dùng sau cải tạo |
| --- | --- | --- | --- | --- |
| STT | Thông số kỹ thuật | Đơn vị | Xe máy chuyên dùng trước cải tạo | Xe máy chuyên dùng sau cải tạo |
| 1 | Loại phương tiện |  |  |  |
| 2 | Kích thước bao (dài x rộng x cao) | mm |  |  |
| 3 | Ký hiệu/loại động cơ |  |  |  |
| 4 | Công suất lớn nhất/tốc độ quay | kW/rpm |  |  |
| 5 | Khối lượng bản thân | kg |  |  |

### A2. Dòng semantic (cột → giá trị)

> Mỗi hàng được viết lại theo dạng `tên cột=giá trị`; ô trống được giữ nguyên dưới dạng `(trống trong bản gốc)`. Dòng tiêu đề lặp bị bỏ qua, còn dòng nhóm/merged vẫn giữ để đối chiếu bố cục.

- Cột chuẩn: STT; Thông số kỹ thuật; Đơn vị; Xe máy chuyên dùng trước cải tạo; Xe máy chuyên dùng sau cải tạo
- Hàng 1: STT=1; Thông số kỹ thuật=Loại phương tiện; Đơn vị=(trống trong bản gốc); Xe máy chuyên dùng trước cải tạo=(trống trong bản gốc); Xe máy chuyên dùng sau cải tạo=(trống trong bản gốc)
- Hàng 2: STT=2; Thông số kỹ thuật=Kích thước bao (dài x rộng x cao); Đơn vị=mm; Xe máy chuyên dùng trước cải tạo=(trống trong bản gốc); Xe máy chuyên dùng sau cải tạo=(trống trong bản gốc)
- Hàng 3: STT=3; Thông số kỹ thuật=Ký hiệu/loại động cơ; Đơn vị=(trống trong bản gốc); Xe máy chuyên dùng trước cải tạo=(trống trong bản gốc); Xe máy chuyên dùng sau cải tạo=(trống trong bản gốc)
- Hàng 4: STT=4; Thông số kỹ thuật=Công suất lớn nhất/tốc độ quay; Đơn vị=kW/rpm; Xe máy chuyên dùng trước cải tạo=(trống trong bản gốc); Xe máy chuyên dùng sau cải tạo=(trống trong bản gốc)
- Hàng 5: STT=5; Thông số kỹ thuật=Khối lượng bản thân; Đơn vị=kg; Xe máy chuyên dùng trước cải tạo=(trống trong bản gốc); Xe máy chuyên dùng sau cải tạo=(trống trong bản gốc)

**Thao tác parser:** append_row=5

### B. Semantic facts dự kiến dùng cho embedding

- **TT-47-2024-BGTVT::p77::t1::1** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 77–77: Hàng 1 của biểu mẫu có trường Loại phương tiện; các giá trị chi tiết chưa được điền.
  - Nguồn: trang 77; hàng 1; ô nguồn: STT=1; Thông số kỹ thuật=Loại phương tiện; confidence=0.92
- **TT-47-2024-BGTVT::p77::t1::2** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 77–77: Hàng 2 xác định Kích thước bao (dài x rộng x cao); Đơn vị: mm.
  - Nguồn: trang 77; hàng 2; ô nguồn: STT=2; Thông số kỹ thuật=Kích thước bao (dài x rộng x cao); Đơn vị=mm; confidence=0.92
- **TT-47-2024-BGTVT::p77::t1::3** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 77–77: Hàng 3 của biểu mẫu có trường Ký hiệu/loại động cơ; các giá trị chi tiết chưa được điền.
  - Nguồn: trang 77; hàng 3; ô nguồn: STT=3; Thông số kỹ thuật=Ký hiệu/loại động cơ; confidence=0.92
- **TT-47-2024-BGTVT::p77::t1::4** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 77–77: Hàng 4 xác định Công suất lớn nhất/tốc độ quay; Đơn vị: kW/rpm.
  - Nguồn: trang 77; hàng 4; ô nguồn: STT=4; Thông số kỹ thuật=Công suất lớn nhất/tốc độ quay; Đơn vị=kW/rpm; confidence=0.92
- **TT-47-2024-BGTVT::p77::t1::5** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 77–77: Hàng 5 xác định Khối lượng bản thân; Đơn vị: kg.
  - Nguồn: trang 77; hàng 5; ô nguồn: STT=5; Thông số kỹ thuật=Khối lượng bản thân; Đơn vị=kg; confidence=0.92

### C. Checklist review

- [ ] Header/cột được nhận diện đúng
- [ ] Từng hàng, thứ tự và nội dung khớp PDF
- [ ] Merged cell/hàng tiếp nối giữa các trang đúng
- [ ] Số, đơn vị, ký hiệu, `x`, `---`, ô trống đúng nghĩa
- [ ] Không có fact thừa hoặc mất fact
- [ ] Có thể truy ngược fact về đúng trang/hàng/ô nguồn
- **Kết luận:** `PASS` / `FIX`
- **Ghi chú:**


---

## 32. TT-47-2024-BGTVT::p77::t2

- **Văn bản:** `TT-47-2024-BGTVT`
- **Trang PDF:** `77`
- **Loại/mode:** `generic_table` / `header`
- **Trạng thái:** `needs_semantic_review`
- **Source hash:** `sha256:42f52b2800526b00b3afdfe822253572544f3817f50e224cba5588778e4a69c3`
- **Vùng nguồn:** p.77, candidate #2, bbox=[85.31, 298.68, 552.6, 349.08]

### A. Bảng chuẩn hóa để đối chiếu PDF

| STT | Thông số kỹ thuật | Đơn vị | Xe máy chuyên dùng trước cải tạo | Xe máy chuyên dùng sau cải tạo |
| --- | --- | --- | --- | --- |
| STT | Thông số kỹ thuật | Đơn vị | Xe máy chuyên dùng trước cải tạo | Xe máy chuyên dùng sau cải tạo |
| 1 |  |  |  |  |

### A2. Dòng semantic (cột → giá trị)

> Mỗi hàng được viết lại theo dạng `tên cột=giá trị`; ô trống được giữ nguyên dưới dạng `(trống trong bản gốc)`. Dòng tiêu đề lặp bị bỏ qua, còn dòng nhóm/merged vẫn giữ để đối chiếu bố cục.

- Cột chuẩn: STT; Thông số kỹ thuật; Đơn vị; Xe máy chuyên dùng trước cải tạo; Xe máy chuyên dùng sau cải tạo
- Hàng 1: STT=1; Thông số kỹ thuật=(trống trong bản gốc); Đơn vị=(trống trong bản gốc); Xe máy chuyên dùng trước cải tạo=(trống trong bản gốc); Xe máy chuyên dùng sau cải tạo=(trống trong bản gốc)

**Thao tác parser:** append_row=1

### B. Semantic facts dự kiến dùng cho embedding

- **TT-47-2024-BGTVT::p77::t2::r1** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 77–77: Biểu mẫu có các trường/cột: STT; Thông số kỹ thuật; Đơn vị; Xe máy chuyên dùng trước cải tạo; Xe máy chuyên dùng sau cải tạo; chưa có giá trị được điền.
  - Nguồn: trang 77; hàng (không đánh số); ô nguồn: (các ô trống/biểu mẫu); confidence=0.8

### C. Checklist review

- [ ] Header/cột được nhận diện đúng
- [ ] Từng hàng, thứ tự và nội dung khớp PDF
- [ ] Merged cell/hàng tiếp nối giữa các trang đúng
- [ ] Số, đơn vị, ký hiệu, `x`, `---`, ô trống đúng nghĩa
- [ ] Không có fact thừa hoặc mất fact
- [ ] Có thể truy ngược fact về đúng trang/hàng/ô nguồn
- **Kết luận:** `PASS` / `FIX`
- **Ghi chú:**


---

## 33. TT-47-2024-BGTVT::p78::t1

- **Văn bản:** `TT-47-2024-BGTVT`
- **Trang PDF:** `78`
- **Loại/mode:** `generic_table` / `header`
- **Trạng thái:** `needs_semantic_review`
- **Source hash:** `sha256:fba2cad9e4d2fcd3e8f9a80cf7c4c15a3fed1f3d6aabf24e9cdb295d03f8c64a`
- **Vùng nguồn:** p.78, candidate #1, bbox=[90.72, 468.24, 545.76, 676.32]

### A. Bảng chuẩn hóa để đối chiếu PDF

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

### A2. Dòng semantic (cột → giá trị)

> Mỗi hàng được viết lại theo dạng `tên cột=giá trị`; ô trống được giữ nguyên dưới dạng `(trống trong bản gốc)`. Dòng tiêu đề lặp bị bỏ qua, còn dòng nhóm/merged vẫn giữ để đối chiếu bố cục.

- Cột chuẩn: STT; Thông số kỹ thuật; Đơn vị; Xe mô tô, xe gắn máy trước cải tạo; Xe mô tô, xe gắn máy sau cải tạo
- Hàng 1: STT=1; Thông số kỹ thuật=Loại phương tiện; Đơn vị=(trống trong bản gốc); Xe mô tô, xe gắn máy trước cải tạo=(trống trong bản gốc); Xe mô tô, xe gắn máy sau cải tạo=(trống trong bản gốc)
- Hàng 2: STT=2; Thông số kỹ thuật=Kích thước bao (dài x rộng x cao); Đơn vị=mm; Xe mô tô, xe gắn máy trước cải tạo=(trống trong bản gốc); Xe mô tô, xe gắn máy sau cải tạo=(trống trong bản gốc)
- Hàng 3: STT=3; Thông số kỹ thuật=Chiều dài cơ sở; Đơn vị=mm; Xe mô tô, xe gắn máy trước cải tạo=(trống trong bản gốc); Xe mô tô, xe gắn máy sau cải tạo=(trống trong bản gốc)
- Hàng 4: STT=4; Thông số kỹ thuật=Khối lượng bản thân; Đơn vị=kg; Xe mô tô, xe gắn máy trước cải tạo=(trống trong bản gốc); Xe mô tô, xe gắn máy sau cải tạo=(trống trong bản gốc)
- Hàng 5: STT=5; Thông số kỹ thuật=Số người cho phép chở; Đơn vị=người; Xe mô tô, xe gắn máy trước cải tạo=(trống trong bản gốc); Xe mô tô, xe gắn máy sau cải tạo=(trống trong bản gốc)
- Hàng 6: STT=6; Thông số kỹ thuật=Khối lượng toàn bộ; Đơn vị=kg; Xe mô tô, xe gắn máy trước cải tạo=(trống trong bản gốc); Xe mô tô, xe gắn máy sau cải tạo=(trống trong bản gốc)
- Hàng 7: STT=7; Thông số kỹ thuật=Động cơ; Đơn vị=(trống trong bản gốc); Xe mô tô, xe gắn máy trước cải tạo=(trống trong bản gốc); Xe mô tô, xe gắn máy sau cải tạo=(trống trong bản gốc)
- Hàng không đánh số 1 (.....): STT=.....; Thông số kỹ thuật=Các thông số kỹ thuật khác của xe mô tô, xe gắn máy nếu có thay đổi; Đơn vị=(trống trong bản gốc); Xe mô tô, xe gắn máy trước cải tạo=(trống trong bản gốc); Xe mô tô, xe gắn máy sau cải tạo=(trống trong bản gốc)

**Thao tác parser:** append_row=8

### B. Semantic facts dự kiến dùng cho embedding

- **TT-47-2024-BGTVT::p78::t1::1** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 78–78: Hàng 1 của biểu mẫu có trường Loại phương tiện; các giá trị chi tiết chưa được điền.
  - Nguồn: trang 78; hàng 1; ô nguồn: STT=1; Thông số kỹ thuật=Loại phương tiện; confidence=0.92
- **TT-47-2024-BGTVT::p78::t1::2** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 78–78: Hàng 2 xác định Kích thước bao (dài x rộng x cao); Đơn vị: mm.
  - Nguồn: trang 78; hàng 2; ô nguồn: STT=2; Thông số kỹ thuật=Kích thước bao (dài x rộng x cao); Đơn vị=mm; confidence=0.92
- **TT-47-2024-BGTVT::p78::t1::3** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 78–78: Hàng 3 xác định Chiều dài cơ sở; Đơn vị: mm.
  - Nguồn: trang 78; hàng 3; ô nguồn: STT=3; Thông số kỹ thuật=Chiều dài cơ sở; Đơn vị=mm; confidence=0.92
- **TT-47-2024-BGTVT::p78::t1::4** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 78–78: Hàng 4 xác định Khối lượng bản thân; Đơn vị: kg.
  - Nguồn: trang 78; hàng 4; ô nguồn: STT=4; Thông số kỹ thuật=Khối lượng bản thân; Đơn vị=kg; confidence=0.92
- **TT-47-2024-BGTVT::p78::t1::5** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 78–78: Hàng 5 xác định Số người cho phép chở; Đơn vị: người.
  - Nguồn: trang 78; hàng 5; ô nguồn: STT=5; Thông số kỹ thuật=Số người cho phép chở; Đơn vị=người; confidence=0.92
- **TT-47-2024-BGTVT::p78::t1::6** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 78–78: Hàng 6 xác định Khối lượng toàn bộ; Đơn vị: kg.
  - Nguồn: trang 78; hàng 6; ô nguồn: STT=6; Thông số kỹ thuật=Khối lượng toàn bộ; Đơn vị=kg; confidence=0.92
- **TT-47-2024-BGTVT::p78::t1::7** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 78–78: Hàng 7 của biểu mẫu có trường Động cơ; các giá trị chi tiết chưa được điền.
  - Nguồn: trang 78; hàng 7; ô nguồn: STT=7; Thông số kỹ thuật=Động cơ; confidence=0.92
- **TT-47-2024-BGTVT::p78::t1::r8** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 78–78: Biểu mẫu có trường: Các thông số kỹ thuật khác của xe mô tô, xe gắn máy nếu có thay đổi; giá trị chi tiết cần điền hiện đang để trống.
  - Nguồn: trang 78; hàng (không đánh số); ô nguồn: STT=.....; Thông số kỹ thuật=Các thông số kỹ thuật khác của xe mô tô, xe gắn máy nếu có thay đổi; confidence=0.92

### C. Checklist review

- [ ] Header/cột được nhận diện đúng
- [ ] Từng hàng, thứ tự và nội dung khớp PDF
- [ ] Merged cell/hàng tiếp nối giữa các trang đúng
- [ ] Số, đơn vị, ký hiệu, `x`, `---`, ô trống đúng nghĩa
- [ ] Không có fact thừa hoặc mất fact
- [ ] Có thể truy ngược fact về đúng trang/hàng/ô nguồn
- **Kết luận:** `PASS` / `FIX`
- **Ghi chú:**


---

## 34. TT-47-2024-BGTVT::p80::t1

- **Văn bản:** `TT-47-2024-BGTVT`
- **Trang PDF:** `80`
- **Loại/mode:** `generic_table` / `header`
- **Trạng thái:** `needs_semantic_review`
- **Source hash:** `sha256:44194c50998f5c3f2e8bfd33f318a2e833f63c32fdff17e17a6a994383809dad`
- **Vùng nguồn:** p.80, candidate #1, bbox=[85.32, 354.12, 538.44, 405.96]

### A. Bảng chuẩn hóa để đối chiếu PDF

| TT | Biển đăng ký | Số động cơ | Số khung | Ký hiệu thiết kế |
| --- | --- | --- | --- | --- |
| TT | Biển đăng ký | Số động cơ | Số khung | Ký hiệu thiết kế |

### A2. Dòng semantic (cột → giá trị)

> Mỗi hàng được viết lại theo dạng `tên cột=giá trị`; ô trống được giữ nguyên dưới dạng `(trống trong bản gốc)`. Dòng tiêu đề lặp bị bỏ qua, còn dòng nhóm/merged vẫn giữ để đối chiếu bố cục.

- Cột chuẩn: TT; Biển đăng ký; Số động cơ; Số khung; Ký hiệu thiết kế

**Thao tác parser:** drop_blank_layout_row=1

### B. Semantic facts dự kiến dùng cho embedding

- **TT-47-2024-BGTVT::p80::t1::r1** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 80–80: Biểu mẫu có các trường/cột: TT; Biển đăng ký; Số động cơ; Số khung; Ký hiệu thiết kế; chưa có giá trị được điền.
  - Nguồn: trang 80; hàng (không đánh số); ô nguồn: (các ô trống/biểu mẫu); confidence=0.8

### C. Checklist review

- [ ] Header/cột được nhận diện đúng
- [ ] Từng hàng, thứ tự và nội dung khớp PDF
- [ ] Merged cell/hàng tiếp nối giữa các trang đúng
- [ ] Số, đơn vị, ký hiệu, `x`, `---`, ô trống đúng nghĩa
- [ ] Không có fact thừa hoặc mất fact
- [ ] Có thể truy ngược fact về đúng trang/hàng/ô nguồn
- **Kết luận:** `PASS` / `FIX`
- **Ghi chú:**


---

## 35. TT-47-2024-BGTVT::p80::t2

- **Văn bản:** `TT-47-2024-BGTVT`
- **Trang PDF:** `80`
- **Loại/mode:** `generic_table` / `header`
- **Trạng thái:** `needs_semantic_review`
- **Source hash:** `sha256:8ca7d00c8a4c553cf43295513a661684c2be581774b5e6d25caee7c70f2d42fe`
- **Vùng nguồn:** p.80, candidate #2, bbox=[70.44, 434.64, 553.2, 683.04]

### A. Bảng chuẩn hóa để đối chiếu PDF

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

### A2. Dòng semantic (cột → giá trị)

> Mỗi hàng được viết lại theo dạng `tên cột=giá trị`; ô trống được giữ nguyên dưới dạng `(trống trong bản gốc)`. Dòng tiêu đề lặp bị bỏ qua, còn dòng nhóm/merged vẫn giữ để đối chiếu bố cục.

- Cột chuẩn: TT; Thông số kỹ thuật; Đơn vị; Xe cơ giới trước cải tạo; Xe cơ giới sau cải tạo
- Hàng 1: TT=1; Thông số kỹ thuật=Loại phương tiện; Đơn vị=không áp dụng (ký hiệu --- trong bản gốc); Xe cơ giới trước cải tạo=(trống trong bản gốc); Xe cơ giới sau cải tạo=(trống trong bản gốc)
- Hàng 2: TT=2; Thông số kỹ thuật=Kích thước bao ngoài (dài x rộng x cao); Đơn vị=mm; Xe cơ giới trước cải tạo=(trống trong bản gốc); Xe cơ giới sau cải tạo=(trống trong bản gốc)
- Hàng 3: TT=3; Thông số kỹ thuật=Khoảng cách trục; Đơn vị=mm; Xe cơ giới trước cải tạo=(trống trong bản gốc); Xe cơ giới sau cải tạo=(trống trong bản gốc)
- Hàng 4: TT=4; Thông số kỹ thuật=Vết bánh xe (trước/sau); Đơn vị=mm; Xe cơ giới trước cải tạo=(trống trong bản gốc); Xe cơ giới sau cải tạo=(trống trong bản gốc)
- Hàng 5: TT=5; Thông số kỹ thuật=Khối lượng bản thân; Đơn vị=kg; Xe cơ giới trước cải tạo=(trống trong bản gốc); Xe cơ giới sau cải tạo=(trống trong bản gốc)
- Hàng 6: TT=6; Thông số kỹ thuật=Số người cho phép chở (ngồi/đứng/nằm): (không bao gồm người lái); Đơn vị=người; Xe cơ giới trước cải tạo=(trống trong bản gốc); Xe cơ giới sau cải tạo=(trống trong bản gốc)
- Hàng 7: TT=7; Thông số kỹ thuật=Khối lượng hàng chuyên chở cho phép lớn nhất; Đơn vị=kg; Xe cơ giới trước cải tạo=(trống trong bản gốc); Xe cơ giới sau cải tạo=(trống trong bản gốc)
- Hàng 8: TT=8; Thông số kỹ thuật=Khối lượng toàn bộ cho phép lớn nhất; Đơn vị=kg; Xe cơ giới trước cải tạo=(trống trong bản gốc); Xe cơ giới sau cải tạo=(trống trong bản gốc)
- Hàng không đánh số 1 (…): TT=…; Thông số kỹ thuật=Các thông số kỹ thuật khác của xe cơ giới có thay đổi sau cải tạo; Đơn vị=(trống trong bản gốc); Xe cơ giới trước cải tạo=(trống trong bản gốc); Xe cơ giới sau cải tạo=(trống trong bản gốc)

**Thao tác parser:** append_row=9

### B. Semantic facts dự kiến dùng cho embedding

- **TT-47-2024-BGTVT::p80::t2::1** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 80–80: Hàng 1 xác định Loại phương tiện; Đơn vị: không áp dụng.
  - Nguồn: trang 80; hàng 1; ô nguồn: TT=1; Thông số kỹ thuật=Loại phương tiện; Đơn vị=---; confidence=0.92
- **TT-47-2024-BGTVT::p80::t2::2** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 80–80: Hàng 2 xác định Kích thước bao ngoài (dài x rộng x cao); Đơn vị: mm.
  - Nguồn: trang 80; hàng 2; ô nguồn: TT=2; Thông số kỹ thuật=Kích thước bao ngoài (dài x rộng x cao); Đơn vị=mm; confidence=0.92
- **TT-47-2024-BGTVT::p80::t2::3** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 80–80: Hàng 3 xác định Khoảng cách trục; Đơn vị: mm.
  - Nguồn: trang 80; hàng 3; ô nguồn: TT=3; Thông số kỹ thuật=Khoảng cách trục; Đơn vị=mm; confidence=0.92
- **TT-47-2024-BGTVT::p80::t2::4** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 80–80: Hàng 4 xác định Vết bánh xe (trước/sau); Đơn vị: mm.
  - Nguồn: trang 80; hàng 4; ô nguồn: TT=4; Thông số kỹ thuật=Vết bánh xe (trước/sau); Đơn vị=mm; confidence=0.92
- **TT-47-2024-BGTVT::p80::t2::5** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 80–80: Hàng 5 xác định Khối lượng bản thân; Đơn vị: kg.
  - Nguồn: trang 80; hàng 5; ô nguồn: TT=5; Thông số kỹ thuật=Khối lượng bản thân; Đơn vị=kg; confidence=0.92
- **TT-47-2024-BGTVT::p80::t2::6** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 80–80: Hàng 6 xác định Số người cho phép chở (ngồi/đứng/nằm): (không bao gồm người lái); Đơn vị: người.
  - Nguồn: trang 80; hàng 6; ô nguồn: TT=6; Thông số kỹ thuật=Số người cho phép chở (ngồi/đứng/nằm): (không bao gồm người lái); Đơn vị=người; confidence=0.92
- **TT-47-2024-BGTVT::p80::t2::7** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 80–80: Hàng 7 xác định Khối lượng hàng chuyên chở cho phép lớn nhất; Đơn vị: kg.
  - Nguồn: trang 80; hàng 7; ô nguồn: TT=7; Thông số kỹ thuật=Khối lượng hàng chuyên chở cho phép lớn nhất; Đơn vị=kg; confidence=0.92
- **TT-47-2024-BGTVT::p80::t2::8** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 80–80: Hàng 8 xác định Khối lượng toàn bộ cho phép lớn nhất; Đơn vị: kg.
  - Nguồn: trang 80; hàng 8; ô nguồn: TT=8; Thông số kỹ thuật=Khối lượng toàn bộ cho phép lớn nhất; Đơn vị=kg; confidence=0.92
- **TT-47-2024-BGTVT::p80::t2::r9** — Trong TT-47-2024-BGTVT, bảng tại PDF trang 80–80: Biểu mẫu có trường: Các thông số kỹ thuật khác của xe cơ giới có thay đổi sau cải tạo; giá trị chi tiết cần điền hiện đang để trống.
  - Nguồn: trang 80; hàng (không đánh số); ô nguồn: TT=…; Thông số kỹ thuật=Các thông số kỹ thuật khác của xe cơ giới có thay đổi sau cải tạo; confidence=0.92

### C. Checklist review

- [ ] Header/cột được nhận diện đúng
- [ ] Từng hàng, thứ tự và nội dung khớp PDF
- [ ] Merged cell/hàng tiếp nối giữa các trang đúng
- [ ] Số, đơn vị, ký hiệu, `x`, `---`, ô trống đúng nghĩa
- [ ] Không có fact thừa hoặc mất fact
- [ ] Có thể truy ngược fact về đúng trang/hàng/ô nguồn
- **Kết luận:** `PASS` / `FIX`
- **Ghi chú:**
